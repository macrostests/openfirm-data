"""Émirats arabes unis : le registre national (National Economic Register) est derrière un captcha. Base PARTIELLE tirée de listes officielles publiées :
 - zone franche Dubai South (DWC) : annuaire complet des sociétés licenciées, avec numéro de licence et dates ;
 - ministère de l'Industrie (MoIAT) : entreprises certifiées « National In-Country Value », fichier ouvert ;
 - ministère de l'Économie et du Tourisme (MoET) : entreprises du programme national des PME, succursales de sociétés étrangères 2023-2025 ;
 - Dubai Healthcare City : annuaire de la zone.
Une entreprise déjà connue (Peppol, LEI) garde son numéro. Ni dirigeant, ni téléphone, ni adresse électronique."""
import hashlib, html as H, io, json, re, urllib.parse

DS = "Dubai South (DWC), annuaire des sociétés de la zone franche"
ICV = "MoIAT, entreprises certifiées National In-Country Value (données ouvertes)"
PME = "MoET, programme national des PME (données ouvertes)"
SUC = "MoET, succursales de sociétés étrangères (données ouvertes)"
DHCC = "Dubai Healthcare City, annuaire de la zone"
LIC = "publication officielle, licence non précisée"
EMIRATS = [("Abu Dhabi", r"abu ?-?dhabi|abudhabi|mussafah|musaffah|al ain\b|أبو ?ظبي|ابو ?ظبي|العين"), ("Sharjah", r"sharjah|الشارقة"), ("Ajman", r"ajman|عجمان"), ("Ras Al Khaimah", r"ras ?-?al ?-?khaim|\brak\b|رأس الخيمة|راس الخيمة"),
           ("Fujairah", r"fujairah|الفجيرة"), ("Umm Al Quwain", r"umm ?-?al ?-?qu?[aiu]*wain|\buaq\b|أم القيوين|ام القيوين"), ("Dubai", r"dubai|jebel ali|\bdeira\b|دبي")]
VIDE = {"", "NAN", "NONE", "NULL", "NA", "N/A", "-"}


def propre(v):
    v = re.sub(r"\s+", " ", H.unescape(str(v if v is not None else ""))).strip(" ,;|")
    return None if v.upper() in VIDE else v


def sans_contact(v):   # adresse : ni numéro de téléphone, ni adresse électronique, ni site
    v = propre(v)
    return propre(re.sub(r"(?i)\b(?:tel|phone|mob(?:ile)?|fax)\b\W*[\d +()/-]*|\+?\d[\d ()-]{7,}\d|\S+@\S+|https?://\S+", " ", v)) if v else None


def emirat(v):
    return next((n for n, m in EMIRATS if re.search(m, str(v or ""), re.I)), None)


def cle(n):
    n = re.sub(r"(?i)\blimited liability company\b", "LLC", str(n or "")).upper()
    return re.sub(r"[\W_]", "", n)


def lire(P, u, mini, **k):
    c, h, b = P.lire(u, timeout=120, **k)
    print(f"[ae] {urllib.parse.urlsplit(u).netloc} : {c} {h.get('Content-Type')} {len(b)} o", flush=True)
    if c != 200 or len(b) < mini:
        raise RuntimeError(f"ae : réponse inattendue ({c}, {len(b)} octets)")
    return b


def dubai_south(R, P):
    d = json.loads(lire(P, "https://www.dubaisouth.ae/api/sales-force/company-directory", 1000000))["data"]["CompanyDirectory"]; auj = R.time.strftime("%Y-%m-%d"); out = []
    for q in d:
        n = propre(q.get("companyName")); num = propre(q.get("licenseNumber"))
        if n and num:
            a = [propre(v) for v in (q.get("lstActivities") or [])]; fin = (q.get("licenseexpiryDate") or "")[:10]
            out.append({"numero": "DWC-" + num, "numero_registre": "DWC-" + num, "nom": n, "forme_brute": propre(q.get("legalFrame")), "statut": "actif" if fin >= auj else "autre", "date_debut": (q.get("licenseIssueDate") or "")[:10] or None, "ville": "Dubai",
                        "activite_brute": next((v for v in a if v), None), "x_activites": " | ".join(v for v in a if v) or None, "x_adresse": sans_contact(q.get("address")), "x_licence_expire": fin or None, "x_zone_franche": "Dubai South", "x_region": "Dubai", "source": DS, "individuelle": False})
    return out


def icv(R, P):
    t = R.pd.read_excel(io.BytesIO(lire(P, "https://www.moiat.gov.ae/api/OpenDataDocumentLibrary/ICVSupplierExportToExcel/?icvsupplierscompany=&icvsupplierscategory=", 500000)), dtype=str)
    out = []
    for n, a, s in zip(t["Name"], t["Address"], t["AreaOfBusiness"]):
        n = propre(n)
        if n and len(n) > 2:
            e = emirat(a) or emirat(n); out.append({"numero": "ICV-" + hashlib.sha256(cle(n).encode()).hexdigest()[:12], "nom": n, "statut": "autre", "ville": e, "activite_brute": propre(s), "x_adresse": sans_contact(a), "x_region": e, "x_certificat_icv": "oui", "source": ICV})
    return out


def moet(R, P):
    b = lire(P, "https://www.moet.gov.ae/en/moec-opendata?delta=60", 100000).decode("utf-8", "replace"); pme, suc, etats = [], {}, {}
    L = [urllib.parse.unquote(urllib.parse.urljoin("https://www.moet.gov.ae/", H.unescape(q))) for q in dict.fromkeys(re.findall(r'href="([^"]*documents/[^"]+)"', b))]
    ouvre = lambda u: R.pd.read_excel(io.BytesIO(lire(P, urllib.parse.quote(u, safe=":/?&=%"), 5000)), sheet_name=None, header=None, dtype=str)
    for u in [u for u in L if "final lists" in u or "final+lists" in u]:
        for k, v in ouvre(u).items():
            i = next((i for i in range(min(10, len(v))) if "Business Name" in list(v.iloc[i])), None)
            if i is not None:
                t = v.iloc[i + 1:].copy(); t.columns = [str(q).strip() for q in v.iloc[i]]
                for q in t.to_dict("records"):
                    n, ar = propre(q.get("Business Name")), propre(q.get("Business Name (Arabic)"))
                    if n or ar:
                        e = emirat(q.get("Business City")); pme.append({"numero": "SME-" + hashlib.sha256(cle(n or ar).encode()).hexdigest()[:12], "nom": n or ar, "x_nom_arabe": ar, "statut": "autre", "ville": propre(q.get("Business City")), "x_region": e, "activite_brute": propre(q.get("Sector")), "source": PME})
    for u in sorted([u for u in L if "فروع الشركات الأجنبية" in u], key=lambda u: max(re.findall(r"20\d\d", u.split("/")[-2]) or ["0"]), reverse=True):   # la plus récente d'abord
        for k, v in ouvre(u).items():
            i = next((i for i in range(min(10, len(v))) if "رقم القيد" in [str(q).strip() for q in v.iloc[i]]), None)
            if i is None:
                continue
            t = v.iloc[i + 1:].copy(); t.columns = [str(q).strip() for q in v.iloc[i]]
            for q in t.to_dict("records"):
                num = propre(q.get("رقم القيد")); n = propre(q.get("اسم الشركة باللغة الإنجليزية")) or propre(q.get("اسم الشركة باللغة العربية")); s = propre(q.get("حالة القيد")) or ""
                if num and n and num not in suc:
                    etats[s] = etats.get(s, 0) + 1; e = emirat(q.get("الإمارة")); d = str(q.get("تاريخ اول القيد") or "")[:10]
                    suc[num] = {"numero": "MOET-FB-" + num, "numero_registre": num, "nom": n, "forme_brute": "Branch of a foreign company", "statut": "actif" if re.fullmatch(r"نشطة?|ساري?ة?|قائمة?|فعالة?|مقيدة?", s) else "autre", "date_debut": d if re.fullmatch(r"\d{4}-\d\d-\d\d", d) else None, "ville": e, "x_region": e,
                                "activite_brute": propre(q.get("النشاط الرئيسي للشركة")), "x_nom_arabe": propre(q.get("اسم الشركة باللغة العربية")), "x_societe_mere": propre(q.get("اسم الشركة الأم بالإنجليزية")), "x_pays_mere": propre(q.get("الجنسية")), "x_forme_mere": propre(q.get("الشكل القانوني للشركة الأم")), "source": SUC, "individuelle": False}
    print(f"[ae] succursales, états publiés : {etats}", flush=True)
    return pme, list(suc.values())


def dhcc(R, P):
    out, k, fin = [], 1, 1; titres = {}
    while k <= min(fin, 80):
        x = lire(P, f"https://www.dhcc.ae/community_all_pagination?page={k}", 1000, entetes={"X-Requested-With": "XMLHttpRequest"}).decode("utf-8", "replace"); fin = max([fin] + [int(q) for q in re.findall(r"page=(\d+)", x)])
        for b in x.split('<div class="communityBox">')[1:]:
            n = re.search(r'(?s)class="communityHead">(.*?)</h2>', b); n = propre(re.sub("<[^>]+>", " ", n.group(1))) if n else None
            f = {propre(a): propre(re.sub("<[^>]+>", " ", c)) for a, c in re.findall(r'(?s)class="typeHead">(.*?)</p>\s*<p class="typeResult">(.*?)</p>', b)}
            for t in f: titres[t] = titres.get(t, 0) + 1
            if n and not re.match(r"(?i)(?:dr|prof|mr|mrs|ms)\b\.?(?!.*(?:clinic|cent|llc|medical|fz))", n):
                out.append({"numero": "DHCC-" + hashlib.sha256(cle(n).encode()).hexdigest()[:12], "nom": n, "statut": "autre", "ville": "Dubai", "x_region": "Dubai", "x_zone_franche": "Dubai Healthcare City", "activite_brute": next((v for t, v in f.items() if re.search("(?i)activit|categ|special|type", t or "")), None), "source": DHCC})
        k += 1
    print(f"[ae] DHCC : {k - 1} pages, champs {titres}", flush=True)
    return out


def assembler(R):
    P = R.Poli(); pd = R.pd; pme, suc = moet(R, P); L = {"Dubai South": dubai_south(R, P), "succursales": suc, "ICV": icv(R, P), "PME": pme}
    try:
        L["DHCC"] = dhcc(R, P)
    except (R.Refus, RuntimeError, OSError) as e:   # petite source : son absence ne bloque pas
        print(f"[ae] DHCC non lu : {type(e).__name__} {str(e)[:120]}", flush=True); L["DHCC"] = []
    print("[ae] lignes lues", {k: len(v) for k, v in L.items()}, flush=True)
    for k, m in (("Dubai South", 4500), ("ICV", 6500), ("PME", 7000), ("succursales", 100)):
        if len(L[k]) < m:
            raise RuntimeError(f"ae : {k}, {len(L[k])} lignes seulement")
    d = pd.DataFrame([q for v in L.values() for q in v]); d["_k"] = d["nom"].map(cle); d = d[d["_k"].str.len() > 2]; n0 = len(d)
    if d["numero"].str.startswith("DWC-").sum() != d.loc[d["numero"].str.startswith("DWC-"), "numero"].nunique():
        print("[ae] numéros de licence en double", flush=True)
    prem = d.groupby("_k", sort=False)["numero"].transform("first"); licence = d["numero"].str.startswith(("DWC-", "MOET-"))   # même nom dans deux listes : une fiche, complétée ; deux licences distinctes restent deux fiches
    d["_g"] = d["numero"].where(licence, prem); d = d.groupby("_g", sort=False).first().reset_index(drop=True); d = d.drop_duplicates("numero")
    print(f"[ae] {n0} lignes, {len(d)} entreprises après réunion des listes", flush=True)
    return d


def recolte(R):
    pd = R.pd; d = assembler(R); d["pays"] = "ae"; d["licence"] = LIC; d["id"] = "ae:" + d["numero"]
    R.r2().download_file("openfirm-site", "_state/europe/ae/entreprises.parquet", "/tmp/ae-anc.parquet"); a = pd.read_parquet("/tmp/ae-anc.parquet"); a["_k"] = a["nom"].map(cle)
    print(f"[ae] base d'avant : {len(a)} ; sources {a['source'].value_counts().head(8).to_dict()} ; numéros distincts {a['numero'].nunique()} ; LEI {int(a['lei'].notna().sum())}", flush=True)
    u = a[~a["_k"].duplicated(keep=False) & ~a["id"].isin(set(d["id"]))].set_index("_k"); m = d["_k"].isin(u.index) & ~d["_k"].duplicated(keep=False)   # déjà connue sous un autre numéro : elle garde le sien
    for c in ("numero", "id", "lei", "numero_registre", "date_debut", "date_fin", "code_postal", "ville", "forme_brute", "activite_brute", "statut"):
        v = d["_k"].map(u[c]) if c in u else pd.Series(None, index=d.index); s = d[c] if c in d else pd.Series(None, index=d.index, dtype=object)
        if c in ("numero", "id"):
            d[c] = v.where(m & v.notna(), s)
        elif c == "statut":
            d[c] = s.where(s.eq("actif") | ~m | v.isna(), v)
        else:
            d[c] = (v.where(m & v.notna(), s) if c in ("lei", "numero_registre") else s.where(s.notna() | ~m, v))
    r = a[~a["id"].isin(set(d["id"]))].copy(); r.loc[r["source"].eq(DS), "statut"] = "autre"   # sortie de l'annuaire : situation inconnue, la fiche reste
    print(f"[ae] {int(m.sum())} entreprises déjà connues par leur nom, {len(r)} fiches d'avant gardées telles quelles, {len(d) - int(m.sum())} autres lignes", flush=True)
    x = pd.concat([d.drop(columns="_k"), r.reindex(columns=[c for c in r.columns if c in R.COLS])], ignore_index=True); assert not x["id"].duplicated().any()
    f = x["nom"].str.contains(r"(?i)sole proprietor|sole establishment|مؤسسة فردية", regex=True, na=False) & ~x["nom"].str.contains(r"(?i)l\W?l\W?c", regex=True, na=False); x["individuelle"] = x["individuelle"].astype(object).where(~f, True)
    print("[ae] noms vides", int(x["nom"].isna().sum()), "; individuelles", int(x["individuelle"].eq(True).sum()), "; sources", x["source"].value_counts().to_dict(), "; statuts", x["statut"].value_counts().to_dict(), "; dates", x["date_debut"].dropna().astype(str).str.len().value_counts().to_dict(), "; détails", {c: int(x[c].notna().sum()) for c in x if c.startswith("x_")}, flush=True)
    R.ecrire("ae", x, {"source": "Listes officielles (Dubai South, MoIAT, MoET, Dubai Healthcare City), annuaire Peppol et LEI", "licence": LIC, "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "registre": False,
                       "note": "le registre national (National Economic Register) est protégé par un captcha ; zone franche Dubai South complète, entreprises certifiées ICV, programme national des PME, succursales étrangères, Dubai Healthcare City, annuaire Peppol ; situation connue seulement pour les sociétés avec licence ou LEI"})


def sonde(R):
    d = assembler(R); print("[ae] colonnes", {c: int(d[c].notna().sum()) for c in d}, "statuts", d["statut"].value_counts().to_dict())

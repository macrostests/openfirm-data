"""Maldives : listes officielles du registre des sociétés publiées par le ministère du Développement économique (sociétés dissoutes, sociétés désignées pour dissolution,
avis de liquidation, investisseurs étrangers), établissements et agences du ministère du Tourisme, courtiers en douane. Le portail du registre (business.egov.mv) et le fisc
(mira.gov.mv) refusent les robots : non lus. Aucun nom d'exploitant personne physique n'est gardé."""
import hashlib, html as H, io, json, re, subprocess, urllib.parse


def textes(b, n="/tmp/mv_s.pdf"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(n, "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", n, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def net(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"(?s)<[^>]+>", " ", x))).strip()


def voir(P, R, u, n=14, mots=None, liens=25):
    try:
        c, e, b = P.lire(u, timeout=120)
    except Exception as x:
        print("==", u[:110], type(x).__name__, str(x)[:120], flush=True); return None
    print(f"== {u[:150]} : {c}, {len(b)} o, {e.get('Content-Type')}", flush=True)
    if b[:4] == b"%PDF":
        t = textes(b); L = [l for l in t.splitlines() if l.strip()]
        print(f"   {t.count(chr(12))} p, {len(L)} lignes, Ltd {len(re.findall(r'(?i)ltd|limited', t))}", flush=True)
        for l in L[:n]:
            print("   >", l[:190], flush=True)
        return t
    t = b.decode("utf-8", "replace"); s = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    print("   texte", net(s)[:n * 60], flush=True); L = {}
    for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", s):
        if re.search(mots or r"(?i)list|regist|licen[cs]|compan|download|supplier|operator|pdf|xls|csv|page", h + net(x)):
            L[urllib.parse.urljoin(u, h)] = net(x)
    for h, x in list(L.items())[:liens]:
        print("   -", h[:170], "|", x[:70], flush=True)
    return t


def base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet"); a = R.pd.read_parquet("/tmp/b.parquet")
        print(f"BASE {cc} {len(a)}", a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), flush=True)
    except Exception as x:
        print("BASE", cc, type(x).__name__, x, flush=True)


DIS = "Registre des sociétés des Maldives, sociétés dissoutes (2021)"
INA = "Registre des sociétés des Maldives, sociétés désignées pour dissolution"
LIQ = "Registre des sociétés des Maldives, avis de liquidation"
FDI = "Registre des investissements étrangers des Maldives (août 2025)"
TOU = "Ministère du Tourisme des Maldives, établissements enregistrés"
DOU = "Douanes des Maldives, courtiers actifs"
CHA = "Ministère du Développement économique des Maldives, chantiers navals (2026)"
SRC = {DIS, INA, LIQ, FDI, TOU, DOU, CHA}
TR, TM = "https://trade.gov.mv/wp-content/uploads/", "https://www.tourism.gov.mv/"
SOC = r"(?i)\b(?:ltd|limited|llp|plc|l\.l\.p|corporation|cooperative|co-operative|inc|gmbh)\b"


def cle(n):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"(?i)\b(?:pvt|ltd|limited|private)\b", "", str(n)).lower())


def numero(x):   # « C14262022 », « C-0138/2016 », « C.0016/2001 » : une seule forme
    m = re.fullmatch(r"([A-Z]{1,3})[-. ]?0*(\d{1,4})/?((?:19|20)\d{2})", x.strip())
    return f"{m.group(1)}-{int(m.group(2)):04d}/{m.group(3)}" if m else None


def lignes(P, u):
    c, e, b = P.lire(u, timeout=200)
    if b[:4] != b"%PDF":
        raise RuntimeError(f"pas un PDF : {u[-50:]} {c}")
    return [l for l in textes(b).splitlines() if l.strip()]


def classeur(P, R, p):
    t = P.lire(TM + "en/registered/" + p)[2].decode("utf-8", "replace"); u = H.unescape(re.search(r"href=[\"']([^\"']+\.xlsx)", t).group(1))
    d = R.pd.read_excel(io.BytesIO(P.lire(urllib.parse.urljoin(TM, u))[2]), dtype=str, engine="xlrd", engine_kwargs={"ignore_workbook_corruption": True}); d.columns = [str(c).strip() for c in d.columns]
    print(f"[mv] tourisme {p} : {len(d)} lignes, colonnes {list(d.columns)}", flush=True); return d


def bloc(v):   # cellule « nom, puis adresse sur plusieurs lignes » ; seules les lignes qui ont la forme d'une adresse sont gardées
    L = [re.sub(r"\s+", " ", q).strip(" ,") for q in str(v).splitlines()] if isinstance(v, str) else []
    L = [q for q in L if q]
    a = [q for q in L[1:] if re.search(r"(?i)\d|,|atoll|magu|floor|city|male|goalhi|building|tower|maldives", q) and not re.search(r"(?i)c/o|attn|\bmrs?\b|\bms\b|@|tel|phone", q)]
    return (L[0] if L else ""), ", ".join(a) or None


def lire(P, R):
    N, S = {}, {}   # sociétés par numéro ; entreprises sans numéro, par nom
    for l in lignes(P, TR + "list-dissolved-companies-by-roc.pdf"):
        m = re.match(r"\s*\d+\s+([A-Z]{1,3}[-.]?\d[\d/]*)\s+(\S.*?)\s*$", l)
        if m and numero(m.group(1)):
            N[numero(m.group(1))] = {"nom": m.group(2), "statut": "radie", "source": DIS}
    n1 = len(N); deux = 0; sans = 0
    for l in lignes(P, TR + "List-of-Inactive-Companies.pdf"):
        m = re.match(r"\s*\d+\s+(C\S*)\s+(\S.*?)\s+Non payment of annual fees\s*$", l)
        if not m:
            continue
        k = numero(m.group(1))
        if not k:
            k = "I" + hashlib.sha1(cle(m.group(2)).encode()).hexdigest()[:12]; sans += 1
        deux += k in N; N[k] = {"nom": m.group(2), "statut": "autre", "source": INA, "x_etat": "désignée pour dissolution par le registre (droits annuels impayés)"}
    print(f"[mv] dissoutes {n1}, avec les sociétés désignées {len(N)} ; dans les deux listes {deux} ; numéro incomplet {sans}", flush=True)
    k0 = len(N); lus = 0
    for p in (1, 2, 3):
        J = json.loads(P.lire(f"https://trade.gov.mv/wp-json/wp/v2/posts?search=liquidation&per_page=100&page={p}&_fields=date,title,content")[2])
        for x in J if isinstance(J, list) else []:
            m = re.match(r"(?i)liquidation of (.+)", net(x["title"]["rendered"])); q = {numero(z) for z in re.findall(r"\bC-?\d{3,4}/?(?:19|20)\d{2}\b", net(x["content"]["rendered"]))} - {None}
            if m and len(q) == 1:
                k = q.pop(); lus += 1; r = N.setdefault(k, {"nom": m.group(1), "statut": "autre", "source": LIQ})
                if r["statut"] != "radie":
                    r["x_etat"] = "avis de liquidation publié le " + x["date"][:10]
        if not isinstance(J, list) or len(J) < 100:
            break
    print(f"[mv] avis de liquidation {lus}, nouvelles sociétés {len(N) - k0}", flush=True)
    noms = {}
    for k, r in N.items():
        if r["statut"] != "radie":
            noms.setdefault(cle(r["nom"]), k)

    def societe(nom, src, actif, **x):
        c = cle(nom)
        if len(c) < 2:
            return
        r = N[noms[c]] if c in noms else S.setdefault("N" + hashlib.sha1(c.encode()).hexdigest()[:12], {"nom": nom, "statut": "autre", "source": src})
        if actif and c not in noms:
            r["statut"] = "actif"
        r["soc"] = True
        for a, v in x.items():
            if a in ("acts", "etabs"):
                r.setdefault(a, []); r[a] += [q for q in v if q and q not in r[a]]
            elif v and not r.get(a):
                r[a] = v
    F = lignes(P, TR + "FI-Registry-September-2025-1.pdf"); nf = coupe = 0
    for l in F:
        m = re.match(r"\s*(\d{1,4})\s+(\S.*?)\s{2,}(\S.*?)\s{2,}((?:19|20)\d{2})\b\s*(.*)$", l)
        if m:
            if not re.search(SOC, m.group(2)):   # nom coupé sur deux lignes : écarté plutôt que faux
                coupe += 1; continue
            s = re.split(r"\s{3,}", m.group(5).strip())[0]; s = None if re.search(r"(?i)^(n/a|[\d,.]+|\*.*|.*:|)$", s) else s
            societe(m.group(2), FDI, False, x_annee_enregistrement=m.group(4), x_type_investissement=m.group(3), acts=[s]); nf += 1
    print(f"[mv] investisseurs étrangers : {nf} lus, {coupe} noms sans forme juridique écartés", flush=True)
    nd = 0
    for l in lignes(P, "https://www.customs.gov.mv/d/Customs%20Broker%20List%20-%20Active.pdf"):
        m = re.match(r"\s*\d+\s+(B\d{3,5})\s+(\S.*?)(?:\s{2,}\S.*)?$", l)
        if m and "@" not in m.group(2) and re.search(SOC, m.group(2)):
            societe(m.group(2), DOU, True, acts=["Customs broker"]); nd += 1
    nc = 0
    for l in lignes(P, TR + "Boat-Yard-List-December-2026.pdf"):
        m = re.match(r"\s*\d+\s+(\S.*?)\s{2,}(\S.*)$", l)
        if m:
            societe(m.group(1), CHA, True, x_adresse=m.group(2).strip(), acts=["Boatyard"]); S.get("N" + hashlib.sha1(cle(m.group(1)).encode()).hexdigest()[:12], {})["soc"] = bool(re.search(SOC, m.group(1))); nc += 1
    print(f"[mv] courtiers en douane {nd}, chantiers navals {nc}", flush=True)
    for p, cols in (("facilities", ("Operator", "Management", "Owner/Lesse")), ("travel_agencies", ("Company",)), ("dive_centers", ("Operator", "Owner"))):
        d = classeur(P, R, p); ns = ne = 0
        for _, r in d.iterrows():
            v = lambda c: re.sub(r"\s+", " ", r[c]).strip() if c in d.columns and isinstance(r[c], str) else None
            nom = bloc(r.get("Name"))[0]; act = v("Facility Type") or {"travel_agencies": "Travel agency", "dive_centers": "Dive center"}[p]; ok = False
            for c in cols:
                s, a = bloc(r.get(c)); s = re.sub(r"(?i)^(.*?\b(?:ltd|limited|llp|plc)\b\.?).*$", r"\1", s)
                if re.search(SOC, s):
                    societe(s, TOU, True, x_adresse=a, acts=[act] if c in ("Operator", "Company") or not ok else [], etabs=[nom]); ok = True; ns += 1
            if not ok and nom and len(nom) > 1:
                o = bloc(r.get(cols[0]))[0]; k = "T" + hashlib.sha1("|".join((act, cle(nom) or nom, v("Island") or "")).encode()).hexdigest()[:12]; ne += 1
                S.setdefault(k, {"nom": nom, "statut": "actif", "source": TOU, "soc": True if re.search(SOC, nom) else None, "ind": bool(re.search(r"\(?\bSP\b\)?", o)), "ville": v("Island"), "x_region": v("Atoll"), "x_adresse": v("Address"), "acts": [act]})
        print(f"[mv] tourisme {p} : {ns} mentions de sociétés, {ne} établissements sans société", flush=True)
    return N, S


def recolte(R):
    P = R.Poli(); N, S = lire(P, R); L = []
    if len(N) < 11000 or len(S) < 1000:
        raise RuntimeError(f"lecture trop courte : {len(N)} et {len(S)}")
    for k, r in [*N.items(), *S.items()]:
        m = re.search(r"/(\d{4})$", k); num = k in N
        L.append({"id": "mv:" + k, "pays": "mv", "numero": k, "nom": r["nom"], "forme_brute": next((f for f, x in (("Private Limited Company", r"(?i)\b(pvt|private)\b.*\b(ltd|limited)\b"), ("Public Limited Company", r"(?i)\bplc\b"), ("Limited Liability Partnership", r"(?i)\bllp\b"), ("Limited Company", r"(?i)\b(ltd|limited)\b")) if re.search(x, r["nom"])), None),
                  "statut": r["statut"], "ville": r.get("ville"), "activite_brute": (r.get("acts") or [None])[0], "source": r["source"], "licence": "licence non précisée (source officielle)",
                  "individuelle": False if num or r.get("soc") else (True if r.get("ind") else None), "numero_registre": k if m else None, "lei": None, "date_debut": None, "x_etat": r.get("x_etat"), "x_annee_enregistrement": m.group(1) if m else r.get("x_annee_enregistrement"),
                  "x_adresse": r.get("x_adresse"), "x_region": r.get("x_region"), "x_type_investissement": r.get("x_type_investissement"), "x_activites": " ; ".join(r.get("acts") or []) or None, "x_etablissements": " ; ".join((r.get("etabs") or [])[:40]) or None})
    d = R.pd.DataFrame(L)
    R.r2().download_file("openfirm-site", "_state/europe/mv/entreprises.parquet", "/tmp/mv_a.parquet"); a = R.pd.read_parquet("/tmp/mv_a.parquet")
    ix = {i: n for n, i in enumerate(d["id"])}; nom = {}
    for n, (c, s) in enumerate(zip(d["nom"].map(cle), d["statut"])):
        if s != "radie" or c not in nom:
            nom[c] = n
    garde = []; lei = 0
    for j, o in enumerate(a.to_dict("records")):   # la base d'avant : réunie par identifiant, numéro ou nom ; sinon gardée telle quelle
        n = ix.get(o["id"]); z = numero(str(o.get("numero_registre") or "")) if n is None else None
        n = ix.get("mv:" + z) if n is None and z else n
        n = nom.get(cle(o["nom"])) if n is None else n
        if n is None:
            if o["source"] not in SRC or str(o["numero"]).startswith("C-"):
                garde.append(j)
            continue
        if isinstance(o.get("lei"), str) and o["lei"]:
            d.at[n, "lei"] = o["lei"]; lei += 1
            if isinstance(o.get("date_debut"), str):
                d.at[n, "date_debut"] = o["date_debut"]
            if d.at[n, "statut"] == "autre" and not d.at[n, "x_etat"] and o["statut"] == "actif":
                d.at[n, "statut"] = "actif"
    print(f"[mv] base d'avant {len(a)} : {len(garde)} gardées telles quelles, {len(a) - len(garde)} réunies, {lei} identifiants LEI reportés ; lignes nouvelles {len(d)}, ids en double {int(d['id'].duplicated().sum())}", flush=True)
    d = R.pd.concat([d, a.iloc[garde]], ignore_index=True)
    print("[mv] sources", d["source"].value_counts().to_dict(), "statuts", d["statut"].value_counts().to_dict(), flush=True)
    R.ecrire("mv", d, {"source": "Registre des sociétés des Maldives (listes publiées), ministères du Tourisme et du Développement économique, douanes, GLEIF, Banque mondiale", "licence": "licence non précisée (sources officielles) ; GLEIF : CC0", "lu_le": "2027-01-01", "partiel": True,
                       "note": "Sociétés dissoutes jusqu'en 2021 et sociétés désignées pour dissolution (droits impayés) ; les sociétés en règle ne sont connues que par les listes sectorielles."})

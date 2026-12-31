"""Azerbaïdjan : le registre du commerce (fisc, e-taxes.gov.az) ne répond pas à GitHub. Base réunie à partir de listes officielles publiques :
registre des établissements et des exploitants alimentaires (AQTA, afsa.gov.az, tableau public paginé), exportateurs (azexport.az, fichiers ouverts), jeunes pousses certifiées (KOBİA),
registre des constructions (tdr.e-tikinti.gov.az, seulement les noms qui portent une forme de société). PARTIEL. VÖEN gardé pour les sociétés seulement (dernier chiffre 1) ;
personnes physiques : individuelle, sans VÖEN ni adresse. Représentants et téléphones jamais gardés. opendata.az : les fichiers sont sur admin.opendata.az, qui répond 403 : ne pas y retourner."""
import re, json, time, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


SOC = re.compile(r"\b(MMC|ASC|QSC|MTK|LLC|OJSC|CJSC)\b|məhdud|səhmdar|kooperativ|cəmiyyət|publik h|filial|nümayəndəlik|birliyi|fondu|idarəsi|məktəb|bağça|nazirliyi|\bbank", re.I)
STRICT = re.compile(r"\b(MMC|ASC|QSC|MTK)\b|məhdud m|səhmdar c|kooperativ", re.I)
PERS = re.compile(r"\b(oğlu|oglu|qızı|qizi)\b", re.I)
bas = lambda t: str(t or "").replace("İ", "i").replace("I", "ı").lower()
net = lambda t: re.sub(r"\s+", " ", H.unescape(str(t or ""))).strip(" ,;") or None


def cle(n):   # nom sans forme ni ponctuation, pour rapprocher les listes
    n = re.sub(r"məhdud\s+məsuliyyətli\s+cəmiyyəti?|(açıq|qapalı)\s+səhmdar\s+cəmiyyəti?|\b(mmc|asc|qsc|llc)\b", " ", bas(n)); return re.sub(r"[\W_]", "", n)


def forme_de(n):
    b = bas(n)
    for m, f in ((r"məhdud\s+məs|\bmmc\b|\bllc\b", "Məhdud Məsuliyyətli Cəmiyyət"), (r"açıq\s+səhmdar|\basc\b|\bojsc\b", "Açıq Səhmdar Cəmiyyəti"), (r"qapalı\s+səhmdar|\bqsc\b|\bcjsc\b", "Qapalı Səhmdar Cəmiyyəti"), (r"səhmdar", "Səhmdar Cəmiyyəti"), (r"kooperativ|\bmtk\b", "Kooperativ"), (r"publik h", "Publik Hüquqi Şəxs"), (r"filial", "Filial"), (r"nümayəndəlik|nümayəndəliyi", "Nümayəndəlik")):
        if re.search(m, b):
            return f
    return None


def ville(a):
    m = re.match(r"\s*(?:AZ\s*\d{4}\s*,?\s*)?([^\W\d_]+(?:[ -][^\W\d_]+)?)\s+(?:şəhər|şəh|ş\.|rayon|ray|r\.)", str(a or ""), re.I); return m.group(1) if m else None


def lire(R, P, u, essais=6, **k):
    for n in range(essais):
        try:
            c, e, b = P.lire(u, timeout=180, **k)
            if c == 200:
                return b
            m = f"HTTP {c}"
        except R.Refus:
            raise
        except Exception as x:
            m = f"{type(x).__name__} {str(x)[:80]}"
        print(f"[az] {m}, nouvel essai", flush=True); time.sleep(20 * (n + 1))
    raise RuntimeError("az : le site ne répond plus")


def aqta(R, P, chemin):   # tableau public paginé ; ne garde en mémoire que les champs utiles
    from collections import Counter
    B = f"https://afsa.gov.az/{chemin}?"; page, V, statuts, fin, t0 = 1, {}, Counter(), None, time.time()
    while fin is None or page <= fin:
        j = json.loads(lire(R, P, f"{B}page={page}&pageSize=100", entetes={"Accept": "application/json"})); D = j.get("Data") or []
        fin = j.get("PageCount") or 0
        if not D and page < fin:
            raise RuntimeError(f"az : page {page} vide sur {fin}")
        for x in D:
            I = ((x.get("Info") or {}).get("ActivityInfo")) or []
            statuts[x.get("CurrentStatus")] += 1
            V[x["Id"]] = {"n": net(x.get("SubjectName")), "v": re.sub(r"\D", "", str(x.get("IdentityNumber") or "")), "u": net(x.get("UnicalNumber")), "d": str(x.get("RegistrationDate") or "")[:10], "a": net(x.get("CurrentAddress")),
                          "r": net(x.get("RegionalSectionName")), "e": net(x.get("OrganizationName")), "act": sorted({" / ".join(dict.fromkeys(q for q in (net(i.get("ActivityDirection")), net(i.get("ActivityType")), net(i.get("ActivityArea"))) if q)) for i in I} - {""}), "s": x.get("CurrentStatus")}
        if page % 50 == 0:
            print(f"[az] {chemin} : page {page}/{fin}, {len(V)} établissements, {time.time() - t0:.0f} s", flush=True)
        page += 1
    print(f"[az] {chemin} : {len(V)} lus, {j.get('DataCount')} annoncés ; états {statuts.most_common(8)}", flush=True)
    if len(V) < .97 * (j.get("DataCount") or 0):
        raise RuntimeError("az : lecture incomplète")
    return list(V.values())


def constructions(R, P):   # maîtres d'ouvrage qui portent une forme de société
    T = "https://tdr.e-tikinti.gov.az/api/search?"; N = {}
    for k in ("permission", "exploitation", "reporting"):
        for q in ("MMC", "Məhdud Məsuliyyətli", "Səhmdar Cəmiyyəti", "ASC", "QSC", "Kooperativ", "MTK"):
            vus, p, total = set(), 0, None
            while p < 700:
                j = json.loads(lire(R, P, T + urllib.parse.urlencode({"category": k, "current": p, "pageSize": 25, "searchText": q}))); D = j.get("data") or []; total = int(j.get("count") or 0)
                neuf = [x for x in D if x["id"] not in vus]; vus |= {x["id"] for x in D}; p += 1
                for x in D:
                    n = net(x.get("customer"))
                    if n and STRICT.search(n) and not PERS.search(bas(n)) and len(n) < 160:
                        N.setdefault(cle(n), n)
                if not D or len(vus) >= total or (not neuf and p > 2):
                    break
            print(f"[az] constructions {k} « {q} » : {len(vus)}/{total}, {len(N)} noms", flush=True)
    N.pop("", None); return N


def recolte(R):
    import hashlib
    P = R.Poli(); E = aqta(R, P, "product-subjects") + aqta(R, P, "product-objects") + aqta(R, P, "product-objects-with-activity")
    src = "AQTA (Agence de sécurité alimentaire), registre public des exploitants et établissements alimentaires"; L = {}
    pers = lambda n, v: bool(PERS.search(bas(n)) and not SOC.search(n)) or not (len(v) == 10 and v.endswith("1") or SOC.search(n))
    for x in E:
        if not x["n"]:
            continue
        L.setdefault(x["v"] or "?" + bas(x["n"]), {}).setdefault(x["u"] or x["n"], x)
    O = []; cles = {}; numeros = set(); noms_p = set()
    for v, G in L.items():
        G = sorted(G.values(), key=lambda x: (x["d"] or "9", x["u"] or "")); x = G[-1]; n = x["n"]; v = "" if v[0] == "?" else v; p = pers(n, v)
        num = v if not p and len(v) == 10 and v.endswith("1") else "AQTA-" + (G[0]["u"] or hashlib.sha1(bas(n).encode()).hexdigest()[:12]); A = list(dict.fromkeys(a for y in G for a in y["act"]))
        if num in numeros:
            num += "-" + hashlib.sha1(cle(n).encode()).hexdigest()[:6]
        numeros.add(num); o = {"numero": num, "nom": n, "forme_brute": "Fərdi sahibkar" if p else forme_de(n), "individuelle": p, "ville": ville(x["a"]), "activite_brute": A[0][:200] if A else None, "source": src}
        if p:
            noms_p.add(cle(n))
        else:
            cles[cle(n)] = o; T = list(dict.fromkeys(y["a"] for y in G if y["a"])); W = list(dict.fromkeys(y["e"] for y in G if y["e"] and cle(y["e"]) != cle(n)))
            o.update(x_adresse=T[0] if T else None, x_etablissements=str(len(G)), x_adresses_etablissements=" ; ".join(T[1:15]) or None, x_enseignes=" ; ".join(W[:10]) or None, x_activites=" ; ".join(A[:15]) or None, x_region=x["r"], x_registre_alimentaire=" ; ".join(y["u"] for y in G[:15] if y["u"]) or None, x_registre_alimentaire_depuis=G[0]["d"] if re.match(r"(19|20)\d\d-", G[0]["d"]) else None)
        O.append(o)
    print(f"[az] AQTA : {len(E)} établissements, {len(O)} entreprises, dont {sum(o['individuelle'] for o in O)} individuelles", flush=True)
    par = {o["numero"]: o for o in O}; k0 = len(O); Z = {}
    for k in ("companies", "products"):   # adresses données par les fiches du portail opendata.az
        for x in json.loads(lire(R, P, f"https://azexport.az/api/open-data/{k}/4sqBeZFBrubs7f4nkTyV"))["data"]:
            q = x if k == "companies" else x.get("producer") or {}; n = net(q.get("name")); v = re.sub(r"\D", "", str(q.get("voen") or ""))
            if n:
                z = Z.setdefault(v or n, {"n": n, "v": v, "c": []}); C = (x.get("categories") or []) if k == "companies" else [x.get("category") or {}]; z["c"] += [net(c.get("az")) for c in C if isinstance(c, dict) and c.get("az")]
    for z in Z.values():
        p = pers(z["n"], z["v"]); C = list(dict.fromkeys(z["c"]))
        if p:
            if cle(z["n"]) in noms_p:
                continue
            noms_p.add(cle(z["n"])); num = "AZX-" + hashlib.sha1(cle(z["n"]).encode()).hexdigest()[:12]
        else:
            num = z["v"] if len(z["v"]) == 10 and z["v"].endswith("1") else "AZX-" + hashlib.sha1(cle(z["n"]).encode()).hexdigest()[:12]
        o = par.get(num) or (None if p else cles.get(cle(z["n"])))
        if o is None:
            o = {"numero": num, "nom": z["n"], "forme_brute": "Fərdi sahibkar" if p else forme_de(z["n"]), "individuelle": p, "activite_brute": C[0] if C else None, "source": "Azexport.az, liste ouverte des producteurs et exportateurs (opendata.az)"}; par[num] = o; O.append(o)
            if not p:
                cles[cle(z["n"])] = o
        if not p:
            o["x_exportateur"] = "azexport.az"; o["x_produits"] = " ; ".join(C[:15]) or None
    print(f"[az] Azexport : {len(Z)} noms, {len(O) - k0} nouveaux", flush=True)
    def ajoute(n, pre, source, **x):
        if cle(n) and cle(n) not in cles:
            o = {"numero": pre + hashlib.sha1(cle(n).encode()).hexdigest()[:12], "nom": n, "forme_brute": forme_de(n), "individuelle": False, "source": source, **x}; cles[cle(n)] = o; O.append(o)
    k0 = len(O); t = lire(R, P, "https://www.smb.gov.az/az/nav/startap-sehadetnamesi").decode("utf-8", "replace")
    for T in re.findall(r"(?s)<table.*?</table>", t):
        for l in re.findall(r"(?s)<tr.*?</tr>", T)[1:]:
            C = [txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)]; n = net(C[1]) if len(C) > 2 else None
            if n and STRICT.search(n) and not PERS.search(bas(n)):
                ajoute(n, "KOB-", "KOBİA, sociétés titulaires du certificat « Startap »", x_startup=net(C[2]))
    print(f"[az] KOBİA : {len(O) - k0} nouveaux", flush=True); k0 = len(O)
    try:
        for n in constructions(R, P).values():
            ajoute(n, "TDR-", "ARXKOM, registre d'État des constructions (maîtres d'ouvrage)")
    except Exception as x:
        print(f"[az] constructions : {type(x).__name__} {str(x)[:150]}", flush=True)
    print(f"[az] constructions : {len(O) - k0} nouveaux", flush=True)
    d = R.pd.DataFrame(O); d["pays"] = "az"; d["id"] = "az:" + d["numero"]; d["statut"] = "autre"; d["licence"] = "non précisée (source officielle publique)"; d = d.drop_duplicates("id")
    ind = d["individuelle"].astype(bool); fuite = d[ind].filter(["numero", "nom"]).apply(lambda s: s.astype(str).str.contains(r"\d{10}")).any(axis=1)
    if fuite.any():   # jamais de VÖEN de personne
        print(f"[az] {int(fuite.sum())} individuelles écartées (numéro dans le nom)", flush=True); d = d.drop(index=fuite[fuite].index)
    print("[az] sources", d["source"].value_counts().to_dict(), "; formes", d["forme_brute"].fillna("(sans)").value_counts().to_dict(), "; remplis", d.notna().mean().round(2).to_dict(), flush=True)
    d = R.avec_ancienne("az", d)
    for c in d.columns:
        if c.startswith("x_"):
            d[c] = d[c].astype("string")
    R.ecrire("az", d, {"source": "AQTA, Azexport, KOBİA, ARXKOM", "licence": "non précisée (sources officielles publiques)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "note": "partiel : exploitants alimentaires, exportateurs, jeunes pousses, maîtres d'ouvrage, contrats Banque mondiale et LEI ; registre du commerce non lu ; état des sociétés inconnu"})


def sonde(R):
    P = R.Poli(); c, e, b = P.lire("https://afsa.gov.az/product-objects?page=2&pageSize=100", entetes={"Accept": "application/json"}); D = json.loads(b)["Data"]; N = [(net(x["SubjectName"]), str(x["IdentityNumber"])) for x in D]
    print("[az] lignes", len(D), "; formes", [forme_de(n) for n, v in N if v.endswith("1")][:40], "; villes trouvées", sum(bool(ville(x["CurrentAddress"])) for x in D), flush=True)
    print("[az] constructions", len(constructions(R, P)), flush=True)

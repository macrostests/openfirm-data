"""Liberia : entreprises vues dans les marchés publics (OCDS), les annexes des rapports LEITI (titres miniers, agricoles, forestiers, contribuables du secteur) et les marchés de la Banque mondiale. PARTIEL.
Registre du commerce (lbr.gov.lr) : certificat autosigné, non lu. Ni propriétaires, ni téléphones, ni adresses électroniques ne sont gardés."""
import hashlib, io, json, re, urllib.parse

SOC = re.compile(r"(?i)\b(?:mining|minerals?|mines?|resources?|gold|diamonds?|ltd|limited|inc|incorporated|llc|corp|corporation|compan(?:y|ies)|comp|co|plc|group|enterprises?|investments?|cooperative|co-operative|coop|association|holdings?|ventures?|logging|timber|plantation|petroleum|exploration|construction|trading|services?|international|industr\w+)\b")
GARDE = re.compile(r"(?i)liberia|\blib\b|bvi|sierra|africa|china|ghana|guinea|^\W*\w{2,4}\W*$")


def net(s):   # une parenthèse porte souvent le nom du propriétaire : gardée seulement si elle nomme un pays, une société ou un sigle
    s = re.sub(r"\(([^()]*)(?:\)|$)", lambda m: m.group(0) if GARDE.search(m.group(1)) or SOC.search(m.group(1)) else " ", str(s))
    return re.sub(r"\s+", " ", re.sub(r"(?i)\b(?:represented by|c/o|owned by|attn)\b.*$", "", s)).strip(" .,;:-*")


cle = lambda n: re.sub(r"[^\w]", "", str(n).upper())


def est_societe(R, n):
    return len(n) > 3 and bool(SOC.search(n) or R.SOCIETE.search(n)) and not re.search(r"(?i)^(?:individual|various|total|grand total|n/?a|nc|payments? made|name|company|taxpayer)\b", n)


def banque_mondiale(R, P, pays):
    """Marchés financés par la Banque mondiale (DS00005) : nom du fournisseur seulement."""
    L = []; n = 0; total = None
    while total is None or n < total:
        u = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?" + urllib.parse.urlencode({"datasetId": "DS00005", "resourceId": "RS00005", "top": 500, "skip": n, "type": "json", "filter": f"supplier_country='{pays}'"}, quote_via=urllib.parse.quote)
        c, e, b = P.lire(u)
        if c != 200:
            raise RuntimeError(f"Banque mondiale : HTTP {c}")
        j = json.loads(b); total = int(j["count"]); q = j["data"]; n += len(q); L += [net(x.get("supplier") or "") for x in q]
        if not q:
            break
    N = {cle(v): v for v in L if est_societe(R, v)}; print(f"Banque mondiale : {n} contrats lus sur {total}, {len(N)} noms de société", flush=True); return N


def assembler(R, cc, nouveaux, infos):
    """nouveaux : [(source, licence, préfixe, {clé: nom})]. Les lignes déjà connues gardent leur numéro ; seuls les noms absents s'ajoutent."""
    pd = R.pd; a = R.avec_ancienne(cc, pd.DataFrame({"id": pd.Series(dtype=str), "nom": pd.Series(dtype=str), "source": pd.Series(dtype=str)})); vus = set(a["nom"].map(cle)); print("avant", len(a), flush=True); S = []
    for src, lic, pre, N in nouveaux:
        K = [(k, n) for k, n in N.items() if k and k not in vus]; vus |= {k for k, _ in K}; print(f"{pre} : {len(N)} noms, {len(K)} nouveaux", flush=True)
        S += [{"numero": pre + "-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": n, "forme_brute": "(entreprise, forme non précisée)", "statut": "autre", "individuelle": False, "source": src, "licence": lic, "pays": cc} for k, n in K]
    d = pd.DataFrame(S)
    if len(d):
        d["id"] = cc + ":" + d["numero"]
    d = pd.concat([a, d], ignore_index=True); d["id"] = d["id"].astype(str); d = d.drop_duplicates("id"); k = d["nom"].map(cle)
    for c in sorted({c for v in infos.values() for c in v}):
        w = k.map(lambda q: infos.get(q, {}).get(c)); d[c] = d[c].where(d[c].notna(), w) if c in d else w
    print("après", len(d), "; noms vides", int(d["nom"].isna().sum()), "; colonnes", {c: int(d[c].notna().sum()) for c in d.columns}, flush=True); return d


D = "https://leiti.org.lr/sites/default/files/documents/"
ANNEXES = {"2025": D + "Annexes%20to%20the%2018th%20LEITI%20Report%20%E2%80%93%20Fiscal%20Year%202025.xlsx", "2024": D + "Annexes%20to%20the%2017th%20LEITI%20Report%20%E2%80%93%20Fiscal%20Year%202024_0.xlsx"}
ANCIEN = D + "updated_companies_database.xlsx"
NOMS = ("owner name", "license holder", "taxpayer", "company", "company name")   # colonnes de nom de société ; jamais celles des personnes


def leiti(R, P):
    N, I = {}, {}
    for an, u in [*ANNEXES.items(), ("2013", ANCIEN)]:
        c, e, b = P.lire(u)
        if c != 200 or b[:2] != b"PK":
            raise RuntimeError(f"LEITI {an} : HTTP {c}")
        for f, t in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            m = re.match(r"\s*Annex (\d+)\s*$", f)
            if an != "2013" and (not m or m.group(1) not in "123479"):
                continue
            tete = None; n = 0; ecartes = 0
            for r in t.fillna("").values.tolist():
                v = [net(x) for x in r]; bas = [x.lower() for x in v]
                if tete is None:
                    k = [i for i, x in enumerate(bas) if x in NOMS]
                    if k:
                        tete = bas; pos = k[0]
                    continue
                nom = v[pos]
                if not nom or nom.lower() in NOMS:
                    continue
                if not est_societe(R, nom):
                    ecartes += 1; continue
                q = cle(nom); N.setdefault(q, nom); n += 1; w = I.setdefault(q, {}); g = lambda *h: next((v[i] for i, x in enumerate(tete) if x in h and v[i] and v[i] != "NC"), None)
                for c, z in (("x_licence_type", g("licence / concession type", "licence type")), ("x_licence_numero", g("licence / concession code", "licence code", "license code")), ("x_activites", g("commodity", "assets")), ("x_secteur", g("sector"))):
                    if z and c not in w:
                        w[c] = z[:120]
            print(f"LEITI {an} feuille {f.strip()} : {n} lignes, {ecartes} noms sans mot de société écartés", flush=True)
    return N, I


def marches(R):   # lecture commune des marchés publics, sans l'écriture
    P = {}; o = R.ecrire
    try:
        R.ecrire = lambda cc, df, extra=None: P.update(d=df); R.fournisseurs("lr", (156,), ("liberia",))
    finally:
        R.ecrire = o
    return P["d"]


def construire(R):
    P = R.Poli(); N, I = leiti(R, P); m = marches(R); L = []
    for (s, l), g in m.groupby(["source", "licence"]):
        if "OCDS" in s:
            L.append((s, l, "OCDS", {re.sub(r"\W+", " ", n.upper()).strip(): n for n in g["nom"]}))
    L = [(s, l, p, {cle(n): n for n in q.values()}) for s, l, p, q in L]
    L += [("LEITI, annexes des rapports 2024 et 2025 et liste des sociétés extractives", "publication officielle, licence non précisée", "LEITI", N),
          ("Banque mondiale, contrats des projets financés", "Creative Commons Attribution 4.0 (à citer : The World Bank)", "BM", banque_mondiale(R, P, "Liberia"))]
    return assembler(R, "lr", L, I)


def sonde(R):
    d = construire(R); print(d.groupby("source").size().to_dict()); x = d[d["numero"].astype(str).str.startswith(("LEITI", "BM"))]; print(x.sample(min(40, len(x)), random_state=1)["nom"].tolist())


def recolte(R):
    d = construire(R)
    R.ecrire("lr", d, {"source": "marchés publics (OCDS), LEITI, Banque mondiale, LEI", "licence": "voir chaque ligne", "lu_le": R.pd.Timestamp.now().strftime("%Y-%m-%d"), "partiel": True,
                       "note": "partiel : entreprises vues dans des marchés publics, titres miniers et paiements du secteur extractif, contrats de la Banque mondiale, et LEI ; numéro interne ; registre non lu"})

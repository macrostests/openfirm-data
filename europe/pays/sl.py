"""Sierra Leone : essais."""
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


def construire(R):
    return assembler(R, "sl", [("Banque mondiale, contrats des projets financés", "Creative Commons Attribution 4.0 (à citer : The World Bank)", "BM", banque_mondiale(R, R.Poli(), "Sierra Leone"))], {})


def sonde(R):
    d = construire(R); print(d.groupby("source").size().to_dict()); x = d[d["numero"].astype(str).str.startswith("BM-")]; print(x.sample(min(40, len(x)), random_state=1)["nom"].tolist())

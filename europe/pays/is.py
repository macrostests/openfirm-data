"""Islande. Base provisoire : lecture du registre déjà faite et gardée dans R2, sources ouvertes de l'État. skatturinn.is n'est plus jamais demandé."""
import collections, io, json, re, urllib.parse


KT = re.compile(r"(?<![\d-])([4-7]\d{5}) ?-? ?(\d{4})(?!\d)")


FORMES = re.compile(r"(?i)[\s,.](ehf|ohf|slhf|svf|slf|ses|bs|hf|sf)\b\.?(?=\s*(?:$|,|\())")
NOTE = ("lecture du registre (Fyrirtækjaskrá) commencée le 23.12.2026 et arrêtée quand le site a cessé de répondre : numéros dont le mois d'inscription est janvier, février et une partie de mars, soit environ un cinquième du registre ; "
        "complétée par l'annuaire Peppol et les identifiants LEI")


def recolte(R):
    """Aucune demande au registre : l'avancement déjà lu est seulement relu dans R2 et n'est pas modifié."""
    pd = R.pd; V = (R.r2_json("is-avance/etat.json") or {}).get("vus") or {}
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["numero", "nom", "statut", "x_adresse"])
    d = d[d["numero"].str.fullmatch(r"[4-7]\d{9}") & d["nom"].fillna("").str.strip().ne("")].drop_duplicates("numero")   # jour + 40 : jamais une personne physique
    if len(d) < 35000:
        raise RuntimeError(f"is : avancement trop petit ({len(d)}), rien n'est écrit")
    m = d["x_adresse"].fillna("").str.extract(r"(?:^|\s)(\d{3})\s+([^\d,]+)$"); d["code_postal"], d["ville"] = m[0], m[1].str.strip()
    d["x_adresse"] = d["x_adresse"].where(d["x_adresse"].fillna("").str.strip().ne(""), None)
    d["forme_brute"] = d["nom"].str.extract(FORMES)[0].str.lower() + "."
    d["pays"] = "is"; d["id"] = "is:" + d["numero"]; d["individuelle"] = False
    d["source"] = "Skatturinn, Fyrirtækjaskrá (recherche publique)"; d["licence"] = "licence non précisée"
    print(f"[is] registre déjà lu : {len(d)} ; statuts {d['statut'].value_counts().to_dict()} ; forme {d['forme_brute'].notna().mean():.2f}, code postal {d['code_postal'].notna().mean():.2f}", flush=True)
    R.r2().download_file("openfirm-site", "_state/europe/is/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet"); n0 = len(a)
    a = a[~a["id"].isin(d["id"]) & ~a["numero"].isin(d["numero"]) & (a["source"] != d["source"].iloc[0])]; cle = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    lei = ~a["numero"].fillna("").str.fullmatch(r"[4-7]\d{9}"); actifs = d[d["statut"] == "actif"]; u = cle(actifs["nom"]); u = set(u[~u.duplicated(keep=False)])
    double = lei & cle(a["nom"]).isin(u)   # même nom qu'une seule société active du registre : l'identifiant LEI est reporté sur elle
    l = a[double].assign(c=lambda x: cle(x["nom"])).drop_duplicates("c").set_index("c")["lei"]; d["lei"] = cle(d["nom"]).where(d["statut"] == "actif").map(l)
    a = a[~double]; print(f"[is] base d'avant {n0} : {len(a)} gardées, {int(double.sum())} réunies à leur société par le nom, {int(d['lei'].notna().sum())} LEI reportés", flush=True)
    d = pd.concat([d, a.reindex(columns=[c for c in a.columns if c in R.COLS])], ignore_index=True).drop_duplicates("id")
    R.ecrire("is", d, {"source": "Fyrirtækjaskrá (lecture partielle), Peppol, GLEIF", "licence": "licence non précisée (registre) ; Peppol et GLEIF selon leurs conditions", "lu_le": "2027-01-01", "partiel": True, "provisoire": True, "note": NOTE})


API = "https://island.is/api/graphql"
Q_FOUR = """query IcelandicGovernmentInstitutionsSuppliers($after: String, $limit: Int) { icelandicGovernmentInstitutionsSuppliers(input: { after: $after, limit: $limit }) { data { id name } totalCount pageInfo { hasNextPage endCursor } } }"""


def demande(P, nom, q, v):
    k, en, b = P.lire(API, data=json.dumps({"operationName": nom, "variables": v, "query": q}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=90)
    j = json.loads(b)
    if k != 200 or not j.get("data"):
        raise RuntimeError(f"island.is : HTTP {k}, {str(j.get('errors'))[:200]}")
    return j["data"]


def sonde(R):
    P = R.Poli(); B = "https://raw.githubusercontent.com/island-is/island.is/main/"
    for f in ("libs/clients/government-invoices/src/lib/dtos/supplier.dto.ts", "libs/clients/government-invoices/src/lib/government-invoices.service.ts", "apps/web/screens/OpenInvoices/hooks/asyncFilterSources.ts", "apps/web/screens/OpenInvoices/constants.ts"):
        k, en, b = P.lire(B + f); print("==", f, k); print("\n".join(x[:140] for x in b.decode().splitlines() if x.strip() and not x.startswith("import"))[:2500])
    ap = None; L = []
    for lim in (10, 100, 1000):
        try:
            j = demande(P, "IcelandicGovernmentInstitutionsSuppliers", Q_FOUR, {"after": ap, "limit": lim})["icelandicGovernmentInstitutionsSuppliers"]
            x = j["data"]; L += x; ap = j["pageInfo"]["endCursor"]; print("limite", lim, "reçus", len(x), "total", j["totalCount"], "suite", j["pageInfo"]["hasNextPage"], R.masque(ap), collections.Counter(R.masque(q["id"]) for q in x).most_common(4), "premier chiffre", sorted(collections.Counter(str(q["id"])[0] for q in x).items()), "sociétés", sum(bool(re.fullmatch(r"[4-7]\d{9}", str(q["id"]))) for q in x))
        except Exception as x:
            print(lim, type(x).__name__, str(x)[:300]); break
    print([q["name"] for q in L if re.search(r"(?i)\b(?:ehf|hf|ltd|gmbh)\b", q["name"] or "")][:12])

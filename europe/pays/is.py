"""Islande. Base provisoire : lecture du registre déjà faite et gardée dans R2, sources ouvertes de l'État. skatturinn.is n'est plus jamais demandé."""
import collections, io, json, re, urllib.parse


KT = re.compile(r"(?<![\d-])([4-7]\d{5}) ?-? ?(\d{4})(?!\d)")


FORMES = re.compile(r"(?i)[\s,.](ehf|ohf|slhf|svf|slf|ses|bs|hf|sf)\b\.?(?=\s*(?:$|,|\())")
NOTE = ("lecture du registre (Fyrirtækjaskrá) commencée le 23.12.2026 et arrêtée quand le site a cessé de répondre : numéros dont le mois d'inscription est janvier, février et une partie de mars, soit environ un cinquième du registre ; "
        "complétée par les fournisseurs de l'État (Opnir reikningar), l'annuaire Peppol et les identifiants LEI")
API = "https://island.is/api/graphql"
Q_FOUR = """query IcelandicGovernmentInstitutionsSuppliers($after: String, $limit: Int) { icelandicGovernmentInstitutionsSuppliers(input: { after: $after, limit: $limit }) { data { id name } totalCount pageInfo { hasNextPage endCursor } } }"""


def demande(P, nom, q, v):
    k, en, b = P.lire(API, data=json.dumps({"operationName": nom, "variables": v, "query": q}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=90)
    j = json.loads(b)
    if k != 200 or not j.get("data"):
        raise RuntimeError(f"island.is : HTTP {k}, {str(j.get('errors'))[:200]}")
    return j["data"]


FOUR = "Fjársýslan, Opnir reikningar ríkisins (factures payées par l'État)"


def fournisseurs(R):
    """Fournisseurs de l'État islandais, liste publique d'island.is, page par page. Seuls les numéros de société sont gardés : ceux des personnes sont écartés dès la lecture."""
    P = R.Poli(); ap, V, vus, hors, total = None, {}, 0, 0, 0
    for k in range(400):
        j = demande(P, "IcelandicGovernmentInstitutionsSuppliers", Q_FOUR, {"after": ap, "limit": 100})["icelandicGovernmentInstitutionsSuppliers"]
        for q in j["data"]:
            vus += 1; n = re.sub(r"\s+", " ", q["name"] or "").strip()
            if re.fullmatch(r"[4-7]\d{9}", str(q["id"])) and n:
                V[q["id"]] = n
            else:
                hors += 1
        total = j["totalCount"]; suite = j["pageInfo"]["endCursor"]
        if not j["pageInfo"]["hasNextPage"] or not j["data"] or suite == ap:
            break
        ap = suite
    print(f"[is] fournisseurs de l'État : {vus} lus sur {total} annoncés, {k + 1} pages, {len(V)} sociétés, {hors} écartés", flush=True)
    if vus < 0.97 * total:
        raise RuntimeError("is : liste des fournisseurs incomplète, rien n'est écrit")
    return R.pd.DataFrame([{"numero": a, "nom": b, "statut": "autre", "source": FOUR, "licence": "licence non précisée"} for a, b in V.items()])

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
    d["source"] = "Skatturinn, Fyrirtækjaskrá (recherche publique)"; d["licence"] = "licence non précisée"
    print(f"[is] registre déjà lu : {len(d)} ; statuts {d['statut'].value_counts().to_dict()} ; forme {d['forme_brute'].notna().mean():.2f}, code postal {d['code_postal'].notna().mean():.2f}", flush=True)
    R.r2().download_file("openfirm-site", "_state/europe/is/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet"); n0 = len(a)
    f = fournisseurs(R); deja = f["numero"].isin(d["numero"]); connus = f["numero"].isin(a["numero"]); f = f[~deja & ~connus]; print(f"[is] fournisseurs déjà au registre lu {int(deja.sum())}, déjà dans la base d'avant {int((~deja & connus).sum())}, nouveaux {len(f)}", flush=True)
    d = pd.concat([d, f], ignore_index=True); d["forme_brute"] = d["nom"].str.extract(FORMES)[0].str.lower() + "."
    d["pays"] = "is"; d["id"] = "is:" + d["numero"]; d["individuelle"] = False
    lei0 = a[a["lei"].notna()].drop_duplicates("numero").set_index("numero")["lei"]; a = a[~a["id"].isin(d["id"]) & ~a["numero"].isin(d["numero"])]
    cle = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True); nr = a["numero_registre"].fillna("").str.replace(r"\D", "", regex=True)
    sans = ~a["numero"].fillna("").str.fullmatch(r"[4-7]\d{9}"); vivants = d["statut"] != "radie"; u = cle(d.loc[vivants, "nom"]); u = set(u[~u.duplicated(keep=False)])
    par_num = sans & nr.isin(set(d["numero"])); par_nom = sans & ~par_num & cle(a["nom"]).isin(u)   # identifiant LEI reporté sur la société : par le numéro du registre, sinon par un nom porté par une seule société non radiée
    l1 = a[par_num].assign(c=nr[par_num]).drop_duplicates("c").set_index("c")["lei"]; l2 = a[par_nom].assign(c=lambda x: cle(x["nom"])).drop_duplicates("c").set_index("c")["lei"]
    d["lei"] = d["numero"].map(lei0).fillna(d["numero"].map(l1)).fillna(cle(d["nom"]).where(vivants).map(l2))
    a = a[~par_num & ~par_nom]; print(f"[is] base d'avant {n0} : {len(a)} gardées telles quelles, {int(par_num.sum())} réunies par le numéro, {int(par_nom.sum())} par le nom ; LEI {int(d['lei'].notna().sum())}", flush=True)
    d = pd.concat([d, a.reindex(columns=[c for c in a.columns if c in R.COLS])], ignore_index=True).drop_duplicates("id")
    R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet").drop_duplicates("LEI").set_index("LEI"); g = g[g["Entity.LegalAddress.Country"] == "IS"]
    m = d["statut"].eq("autre") & d["lei"].isin(g.index); d.loc[m, "statut"] = d.loc[m, "lei"].map(g["Entity.EntityStatus"]).map({"ACTIVE": "actif", "INACTIVE": "radie"}).fillna("autre")   # situation inconnue de la source : celle du fichier LEI
    for c, e in (("code_postal", "Entity.LegalAddress.PostalCode"), ("ville", "Entity.LegalAddress.City")):
        d[c] = d[c].fillna(d["lei"].map(g[e]))
    print(f"[is] situation reprise du fichier LEI : {int(m.sum())} ; statuts {d['statut'].value_counts().to_dict()}", flush=True)
    R.ecrire("is", d, {"source": "Fyrirtækjaskrá (lecture partielle), fournisseurs de l'État, Peppol, GLEIF", "licence": "licence non précisée (registre) ; Peppol et GLEIF selon leurs conditions", "lu_le": __import__("time").strftime("%Y-%m-%d"), "partiel": True, "provisoire": True, "note": NOTE})




def sonde(R):
    R.r2().download_file("openfirm-site", "_state/europe/is/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print(len(a), "numéros uniques", a["numero"].nunique(), "noms vides", a["nom"].isna().sum())
    print(a.assign(l=a["lei"].notna()).groupby(["source", "statut", "l"]).size().to_string())

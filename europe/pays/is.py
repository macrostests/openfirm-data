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


def sonde(R):
    P = R.Poli(); B = "https://raw.githubusercontent.com/island-is/island.is/main/"; H = {"Content-Type": "application/json", "Accept": "application/json"}
    def l(u, **k):
        try:
            c, en, b = P.lire(u, timeout=90, **k); return c, b.decode("utf-8", "replace")
        except Exception as x:
            return type(x).__name__, str(x)[:150]
    txt = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))
    for u in ("https://island.is/s/stafraent-island/notendaskilmalar-islandis-terms-and-conditions-stefnur-og-skilmalar-1/notendaskilmalar-island-is", "https://island.is/s/fjarsyslan/um-opna-reikninga-rikisins"):
        k, t = l(u); t = txt(t); j = t.rfind("Hlusta"); print("==", u[-50:], k); [print("  ", t[j:j + 5500][a:a + 1100]) for a in range(0, 5500, 1100)]
    k, t = l("https://api.github.com/repos/island-is/island.is/git/trees/main?recursive=1"); F = [x["path"] for x in json.loads(t)["tree"]] if k == 200 else []
    G = [f for f in F if re.search(r"(?i)(?:api/domains|apps/web|libs/clients).*(?:invoice|open-?inv|financial-management)|apps/web.*(?:passenger|TransportAuth|exporter|operatorLic)|clients/.*(?:elfur|transport-authority)", f) and not re.search(r"(?i)test|stories|spec|\.svg|messages|index|jest|eslint|tsconfig|project\.json|README|babel", f) and re.search(r"\.(?:tsx?|json|ya?ml)$", f)]
    for a in range(0, min(len(G), 90), 9): print(G[a:a + 9])
    for f in [f for f in G if re.search(r"(?i)invoice", f) and re.search(r"(?i)queries|resolver|input|apps/web.*graphql", f) and "payment" not in f.lower()][:9]:
        k, t = l(B + f); print("==", f, k, len(t)); print("\n".join(x[:150] for x in t.splitlines() if x.strip() and not x.startswith("import"))[:3000])
    k, t = l("https://island.is/api/graphql", data=json.dumps({"operationName": "GetOperatingLicensesCSV", "variables": {}, "query": "query GetOperatingLicensesCSV { getOperatingLicensesCSV { value } }"}).encode(), entetes=H); print("csv", k, len(t))
    try:
        v = json.loads(t)["data"]["getOperatingLicensesCSV"]["value"]; x = v.splitlines(); print(len(x), x[0][:900], "kennitala", len(set(KT.findall(v)))); print(R.masque(x[1]), R.masque(x[1][60:]))
    except Exception as e:
        print(type(e).__name__, t[:300])
    k, t = l("https://island.is/listi-farthegaflutningar"); m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
    if m:
        x = m.group(1); j = x.find("farþegaflutninga"); g = [(a.start(), len(a.group(0))) for a in re.finditer(r'"(?:[^"\\\\]|\\\\.){20000,}"', x)]; print("grands textes", g[:5], collections.Counter(re.findall(r'"nodeType":"([a-z0-9-]+)"', x)).most_common(8)); z = [re.sub(r"\s+", " ", q) for q in re.findall(r'"value":"([^"]{2,60})"', x)]; print(len(z), z[40:60])

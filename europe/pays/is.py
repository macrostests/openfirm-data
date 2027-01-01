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
    """Code public du portail island.is : quelles listes ouvertes donnent le numéro des sociétés ?"""
    P = R.Poli(); B = "https://raw.githubusercontent.com/island-is/island.is/main/"
    def l(u):
        try:
            k, en, b = P.lire(u, timeout=60); return k, b.decode("utf-8", "replace")
        except Exception as x:
            return type(x).__name__, str(x)[:150]
    k, t = l("https://api.github.com/repos/island-is/island.is/git/trees/main?recursive=1"); print("arbre", k, len(t))
    try:
        F = [x["path"] for x in json.loads(t)["tree"]]
    except Exception:
        F = []; print(t[:200])
    print(len(F), [f for f in F if re.search(r"(?i)invoice|syslumenn.*(?:model|resolver)|apps/web/.*(?:passenger|transport|licen[cs]e|exporter|broker)", f) and not re.search(r"(?i)test|stories|spec|\.svg", f)][:110])
    for f, m in (("apps/web/screens/queries/Organization.tsx", r"(?i)licen|csv|invoice|transport"), ("libs/api/domains/syslumenn/src/lib/syslumenn.resolver.ts", r"@Query|async |@Directive"), ("libs/api/domains/syslumenn/src/lib/models/operatingLicensesCSV.ts", "."), ("apps/web/screens/Organization/Syslumenn/OperatingLicenses.tsx", r"(?i)csv|fields|header|kennit")):
        k, t = l(B + f); print("==", f, k, len(t)); print("\n".join(x[:170] for x in t.splitlines() if re.search(m, x))[:5000])

"""Groenland. Les sociétés groenlandaises sont inscrites au registre danois (CVR, communes 955 à 960). En attendant cet accès : licences de tourisme
publiées par le ministère de l'Industrie et des Matières premières, avec le numéro CVR, et identifiants LEI déjà connus."""
import html, io, json, re

U = "https://www.businessingreenland.gl/da/turismelicens/turismelicens-og-dispensationer"
SRC = "Naalakkersuisut (Groenland), licences de tourisme et dispenses"
FORME = re.compile(r"(?i)(?<![^\W_])(aps|a/s|i/s|p/s|k/s|ivs|a\.m\.b\.a|amba|smba|fmba)(?![^\W_])")


def tables(t):
    propre = lambda c: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    return [[[propre(c) for c in re.findall(r"(?s)<t[dh]\b[^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr\b[^>]*>(.*?)</tr>", x)] for x in re.findall(r"(?s)<table\b.*?</table>", t)]


def recolte(R):
    pd = R.pd; P = R.Poli(); k, en, b = P.lire(U); L = []
    for x in tables(b.decode("utf-8", "replace")):
        for l in x:
            n = [i for i, c in enumerate(l) if re.fullmatch(r"\d{8}", c.replace(" ", ""))]
            if n and n[0] >= 1 and len(l) >= n[0] + 3 and l[n[0] - 1]:
                i = n[0]; L.append({"cvr": l[i].replace(" ", ""), "nom": l[i - 1], "code_postal": l[i + 1] if re.fullmatch(r"\d{4}", l[i + 1]) else None, "ville": l[i + 2] or None})
    d = pd.DataFrame(L).drop_duplicates("cvr"); print(f"[gl] licences de tourisme : HTTP {k}, {len(L)} lignes, {len(d)} numéros CVR ; villes {d['ville'].notna().mean():.2f}", flush=True)
    if len(d) < 80:
        raise RuntimeError("gl : tableau des licences trop court, rien n'est écrit")
    R.r2().download_file("openfirm-site", "_state/europe/gl/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet"); n0 = len(a)
    a = a[a["source"] != SRC]; cle = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    connu = d["cvr"].isin(a["numero_registre"].fillna("").str.replace(r"\D", "", regex=True)) | cle(d["nom"]).isin(set(cle(a["nom"]))); d = d[~connu]
    f = d["nom"].str.extract(FORME)[0]; d["forme_brute"] = f.str.lower().map({"aps": "ApS", "a/s": "A/S", "i/s": "I/S", "p/s": "P/S", "k/s": "K/S", "ivs": "IVS"}).fillna(f.str.upper()); d["numero"] = d["numero_registre"] = d["cvr"]; d["pays"] = "gl"; d["id"] = "gl:" + d["cvr"]
    d["statut"] = "autre"; d["individuelle"] = [False if x == x and x else (True if re.search(r"(?i)\bv(?:/|ed )", n) else None) for x, n in zip(d["forme_brute"], d["nom"])]   # sans forme : souvent une entreprise personnelle, mais la source ne le dit pas
    d["source"] = SRC; d["licence"] = "licence non précisée"; print(f"[gl] déjà connues {int(connu.sum())}, nouvelles {len(d)}, avec forme {int(d['forme_brute'].notna().sum())}", flush=True)
    a = a.reindex(columns=R.COLS)   # base d'avant, identifiants LEI
    R.ecrire("gl", pd.concat([a, d.drop(columns="cvr")], ignore_index=True), {"source": "GLEIF ; " + SRC, "licence": "GLEIF CC0 ; licences de tourisme : licence non précisée", "lu_le": __import__("time").strftime("%Y-%m-%d"), "partiel": True, "note": "les sociétés groenlandaises sont au registre danois (CVR) : base très partielle en attendant cet accès"})

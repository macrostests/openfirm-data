"""Deuxième vague : adresses, formats et colonnes des jeux ouverts par pays. Noms de colonnes et tailles seulement, jamais une valeur."""
import concurrent.futures as cf, json, re, urllib.request
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def ouvrir(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)


def entete(u):
    r = ouvrir(u); b = r.read(30000); h = r.headers
    base = f"{h.get('Content-Type')} {int(h.get('Content-Length') or 0) // 1000} ko"
    if b[:2] == b"PK" or b[:2] == b"\x1f\x8b":
        return base + " archive"
    l = b.split(b"\n", 1)[0].decode("utf-8-sig", "replace").strip()
    return base + " | " + (l[:700] if not re.search(r"\d{6}", l) else "première ligne avec des chiffres, non montrée")


def liens(u, motif):
    b = ouvrir(u).read(3000000).decode("utf-8", "replace")
    return sorted({x for x in re.findall(r'(?:href|src)="([^"]+)"', b) if re.search(motif, x, re.I)})[:40]


def ckan(base, q):
    j = json.loads(ouvrir(f"{base}/api/3/action/package_search?rows=6&q={q}").read())["result"]
    return [(p["name"], p.get("license_id"), [(r.get("format"), r.get("url")) for r in p["resources"]][-6:]) for p in j["results"]]


def datagouv(i):
    j = json.loads(ouvrir(f"https://www.data.gouv.fr/api/1/datasets/{i}/").read())
    return j.get("license"), [(r["title"][:80], r["format"], (r.get("filesize") or 0) // 1_000_000, r["url"]) for r in j["resources"]][:25]


def parquet(u):
    import duckdb
    c = duckdb.connect(); c.execute("INSTALL httpfs; LOAD httpfs")
    return [f"{x[0]}:{x[1]}" for x in c.execute(f"DESCRIBE SELECT * FROM read_parquet('{u}')").fetchall()]


def gz1(u):
    import gzip
    return gzip.open(ouvrir(u)).read(60000)


def cles(b, n=0):
    """Noms des champs JSON seulement."""
    return sorted(set(re.findall(rb'"([A-Za-z_]{2,40})"\s*:', b)))


V = "https://vardefulla-datamangder.bolagsverket.se/"
T = {
    "fr-annuaire-ul": lambda: parquet(next(r["url"] for r in json.loads(ouvrir("https://www.data.gouv.fr/api/1/datasets/667ebdd4547ab9bd6e4682d3/").read())["resources"] if r["title"].startswith("unites-legales") and r["format"] == "parquet")),
    "fr-annuaire-licence": lambda: json.loads(ouvrir("https://www.data.gouv.fr/api/1/datasets/667ebdd4547ab9bd6e4682d3/").read())["description"][:1500],
    "lv-stat": lambda: entete("https://data.gov.lv/dati/dataset/b3d1d9aa-bf90-4787-8ee6-d6f2d060363d/resource/54b94af1-a98e-4812-8959-74dcbfd8dc1b/download/legal_entities_statistics_previous_year.csv"),
    "lv-invest": lambda: entete("https://data.gov.lv/dati/dataset/b3d1d9aa-bf90-4787-8ee6-d6f2d060363d/resource/1bf295fa-524b-411d-b6a8-6597941d67f5/download/legal_entities_investments_last_year.csv"),
    "no-roles": lambda: cles(gz1("https://data.brreg.no/enhetsregisteret/api/roller/totalbestand")),
    "no-unites": lambda: gz1("https://data.brreg.no/enhetsregisteret/api/enheter/lastned/csv").split(b"\n", 1)[0][:2500],
    "gb-mois": lambda: sorted(set(re.findall(r"[\w/.-]*Accounts_[\w-]+\.zip", ouvrir("https://download.companieshouse.gov.uk/en_monthlyaccountsdata.html").read().decode()))),
    "gb-archives": lambda: sorted(set(re.findall(r"[\w/.-]*Accounts_[\w-]+\.zip", ouvrir("https://download.companieshouse.gov.uk/historicmonthlyaccountsdata.html").read().decode()))),
    "se-racine": lambda: liens(V, r"."),
    "se-arsred": lambda: liens(V + "arsredovisningar-bulkfiler", r"."),
    "se-arsred2": lambda: liens(V + "arsredovisningar", r"."),
    "se-page": lambda: re.findall(r"https?://[^\"'<> ]*vardefulla[^\"'<> ]*", ouvrir("https://bolagsverket.se/apierochoppnadata/hamtaforetagsinformation/vardefulladatamangder.5528.html").read().decode("utf-8", "replace"))[:30],
    "fi-vero": lambda: liens("https://www.vero.fi/avoindata", r"avoin|yhteis|contentassets|globalassets|csv"),
    "fi-vero2": lambda: [x for x in liens("https://vero.fi/tietoa-verohallinnosta/verohallinnon_esittely/tietosuoja-ja-julkisuus/verotuksen_julkiset_tiedo/yhteisoasiakkaan_tuloverotuksen_julkise/", r"20[12]\d|asset|tiedost")],
    "au-ato": lambda: ckan("https://data.gov.au/data", "corporate+tax+transparency"),
    "xbrl-europe": lambda: json.loads(ouvrir("https://filings.xbrl.org/api/filings?page%5Bsize%5D=2").read()).keys(),
    "sk-api": lambda: ouvrir("https://www.registeruz.sk/cruz-public/api/uctovna-jednotka?id=1", 100).read(300)[:20],
    "co-resultat": lambda: [(x["concepto"], x["n"]) for x in json.loads(ouvrir("https://www.datos.gov.co/resource/prwj-nzxa.json?$select=concepto,count(*)%20as%20n&$group=concepto&$order=n%20desc&$limit=25").read())],
    "co-bilan": lambda: [(x["concepto"], x["n"]) for x in json.loads(ouvrir("https://www.datos.gov.co/resource/pfdp-zks5.json?$select=concepto,count(*)%20as%20n&$group=concepto&$order=n%20desc&$limit=40").read())],
    "co-annees": lambda: json.loads(ouvrir("https://www.datos.gov.co/resource/6cat-2gcs.json?$select=a_o_de_corte,count(*)%20as%20n&$group=a_o_de_corte").read()),
    "co-periodes": lambda: json.loads(ouvrir("https://www.datos.gov.co/resource/pfdp-zks5.json?$select=periodo,punto_entrada,count(*)%20as%20n&$group=periodo,punto_entrada").read()),
    "ec-etats": lambda: liens("https://mercadodevalores.supercias.gob.ec/reportes/balancesConsolidadosMv.jsf", r"xls|zip|txt|bal"),
}


def un(k):
    try:
        return k, str(T[k]())
    except Exception as e:
        return k, f"{type(e).__name__} {str(e)[:120]}"


with cf.ThreadPoolExecutor(8) as p:
    for k, v in p.map(un, T):
        print(f"@{k} | {v[:3500]}", flush=True)

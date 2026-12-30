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


T = {
    "fr-annuaire": lambda: datagouv("667ebdd4547ab9bd6e4682d3"),
    "fr-sirene": lambda: datagouv("5b7ffc618b4c4169d30727e0"),
    "fi-vero": lambda: liens("https://vero.fi/tietoa-verohallinnosta/verohallinnon_esittely/tietosuoja-ja-julkisuus/verotuksen_julkiset_tiedo/yhteisoasiakkaan_tuloverotuksen_julkise/", r"csv|xls|zip|contentassets"),
    "fi-avoindata": lambda: ckan("https://www.avoindata.fi/data", "yhteisojen+tuloverotuksen+julkiset"),
    "se-bolagsverket": lambda: liens("https://bolagsverket.se/apierochoppnadata/hamtaforetagsinformation/vardefulladatamangder.5528.html", r"zip|bulk|vardefull|nedladd"),
    "se-bulk": lambda: liens("https://vardefulladatamangder.bolagsverket.se/arsredovisningar-bulkfiler/", r"."),
    "gb-mois": lambda: liens("https://download.companieshouse.gov.uk/en_monthlyaccountsdata.html", r"zip"),
    "gb-archives": lambda: liens("https://download.companieshouse.gov.uk/historicmonthlyaccountsdata.html", r"zip"),
    "au-ato": lambda: ckan("https://data.gov.au/data", "corporate+tax+transparency"),
    "md-societes": lambda: ckan("https://dataset.gov.md", "unitati+de+drept"),
    "md-comptes": lambda: ckan("https://dataset.gov.md", "situatii+financiare"),
    "ua-comptes": lambda: ckan("https://data.gov.ua", "фінансова+звітність".encode().hex() and "%D1%84%D1%96%D0%BD%D0%B0%D0%BD%D1%81%D0%BE%D0%B2%D0%B0+%D0%B7%D0%B2%D1%96%D1%82%D0%BD%D1%96%D1%81%D1%82%D1%8C"),
    "sk-api": lambda: ouvrir("https://www.registeruz.sk/cruz-public/home/api").read(3000).decode("utf-8", "replace")[:200],
    "ec-portail": lambda: liens("https://mercadodevalores.supercias.gob.ec/reportes/", r"xls|zip|jsf|txt"),
    "co-super": lambda: [(x["resource"]["name"], x["resource"]["id"], x["resource"]["columns_field_name"][:30]) for x in json.loads(ouvrir("https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=supersociedades%20estados%20financieros&limit=8").read())["results"]],
    "co-empresas": lambda: [(x["resource"]["name"], x["resource"]["id"], x["resource"]["columns_field_name"][:30]) for x in json.loads(ouvrir("https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=10.000%20empresas%20mas%20grandes&limit=5").read())["results"]],
    "no-roles": lambda: entete("https://data.brreg.no/enhetsregisteret/api/roller/totalbestand"),
    "no-unites": lambda: entete("https://data.brreg.no/enhetsregisteret/api/enheter/lastned/csv"),
    "xbrl-europe": lambda: json.loads(ouvrir("https://filings.xbrl.org/api/filings?page%5Bsize%5D=1").read())["meta"],
    "lv-jeux": lambda: ckan("https://data.gov.lv/dati", "uz%C5%86%C4%93mumu+re%C4%A3istrs"),
}


def un(k):
    try:
        return k, str(T[k]())
    except Exception as e:
        return k, f"{type(e).__name__} {str(e)[:120]}"


with cf.ThreadPoolExecutor(8) as p:
    for k, v in p.map(un, T):
        print(f"@{k} | {v[:3500]}", flush=True)

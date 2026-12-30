"""Troisième vague : adresses, formats et colonnes des jeux ouverts par pays. Noms de colonnes et tailles seulement, jamais une valeur."""
import concurrent.futures as cf, io, json, re, urllib.parse, urllib.request, zipfile
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def ouvrir(u, t=60):
    return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)


def entete(u):
    r = ouvrir(u); b = r.read(60000); h = r.headers
    base = f"{h.get('Content-Type')} {int(h.get('Content-Length') or 0) // 1000} ko"
    if b[:2] == b"PK":
        if int(h.get("Content-Length") or 0) < 150e6:
            z = zipfile.ZipFile(io.BytesIO(b + r.read())); n = z.namelist()
            m = next((x for x in n if x.lower().endswith((".csv", ".txt"))), None)
            l = z.open(m).readline() if m else b""
            return base + f" zip {n[:4]} ({len(n)}) | " + propre(l)
        return base + " archive"
    return base + " | " + propre(b.split(b"\n", 1)[0])


def propre(b):
    for e in ("utf-8-sig", "latin-1"):
        try:
            l = b.decode(e).strip(); break
        except UnicodeDecodeError:
            continue
    return l[:900] if not re.search(r"\d{6}", l) else "première ligne avec des chiffres, non montrée"


def liens(u, motif):
    b = ouvrir(u).read(3000000).decode("utf-8", "replace")
    return sorted({x for x in re.findall(r'(?:href|src)="([^"]+)"', b) if re.search(motif, x, re.I)})[:40]


def ckan(base, q):
    j = json.loads(ouvrir(f"{base}/api/3/action/package_search?rows=8&q={urllib.parse.quote(q)}").read())["result"]
    return [(p["name"], p.get("license_id"), [(r.get("format"), r.get("url")) for r in p["resources"]][-5:]) for p in j["results"]]


def datagouv(q):
    j = json.loads(ouvrir(f"https://www.data.gouv.fr/api/1/datasets/?page_size=5&q={urllib.parse.quote(q)}").read())
    return [(d["title"], d["license"], [(r["format"], r["url"]) for r in d["resources"]][:4]) for d in j["data"]]


V = "https://vardefulla-datamangder.bolagsverket.se/arsredovisningar-bulkfiler"
S = {
    "gb-jour": lambda: liens("https://download.companieshouse.gov.uk/en_accountsdata.html", r"\.zip"),
    "gb-mois": lambda: liens("https://download.companieshouse.gov.uk/en_monthlyaccountsdata.html", r"\.zip|account"),
    "se-liste": lambda: re.findall(r"<Key>([^<]+)</Key>.{0,300}?<Size>(\d+)</Size>", ouvrir(V + "?prefix=arsredovisningar/").read().decode())[:300:12],
    "lt-sodra": lambda: liens("https://atvira.sodra.lt/imones/rinkiniai/index.html", r"."),
    "lt-sodra2": lambda: entete("https://atvira.sodra.lt/imones/downloads/2026/monthly-2026.csv.zip"),
    "ee-emta": lambda: liens("https://www.emta.ee/en/business-client/board-news-and-contact/news-press-information-statistics/statistics-and-open-data", r"csv|xlsx|tasutud|taxes|open"),
    "ee-emta2": lambda: liens("https://avaandmed.eesti.ee/", r"."),
    "lv-vid": lambda: ckan("https://data.gov.lv/dati", "nodokļu maksātāju samaksāto nodokļu kopsummas"),
    "lv-vid2": lambda: ckan("https://data.gov.lv/dati", "komersantu nodokļi nodarbināto skaits"),
    "cl-sii": lambda: liens("https://www.sii.cl/sobre_el_sii/nominapersonasjuridicas.html", r"zip|xlsx|csv|txt"),
    "cl-sii2": lambda: liens("https://www.sii.cl/sobre_el_sii/estadisticas_de_empresas.html", r"zip|xlsx|csv|nomina"),
    "gb-paygap": lambda: entete("https://gender-pay-gap.service.gov.uk/viewing/download-data/2025"),
    "fr-egapro": lambda: datagouv("index egalité professionnelle entreprises 50 salariés"),
    "fr-sirene": lambda: datagouv("base sirene des entreprises et de leurs établissements"),
    "ie-cro": lambda: ckan("https://opendata.cro.ie", "financial statements"),
    "cz-res": lambda: entete("https://opendata.csu.cz/soubory/od/od_org03/res_data.csv"),
    "au-ato": lambda: ckan("https://data.gov.au/data", "corporate tax transparency"),
    "xbrl-europe": lambda: json.loads(ouvrir("https://filings.xbrl.org/api/filings?page%5Bsize%5D=1").read())["data"][0]["attributes"].keys(),
    "ofac": lambda: entete("https://www.treasury.gov/ofac/downloads/sdn.csv"),
    "onu": lambda: entete("https://scsanctions.un.org/resources/xml/en/consolidated.xml"),
    "gb-sanctions": lambda: liens("https://www.gov.uk/government/publications/the-uk-sanctions-list", r"\.(csv|xlsx|xml|ods)"),
    "gleif-isin": lambda: ouvrir("https://isinmapping.gleif.org/api/v2/isin-lei/latest").read(1200).decode(),
    "ted": lambda: liens("https://ted.europa.eu/en/simap/developers-corner-for-reusers", r"csv|bulk|open"),
    "ted-csv": lambda: json.loads(ouvrir("https://data.europa.eu/api/hub/search/datasets/ted-csv").read())["result"].get("distributions", [])[-3:],
    "cordis": lambda: entete("https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip"),
    "wikidata": lambda: ouvrir("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote("SELECT (COUNT(*) AS ?n) WHERE {?e wdt:P1278 ?l}")).read().decode()[-120:],
    "ua-fin": lambda: ckan("https://data.gov.ua", "фінансова звітність підприємств"),
    "ua-edr": lambda: ckan("https://data.gov.ua", "Єдиний державний реєстр юридичних осіб"),
    "sk-ruz": lambda: ouvrir("https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-01&max-zaznamov=5", 100).read(300).decode(),
    "us-ppp": lambda: ckan("https://data.sba.gov", "ppp foia"),
    "hr-fina": lambda: ckan("https://data.gov.hr/ckan", "sudski registar"),
    "bg-nra": lambda: ouvrir("https://data.egov.bg/").status,
    "ge-reportal": lambda: ouvrir("https://reportal.ge/").status,
    "md-stat": lambda: ckan("https://dataset.gov.md", "situatii financiare"),
    "pe-sunat": lambda: ckan("https://www.datosabiertos.gob.pe", "empresas"),
    "br-cvm": lambda: liens("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/", r"zip"),
    "br-pgfn": lambda: liens("https://portaldatransparencia.gov.br/download-de-dados/ceis", r"."),
    "tw-twse": lambda: entete("https://mopsfin.twse.com.tw/opendata/t187ap03_L.csv"),
    "in-mca": lambda: ouvrir("https://www.data.gov.in/").status,
    "nz-insolv": lambda: ouvrir("https://catalogue.data.govt.nz/api/3/action/package_search?q=companies&rows=3").status,
}


def un(k):
    try:
        return k, str(S[k]())[:3000]
    except Exception as e:
        return k, f"{type(e).__name__} {str(e)[:200]}"


with cf.ThreadPoolExecutor(12) as p:
    for k, v in p.map(un, S):
        print(f"@{k} | {v}", flush=True)

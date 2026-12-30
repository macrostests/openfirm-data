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
def membres(u, n=3):
    """Archive lue en entier : noms des fichiers et colonnes."""
    z = zipfile.ZipFile(io.BytesIO(ouvrir(u, 170).read())); r = []
    for m in z.namelist()[:n]:
        l = z.open(m).read(1500)
        r.append((m, z.getinfo(m).file_size, propre(l.split(b"\n", 1)[0]) if m.lower().endswith((".csv", ".txt")) else re.findall(rb"<([A-Za-z_][\w]*)", l)[:40]))
    return len(z.namelist()), r


UAZ = "https://data.gov.ua/dataset/6456ef0c-985c-4bb7-bf9d-16831161b416/resource/"
S = {
    "se-liste": lambda: (lambda r: (r.status, r.headers.get("Content-Type"), re.sub(r"\d{6,}", "#", r.read(1500).decode("utf-8", "replace"))))(ouvrir(V + "?prefix=arsredovisningar%2F&marker=")),
    "ua-fin-24": lambda: entete(UAZ + "c58bf087-77b1-4355-9879-16d8cea35677/download/fin_zvit_2024_ric_-2026-01-01_2026-12-15.zip"),
    "ua-fin-25": lambda: membres(UAZ + "fe3f6731-8a79-463b-b3af-03811d7a0e26/download/fin_zvit_2025_ric_2026-01-01_2026-12-15.zip"),
    "ua-fin-liste": lambda: [(r["name"], r["url"], r.get("size")) for r in json.loads(ouvrir("https://data.gov.ua/api/3/action/package_show?id=7436ae83-dfc1-4836-9962-8af3e831c522").read())["result"]["resources"]],
    "cl-sii-25": lambda: membres("https://www.sii.cl/estadisticas/nominas/PUB_EMPRESAS_PJ_2025.zip"),
    "cl-sii-20": lambda: membres("https://www.sii.cl/estadisticas/nominas/PUB_EMPRESAS_PJ_2020_A_2024.zip"),
    "cl-sii-act": lambda: membres("https://www.sii.cl/estadisticas/nominas/PUB_NOM_ACTECOS.zip"),
    "ie-24": lambda: entete("https://opendata.cro.ie/dataset/99e64d94-0a2f-4cd1-b237-7164bec1426e/resource/4dc79788-845b-4373-aaf9-77be6feb049b/download/financial_statements_2024.csv"),
    "ie-liste": lambda: [(p["name"], [r["url"] for r in p["resources"]]) for p in json.loads(ouvrir("https://opendata.cro.ie/api/3/action/package_search?rows=50").read())["result"]["results"]],
    "lv-vid-an": lambda: entete("https://data.gov.lv/dati/dataset/5ed74664-b49d-4b28-aacb-040931646e9b/resource/a42d6e8c-1768-4939-ba9b-7700d4f1dd3a/download/pdb_nm_komersantu_samaksato_nodoklu_kopsumas_odata.csv"),
    "lv-vid-cet": lambda: entete("https://data.gov.lv/dati/dataset/364f3fa8-916f-48fe-9c81-12f13adb35f3/resource/9117ca92-7858-41cc-8c78-d5241ae5fcec/download/pdb_samaksato_nodoklu_kopsummas_cet.csv"),
    "fi-25": lambda: entete("https://www.vero.fi/contentassets/a7b04897ccd44feda446bd1894c1fd74/yhteiso_tuloverotus_julk_2025.csv"),
    "fi-20": lambda: entete("https://www.vero.fi/contentassets/a7b04897ccd44feda446bd1894c1fd74/verohallinto_yhteisojen-tuloverotuksen-julkiset-tiedot-2020.csv"),
    "ee-taxes": lambda: [x for x in re.findall(r'href="([^"]+)"', ouvrir("https://www.emta.ee/en/business-client/board-news-and-contact/news-press-information-statistics/statistics-and-open-data").read().decode()) if re.search(r"\.(csv|xlsx|zip)|ncfailid|media", x)][:30],
    "br-dfp": lambda: membres("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/dfp_cia_aberta_2025.zip", 20),
    "br-cad": lambda: entete("https://dados.cvm.gov.br/dados/CIA_ABERTA/CAD/DADOS/cad_cia_aberta.csv"),
    "gb-sanctions": lambda: (lambda b: [propre(l) for l in b.split(b"\n")[:3]])(ouvrir("https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv").read(5000)),
    "ch-seco": lambda: liens("https://www.seco.admin.ch/seco/en/home/Aussenwirtschaftspolitik_Wirtschaftliche_Zusammenarbeit/Wirtschaftsbeziehungen/exportkontrollen-und-sanktionen/sanktionen-embargos/sanktionsmassnahmen.html", r"xml|sesam|search"),
    "ted-tous": lambda: [d.get("access_url") for d in json.loads(ouvrir("https://data.europa.eu/api/hub/search/datasets/ted-csv").read())["result"].get("distributions", [])],
    "fr-decp": lambda: datagouv("données essentielles de la commande publique consolidées format tabulaire"),
    "fr-egapro": lambda: entete("https://egapro.travail.gouv.fr/index-egalite-fh.xlsx"),
    "cz-res2": lambda: ouvrir("https://csu.gov.cz/produkty/registr-ekonomickych-subjektu-otevrena-data").status,
    "tw-rev": lambda: entete("https://mopsfin.twse.com.tw/opendata/t187ap05_L.csv"),
    "tw-is": lambda: entete("https://mopsfin.twse.com.tw/opendata/t187ap06_L_ci.csv"),
    "au-ato2": lambda: entete("https://data.gov.au/data/dataset/corporate-transparency"),
    "xbrl": lambda: json.loads(ouvrir("https://filings.xbrl.org/api/filings?page%5Bsize%5D=1", 150).read())["data"][0]["attributes"].keys(),
}


def un(k):
    try:
        return k, str(S[k]())[:3000]
    except Exception as e:
        return k, f"{type(e).__name__} {str(e)[:200]}"


with cf.ThreadPoolExecutor(12) as p:
    for k, v in p.map(un, S):
        print(f"@{k} | {v}", flush=True)

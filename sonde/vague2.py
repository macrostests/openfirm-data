"""Sonde : autres comptes de sociétés publiés par des administrations. Titres et colonnes seulement."""
import concurrent.futures as F, json, re, ssl, urllib.parse, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
c = ssl.create_default_context(); c.set_ciphers("ALL:@SECLEVEL=0"); c.minimum_version = ssl.TLSVersion.TLSv1; c.options |= 0x4
def p(u, n=10**7, t=40): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t, context=c).read(n)
def ckan(b, q): return [(str(x["title"])[:90], [(y.get("format"), (y.get("url") or "")[:120]) for y in x["resources"]][:2]) for x in json.loads(p(f"{b}/api/3/action/package_search?rows=10&q=" + urllib.parse.quote(q)))["result"]["results"]]
def tete(u): return p(u, 1500).decode("utf8", "replace")[:500]
S = {
 "sk-uz": lambda: tete("https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-20&max-zaznamov=5"),
 "sk-uz2": lambda: tete("http://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-20&max-zaznamov=5"),
 "gr": lambda: ckan("https://data.gov.gr", "εταιρείες"), "ro": lambda: ckan("https://data.gov.ro", "situatii financiare 2025"),
 "md": lambda: ckan("https://dataset.gov.md", "intreprinderi"), "au-ato": lambda: ckan("https://data.gov.au/data", "corporate tax transparency"),
 "il": lambda: ckan("https://data.gov.il", "תאגידים"), "sg": lambda: ckan("https://data.gov.sg", "acra"), "tw-tax": lambda: tete("https://data.gov.tw/api/v2/rest/dataset/9400"),
 "kr": lambda: tete("https://www.data.go.kr/en/tcs/dss/selectDataSetList.do?keyword=company+financial"), "vn": lambda: ckan("https://data.gov.vn", "doanh nghiep"),
 "co-super": lambda: tete("https://www.datos.gov.co/resource/prwj-nzxa.json?$limit=1"), "co-siis": lambda: json.dumps([(x["resource"]["name"], x["resource"]["id"]) for x in json.loads(p("https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&q=estados%20financieros%20supersociedades&limit=15"))["results"]], ensure_ascii=False),
 "pe-top": lambda: tete("https://www.datosabiertos.gob.pe/api/3/action/package_search?q=empresas+ingresos"), "cr": lambda: ckan("https://datosabiertos.gob.go.cr", "empresas"),
 "it": lambda: ckan("https://www.dati.gov.it/opendata", "bilanci società partecipate"), "es": lambda: tete("https://datos.gob.es/apidata/catalog/dataset/title/sociedades.json?_pageSize=5"),
 "pl": lambda: tete("https://api.dane.gov.pl/1.4/datasets?q=CIT+podatnik%C3%B3w&per_page=8"), "se": lambda: tete("https://admin.dataportal.se/store/search?query=bolag&limit=3"),
 "ua-fin": lambda: ckan("https://data.gov.ua", "фінансова звітність"), "kz": lambda: tete("https://data.egov.kz/datasets/listbycategory?categoryId=1"), "bg": lambda: tete("https://portal.registryagency.bg/"),
 "am": lambda: ckan("https://data.gov.am", "companies"), "al": lambda: tete("https://opencorporates.al/"), "mk": lambda: ckan("https://data.gov.mk", "друштва"),
 "is": lambda: tete("https://opingogn.is/api/3/action/package_search?q=fyrirtaeki"), "ph": lambda: ckan("https://data.gov.ph", "corporations"),
 "pt-racius": lambda: ckan("https://dados.gov.pt", "empresas"),
}
def go(k):
    try: return S[k]()
    except Exception as e: return f"erreur {type(e).__name__} {str(e)[:80]}"
with F.ThreadPoolExecutor(14) as x:
    for k, v in zip(S, x.map(go, S)): print("##", k, str(v)[:1300].replace("\n", " "), flush=True)

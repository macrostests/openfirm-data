"""Sonde : contrats publics slovaques, notices de faillite, autres registres ouverts. Colonnes et totaux seulement."""
import concurrent.futures as F, io, json, re, urllib.request, zipfile
import xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)", "Accept": "*/*"}
def p(u, n=9**9, t=45): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read(n)
def crz():
    z = zipfile.ZipFile(io.BytesIO(p("https://www.crz.gov.sk/export/2026-12-01.zip"))); r = ET.fromstring(z.read(z.namelist()[0]))
    return r.tag, len(r), [x.tag for x in r[0]]
def ckan(b, q): return lambda: [(x["title"] if isinstance(x["title"], str) else x["name"], [(y.get("format"), (y.get("url") or "")[:140]) for y in x["resources"]][-2:]) for x in json.loads(p(b + "/api/3/action/package_search?rows=8&q=" + q))["result"]["results"]]
def tete(u): return lambda: p(u, 3000).decode("utf8", "replace")[:700]
def liens(u, m): return lambda: sorted(set(re.findall(r'href="([^"]*(?:%s)[^"]*)"' % m, p(u).decode("utf8", "replace"))))[:25]
S = {"sk-crz": crz, "nl": ckan("https://data.overheid.nl/data", "bedrijven"), "ie": ckan("https://data.gov.ie", "companies"), "ch-simap": ckan("https://ckan.opendata.swiss", "simap"),
 "gb-gazette": tete("https://www.thegazette.co.uk/insolvency/notice/data.json?results-page-size=1"), "gb-food": tete("https://api.companieshouse.gov.uk/"),
 "au-abn": liens("https://asic.gov.au/online-services/search-asic-registers/", "csv|zip"), "in": ckan("https://ckandev.indiadataportal.com", "company"), "hk": tete("https://data.gov.hk/en-datasets/search/companies"),
 "th": ckan("https://data.go.th", "juristic"), "my": tete("https://api.data.gov.my/data-catalogue?id=companies&limit=1"), "ph": tete("https://www.sec.gov.ph/"), "ke": tete("https://brs.go.ke/"),
 "il-comptes": ckan("https://data.gov.il", "contractors"), "ar": ckan("https://datos.gob.ar", "sociedades"), "pe": tete("https://www.datosabiertos.gob.pe/search/type/dataset?query=ruc"),
 "uy-san": tete("https://catalogodatos.gub.uy/dataset/85e54885-c53d-45b5-893c-02471cb0f44d/resource/fcdb2d2b-eecb-44c1-a079-92b79c2fefcb/download/datos_sanciones_2017_2025.csv"),
 "hu": tete("https://e-beszamolo.im.gov.hu/"), "is": tete("https://www.skatturinn.is/"), "lt": tete("https://get.data.gov.lt/datasets/gov/rc/jar/:ns"), "lt2": tete("https://atvira.sodra.lt/imones/rinkiniai/index.html"),
 "lt-sodra": liens("https://atvira.sodra.lt/imones/rinkiniai/index.html", "zip|csv"), "pt": ckan("https://dados.gov.pt", "contratos"), "pt2": tete("https://dados.gov.pt/api/1/datasets/?q=contratos+publicos&page_size=3"),
 "ro": tete("https://data.gov.ro/api/3/action/package_search?q=situatii+financiare&rows=3"), "se": tete("https://www.konkurrensverket.se/"), "za": tete("https://ocds-api.etenders.gov.za/api/OCDSReleases?PageNumber=1&PageSize=1&dateFrom=2026-11-01&dateTo=2026-11-02"),
 "mx-contratos": ckan("https://datos.gob.mx/busca", "contratos"), "cl-compra": liens("https://datos-abiertos.chilecompra.cl/descargas", "zip|csv|blob"), "br-ceis": tete("https://portaldatransparencia.gov.br/download-de-dados/ceis/20261229"),
 "br-trabalho": liens("https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/areas-de-atuacao/combate-ao-trabalho-escravo-e-analogo-ao-de-escravo", "csv|pdf|xlsx")}
def go(k):
    try: return S[k]()
    except Exception as e: return f"erreur {type(e).__name__} {str(e)[:80]}"
with F.ThreadPoolExecutor(14) as x:
    for k, v in zip(S, x.map(go, S)): print("##", k, str(v)[:1100].replace("\n", " "), flush=True)

"""Compte ce que contient chaque source ouverte. Seuls des totaux sont affichés, jamais un nom."""
import concurrent.futures as cf, csv, gzip, io, json, re, struct, sys, urllib.request, urllib.parse, zipfile
import xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-check/1.0)", "Accept-Encoding": "identity"}
csv.field_size_limit(10**9)

def ouvrir(url, h=None, data=None, t=60):
    return urllib.request.urlopen(urllib.request.Request(url, data=data, headers={**UA, **(h or {})}), timeout=t)
def lire(url, **k):
    return ouvrir(url, **k).read()

class Distant(io.RawIOBase):
    """Fichier lu par morceaux : permet de lire l'index d'un zip sans tout télécharger."""
    def __init__(s, url):
        s.url, s.pos = url, 0
        s.n = int(ouvrir(url, {"Range": "bytes=0-0"}).headers["Content-Range"].split("/")[1])
    def seekable(s): return True
    def readable(s): return True
    def tell(s): return s.pos
    def seek(s, o, w=0): s.pos = o if w == 0 else (s.pos + o if w == 1 else s.n + o); return s.pos
    def read(s, k=-1):
        fin = s.n if k < 0 else min(s.n, s.pos + k)
        if fin <= s.pos: return b""
        b = lire(s.url, h={"Range": f"bytes={s.pos}-{fin-1}"}); s.pos += len(b); return b
def index(url): return zipfile.ZipFile(Distant(url)).namelist()

def sec(): return f"{len(index('https://www.sec.gov/Archives/edgar/daily-index/xbrl/companyfacts.zip'))} sociétés avec comptes XBRL"
def uk_comptes():
    b = "https://download.companieshouse.gov.uk/"
    t = lire(b + "en_monthlyaccountsdata.html").decode("utf-8", "replace")
    z = re.findall(r'href="([^"]+\.zip)"', t)
    x = {}
    for u in z[:2] + z[-1:]:
        n = index(u if u.startswith("http") else b + u)
        x[u] = (len(n), len({i.split("_")[2] for i in n if i.count("_") >= 3}))
    return f"{len(z)} fichiers ; {x}"
def uk_psc():
    b = "https://download.companieshouse.gov.uk/"
    z = sorted(set(re.findall(r'href="(psc-snapshot[^"]+\.zip)"', lire(b + "en_pscdata.html").decode())))
    f = zipfile.ZipFile(io.BytesIO(lire(b + z[0], t=120))); c = {}
    for l in f.open(f.namelist()[0]):
        m = re.search(rb'"kind":"([^"]+)"', l); k = m.group(1).decode() if m else "?"; c[k] = c.get(k, 0) + 1
    return f"{len(z)} parties ; partie 1 : {c}"
def isin():
    f = zipfile.ZipFile(io.BytesIO(lire("https://mapping.gleif.org/api/v2/isin-lei/latest/download", t=120))); s = set(); n = 0
    for l in io.TextIOWrapper(f.open(f.namelist()[0])): s.add(l.split(",")[0]); n += 1
    return f"{n} ISIN, {len(s)} LEI"
def gleif():
    d = json.loads(lire("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest"))["data"]
    return " ".join(f"{k} {v['full_file']['csv']['record_count']}" for k, v in d.items() if isinstance(v, dict))
def fr():
    b = "https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/ratios_inpi_bce/"
    d = json.loads(lire(b)); a = json.loads(lire(b + "records?limit=1&select=" + urllib.parse.quote("count(distinct siren) as s, max(date_cloture_exercice) as d, count(*) as n")))
    m = d["metas"]["default"]; return f"{a['results']} licence={m.get('license')} modifié={m.get('modified')} champs={[x['name'] for x in d['fields']]}"
def lv():
    d = json.loads(lire("https://data.gov.lv/dati/api/3/action/package_search?q=gada+parskat&rows=20"))["result"]["results"]; r = []
    for p in d:
        for x in p["resources"]:
            if "financial_statements" in x["url"]:
                f = io.TextIOWrapper(ouvrir(x["url"], t=90), encoding="utf-8", errors="replace"); e = next(csv.reader(f, delimiter=";")); s = set(); n = 0
                i = e.index("legal_entity_registration_number")
                for l in csv.reader(f, delimiter=";"): n += 1; s.add(l[i])
                return f"{n} comptes, {len(s)} sociétés, licence {p.get('license_title')}"
        r.append(p["title"][:60])
    return str(r)
def esef():
    d = json.loads(lire("https://filings.xbrl.org/api/filings?page%5Bsize%5D=1", t=90)); return f"{d.get('meta')}"
def sk():
    d = json.loads(lire("https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-20&max-zaznamov=1000", t=90)); return f"clés {list(d)} lus {len(d.get('id', []))} suite={d.get('existujeDalsieId')}"
def fi():
    r = []
    for u in ("https://avoindata.prh.fi/opendata-xbrl-api/v3/all_financials?businessId=0112038-9", "https://avoindata.prh.fi/opendata-xbrl-api/v3/financials?businessId=0112038-9", "https://avoindata.prh.fi/en/xbrl/swagger-ui"):
        try: r.append(lire(u)[:300].decode("utf-8", "replace"))
        except Exception as e: r.append(f"{e} {getattr(e,'read',lambda:b'')()[:200]}")
    return str(r)
def ee():
    t = lire("https://avaandmed.ariregister.rik.ee/en/downloading-open-data").decode("utf-8", "replace")
    return str(sorted(set(re.findall(r'href="([^"]+\.(?:zip|csv)[^"]*)"', t)))[:40])
def ofac():
    c = {}
    for l in csv.reader(io.StringIO(lire("https://www.treasury.gov/ofac/downloads/sdn.csv").decode("utf-8", "replace"))):
        if len(l) > 2: c[l[2].strip()] = c.get(l[2].strip(), 0) + 1
    return f"type → nombre ('-0-' = entité) {c}"
def onu():
    r = ET.fromstring(lire("https://scsanctions.un.org/resources/xml/en/consolidated.xml")); return f"entités {len(r.findall('.//ENTITY'))}"
def ue():
    t = io.StringIO(lire("https://webgate.ec.europa.eu/fsd/fsf/public/files/csvFullSanctionsList_1_1/content?token=dG9rZW4tMjAxNw", t=120).decode("utf-8-sig")); s = {}
    for l in csv.DictReader(t, delimiter=";"): s[l["Entity_LogicalId"]] = l["Entity_SubjectType"]
    v = list(s.values()); return str({k: v.count(k) for k in set(v)})
def seco():
    r = ET.fromstring(lire("https://www.sesam.search.admin.ch/sesam-search-web/pages/downloadXmlGesamtliste.xhtml?lang=en&action=downloadXmlGesamtlisteAction", t=120))
    return f"entités {len(r.findall('.//entity'))} date {r.get('date')}"
def icij():
    f = zipfile.ZipFile(io.BytesIO(lire("https://offshoreleaks-data.icij.org/offshoreleaks/csv/full-oldb.LATEST.zip", t=120)))
    return str({n: sum(1 for _ in csv.reader(io.TextIOWrapper(f.open(n), encoding="utf-8"))) - 1 for n in f.namelist() if "entities" in n or "relationships" in n})
def ted():
    r = {}
    for a in (2024, 2025, 2026):
        q = json.dumps({"query": f"publication-date>={a}0101 AND publication-date<={a}1231 AND notice-type IN (can-standard)", "fields": ["publication-number"], "limit": 1}).encode()
        r[a] = json.loads(lire("https://api.ted.europa.eu/v3/notices/search", data=q, h={"Content-Type": "application/json"})).get("totalNoticeCount")
    return str(r)
def xlsx(url):
    f = zipfile.ZipFile(io.BytesIO(lire(url, t=120))); return max(len(re.findall(rb"<row ", f.read(n))) for n in f.namelist() if "worksheets/sheet" in n)
def sbti(): return f"{xlsx('https://files.sciencebasedtargets.org/production/files/companies-excel.xlsx')} lignes"
def fts(): return f"{xlsx('https://ec.europa.eu/budget/financial-transparency-system/download/2024_FTS_dataset_en.xlsx')} lignes (2024)"
def cordis():
    f = zipfile.ZipFile(io.BytesIO(lire("https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip", t=120))); n = [x for x in f.namelist() if "organization" in x][0]
    s = {l["organisationID"] for l in csv.DictReader(io.TextIOWrapper(f.open(n), encoding="utf-8-sig"), delimiter=";") if l.get("activityType") == "PRC"}; return f"{len(s)} entreprises (PRC)"
def wikidata():
    r = {}
    for n, m in (("LEI", "?s wdt:P1278 ?o"), ("ISIN", "?s wdt:P946 ?o"), ("LEI et logo", "?s wdt:P1278 ?l . ?s wdt:P154 ?g"), ("LEI et site", "?s wdt:P1278 ?l . ?s wdt:P856 ?g")):
        q = "PREFIX wdt: <http://www.wikidata.org/prop/direct/> SELECT (COUNT(DISTINCT ?s) AS ?n) WHERE { %s }" % m
        r[n] = json.loads(lire("https://qlever.dev/api/wikidata?query=" + urllib.parse.quote(q), h={"Accept": "application/sparql-results+json"}))["results"]["bindings"][0]["n"]["value"]
    return str(r)
def ee_comptes():
    f = zipfile.ZipFile(io.BytesIO(lire("https://avaandmed.ariregister.rik.ee/sites/default/files/1.aruannete_yldandmed_kuni_30112026_0.zip", t=100)))
    t = io.TextIOWrapper(f.open(f.namelist()[0]), encoding="utf-8-sig", errors="replace"); r = csv.reader(t, delimiter=";"); e = next(r)
    i = e.index("registrikood"); s = set(); n = 0
    for l in r: n += 1; s.add(l[i])
    return f"{n} rapports, {len(s)} sociétés, colonnes {e}"
def eprtr(): r = ouvrir("https://industry.eea.europa.eu/download"); return str(r.status)

T = [sec, uk_comptes, uk_psc, isin, gleif, fr, lv, esef, sk, fi, ee, ofac, onu, ue, seco, icij, ted, sbti, fts, cordis, wikidata, eprtr, ee_comptes]
def go(f):
    try: return f"{f.__name__} : {f()}"
    except Exception as e: return f"{f.__name__} ECHEC {type(e).__name__} {str(e)[:200]}"
for f in T:
    if f.__name__ in sys.argv[1:]: print(go(f)[:1800], flush=True)

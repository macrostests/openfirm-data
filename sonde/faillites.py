"""Sonde : événements des sociétés (faillites, exclusions, amendes). Statuts HTTP, tailles, titres de jeux, colonnes et formats seulement."""
import io, json, re, sys, time, urllib.parse, urllib.request, urllib.robotparser, zipfile
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
R = {}


def permis(u):
    h = "/".join(u.split("/")[:3])
    if h not in R:
        p = urllib.robotparser.RobotFileParser()
        try:
            p.parse(urllib.request.urlopen(urllib.request.Request(h + "/robots.txt", headers=UA), timeout=20).read().decode("utf-8", "replace").splitlines())
        except Exception as e:
            p.allow_all = getattr(e, "code", 0) not in (401, 403)
            p.disallow_all = not p.allow_all
        R[h] = p
    return R[h].can_fetch(UA["User-Agent"], u)


def lire(u, n=400000, data=None, h=None):
    r = urllib.request.urlopen(urllib.request.Request(u, headers={**UA, **(h or {})}, data=data), timeout=60)
    return r, r.read(n)


def tete(b):
    """Première ligne (en-tête) d'un CSV, chiffres masqués, coupée."""
    for e in ("utf-8-sig", "cp1252"):
        try:
            t = b.decode(e); break
        except UnicodeDecodeError:
            t = b.decode("utf-8", "replace")
    return re.sub("[0-9]", "9", t.split("\n", 1)[0])[:900]


def voir(nom, u):
    try:
        ok = permis(u); r, b = lire(u); k = r.headers.get("Content-Type") or ""
        print(f"## {nom} | {r.status} {k[:40]} {r.headers.get('Content-Length')} robots={'oui' if ok else 'NON'}", flush=True)
        if b[:2] == b"PK":
            if r.headers.get("Content-Length") and int(r.headers["Content-Length"]) > 60e6:
                print("   zip, grand"); return
            b += r.read(); z = zipfile.ZipFile(io.BytesIO(b)); print("   zip", [(i.filename, i.file_size) for i in z.infolist()][:12])
            for m in [x for x in z.namelist() if x.lower().endswith((".csv", ".txt"))][:6]:
                print("  ", m, tete(z.open(m).read(5000)))
        elif b"<html" in b[:3000].lower() or "html" in k:
            t = b.decode("utf-8", "replace")
            print("   titre", re.findall(r"<title[^>]*>([^<]*)", t)[:1], "fichiers", list(dict.fromkeys(re.findall(r"""["']([^"' ]+\.(?:csv|xlsx?|zip|json|xml|ods)(?:\?[^"' ]*)?)["']""", t, re.I)))[:30])
            print("   en-têtes", [re.sub(r"<[^>]+>|\s+", " ", x).strip()[:40] for x in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)][:25])
        elif b[:1] in b"{[":
            def cles(o, p="", d=0):
                if d > 3: return []
                if isinstance(o, dict): return [y for a, v in list(o.items())[:60] for y in ([p + a] + cles(v, p + a + ".", d + 1))]
                if isinstance(o, list) and o: return cles(o[0], p + "[].", d + 1)
                return []
            try: print("   json", cles(json.loads(b + r.read()))[:70])
            except Exception as e: print("   json illisible", type(e).__name__)
        elif b[:5] == b"<?xml":
            print("   xml", list(dict.fromkeys(re.findall(r"<([A-Za-z:_]+)", b.decode("utf-8", "replace"))))[:40])
        else:
            print("   ", tete(b))
    except Exception as e:
        print(f"## {nom} | ERREUR {type(e).__name__} {getattr(e, 'code', '')} {str(getattr(e, 'reason', ''))[:80]}", flush=True)


def ckan(nom, base, *q):
    vus = set()
    for x in q:
        try:
            _, b = lire(f"{base}/api/3/action/package_search?rows=12&q={urllib.parse.quote(x)}", 20_000_000)
            for p in json.loads(b)["result"]["results"]:
                if p["id"] in vus: continue
                vus.add(p["id"]); L = p.get("resources") or []
                print(f"@@ {nom} [{x}] {str(p.get('title'))[:110]} | {p.get('license_title') or p.get('license_id')} | maj {str(p.get('metadata_modified'))[:10]} | {len(L)} :", [((y.get("format") or "")[:5], (y.get("url") or "")[:190]) for y in L[-3:]], flush=True)
        except Exception as e:
            print(f"@@ {nom} [{x}] ERREUR {type(e).__name__} {getattr(e, 'code', '')} {str(getattr(e, 'reason', ''))[:80]}", flush=True)
        time.sleep(1)


def socrata(nom, dom, *q):
    for x in q:
        try:
            _, b = lire(f"https://api.us.socrata.com/api/catalog/v1?domains={dom}&search_context={dom}&limit=12&q={urllib.parse.quote(x)}", 5_000_000)
            for p in json.loads(b)["results"]:
                y = p["resource"]; print(f"@@ {nom} [{x}] {y['id']} {y['name'][:100]} | {(p.get('metadata') or {}).get('license')} | maj {y.get('updatedAt', '')[:10]} | {y.get('columns_field_name', [])[:30]}", flush=True)
        except Exception as e:
            print(f"@@ {nom} [{x}] ERREUR {type(e).__name__} {getattr(e, 'code', '')}", flush=True)


ETAPE = sys.argv[1] if len(sys.argv) > 1 else "1"
if ETAPE == "1":
    for n, u in [l.split(" ", 1) for l in """dol-catalogue https://enforcedata.dol.gov/views/data_catalogs.php
msha-amendes https://arlweb.msha.gov/OpenGovernmentData/DataSets/AssessedViolations.zip
epa-cas https://echo.epa.gov/files/echodownloads/case_downloads.zip
fdic-faillites https://banks.data.fdic.gov/api/failures?limit=1
fed-sanctions https://www.federalreserve.gov/supervisionreg/files/enforcementactions.csv
occ-sanctions https://apps.occ.gov/EASearch/
cfpb-actions https://www.consumerfinance.gov/enforcement/actions/
cfpb-plaintes https://files.consumerfinance.gov/ccdb/complaints.csv.zip
leie https://oig.hhs.gov/exclusions/downloadables/UPDATED.csv
sam-page https://sam.gov/api/prod/fileextractservices/v1/api/listfiles?domain=Exclusions/Public%20V2&privacy=Public
sam-page2 https://sam.gov/data-services/Exclusions/Public%20V2?privacy=Public
cftc https://www.cftc.gov/LawRegulation/EnforcementActions/index.htm
nlrb https://www.nlrb.gov/reports/graphs-data/recent-filings
gazette https://www.thegazette.co.uk/insolvency/notice/data.json?results-page-size=1&noticetypes=2443
ea-registre https://environment.data.gov.uk/public-register/enforcement-action/registration.csv?_limit=1
hse https://resources.hse.gov.uk/convictions/
gambling https://www.gamblingcommission.gov.uk/public-register/regulatory-actions/full
ico https://ico.org.uk/action-weve-taken/enforcement/
nmw https://www.gov.uk/api/search.json?q=national+minimum+wage+named+employers&count=10&fields=title,link
wb https://financesone.worldbank.org/debarred-firms-and-individuals/DS00048
wb-liste https://projects.worldbank.org/en/projects-operations/procurement/debarred-firms
iadb https://data.iadb.org/dataset/dataset-of-sanctioned-firms-and-individuals
adb https://www.adb.org/who-we-are/integrity/sanctions
afdb https://www.afdb.org/en/projects-operations/debarment-and-sanctions-procedures
ebrd https://www.ebrd.com/home/who-we-are/strategies-governance-compliance/ineligible-entities.html
eib https://www.eib.org/en/about/accountability/anti-fraud/exclusion/index
edes https://commission.europa.eu/strategy-and-policy/eu-budget/how-it-works/annual-lifecycle/implementation/anti-fraud-measures/edes/database_en
esma https://registers.esma.europa.eu/solr/esma_registers_sanctions/select?q=*:*&rows=1&wt=json
ue-concurrence https://competition-cases.ec.europa.eu/search
kz-listes https://kgd.gov.kz/ru/content/nedeystvuyushchie-nalogoplatelshchiki-1
kz-faillites https://kgd.gov.kz/ru/section/spiski-nesostoyatelnyh-dolzhnikov
mx-69b http://omawww.sat.gob.mx/cifras_sat/Documents/Listado_Completo_69-B.csv
mx-69 http://omawww.sat.gob.mx/cifras_sat/Documents/Cancelados.csv
ar-repsal https://repsal.trabajo.gob.ar/
ibbi https://ibbi.gov.in/en/public-announcement
za-exclus https://www.treasury.gov.za/publications/other/Database%20of%20Restricted%20Suppliers.pdf
za-exclus2 https://www.treasury.gov.za/publications/other/Database%20of%20Restricted%20Suppliers.xls
ua-amcu https://amcu.gov.ua/napryami/oskarzhennya-publichnih-zakupivel/zvedeni-vidomosti-shchodo-spotvorennya-rezultativ-torgiv
ph-noire https://notices.philgeps.gov.ph/
tw-refus https://web.pcc.gov.tw/vms/rvlm/rvlmPublicSearch/queryRVFile
tw-refus2 https://web.pcc.gov.tw/vms/rvlm/rvlmPublicSearch/queryRVFile.zip
tw-travail https://announcement.mol.gov.tw/
ca-tpsgc https://www.tpsgc-pwgsc.gc.ca/ci-if/four-inel-eng.html
ca-ircc https://www.canada.ca/en/immigration-refugees-citizenship/services/work-canada/employers-non-compliant.html
ca-bsf https://ised-isde.canada.ca/site/office-superintendent-bankruptcy/en
pl-krz https://krz.ms.gov.pl/
cz-uohs https://www.uohs.cz/cs/verejne-zakazky/rejstrik-osob-se-zakazem-plneni-verejnych-zakazek.html
sk-uvo https://www.uvo.gov.sk/register-osob-so-zakazom-ucasti-vo-verejnom-obstaravani
sk-replik https://replik-ws.justice.sk/ru-verejnost-ws/konanieService.wsdl
lt-vpt https://vpt.lrv.lt/lt/nuorodos/nepatikimi-tiekejai-1/
nl-kvk https://static.kvk.nl/download/kvk-open-dataset.zip
be-nbb https://kbopub.economie.fgov.be/kbo-open-data/static/pdf/licence-kbo-opendata_fr.pdf
se-bulk https://vardefulla-datamangder.bolagsverket.se/bolagsverket/bolagsverket_bulkfil.zip
br-pt https://portaldatransparencia.gov.br/download-de-dados/cepim
br-leniencia https://portaldatransparencia.gov.br/download-de-dados/acordos-leniencia
br-travail https://www.gov.br/trabalho-e-emprego/pt-br/assuntos/inspecao-do-trabalho/areas-de-atuacao/cadastro_de_empregadores.csv
pe-osce https://www.datosabiertos.gob.pe/api/3/action/package_list
pe-sanc https://www.gob.pe/institucion/oece/colecciones
ec-sercop https://www.compraspublicas.gob.ec/ProcesoContratacion/compras/EP/busquedaProveedorIncumplido.cpe
id-noire https://daftar-hitam.inaproc.id/
ke-ppra https://ppra.go.ke/debarred-firms/
es-boe https://www.boe.es/datosabiertos/api/boe/sumario/20261215
fr-cnil https://www.data.gouv.fr/api/1/datasets/?q=sanctions%20cnil&page_size=5
fr-dgccrf https://www.data.gouv.fr/api/1/datasets/?q=amende%20administrative%20entreprises%20sanctions&page_size=10
ro-date https://data.gov.ro/api/3/action/package_search?q=firme&rows=3
jp-travail https://www.mhlw.go.jp/kinkyu/151106.html
cn-vide https://www.ccgp.gov.cn/cr/list""".split("\n")]:
        voir(n, u); time.sleep(.5)
elif ETAPE == "2":
    ckan("lv", "https://data.gov.lv/dati", "maksātnespēja", "insolvency", "likvidācija", "nodokļu parādnieki", "sods", "izslēgti publiskie iepirkumi")
    ckan("ua", "https://data.gov.ua", "банкрутство", "спотворення торгів", "боржників податків", "санкції штраф ліцензія")
    ckan("il", "https://data.gov.il", "חדלות פירעון", "פירוק חברות", "עיצומים כספיים", "קנסות מעסיקים", "חברות מפרות", "הפרות")
    ckan("au", "https://data.gov.au/data", "insolvency notices", "ASIC banned organisations", "infringement notices companies", "enforceable undertakings", "civil penalties")
    ckan("ca", "https://open.canada.ca/data/en", "insolvency companies", "non-compliant employers", "administrative monetary penalties", "environmental offenders registry", "ineligible suppliers", "penalties enforcement companies")
    ckan("ro", "https://data.gov.ro", "firme insolventa", "firme inregistrate registrul comertului", "datornici anaf", "amenzi")
    ckan("md", "https://dataset.gov.md", "insolvabilitate", "lista de interdictie", "datorii")
    ckan("gb", "https://data.gov.uk", "insolvency", "enforcement penalties companies", "prosecutions", "HSE notices", "health and safety convictions")
    ckan("us", "https://catalog.data.gov", "debarment", "civil penalties companies", "enforcement actions", "dol wage hour compliance", "osha enforcement", "bankruptcy")
    ckan("ie", "https://data.gov.ie", "insolvency", "enforcement prosecutions")
    ckan("iadb", "https://data.iadb.org", "sanctioned firms")
    ckan("sg", "https://data.gov.sg", "penalties")
    ckan("gr", "https://data.gov.gr", "πτώχευση")
    ckan("hr", "https://data.gov.hr/ckan", "stečaj", "blokirani", "insolventnost")
    ckan("rs", "https://data.gov.rs", "stečaj")
    ckan("si", "https://podatki.gov.si", "stečaj", "insolventnost", "neplačniki davkov", "globe")
    ckan("se", "https://www.dataportal.se", "konkurs")
    ckan("fi", "https://avoindata.suomi.fi/data", "konkurssi", "seuraamusmaksu")
    ckan("cz", "https://data.gov.cz", "insolvence")
    ckan("th", "https://data.go.th", "ผู้ทิ้งงาน", "ล้มละลาย", "นิติบุคคลเลิก")
    ckan("br", "https://dados.gov.br", "multas empresas")
    ckan("ar", "https://datos.gob.ar", "sanciones laborales", "apócrifas", "multas empresas", "concursos y quiebras")
    ckan("uy", "https://catalogodatos.gub.uy", "sanciones proveedores", "concursos quiebra", "multas")
    ckan("cl", "https://datos.gob.cl", "quiebras", "superintendencia de insolvencia", "multas empresas", "proveedores sancionados")
    ckan("pe", "https://www.datosabiertos.gob.pe", "proveedores sancionados", "multas", "concursal", "penalidades")
    ckan("mx", "https://datos.gob.mx", "proveedores sancionados", "multas impuestas", "concursos mercantiles")
    ckan("ec", "https://datosabiertos.gob.ec", "proveedores incumplidos", "sanciones", "multas")
    ckan("py", "https://datos.gov.py", "inhabilitados", "sanciones")
    ckan("do", "https://datos.gob.do", "proveedores inhabilitados", "sanciones")
    ckan("cr", "https://datosabiertos.gob.go.cr", "sanciones")
    ckan("pa", "https://www.datosabiertos.gob.pa", "multas")
    ckan("hk", "https://data.gov.hk/en-data", "convicted employers", "winding up")
    ckan("my", "https://www.data.gov.my", "penalty")
    ckan("id", "https://data.go.id", "daftar hitam")
    ckan("za", "https://vulekamali.gov.za", "restricted suppliers")
    ckan("gh", "https://data.gov.gh", "liquidation")
    ckan("ng", "https://nocopo.bpp.gov.ng", "debarred")
    ckan("tn", "https://catalog.data.gov.tn", "sanction entreprises")
    ckan("it", "https://www.dati.gov.it/opendata", "sanzioni imprese", "fallimenti", "interdittive")
    ckan("es", "https://datos.gob.es", "concursal")
    ckan("pt", "https://dados.gov.pt", "insolvência")
    ckan("dk", "https://www.opendata.dk", "konkurs")
    ckan("sk", "https://data.slovensko.sk", "konkurz", "daňoví dlžníci")
    for n, d in (("co", "www.datos.gov.co"), ("ny", "data.ny.gov"), ("nyc", "data.cityofnewyork.us"), ("tx", "data.texas.gov"), ("ca", "data.ca.gov"), ("wa", "data.wa.gov"), ("dot", "data.transportation.gov"), ("cms", "data.cms.gov"), ("nj", "data.nj.gov"), ("il", "data.illinois.gov"), ("ct", "data.ct.gov")):
        socrata(n, d, *(("insolvencia sociedades", "liquidacion judicial", "multas y sanciones", "sanciones empresas", "sanciones superintendencia") if n == "co" else ("debarred", "violations penalties company", "bankruptcy")))

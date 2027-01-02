"""Sonde du lot « effectifs » (02.01.2027) : adresses, tailles, colonnes et licences des fichiers officiels d'effectifs, d'impôts, de dettes et de TVA. Le journal public ne montre ni ligne ni valeur."""
import json, os, re, sys, time, urllib.parse, urllib.request
sys.path.insert(0, "europe")
U = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
ouvrir = lambda u, t=40, **h: urllib.request.urlopen(urllib.request.Request(u, headers={**U, **h}), timeout=t)
forme = lambda x: re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", x))


def essai(f, *a):
    try:
        return f(*a)
    except Exception as e:
        print("   échec", a[:1], type(e).__name__, getattr(e, "code", ""), str(getattr(e, "reason", ""))[:80], flush=True)


def bases():
    import duckdb
    from comptes import RACINE, SEAU, r2
    s3, c = r2(), duckdb.connect(); L = []; t = None
    while True:
        r = s3.list_objects_v2(Bucket=SEAU, Prefix=RACINE, **({"ContinuationToken": t} if t else {}))
        L += [(x["Key"][len(RACINE):], x["Size"]) for x in r.get("Contents", [])]; t = r.get("NextContinuationToken")
        if not t:
            break
    pays = {}
    for k, n in L:
        cc, _, f = k.partition("/"); pays.setdefault(cc, []).append(f)
    for cc in sorted(pays):
        ligne = ""
        if "entreprises.parquet" in pays[cc]:
            s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet")
            cols = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]
            x = [y for y in cols if re.search("numero|num|fiscal|tva|siren|nif|id", y)]
            ligne = str([(y, c.execute(f"""SELECT regexp_replace(regexp_replace(CAST("{y}" AS VARCHAR), '[0-9]', '9', 'g'), '[a-zA-Z]', 'A', 'g') m, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 3""").fetchall()) for y in x if y.startswith("numero") or re.search("fiscal|tva|nif", y)])
        print(cc, [x for x in pays[cc] if x.endswith("parquet")], ligne[:500], flush=True)


CKAN = {"https://data.gov.lv/dati": ["nodokļu", "parād", "PVN", "VID"], "https://data.gov.ro": ["ANAF", "restante obligatii", "TVA"], "https://data.gov.ua": ["податковий борг", "платник податку на додану вартість", "великих платників податків", "заборгованість єдиного внеску", "сплачені податки"],
        "https://data.gov.hr/ckan": ["porezni dug", "poslodavci", "PDV"], "https://podatki.gov.si": ["davčni zavezanci", "FURS", "neplačniki"], "https://data.gov.ie": ["tax defaulters", "employers"], "https://data.gov.au/data": ["corporate tax transparency", "WGEA", "ACNC"],
        "https://data.gov.il": ["מעסיקים", "רשות המסים", "חייבים"], "https://datosabiertos.gob.ec": ["SRI catastro", "contribuyentes", "patronos"], "https://catalogodatos.gub.uy": ["DGI", "BPS empresas", "trabajadores empresas"], "https://datos.gob.do": ["DGII", "TSS empleadores"],
        "https://datos.gob.ar": ["empleadores", "AFIP", "MiPyME", "REPSAL"], "https://www.datosabiertos.gob.pe": ["RUC", "trabajadores empresas"], "https://open.canada.ca/data": ["employment equity employer", "employer"], "https://date.gov.md/ckan": ["TVA", "debitori", "SFS"],
        "https://dados.gov.br": ["FGTS"], "https://opendata.gov.cz": ["VZP"], "https://dati.gov.it/opendata": ["debitori"], "https://data.gov.kg": ["налог"], "https://datos.gob.mx/busca": ["SAT contribuyentes", "incumplidos"], "https://data.gov.lt": ["draudėjai"], "https://data.go.id": ["pajak"]}


def ckan(b, q):
    j = json.load(ouvrir(f"{b}/api/3/action/package_search?rows=12&q=" + urllib.parse.quote(q)))["result"]
    print(f"\n## {b} « {q} » : {j['count']}", flush=True)
    for d in j["results"]:
        print(" *", str(d.get("title"))[:110], "|", d.get("name"), "|", d.get("license_id") or d.get("license_title"), flush=True)
        for r in (d.get("resources") or [])[-4:]:
            print("     ", r.get("format"), r.get("size"), str(r.get("last_modified"))[:10], r.get("url"), flush=True)


def udata(b, q):
    j = json.load(ouvrir(f"{b}/api/1/datasets/?page_size=10&q=" + urllib.parse.quote(q)))
    print(f"\n## {b} « {q} » : {j['total']}", flush=True)
    for d in j["data"]:
        print(" *", d["title"][:110], "|", d["slug"], "|", d.get("license"), flush=True)
        r = d.get("resources")
        for r in (r if isinstance(r, list) else [])[:3]:
            print("     ", r.get("format"), r.get("filesize"), str(r.get("last_modified"))[:10], r.get("url"), flush=True)


def tete(u):
    with ouvrir(u, 60, Range="bytes=0-65535") as r:
        b = r.read(65536); print("\n>>", u[:200], "|", r.status, r.headers.get("Content-Type"), r.headers.get("Content-Range") or r.headers.get("Content-Length"), flush=True)
    if b[:2] in (b"PK", b"\x1f\x8b"):
        return print("   archive", re.findall(rb"[\w.-]+\.(?:csv|txt|xml|xlsx|json)", b[:300])[:3])
    try:
        t = b.decode("utf-8")
    except UnicodeDecodeError:
        t = b.decode("utf-8", "replace")
    if "html" in str(r.headers.get("Content-Type")):
        L = re.findall(r'href="([^"]+?\.(?:csv|zip|xlsx?|xml|json|ods|pdf|txt)[^"]*)"', t); print("   liens", len(L), L[:25])
        return
    l = t.splitlines()
    print("   entête :", forme(l[0])[:400] if re.search(r"\d{6}", l[0]) else l[0][:700]); print("   forme :", [forme(x)[:200] for x in l[1:3]], flush=True)


URL = sys.argv[2:] if len(sys.argv) > 2 else """https://atvira.sodra.lt/imones/downloads/2026/monthly-2026.csv.zip
https://atvira.sodra.lt/imones/downloads/2024/monthly-2024.csv.zip
https://atvira.sodra.lt/imones/rinkiniai/index.html
https://opendata.financnasprava.sk/
https://report.financnasprava.sk/ds_dsdd.zip
https://report.financnasprava.sk/ds_dphs.zip
https://report.financnasprava.sk/ds_dppos.zip
https://report.financnasprava.sk/ds_dsrdp.zip
https://www.socpoist.sk/socialna-poistovna/otvorene-data
https://nra.bg/wps/portal/nra/registers
https://data.egov.bg/data
https://www.anaf.ro/restante/
http://datoteke.durs.gov.si/DURS_zavezanci_PO.zip
https://www.fu.gov.si/drugo/seznami/
https://skat.dk/borger/aarsopgoerelse/skatteoplysninger-for-selskaber
https://skat.dk/erhverv/ekapital/selskaber/skatteoplysninger-for-selskaber
https://www.wgea.gov.au/Pay-and-gender/gender-pay-gap-data
https://positive-ryouritsu.mhlw.go.jp/positivedb/opendata/
https://info.gbiz.go.jp/hojin/DownloadTop
https://www.data.go.kr/data/15083277/fileData.do
https://eip.fia.gov.tw/data/BGMOPEN1.zip
https://stat.gov.kz/ru/juridical/
https://kgd.gov.kz/ru/content/spiski-nalogoplatelshchikov
http://omawww.sat.gob.mx/cifras_sat/Documents/Firmes.csv
http://omawww.sat.gob.mx/cifras_sat/Documents/Listado_Completo_69-B.csv
https://dgii.gov.do/app/WebApps/Consultas/RUC/DGII_RUC.zip
https://www.portaldasfinancas.gov.pt/pt/listaDevedores/main.jsp
https://www.purs.gov.rs/
https://petekamutner.am/Content.aspx?itn=tpBigTaxpayers
https://nav.gov.hu/adatbazisok
https://www.aade.gr/
https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/""".split()


if __name__ == "__main__":
    if sys.argv[1] == "bases":
        essai(bases)
    elif sys.argv[1] == "portails":
        for b, Q in CKAN.items():
            for q in Q:
                essai(ckan, b, q); time.sleep(1)
        for b, Q in {"https://data.gov.rs": ["пореск", "запослени", "ПДВ"], "https://dados.gov.pt": ["devedores", "trabalhadores empresas"], "https://www.data.gouv.fr": ["index egalité"]}.items():
            for q in Q:
                essai(udata, b, q)
    else:
        for u in URL:
            essai(tete, u)

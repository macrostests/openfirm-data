"""Sonde des marchés publics : registre OCDS, catalogues des pays, bases déjà rangées. Ne montre que des totaux, des noms de colonnes et des formats."""
import sys, json, re, time, urllib.request, urllib.parse, urllib.error, os
sys.path.insert(0, "europe")
U = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def lire(u, t=60, n=None):
    return urllib.request.urlopen(urllib.request.Request(u, headers=U), timeout=t).read(n) if n else urllib.request.urlopen(urllib.request.Request(u, headers=U), timeout=t).read()


def erreur(e):
    return f"{type(e).__name__} {getattr(e, 'code', '')} {str(getattr(e, 'reason', ''))[:60]}"


def bases():
    import duckdb
    from comptes import r2, SEAU, RACINE
    s3 = r2(); c = duckdb.connect()
    c.execute(f"INSTALL httpfs; LOAD httpfs; SET s3_endpoint='{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com'; SET s3_region='auto'; SET s3_url_style='path'; SET s3_access_key_id='{os.environ['R2_ACCESS_KEY_ID']}'; SET s3_secret_access_key='{os.environ['R2_SECRET_ACCESS_KEY']}'")
    for cc in "ua cz pl hu ro hr si rs mk al xk lt lv ee pt es nl be de at ch no se dk fi ie gb ca ca-qc ca-bc ca-on mx ar cr pa do za ke ug ng gh tz sg hk tw jp kr in ph id ge am kz kg uz".split():
        try:
            f = f"s3://{SEAU}/{RACINE}{cc}/entreprises.parquet"
            k = [x[0] for x in c.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall()]
            n = c.execute(f"SELECT count(*) FROM '{f}'").fetchone()[0]
            m = c.execute(f"SELECT regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g') m, count(*) FROM (SELECT numero FROM '{f}' LIMIT 300000) GROUP BY 1 ORDER BY 2 DESC LIMIT 3").fetchall()
            print(cc, n, [(a if re.fullmatch(r"[A-Z9 ./-]{1,25}", a or "") else "autre", b) for a, b in m], k, flush=True)
        except Exception as e:
            print(cc, "pas de base", type(e).__name__, flush=True)
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            if re.search(r"march|contrat", o["Key"]):
                print(o["Key"], o["Size"])


def registre():
    for u in ("https://data.open-contracting.org/en/publications.json", "https://data.open-contracting.org/robots.txt"):
        try:
            b = lire(u); print(u, len(b), b[:600] if u.endswith("txt") else "", flush=True)
            if u.endswith("json"):
                j = json.loads(b); j = j if isinstance(j, list) else j.get("publications") or list(j.values())[0]
                print("colonnes", list(j[0]))
                for x in j:
                    print(json.dumps({k: (v if not isinstance(v, str) else v[:90]) for k, v in x.items() if re.search(r"^id$|country|^title|licen|date_from|date_to|retrieval|frequency|region|parties_count|contracts_count|awards_count|frozen", k)}, ensure_ascii=False), flush=True)
        except Exception as e:
            print(u, erreur(e), flush=True)


CKAN = {"https://data.gov.ro/api/3/action/": ["achizitii directe", "contracte SEAP", "achizitii publice"], "https://data.gov.lv/dati/api/3/action/": ["iepirkumi", "iepirkumu rezultāti"],
        "https://open.canada.ca/data/api/3/action/": ["proactive disclosure contracts"], "https://www.donneesquebec.ca/recherche/api/3/action/": ["SEAO"], "https://data.gov.ua/api/3/action/": ["prozorro договори"],
        "https://podatki.gov.si/api/3/action/": ["javna naročila", "ERAR"], "https://data.gov.hr/ckan/api/3/action/": ["javna nabava", "ugovori"], "https://data.gov.ie/api/3/action/": ["contracts awarded", "etenders"],
        "https://avaandmed.eesti.ee/api/": [], "https://data.norge.no/": [], "https://datos.gob.ar/api/3/action/": ["contrataciones", "COMPR.AR"], "https://datosabiertos.gob.pa/api/3/action/": ["contratos", "panamacompra"],
        "https://www.datosabiertos.gob.pa/api/3/action/": ["panamacompra"], "https://datos.gob.do/api/3/action/": ["contratos DGCP"], "https://data.gov.hk/en-data/api/3/action/": ["contracts awarded", "tender"],
        "https://dados.gov.pt/api/1/datasets/?q=contratos+base&page_size=8": None, "https://opendata.swiss/api/3/action/": ["simap"], "https://www.data.gv.at/katalog/api/3/action/": ["Kerndaten Vergabe", "vergebene Aufträge"],
        "https://dados.gov.pt/api/3/action/": ["contratos"], "https://ckan.govdata.de/api/3/action/": ["Vergabe Auftrag"], "https://data.gov.sg/api/action/": ["gebiz"], "https://data.gov.il/api/3/action/": ["התקשרויות"],
        "https://data.opendata.am/api/3/action/": ["procurement"], "https://data.gov.cz/": [], "https://api.dane.gov.pl/1.4/datasets?q=zam%C3%B3wienia+publiczne&per_page=10": None, "https://data.gov.rs/api/1/datasets/?q=javne+nabavke&page_size=10": None,
        "https://data.gov.lt/datasets/?q=pirkimai": None, "https://www.avoindata.fi/data/api/3/action/": ["hankinnat", "ostot valtio", "ostolaskut"], "https://data.overheid.nl/data/api/3/action/": ["aanbestedingen", "inkoop"],
        "https://datos.gob.cl/api/3/action/": [], "https://repodatos.atdt.gob.mx/api/": [], "https://www.datos.gob.mx/api/3/action/": ["compranet contratos", "contrataciones"]}


def catalogues():
    for b, q in CKAN.items():
        if q is None:
            try:
                d = lire(b); j = json.loads(d); print("##", b[:60], len(d), [(x.get("title") or x.get("attributes", {}).get("title"), x.get("slug") or x.get("id"), x.get("license")) for x in j.get("data", [])], flush=True)
            except Exception as e:
                print("##", b[:60], erreur(e), flush=True)
        for x in q or []:
            try:
                j = json.loads(lire(b + "package_search?rows=12&q=" + urllib.parse.quote(x)))["result"]
                print("##", b, x, j["count"])
                for r in j["results"]:
                    t = r.get("title"); print("  -", str(t)[:100], "|", r["name"][:80], "|", r.get("license_title"), "|", (r.get("organization") or {}).get("name"), "|", len(r.get("resources", [])), [(z.get("format"), z.get("url", "")[-70:]) for z in r["resources"][-2:]], flush=True)
            except Exception as e:
                print("##", b, x, erreur(e), flush=True)
            time.sleep(1)


SITES = """https://data.smlouvy.gov.cz/index.xml
https://data.smlouvy.gov.cz/
https://isvz.nipez.cz/opendata
https://isvz.nipez.cz/opendata/opendata2
https://nen.nipez.cz/
https://public-api.prozorro.gov.ua/api/2.5/contracts?descending=1&limit=10
https://public.api.openprocurement.org/api/2.5/contracts?limit=10
https://opendata.riigihanked.ee/
https://riigihanked.riik.ee/rhr/api/public/v1/opendata/notice_award/2025/month/5/xml
https://riigihanked.riik.ee/rhr/api/public/v1/opendata/contract/2025/month/5/xml
https://riigihanked.riik.ee/rhr/api/public/v1/opendata/notice/2025/month/5/xml
https://ezamowienia.gov.pl/mo-board/api/v1/Board/Search?publicationDateFrom=2026-05-01&publicationDateTo=2026-05-02&SortingColumnName=PublicationDate&SortingDirection=DESC&PageNumber=0&PageSize=2&NoticeType=TenderResultNotice
https://ezamowienia.gov.pl/mo-board/api/v1/notice?NoticeType=TenderResultNotice&PublicationDateFrom=2026-05-01&PublicationDateTo=2026-05-02&PageSize=2
https://contrataciondelsectorpublico.gob.es/sindicacion/sindicacion_643/licitacionesPerfilesContratanteCompleto3_202601.zip
https://contrataciondelestado.es/sindicacion/sindicacion_1143/contratosMenoresPerfilesContratantes_202601.zip
https://www.base.gov.pt/Base4/pt/
https://www.ejn.gov.si/ponudba/pages/aktualno/vec_informacij_ponudniki/statisticna_porocila_in_analize.html
https://jnportal.ujn.gov.rs/
https://e-nabavki.gov.mk/
https://cvpp.eviesiejipirkimai.lt/
https://data.gov.lt/
https://www.hankeilmoitukset.fi/
https://tutkihankintoja.fi/
https://tutkihankintoja.fi/data
https://www.tutkihankintoja.fi/static/data.zip
https://www.etenders.gov.ie/
https://api.publiccontractsscotland.gov.uk/v1/Notices?dateFrom=05-2026&noticeType=6&outputType=0
https://api.sell2wales.gov.wales/v1/Notices?dateFrom=05-2026&noticeType=6&outputType=0
https://www.etenders.gov.za/
https://ocds-api.etenders.gov.za/api/OCDSReleases?PageNumber=1&PageSize=2&dateFrom=2026-05-01&dateTo=2026-05-31
https://tenders.go.ke/api/ocds/tenders?fy=2024-2025
https://gpp.ppda.go.ug/adminapi/public/api/open-data/v1/releases/2024-2025
https://nocopo.bpp.gov.ng/
https://tenders.ppa.gov.gh/contracts
https://nest.go.tz/
https://web.pcc.gov.tw/opendata
https://web.pcc.gov.tw/tps/tp/OpenData/showList
https://www.p-portal.go.jp/pps-web-biz/UAB02/OAB0201
https://www.p-portal.go.jp/pps-web-biz/UAB03/OAB0301
https://apis.data.go.kr/
https://eproc.gov.in/
https://notices.philgeps.gov.ph/
https://open.philgeps.gov.ph/
https://data.lkpp.go.id/
https://isb.lkpp.go.id/
https://odapi.spa.ge/api/
https://tenders.procurement.gov.ge/
https://armeps.am/ocds/release
https://armeps.am/ppcm/public/contracts
https://ows.goszakup.gov.kz/v3/contract
https://goszakup.gov.kz/
https://data.egov.kz/
https://ocds.zakupki.okmot.kg/api/tendering
https://zakupki.okmot.kg/
https://xarid.uz/
https://app.gov.al/
https://e-prokurimi.rks-gov.net/
https://www.simap.ch/api/publications/v2/project/project-search
https://www.sicop.go.cr/
https://www.panamacompra.gob.pa/
https://api.dgcp.gob.do/
https://datosabiertos.dgcp.gob.do/
https://comprasmx.buengobierno.gob.mx/
https://upcp-compranet.buengobierno.gob.mx/cnetassets/datos_abiertos_contratos_expedientes/Contratos_CompraNet2024.csv
https://infra.datos.gob.ar/catalog/jgm/dataset/4/distribution/4.20/download/contrataciones-2020.csv
https://eojn.hr/
https://eojn.nn.hr/
https://www.kozbeszerzes.hu/
https://ekr.gov.hu/
https://ekr.gov.hu/portal/kozbeszerzes/eljarasok/lista
https://www.pianoo.nl/nl/inkoopproces/data-aanbestedingen-tenderned
https://www.tenderned.nl/papi/tenderned-rs-tns/v2/publicaties?page=0&size=1
https://www.oeffentlichevergabe.de/api/notice-exports?pubMonth=2026-05&format=ocds.zip
https://publicprocurement.be/
https://www.doffin.no/
https://dataset.doffin.no/
https://www.upphandlingsmyndigheten.se/statistik/
https://udbud.dk/
https://mercell.dk/"""


def sites():
    for u in SITES.split():
        try:
            r = urllib.request.urlopen(urllib.request.Request(u, headers=U), timeout=40); b = r.read(3000)
            i = re.search(r"<title[^>]*>([^<]{0,80})", b.decode("utf-8", "replace")); print(r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), u[:130], "->", r.url[:90] if r.url != u else "", "|", i and i[1].strip(), flush=True)
        except Exception as e:
            print(erreur(e), u[:130], flush=True)


if __name__ == "__main__":
    for x in sys.argv[1:]:
        print("=====", x, flush=True)
        try:
            globals()[x]()
        except Exception as e:
            print("arrêt", type(e).__name__, str(e)[:150] if isinstance(e, KeyError) else "", flush=True)

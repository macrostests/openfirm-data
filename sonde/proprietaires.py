"""Sonde : sources ouvertes de propriété entre sociétés. Statut, taille, liens de fichiers, noms de colonnes et conditions. Jamais une ligne de données."""
import io, json, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def lire(u, n=3_000_000, t=60):
    u = urllib.parse.quote(u, safe=":/?&=%+,;~$!*'()@#[]")
    r = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t)
    return r, r.read(n)


def voir(u, motif=r"\.(csv|xlsx?|zip|json|xml|parquet|ods|txt|jsonl|gz)(\?|$)|download|descarg|export", n=40, mots=None):
    try:
        r, b = lire(u)
    except Exception as e:
        print("XX", u[:130], type(e).__name__, getattr(e, "code", ""), str(getattr(e, "reason", ""))[:80], flush=True); return None
    ct = r.headers.get("Content-Type", ""); print("OK", u[:150], r.status, ct[:50], r.headers.get("Content-Length"), len(b), "->", r.geturl()[:120] if r.geturl() != u else "", flush=True)
    if "html" in ct:
        h = b.decode("utf-8", "replace"); L = []
        for x in re.findall(r'href=["\']([^"\']+)["\']', h):
            x = urllib.parse.urljoin(r.geturl(), x.replace("&amp;", "&"))
            if re.search(motif, x, re.I) and x not in L:
                L.append(x)
        t = re.search(r"<title[^>]*>(.*?)</title>", h, re.S); print("   titre", " ".join(t[1].split())[:90] if t else "", "| liens", len(L))
        for x in L[:n]:
            print("   ", x[:230])
        txt = " ".join(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", h)).split())
        for m in list(re.finditer(mots or r"(?i)licen[cs]e|lizenz|licenza|licencia|terms of use|CC BY|open government", txt))[:4]:
            print("   ~", txt[max(0, m.start() - 60):m.end() + 120])
    elif re.search("json", ct):
        try:
            j = json.loads(b); print("   json", type(j).__name__, list(j)[:25] if isinstance(j, dict) else (len(j), list(j[0])[:30] if j and isinstance(j[0], dict) else ""))
        except ValueError:
            print("   json partiel, clés", list(dict.fromkeys(re.findall(r'"([A-Za-z_ ]{2,40})":', b[:20000].decode("utf-8", "replace"))))[:40])
    elif b[:2] != b"PK" and b[:4] != b"%PDF" and len(b):
        e = b.split(b"\n", 1)[0]; e = e.decode("utf-8", "replace")[:900]
        print("   en-tête", re.sub(r"\d", "9", e))
    return b


def ckan(base, q, n=6, m=None):
    try:
        _, b = lire(f"{base}/api/3/action/package_search?rows={n}&q=" + urllib.parse.quote(q))
        for p in json.loads(b)["result"]["results"]:
            print(" *", base.split("/")[2], "|", p["name"][:80], "|", str(p.get("title"))[:90], "|", p.get("license_title") or p.get("license_id"), "|", (p.get("metadata_modified") or "")[:10])
            for r in p["resources"][:m or 5]:
                print("     ", r.get("format"), str(r.get("name"))[:50], str(r.get("url"))[:200])
    except Exception as e:
        print("XX ckan", base, q, type(e).__name__, getattr(e, "code", ""), flush=True)


def r2():
    import os, duckdb
    sys.path.insert(0, "europe")
    from comptes import RACINE, SEAU, r2 as f
    s3, c = f(), duckdb.connect(); L = {}
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            k = o["Key"][len(RACINE):].split("/", 1)
            if len(k) == 2 and re.search(r"entreprises\.parquet$|detentions\.parquet$|complements/.*(parquet)$", k[1]):
                L.setdefault(k[0], []).append(k[1].replace("complements/", "+").replace(".parquet", ""))
    for cc, v in sorted(L.items()):
        print(cc, v[:30], flush=True)
    for cc in sys.argv[2:]:
        try:
            s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet")
            k = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]
            print(cc, c.execute("SELECT count(*), count(DISTINCT numero) FROM '/tmp/b.parquet'").fetchone(), k, c.execute("SELECT regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g') f, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), flush=True)
        except Exception as e:
            print(cc, "XX", type(e).__name__, flush=True)


def un():
    voir("https://www.oecd.org/en/data/dashboards/oecd-unsd-multinational-enterprise-information-platform.html")
    voir("https://www150.statcan.gc.ca/n1/pub/61-517-x/61-517-x2025001-eng.htm")
    voir("https://www150.statcan.gc.ca/n1/en/catalogue/61-517-X")
    voir("https://www.de.mef.gov.it/it/attivita_istituzionali/partecipazioni_pubbliche/open_data_partecipazioni/index.html")
    voir("https://www.de.mef.gov.it/it/attivita_istituzionali/partecipazioni_pubbliche/", r"open|dati|csv|xls|zip")
    voir("https://www.dt.mef.gov.it/it/attivita_istituzionali/partecipazioni_pubbliche/open_data_partecipazioni/")
    voir("https://portal.mvp.bafin.de/database/AnteileInfo/", r"csv|export|xls|suche")
    voir("https://www.afm.nl/en/sector/registers/meldingenregisters/substantiele-deelnemingen", r"export|csv|xml")
    voir("https://www.afm.nl/export.aspx?type=1331d46f-3fb6-4a36-b903-9584972675af&format=csv")
    voir("https://api-krs.ms.gov.pl/api/krs/OdpisAktualny/0000028860?rejestr=P&format=json")
    voir("https://api-krs.ms.gov.pl/robots.txt"); voir("https://prs.ms.gov.pl/krs/openApi", mots=r"(?i)limit|regulamin|licenc")
    voir("https://data.egov.bg/api/searchDatasets"); voir("https://data.egov.bg/organisation/datasets/2df0c2af-e769-4397-be33-fcbe269806f3", r"data/view|dataset|resourceView")
    ckan("https://dataset.gov.md", "unităților de drept", 4, 3)
    ckan("https://data.gov.ro", "ONRC firme", 5); ckan("https://data.gov.ro", "actionari", 6); ckan("https://data.gov.ro", "participatii stat societati", 6)
    voir("https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/FRE/DADOS/"); ckan("https://dados.cvm.gov.br", "fre", 3)
    voir("https://openapi.twse.com.tw/v1/swagger.json"); voir("https://mopsfin.twse.com.tw/opendata/t187ap02_L.csv"); voir("https://mopsfin.twse.com.tw/opendata/t187ap02_O.csv")
    voir("https://www.ffiec.gov/npw/FinancialReport/DataDownload"); voir("https://www.ffiec.gov/npw/FinancialReport/ReturnRelationshipsZipFileCSV")
    for x in ("Hospital All Owners", "Skilled Nursing Facility All Owners", "Home Health Agency All Owners", "Hospice All Owners", "Rural Health Clinic All Owners", "Federally Qualified Health Center All Owners"):
        pass
    try:
        _, b = lire("https://data.cms.gov/data.json", 60_000_000)
        for d in json.loads(b)["dataset"]:
            if re.search(r"(?i)all owners|enrollments|change of owner", d["title"]):
                print(" *", d["title"], "|", d.get("license"), "|", d.get("modified"), "|", next((x.get("downloadURL") for x in d.get("distribution", []) if x.get("downloadURL")), None))
    except Exception as e:
        print("XX cms", type(e).__name__, getattr(e, "code", ""))
    for q in ("grupos empresariales situacion de control", "situaciones de control matriz", "empresas con participacion estatal", "composicion accionaria"):
        try:
            _, b = lire("https://api.us.socrata.com/api/catalog/v1?domains=www.datos.gov.co&search_context=www.datos.gov.co&limit=8&q=" + urllib.parse.quote(q))
            for r in json.loads(b)["results"]:
                print(" * CO", r["resource"]["id"], r["resource"]["name"][:90], "|", r["resource"].get("columns_name")[:14], "|", r["metadata"].get("license"))
        except Exception as e:
            print("XX socrata", type(e).__name__)
    ckan("https://www.datosabiertos.gob.pe", "proveedores conformacion societaria"); voir("https://www.datosabiertos.gob.pe/search/field_topic/?query=proveedores+socios", r"/dataset/")
    voir("https://bi.seace.gob.pe/pentaho/api/repos/:public:portal:datosabiertos.html/content?userid=public&password=key", r"xls|csv|zip")
    voir("https://www.datosabiertos.gob.pe/dataset/conformaci%C3%B3n-jur%C3%ADdica-de-los-proveedores-del-estado")
    ckan("https://datos.jus.gob.ar", "sociedades", 8); ckan("https://datos.gob.ar", "participaciones societarias estado", 6)
    ckan("https://datos.gob.cl", "empresas participacion estado filiales", 6)
    ckan("https://data.gov.lt", "JADIS"); voir("https://www.registrucentras.lt/p/1094", r"csv|txt|zip|download")
    ckan("https://data.gov.hr/ckan", "društva udjel Republika Hrvatska", 8); ckan("https://podatki.gov.si", "kapitalske naložbe države", 8); ckan("https://podatki.gov.si", "poslovni register", 5)
    ckan("https://data.gov.ua", "корпоративні права держави", 6); ckan("https://opendata.swiss", "Beteiligungen", 4)
    for q in ("spółki z udziałem skarbu państwa", "udziały spółek jednostek samorządu"):
        voir("https://api.dane.gov.pl/1.4/datasets?q=" + urllib.parse.quote(q))
    for q in ("participations de l'état entreprises", "RECME entreprises contrôlées par l'état", "sociétés d'économie mixte actionnaires", "participations capital collectivité"):
        try:
            _, b = lire("https://www.data.gouv.fr/api/1/datasets/?page_size=8&q=" + urllib.parse.quote(q))
            for d in json.loads(b)["data"]:
                print(" * FR", d["id"], d["title"][:90], "|", d.get("license"), "|", [x["url"][:120] for x in d["resources"][:2]] if isinstance(d.get("resources"), list) else "")
        except Exception as e:
            print("XX fr", type(e).__name__)
    voir("https://www.bankingsupervision.europa.eu/framework/supervised-banks/html/index.en.html", r"listofsupervised|xlsx|csv")
    voir("https://use-land-property-data.service.gov.uk/datasets/ccod", r"ccod|ocod|licen"); voir("https://use-land-property-data.service.gov.uk/datasets/ocod", r"ccod|ocod|licen")
    voir("https://www.cnmv.es/portal/Consultas/BusquedaPorEntidad.aspx"); voir("https://www.consob.it/web/area-pubblica/assetti-proprietari", r"assett|xls|csv|xml")
    voir("https://e-gov.am"); voir("https://bo.e-register.am/en/"); voir("https://www.e-register.am/en/")
    voir("https://datos.cnmv.es"); voir("https://www.boe.es/datosabiertos/api/borme/sumario/20240105")


r2() if sys.argv[1:2] == ["r2"] else globals()[sys.argv[1]]() if len(sys.argv) > 1 else un()

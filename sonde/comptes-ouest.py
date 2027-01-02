"""Sonde du lot « comptes Ouest » : statuts, tailles, noms de colonnes, licences et formes de numéro seulement (journal public)."""
import json, re, sys, time, os, urllib.request, urllib.parse
sys.path.insert(0, "europe")
import duckdb
from comptes import RACINE, SEAU, r2
H = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def lire(u, n=3_000_000, data=None, h={}, t=60):
    time.sleep(1)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**H, **h}, data=data), timeout=t) as r:
            b = r.read(n); print("#", r.status, r.headers.get("Content-Type"), r.headers.get("Content-Length"), len(b), u[:150], "->" + r.url[:150] if r.url != u else "", flush=True); return b
    except Exception as e:
        print("#", getattr(e, "code", type(e).__name__), str(getattr(e, "reason", ""))[:80], u[:150], flush=True); return b""


def liens(u, motif, n=40):
    b = lire(u).decode("utf-8", "replace"); L = list(dict.fromkeys(re.findall(r"""(?:href|src)=["']([^"']+)""", b)))
    print("  liens", len(L), [x[:170] for x in L if re.search(motif, x, re.I)][:n], flush=True); return b


def bases():
    s3 = r2(); objets = {}
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            x = o["Key"][len(RACINE):].split("/", 1)
            if len(x) == 2:
                objets.setdefault(x[0], []).append((x[1], round(o["Size"] / 1e6, 1)))
    print("pays", len(objets), " ".join(sorted(objets)))
    for cc in "nl be lu de at ie is es pt it gr cy mt ad li mc tr gl fo je gg im gi ch monde".split():
        if cc not in objets:
            print("##", cc, "ABSENT"); continue
        print("##", cc, [x for x in objets[cc] if x[0].endswith(".parquet")][:40])
        if any(x[0] == "entreprises.parquet" for x in objets[cc]):
            s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet"); c = duckdb.connect()
            k = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]; print("  ", k)
            print("  ", c.execute("""SELECT regexp_replace(regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g'), '[A-Za-z]', 'A', 'g') f, count(*), count_if(nom IS NULL) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 7""").fetchall(),
                  c.execute("SELECT statut, count(*) FROM '/tmp/b.parquet' GROUP BY 1").fetchall() if "statut" in k else "", flush=True)
            if "forme" in k or "forme_brute" in k:
                print("   formes", c.execute(f"SELECT {'forme_brute' if 'forme_brute' in k else 'forme'}, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 15").fetchall())


def sites():
    for h in ("https://webgate.ec.europa.eu", "https://www.rna.gov.it", "https://www.infosubvenciones.es", "https://kohesio.ec.europa.eu", "https://opendata.kvk.nl", "https://transparencia.gov.pt", "https://www.rijksfinancien.nl", "https://foerderportal.bund.de", "https://www.foerderportal.bund.de"):
        b = lire(h + "/robots.txt").decode("utf-8", "replace"); print("  robots", repr(b[:500]) if "<html" not in b.lower() else "html")
    b = liens("https://webgate.ec.europa.eu/competition/transparency/public?lang=en", ".", 40); print("  form", re.findall(r'<(?:form|input|select|button)[^>]*>', b)[:60])
    liens("https://www.rna.gov.it/open-data/aiuti-e-misure", "open|xml|zip|licen|cc", 60); liens("https://www.rna.gov.it/open-data", "open|xml|zip|licen|cc", 60)
    b = lire("https://www.infosubvenciones.es/bdnstrans/api/concesiones/busqueda?page=0&pageSize=2&vpd=GE"); print("  ", re.sub(r'(?<=:)("[^"]*"|[0-9.]+)', "_", b.decode("utf-8", "replace"))[:900])
    for x in ("ayudasestado", "minimis", "grandesbeneficiarios"):
        b = lire(f"https://www.infosubvenciones.es/bdnstrans/api/{x}/busqueda?page=0&pageSize=2&vpd=GE"); print("  ", re.sub(r'(?<=:)("[^"]*"|[0-9.]+)', "_", b.decode("utf-8", "replace"))[:900], re.findall(rb'"total(?:Elements|Pages)":\d+', b))
    b = liens("https://kohesio.ec.europa.eu/en/data/projects", "csv|xlsx|parquet|zip|latest", 60); b = liens("https://kohesio.ec.europa.eu/en/services", "csv|xlsx|zip|data", 40)
    b = lire("https://kohesio.ec.europa.eu/en/data/beneficiaries"); print("  ", b[:300]) if b"<" in b[:10] else None
    liens("https://ec.europa.eu/budget/financial-transparency-system/download.html", "xls|csv|zip|download", 60); liens("https://ec.europa.eu/budget/financial-transparency-system/analysis.html", "xls|csv|zip|download", 60)
    for a in (2023, 2024, 2025):
        lire(f"https://ec.europa.eu/budget/financial-transparency-system/download/{a}_FTS_dataset_en.xlsx", 1000)
    liens("https://www.kvk.nl/producten-bestellen/kvk-jaarrekeningen-open-data-set/", "zip|opendata|csv|voorwaard", 40)
    b = lire("https://data.public.lu/api/1/datasets/?organization=centrale-des-bilans&page_size=50")
    for d in json.loads(b or "{}").get("data", []):
        print("  LU", d["title"], d["license"], [(r["title"][:60], r["format"], r["filesize"], r["url"][-90:]) for r in d["resources"]][:12])
    for m in ("financiele instrumenten", "subsidies ontvangers", "jaarrekeningen", "NOW werkgevers"):
        b = lire("https://data.overheid.nl/data/api/3/action/package_search?rows=12&q=" + urllib.parse.quote(m))
        for d in json.loads(b or "{}").get("result", {}).get("results", []):
            print("  NL", d["title"][:80], d.get("license_id"), [(r.get("format", "")[-8:], r["url"][:170]) for r in d["resources"]][:4])
    for h, q in (("https://dados.gov.pt", "subvenções"), ("https://dados.gov.pt", "beneficiários"), ("https://dados.gov.pt", "projetos aprovados"), ("https://data.public.lu", "aides")):
        b = lire(f"{h}/api/1/datasets/?page_size=15&q=" + urllib.parse.quote(q))
        for d in json.loads(b or "{}").get("data", []):
            print("  ", h[8:], d["title"][:90], d["license"], [(r["format"], r["url"][:150]) for r in d["resources"]][:3])
    liens("https://transparencia.gov.pt/en/fundos-europeus/prr/beneficiarios-projetos", "csv|xls|download|dados|export", 30)
    liens("https://foerderportal.bund.de/foekat/jsp/StartAction.do", ".", 40)
    for h, q in (("https://data.gov.ie", "grants companies"), ("https://data.gov.ie", "state aid"), ("https://data.gov.ie", "financial statements company"), ("https://www.data.gv.at/katalog", "förderungen empfänger"), ("https://www.data.gv.at/katalog", "jahresabschluss"), ("https://www.data.gov.cy", "state aid"), ("https://data.gov.gr", "ενισχύσεις")):
        b = lire(f"{h}/api/3/action/package_search?rows=12&q=" + urllib.parse.quote(q))
        try:
            for d in json.loads(b)["result"]["results"]:
                print("  ", h[8:], d["title"][:90], d.get("license_id"), [(r.get("format"), r["url"][:130]) for r in d["resources"]][:3])
        except Exception as e:
            print("  pas de JSON")


for f in sys.argv[1:]:
    try:
        globals()[f]()
    except Exception as e:
        print("ARRET", f, type(e).__name__, e.__traceback__.tb_next and e.__traceback__.tb_next.tb_lineno)

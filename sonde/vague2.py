"""Sonde : comptes de sociétés dans d'autres pays. Codes de réponse, noms de fichiers et de colonnes seulement."""
import json, re, urllib.request, concurrent.futures as cf
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def o(u, n=60000, t=50):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
            return r.status, r.headers.get("Content-Length"), r.read(n) if n else r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), None, b""
def ckan(nom, base, q, motif="(?i)csv|txt|zip|xls"):
    s, _, b = o(f"{base}/api/3/action/package_search?rows=15&q={q}", None)
    try:
        r = [(p["title"][:90], [x["url"] for x in p["resources"] if re.search(motif, x.get("format") or x["url"])][:12]) for p in json.loads(b)["result"]["results"]]
    except Exception:
        r = b[:80]
    return f"## {nom} {s} {json.dumps(r, ensure_ascii=False) if isinstance(r, list) else r}"[:6000]
def tete(nom, u):
    s, l, b = o(u); t = b[:700].decode("utf-8", "replace")
    return f"## {nom} {s} {l} " + (" ".join(t.split()) if b[:2] != b"PK" else "zip")
def liens(nom, u, motif):
    s, _, b = o(u, None); t = b.decode("utf-8", "replace")
    return f"## {nom} {s} {len(b)} {sorted(set(x for x in re.findall(chr(34) + '([^' + chr(34) + ']+)' + chr(34), t) if re.search(motif, x)))[:60]}"[:5000]
def lit():
    out = []
    for p in ("datasets/gov/rc/jar/:ns", "datasets/gov/rc/:ns", "datasets/gov/rc/jar/fa/:ns", "datasets/gov/vmi/:ns", "datasets/gov/vsd/:ns"):
        s, _, b = o("https://get.data.gov.lt/" + p + "?format=json"); 
        out.append(f"## lt {p} {s} " + " ".join(sorted(set(re.findall(r'"name": ?"([^"]+)"', b.decode("utf-8", "replace")))))[:2500])
    return "\n".join(out)
T = [lit,
 lambda: liens("lt-rc", "https://www.registrucentras.lt/p/1094", r"(?i)csv|aduomenys|zip"),
 lambda: ckan("ro", "https://data.gov.ro", "situatii+financiare"),
 lambda: tete("fi", "https://avoindata.prh.fi/opendata-xbrl-api/v3/schema?lang=en"),
 lambda: tete("fi2", "https://avoindata.prh.fi/opendata-xbrl-api/v3/all_financials"),
 lambda: tete("ec", "https://appscvsmovil.supercias.gob.ec/ranking/recursos/bi_ranking.csv"),
 lambda: tete("ec2", "https://appscvs1.supercias.gob.ec/ranking/recursos/bi_ranking.csv"),
 lambda: tete("ec3", "https://appscvsgen.supercias.gob.ec/ranking/recursos/bi_ranking.csv"),
 lambda: liens("jp", "https://info.gbiz.go.jp/hojin/DownloadTop", r"(?i)download|csv|zip"),
 lambda: liens("jp2", "https://info.gbiz.go.jp/hojin/dashboard", r"(?i)download|csv|zip"),
 lambda: tete("jp-robots", "https://info.gbiz.go.jp/robots.txt"),
 lambda: liens("mx", "https://www.inegi.org.mx/app/descarga/?ti=6", r"(?i)denue|zip"),
 lambda: tete("mx2", "https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_31-33_csv.zip"),
 lambda: tete("sk", "https://www.registeruz.sk/cruz-public/api/uctovne-jednotky?zmenene-od=2026-12-01&max-zaznamov=5"),
 lambda: ckan("md", "https://date.gov.md/ckan", "situatii+financiare"),
 lambda: ckan("hr", "https://data.gov.hr/ckan", "financijski"),
 lambda: ckan("rs", "https://data.gov.rs", "finansijski"),
 lambda: ckan("au", "https://data.gov.au/data", "acnc"),
 lambda: tete("ru", "https://www.nalog.gov.ru/opendata/7707329152-revexp/"),
 lambda: tete("ge", "https://reportal.ge/en"),
 lambda: ckan("co", "https://www.datos.gov.co", "x"),
 lambda: tete("tw", "https://data.gov.tw/dataset/96731"),
]
with cf.ThreadPoolExecutor(10) as p:
    for f in cf.as_completed([p.submit(x) for x in T]):
        try:
            print(f.result(), flush=True)
        except Exception as e:
            print("## erreur", type(e).__name__)

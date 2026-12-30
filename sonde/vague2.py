"""Sonde : Japon, Finlande, Mexique, Russie. Structure des fichiers seulement."""
import io, json, os, re, urllib.request, zipfile, sys
sys.path.insert(0, "europe")
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def o(u, n=None, t=90):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
            return r.status, r.headers.get("Content-Length"), r.read(n) if n else r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), None, b""
from comptes import r2, SEAU, RACINE
s3 = r2()
print("## bases", sorted({p["Prefix"][len(RACINE):-1] for x in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE, Delimiter="/") for p in x.get("CommonPrefixes", [])}))
t = o("https://info.gbiz.go.jp/hojin/DownloadTop")[2].decode()
print("## jp formes", re.findall(r"<form[^>]*>", t), re.findall(r"<input[^>]*(?:hidden|radio|checkbox)[^>]*>", t)[:40])
print("## jp script", re.findall(r"(?:function|location|submit|action|href|ajax|url)[^\n]{0,160}", t)[:60])
t = o("https://avoindata.prh.fi/opendata-xbrl-api/v3/schema?lang=en")[2].decode()
print("## fi", " | ".join(" ".join(l.split()) for l in t.splitlines() if re.match(r"\s{2}/|\s+(summary|description|- in|name|required|operationId|example)", l))[:4500])
for a in range(1, 4):
    t = o("https://www.nalog.gov.ru/opendata/7707329152-" + ("revexp", "sshr2019", "paytax")[a - 1] + "/")[2].decode("utf-8", "replace")
    L = sorted(set(re.findall(r'https?://[^"\s<>]+\.(?:zip|xsd)', t)))
    print("## ru", len(t), L[-6:], [o(x, 100)[:2] for x in L if x.endswith("zip")][-1:])
s, l, b = o("https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_31-33_csv.zip")
z = zipfile.ZipFile(io.BytesIO(b)); print("## mx", [(i.filename, i.file_size) for i in z.infolist()])
for m in z.namelist():
    if m.endswith(".csv"):
        print("## mx", m, z.open(m).readline()[:1500])

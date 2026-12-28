"""Sonde des comptes de Norvège et du Danemark : formats, débit, conditions. Sociétés prises dans la base, aucun nom ni numéro affiché."""
import json, sys, time, urllib.request, urllib.error, duckdb
sys.path.insert(0, "europe")
from comptes import r2, SEAU, RACINE, UA


def lire(url, corps=None, n=None):
    r = urllib.request.Request(url, data=json.dumps(corps).encode() if corps else None, headers={**UA, "Accept": "application/json", **({"Content-Type": "application/json"} if corps else {})})
    with urllib.request.urlopen(r, timeout=60) as x: return dict(x.headers), x.read(n)


def cles(o, p=""):
    if isinstance(o, dict): return [k for a, v in o.items() for k in cles(v, f"{p}.{a}")]
    if isinstance(o, list): return cles(o[0], p + "[]") if o else [p + "[]"]
    return [p]


for u in ("https://data.brreg.no/robots.txt", "https://data.brreg.no/regnskapsregisteret/regnskap/v3/api-docs", "http://distribution.virk.dk/robots.txt"):
    try: h, b = lire(u); print("##", u, len(b), b[:600].decode("utf8", "replace").replace("\n", " | "))
    except Exception as e: print("##", u, repr(e))

r2().download_file(SEAU, f"{RACINE}no/entreprises.parquet", "/tmp/no.parquet")
c = duckdb.connect()
print("colonnes :", [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/no.parquet'").fetchall()])
forme = "forme" if "forme" in [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/no.parquet'").fetchall()] else None
if forme: print(c.execute("SELECT forme, count(*) FROM '/tmp/no.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 12").fetchall())
L = [x[0] for x in c.execute(f"SELECT numero FROM '/tmp/no.parquet' WHERE {'forme IN (SELECT DISTINCT forme FROM ' + chr(39) + '/tmp/no.parquet' + chr(39) + ' WHERE forme ILIKE ' + chr(39) + '%AS%' + chr(39) + ')' if forme else 'true'} USING SAMPLE 60 ROWS").fetchall()]
t, etats, exemple = time.time(), {}, None
for n in L:
    try: h, b = lire(f"https://data.brreg.no/regnskapsregisteret/regnskap/{n}"); e = 200; exemple = exemple or json.loads(b); nb = len(json.loads(b)); etats[f"exercices {nb}"] = etats.get(f"exercices {nb}", 0) + 1
    except urllib.error.HTTPError as x: e = x.code
    except Exception as x: e = type(x).__name__
    etats[e] = etats.get(e, 0) + 1
print("Norvège :", etats, f"{len(L) / (time.time() - t):.1f} appels/s"); print(sorted(set(cles(exemple))) if exemple else "")

try:
    h, b = lire("http://distribution.virk.dk/offentliggoerelser/_search", {"size": 1, "track_total_hits": True, "query": {"match_all": {}}, "sort": [{"offentliggoerelsesTidspunkt": "desc"}]})
    d = json.loads(b); print("Danemark :", d["hits"]["total"], cles(d["hits"]["hits"][0]))
    docs = d["hits"]["hits"][0]["_source"].get("dokumenter", []); print([(x.get("dokumentMimeType"), x.get("dokumentType")) for x in docs])
    x = [x for x in docs if "xml" in (x.get("dokumentMimeType") or "")]
    if x: h, b = lire(x[0]["dokumentUrl"]); print("XBRL :", len(b), h.get("Content-Encoding"), h.get("Content-Type"), b[:60])
except Exception as e: print("Danemark :", repr(e), e.read()[:300] if hasattr(e, "read") else "")

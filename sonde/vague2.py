"""Sonde : bases et formulaires. Structure seulement."""
import io, json, re, sys, urllib.request
sys.path.insert(0, "europe")
import duckdb
from comptes import r2, SEAU, RACINE
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def o(u, n=None, t=90):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
            return r.status, r.headers.get("Content-Length"), r.read(n) if n else r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), None, b""
s3, c = r2(), duckdb.connect()
for cc in ("jp", "fi", "mx", "ru"):
    for _ in range(3):
        try:
            s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet"); break
        except Exception as e:
            print(cc, type(e).__name__)
    print("## base", cc, [x[:2] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()],
          c.execute("SELECT regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g') m, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), c.execute("SELECT any_value(source) FROM '/tmp/b.parquet'").fetchall() if "source" in str(c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()) else "", flush=True)
t = o("https://info.gbiz.go.jp/hojin/DownloadTop")[2].decode()
i = t.index('id="down"'); print("## jp", re.sub(r"\s+", " ", re.sub(r"<(?!input|button|select|option)[^>]*>", " ", t[i:]))[:200], [re.sub(r"\s+", " ", x)[:260] for x in re.findall(r"<(?:input|button|select|option)[^>]*>", t[i:]) if "hidden" not in x or "own" in x][:45])
i = t.index("Kihonjoho_UTF-8.zip"); print("## jp2", re.sub(r"\s+", " ", t[i - 1500:i + 400]))
for a, b in (("2024-01-01", "2024-01-31"), ("2025-06-01", "2025-06-30"), ("2026-06-01", "2026-06-30")):
    r = o(f"https://avoindata.prh.fi/opendata-xbrl-api/v3/all_financial_statements?registeredDateStart={a}&registeredDateEnd={b}")
    print("## fi", a, r[0], r[2][:40], len(r[2]))

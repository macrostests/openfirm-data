"""Licence et source de chaque base du Monde, lues dans R2. Aucune donnée de société affichée."""
import os, re, sys, duckdb
from concurrent.futures import ThreadPoolExecutor
sys.path.insert(0, "europe")
from comptes import r2, SEAU, RACINE
s3 = r2(); K = [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE, Delimiter="/") for o in p.get("CommonPrefixes", []) for o in [{"Key": o["Prefix"]}]]
C = sorted(re.sub(r".*/([^/]+)/$", r"\1", k) for k in K)
def un(cc):
    c = duckdb.connect(); c.execute("INSTALL httpfs; LOAD httpfs; SET threads=2")
    c.execute(f"CREATE SECRET (TYPE r2, KEY_ID '{os.environ['R2_ACCESS_KEY_ID']}', SECRET '{os.environ['R2_SECRET_ACCESS_KEY']}', ACCOUNT_ID '{os.environ['R2_ACCOUNT_ID']}')")
    try:
        L = c.execute(f"SELECT coalesce(licence,'?') l, any_value(regexp_replace(coalesce(source,''), '[0-9]{{3,}}.*', '')) s, count(*) n FROM read_parquet('r2://{SEAU}/{RACINE}{cc}/entreprises.parquet') GROUP BY 1 ORDER BY 3 DESC LIMIT 3").fetchall()
        return cc + " | " + " || ".join(f"{n} ; {l[:110]} ; {s[:60]}" for l, s, n in L)
    except Exception as e:
        return None if "404" in str(e) or "No files" in str(e) else f"{cc} ECHEC {type(e).__name__}"
with ThreadPoolExecutor(8) as p:
    for x in p.map(un, C):
        if x: print(x, flush=True)

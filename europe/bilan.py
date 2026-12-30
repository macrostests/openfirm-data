"""OpenFirm Monde — bilan de ce qui est rangé : profondeur d'historique des comptes et liens entre sociétés. Totaux seulement, relancé après chaque nouveau pays."""
import json, duckdb
from comptes import RACINE, SEAU, r2
s3, c = r2(), duckdb.connect()
cles = [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE) for o in p.get("Contents", [])]
total = [0, 0, 0]
for k in sorted(cles):
    cc, nom = k[len(RACINE):].split("/", 1) if "/" in k[len(RACINE):] else ("", "")
    if nom not in ("comptes.parquet", "detentions.parquet", "comptes_lei.parquet"):
        continue
    s3.download_file(SEAU, k, "/tmp/x.parquet")
    if nom.startswith("comptes"):
        cols = {x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/x.parquet'").fetchall()}
        ident = next((x for x in ("numero", "lei", "id") if x in cols), None)
        r = c.execute(f"""SELECT count(*), count_if(a >= 3), count_if(a >= 5), min(p), max(d) FROM (SELECT {ident}, count(DISTINCT year(fin)) a, min(year(fin)) p, max(year(fin)) d
            FROM '/tmp/x.parquet' GROUP BY 1)""").fetchone()
        print(f"comptes {cc}/{nom} : sociétés {r[0]}, 3 exercices ou plus {r[1]}, 5 ou plus {r[2]}, de {r[3]} à {r[4]}", flush=True)
        total = [a + b for a, b in zip(total, r[:3])]
    else:
        print(f"liens {cc} :", c.execute("SELECT count(*), count(DISTINCT id), count(detenteur_id) FROM '/tmp/x.parquet' WHERE fin IS NULL").fetchone(), flush=True)
print("comptes, total :", total)

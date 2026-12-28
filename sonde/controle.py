"""Contrôle : relit dans R2 les comptes de trois grandes sociétés, à comparer à leurs rapports publiés."""
import os, sys, duckdb
sys.path.insert(0, "europe")
from comptes import r2, SEAU, RACINE
for cc, n in (("lv", "40003032949"), ("ee", "10421629"), ("fr", "441639465")):
    print("##", cc, flush=True)
    r2().download_file(SEAU, f"{RACINE}{cc}/comptes.parquet", "/tmp/c.parquet")
    for l in duckdb.sql(f"SELECT id, fin, consolide, devise, chiffre_affaires, resultat_net, total_actif, effectif FROM '/tmp/c.parquet' WHERE numero = '{n}' ORDER BY fin DESC LIMIT 6").fetchall():
        print(*l, flush=True)

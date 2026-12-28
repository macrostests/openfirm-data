"""Forme des numéros danois dans la base (chiffres remplacés par 9), aucun nom ni numéro affiché."""
import sys, duckdb
sys.path.insert(0, "europe")
from comptes import r2, SEAU, RACINE
r2().download_file(SEAU, f"{RACINE}dk/entreprises.parquet", "/tmp/b.parquet")
c = duckdb.connect()
f = lambda x: f"regexp_replace(regexp_replace(CAST({x} AS VARCHAR), '[0-9]', '9', 'g'), '[A-Z]', 'A', 'g')"
for q in ("DESCRIBE SELECT * FROM '/tmp/b.parquet'", f"SELECT source, {f('numero')} n, {f('numero_registre')} r, {f('id')} i, count(*) k FROM '/tmp/b.parquet' GROUP BY ALL ORDER BY k DESC LIMIT 15"):
    try:
        for l in c.execute(q).fetchall(): print("##", l)
    except Exception as e: print("##", e)

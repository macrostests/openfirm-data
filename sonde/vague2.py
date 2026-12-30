"""Colombie : formes des périodes et unité des états financiers, comparées à la liste des 10 000 plus grandes sociétés. Totaux seulement."""
import sys; sys.path.insert(0, "europe")
import duckdb
from comptes import RACINE, SEAU, r2
s = r2(); c = duckdb.connect()
for f in ("co-niif", "co-grandes"):
    s.download_file(SEAU, f"{RACINE}co/complements/{f}.parquet", f"/tmp/{f}.parquet")
q = lambda x: print("@", c.execute(x).fetchall(), flush=True)
q("SELECT jeu, regexp_replace(periodo, '[0-9]{4}', 'AAAA', 'g') p, count(*) FROM '/tmp/co-niif.parquet' GROUP BY ALL ORDER BY 3 DESC LIMIT 24")
q("SELECT jeu, left(CAST(fecha_corte AS VARCHAR), 16) p, count(*) FROM '/tmp/co-niif.parquet' GROUP BY ALL ORDER BY 3 DESC LIMIT 14")
q("SELECT punto_entrada, count(DISTINCT numero) FROM '/tmp/co-niif.parquet' GROUP BY ALL ORDER BY 2 DESC LIMIT 14")
q("SELECT a_o_de_corte, count(*), median(TRY_CAST(replace(replace(ingresos_operacionales, '$', ''), ',', '') AS DOUBLE)), max(regexp_replace(ingresos_operacionales, '[0-9]', '9', 'g')) FROM '/tmp/co-grandes.parquet' GROUP BY 1 ORDER BY 1")
q("""WITH a AS (SELECT numero, year(TRY_CAST(left(CAST(fecha_corte AS VARCHAR), 10) AS DATE)) an, periodo, valor FROM '/tmp/co-niif.parquet' WHERE starts_with(concepto, 'Ingresos de act')),
 b AS (SELECT numero, CAST(TRY_CAST(a_o_de_corte AS DOUBLE) AS INT) an, TRY_CAST(replace(replace(ingresos_operacionales, '$', ''), ',', '') AS DOUBLE) v FROM '/tmp/co-grandes.parquet')
 SELECT an, regexp_replace(periodo, '[0-9]{4}', 'A') p, count(*), median(a.valor / b.v), quantile_cont(a.valor / b.v, 0.25), quantile_cont(a.valor / b.v, 0.75) FROM a JOIN b USING (numero, an) WHERE b.v <> 0 GROUP BY ALL HAVING count(*) > 300 ORDER BY 3 DESC LIMIT 12""")
q("SELECT count(*) FILTER (n > 1), count(*) FROM (SELECT count(DISTINCT valor) n FROM '/tmp/co-niif.parquet' WHERE concepto = 'Total de activos' GROUP BY numero, fecha_corte, periodo, punto_entrada)")

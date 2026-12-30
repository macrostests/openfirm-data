"""OpenFirm Europe — comptes annuels des sociétés de Colombie (30.12.2026).

Source : Superintendencia de Sociedades, états financiers NIIF (datos.gov.co), déjà rangés par complements.py co-niif. Milliers de pesos ramenés à l'unité :
vérifié contre la liste officielle des 10 000 plus grandes sociétés (rapport médian 0,97 à 0,99 pour l'exercice en cours, de 2021 à 2025).
Usage : python europe/comptes_co.py
"""
import duckdb
from comptes import RACINE, SEAU, finir, r2

c = duckdb.connect("/tmp/comptes.duckdb")
r2().download_file(SEAU, f"{RACINE}co/complements/co-niif.parquet", "/tmp/n.parquet")
c.execute("""CREATE TABLE n AS SELECT numero, TRY_CAST(left(CAST(fecha_corte AS VARCHAR), 10) AS DATE) clot, periodo p, valor * 1000 v, regexp_matches(punto_entrada, 'Consolidad') con,
    CASE WHEN starts_with(concepto, 'Ingresos de actividades ordinarias') THEN 'ca' WHEN regexp_matches(concepto, '^Ganancia \\(p[^)]*\\)$') THEN 'rn' WHEN regexp_matches(concepto, '^Ganancia \\(p[^)]*\\) por actividades de operaci') THEN 'ebit'
         WHEN concepto = 'Total de activos' THEN 'actif' WHEN concepto = 'Patrimonio total' THEN 'cp' WHEN concepto = 'Efectivo y equivalentes al efectivo' THEN 'tr' END k
    FROM '/tmp/n.parquet' WHERE NOT regexp_matches(coalesce(punto_entrada, ''), 'Combinad')""")
c.execute("""CREATE TABLE m AS SELECT * FROM (SELECT *, CASE WHEN p = 'Periodo Actual' THEN clot WHEN p = 'Periodo Anterior' THEN CAST(clot - INTERVAL 1 YEAR AS DATE)
    WHEN regexp_matches(p, '^[0-9]{4}$') AND k IN ('ca', 'rn', 'ebit') THEN make_date(CAST(p AS INT), 12, 31)
    WHEN regexp_matches(p, '^[0-9]{4}-(dic|Dec)-31$') THEN make_date(CAST(left(p, 4) AS INT), 12, 31) END fin FROM n) WHERE fin IS NOT NULL AND k IS NOT NULL""")
print("lignes gardées :", c.execute("SELECT (SELECT count(*) FROM n), (SELECT count(*) FROM m)").fetchone(), flush=True)
# L'exercice du dépôt prime sur le comparatif ; deux valeurs différentes : la valeur reste vide
v = lambda k: f"""CASE WHEN count(v) FILTER (k = '{k}' AND fin = clot) > 0 THEN CASE WHEN count(DISTINCT v) FILTER (k = '{k}' AND fin = clot) = 1 THEN max(v) FILTER (k = '{k}' AND fin = clot) END
    WHEN count(DISTINCT v) FILTER (k = '{k}') = 1 THEN max(v) FILTER (k = '{k}') END"""
c.execute(f"""CREATE TABLE t AS SELECT 'co' pays, numero, NULL::DATE debut, fin, con consolide, 'COP' devise, {v('ca')} chiffre_affaires, {v('rn')} resultat_net, NULL::DOUBLE ebitda, {v('ebit')} ebit, {v('actif')} total_actif,
    {v('cp')} capitaux_propres, {v('tr')} tresorerie, NULL::DOUBLE effectif, NULL::DOUBLE endettement_pct, false resultat_confidentiel, NULL::DATE depose_le,
    'Superintendencia de Sociedades, estados financieros NIIF (datos.gov.co)' AS source, 'CC BY-SA 4.0' licence FROM m GROUP BY numero, fin, con""")
finir(c, "co")

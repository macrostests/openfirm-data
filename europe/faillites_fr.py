"""OpenFirm Europe — procédures collectives des sociétés françaises (BODACC, DILA), 28.12.2026.

Seulement les annonces reliées par le SIREN à une société de la base : une entreprise individuelle est une personne, ses annonces ne sont pas gardées.
Le texte libre du jugement (il peut nommer des personnes) et le nom du commerçant ne sont ni demandés ni gardés.
Sortie (R2) : _state/europe/fr/faillites.parquet et faillites_stats.json. Journal : totaux seulement.
"""
import json, os, time, urllib.parse
import duckdb
from botocore.exceptions import ClientError
from comptes import r2, telecharger, SEAU, RACINE

API = "https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/exports/parquet?"

if __name__ == "__main__":
    telecharger(API + urllib.parse.urlencode({"select": "id,registre,dateparution,typeavis,jugement", "where": 'familleavis="collective"'}), "/tmp/bodacc.parquet")
    c = duckdb.connect("/tmp/f.duckdb"); c.execute("SET memory_limit='10GB'")
    un = lambda q: c.execute(q).fetchone()
    print("colonnes :", c.execute("DESCRIBE SELECT * FROM '/tmp/bodacc.parquet'").fetchall(), flush=True)
    c.execute("""CREATE TABLE a AS SELECT id AS annonce, TRY_CAST(dateparution AS DATE) parution, typeavis AS type_avis,
        regexp_extract(replace(CAST(registre AS VARCHAR), ' ', ''), '(^|[^0-9])([0-9]{9})([^0-9]|$)', 2) numero,
        json_extract_string(TRY_CAST(jugement AS JSON), '$.famille') famille, json_extract_string(TRY_CAST(jugement AS JSON), '$.nature') nature,
        TRY_CAST(json_extract_string(TRY_CAST(jugement AS JSON), '$.date') AS DATE) date_jugement
        FROM '/tmp/bodacc.parquet'""")
    s3 = r2()
    s3.download_file(SEAU, f"{RACINE}fr/entreprises.parquet", "/tmp/base.parquet")
    c.execute("CREATE TABLE b AS SELECT DISTINCT ON (id) CAST(numero AS VARCHAR) numero, statut FROM '/tmp/base.parquet' WHERE NOT coalesce(individuelle, false)")
    c.execute("""CREATE TABLE f AS SELECT 'fr:' || a.numero AS id, 'fr' pays, a.*, statut, 'https://www.bodacc.fr' AS source, 'Licence Ouverte 2.0' licence
        FROM a JOIN b USING (numero)""")
    lus, sans, gardes, soc, act = (*un("SELECT count(*), count(*) FILTER (coalesce(numero, '') = '') FROM a"),
                                   *un("SELECT count(*), count(DISTINCT numero), count(DISTINCT CASE WHEN statut = 'actif' THEN numero END) FROM f"))
    st = {"lu_le": time.strftime("%Y-%m-%d"), "annonces_lues": lus, "sans_siren": sans, "annonces": gardes, "societes": soc, "dont_actives": act,
          "derniere_parution": str(un("SELECT max(parution) FROM f")[0]), "sans_nature": un("SELECT count(*) FROM f WHERE nature IS NULL")[0],
          "familles": dict(c.execute("SELECT coalesce(famille, '?'), count(*) FROM f GROUP BY 1 ORDER BY 2 DESC LIMIT 12").fetchall())}
    print(json.dumps(st, ensure_ascii=False, indent=1), flush=True)
    try:
        avant = json.loads(s3.get_object(Bucket=SEAU, Key=f"{RACINE}fr/faillites_stats.json")["Body"].read())["annonces"]
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("NoSuchKey", "404"):
            raise
        avant = 0
    if lus < 3_000_000 or gardes < 0.95 * avant or gardes < 0.3 * lus:
        raise RuntimeError(f"{lus} annonces lues, {gardes} gardées contre {avant} avant ; rien n'est écrit")
    c.execute("COPY (SELECT * EXCLUDE (statut) FROM f ORDER BY numero, parution) TO '/tmp/faillites.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/faillites.parquet", SEAU, f"{RACINE}fr/faillites.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}fr/faillites_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print(f"écrit : {os.path.getsize('/tmp/faillites.parquet') / 1e6:.0f} Mo", flush=True)

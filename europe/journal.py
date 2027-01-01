"""OpenFirm Europe — journal des changements d'un pays entre deux récoltes (20.12.2026).

Compare sortie/<cc>/entreprises.parquet (nouvelle récolte) à la version précédente dans R2, avant l'envoi.
Écrit dans sortie/<cc>/ : changements-<date>.parquet (numéros nouveaux, disparus, radiés, renommés : non publié)
et journal.json (historique des comptes, une ligne par récolte). Le journal public ne montre que des comptes.
"""
import json, os, sys, time
import boto3, duckdb

cc = sys.argv[1]
cli = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                   aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                   region_name="auto")
neuf = f"sortie/{cc}/entreprises.parquet"
if not os.path.exists(neuf):
    sys.exit(0)
try:
    cli.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/ancien.parquet")
except Exception:
    print(f"[{cc}] pas de récolte précédente : journal commencé"); open("/tmp/ancien.parquet", "w").close()
try:
    journal = json.loads(cli.get_object(Bucket="openfirm-site", Key=f"_state/europe/{cc}/journal.json")["Body"].read())
except Exception:
    journal = []
jour = time.strftime("%Y-%m-%d")
con = duckdb.connect(); con.execute("SET memory_limit='8GB'")
if os.path.getsize("/tmp/ancien.parquet") == 0:
    ligne = {"jour": jour, "premiere": True, "total": con.execute(f"SELECT count(*) FROM '{neuf}'").fetchone()[0]}
else:
    con.execute(f"""CREATE TABLE ch AS
      WITH n AS (SELECT DISTINCT ON (numero) numero, nom, statut FROM '{neuf}' WHERE numero IS NOT NULL),
           a AS (SELECT DISTINCT ON (numero) numero, nom, statut FROM '/tmp/ancien.parquet' WHERE numero IS NOT NULL)
      SELECT coalesce(n.numero, a.numero) AS numero,
        CASE WHEN a.numero IS NULL THEN 'nouvelle' WHEN n.numero IS NULL THEN 'disparue'
             WHEN a.statut = 'actif' AND n.statut = 'radie' THEN 'radiee'
             WHEN a.statut = 'radie' AND n.statut = 'actif' THEN 'reactivee'
             WHEN a.statut <> n.statut THEN 'situation_changee'   -- 1.01.2027 : « actif » devenu « autre » (situation inconnue) n'est pas une radiation
             WHEN coalesce(a.nom, '') <> coalesce(n.nom, '') THEN 'renommee' END AS changement
      FROM n FULL OUTER JOIN a USING (numero)""")
    con.execute("DELETE FROM ch WHERE changement IS NULL")
    c = dict(con.execute("SELECT changement, count(*) FROM ch GROUP BY 1").fetchall())
    con.execute(f"COPY ch TO 'sortie/{cc}/changements-{jour}.parquet' (FORMAT parquet, COMPRESSION zstd)")
    ligne = {"jour": jour, **{k: int(v) for k, v in c.items()}}
journal = [j for j in journal if j.get("jour") != jour] + [ligne]
json.dump(journal[-400:], open(f"sortie/{cc}/journal.json", "w"), ensure_ascii=False)
print(f"[{cc}] journal : {json.dumps(ligne, ensure_ascii=False)}")

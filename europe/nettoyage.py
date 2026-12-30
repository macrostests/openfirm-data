"""Retire des fichiers de dirigeants déjà rangés les lignes où le nom d'une personne contient un numéro, une date ou un courriel (second contrôle du 30.12.2026). Journal : totaux."""
import json, re
import duckdb
from comptes import RACINE, SEAU, r2
from dirigeants import SUSPECT

s3 = r2()
for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
    for o in p.get("Contents", []):
        m = re.fullmatch(re.escape(RACINE) + r"([\w-]+)/(dirigeants(?:_a_decider)?)\.parquet", o["Key"])
        if not m:
            continue
        s3.download_file(SEAU, o["Key"], "/tmp/f.parquet")
        c = duckdb.connect(); c.execute("SET memory_limit='11GB'")
        # Entreprises individuelles d'après la base d'aujourd'hui, et numéros vides (« 0000 ») partagés par des milliers de fiches
        s3.download_file(SEAU, f"{RACINE}{m[1]}/entreprises.parquet", "/tmp/b.parquet")
        k = {x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()}
        ind = "SELECT CAST(numero AS VARCHAR) n FROM '/tmp/b.parquet' WHERE numero IS NOT NULL AND " + ("coalesce(TRY_CAST(individuelle AS BOOLEAN), false)" if "individuelle" in k else "false")
        c.execute(f"CREATE TABLE i AS SELECT DISTINCT n FROM ({ind})")
        print(m[1], "sociétés avec plus de 1 000 noms :", c.execute("SELECT count(*), max(n), count_if(regexp_matches(numero, '^[0.\\- ]*$')) FROM (SELECT numero, count(*) n FROM '/tmp/f.parquet' GROUP BY 1 HAVING count(*) > 1000)").fetchone(), flush=True)
        ou = f"(type = 'personne' AND regexp_matches(nom, '{SUSPECT}')) OR regexp_matches(numero, '^[0.\\- ]*$') OR numero IN (SELECT n FROM i)"
        n, avant = c.execute(f"SELECT coalesce(count_if({ou}), 0), count(*) FROM '/tmp/f.parquet'").fetchone()
        print(m[1], m[2], ": lignes", avant, "; retirées", n, flush=True)
        if n > 0.06 * avant:
            raise RuntimeError(f"{m[1]} : trop de lignes à retirer, rien n'est écrit")
        if not n:
            continue
        c.execute(f"COPY (SELECT * FROM '/tmp/f.parquet' WHERE ({ou}) IS NOT TRUE ORDER BY numero) TO '/tmp/g.parquet' (FORMAT parquet, COMPRESSION zstd)")
        k = f"{RACINE}{m[1]}/{m[2]}_stats.json"
        st = json.loads(s3.get_object(Bucket=SEAU, Key=k)["Body"].read()); st["lignes"] = avant - n; st["retirees_au_second_controle"] = n
        s3.upload_file("/tmp/g.parquet", SEAU, o["Key"]); s3.put_object(Bucket=SEAU, Key=k, Body=json.dumps(st, ensure_ascii=False).encode())

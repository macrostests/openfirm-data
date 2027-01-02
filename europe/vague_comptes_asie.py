"""OpenFirm Europe — comptes et chiffres clés des sociétés d'Asie et d'Océanie (02.01.2027).

Une fonction par jeu, fichiers officiels ouverts seulement. Tout reste privé (R2, _state/europe/<cc>/). Journal public : totaux et noms de colonnes, jamais une ligne.
Usage : python europe/vague_comptes_asie.py <jeu>
"""
import csv, io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
import duckdb
import complements
from complements import norm, base, colonnes, page, lire_csv
from comptes import RACINE, SEAU, UA, r2, telecharger
import comptes


def bases(c):
    """Ce que contiennent nos bases : colonnes, forme des numéros (chiffres remplacés par 9), fichiers déjà rangés."""
    s3 = r2()
    for cc in "au nz in th vn tw hk sg my id ph jp kr cn mn lk pk bd np kh la fj mv mo".split():
        noms = [x["Key"][len(RACINE) + len(cc) + 1:] + f" {x['Size']}" for x in s3.list_objects_v2(Bucket=SEAU, Prefix=f"{RACINE}{cc}/").get("Contents", []) if "paquet" not in x["Key"] and "/fiches" not in x["Key"]]
        print("==", cc, noms[:25], flush=True)
        try:
            s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet")
        except Exception as e:
            print("pas de base", type(e).__name__); continue
        k = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]
        print(k, c.execute("SELECT count(*) FROM '/tmp/b.parquet'").fetchone()[0], flush=True)
        for x in [y for y in k if re.search("numero|ntn|code|isin|lei|autre", y)]:
            print("  ", x, c.execute(f"SELECT regexp_replace(regexp_replace(CAST({x} AS VARCHAR), '[0-9]', '9', 'g'), '[a-zA-Z]', 'A', 'g') f, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), flush=True)


if __name__ == "__main__":
    con = duckdb.connect("/tmp/vague.duckdb")
    con.execute("SET memory_limit='11GB'; SET preserve_insertion_order=false")
    jeu = sys.argv[1]
    globals()[jeu.replace("-", "_")](con)

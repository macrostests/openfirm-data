"""OpenFirm Monde — tirer plus de ce qui est déjà rangé dans R2, sans nouvelle collecte (02.01.2027).

inventaire : nombre de lignes, de sociétés et de sociétés reliées à une fiche, pour chaque base et chaque fichier.
Tout reste privé. Journal (public) : totaux, noms de colonnes et formats de numéro (chiffres remplacés par 9) seulement.
Usage : python europe/vague_liaisons.py inventaire <tranche> <tranches>
"""
import json, os, re, sys, time
import duckdb
from comptes import RACINE, SEAU, r2
import complements    # masque aussi le détail des erreurs dans le journal
from complements import norm

S3 = f"s3://{SEAU}/{RACINE}"
MOTIF = re.escape(RACINE) + r"([\w-]+)/((?:entreprises|comptes|comptes_lei|faillites|detentions|liens_etats|ratios|complements/[\w-]+)\.parquet)"


def ouvrir():
    c = duckdb.connect("/tmp/liaisons.duckdb")
    c.execute(f"""INSTALL httpfs; LOAD httpfs; SET memory_limit='12GB'; SET temp_directory='/tmp/t'; SET preserve_insertion_order=false; SET http_retries=8; SET http_timeout=300;
        CREATE OR REPLACE SECRET r (TYPE s3, KEY_ID '{os.environ["R2_ACCESS_KEY_ID"]}', SECRET '{os.environ["R2_SECRET_ACCESS_KEY"]}', ENDPOINT '{os.environ["R2_ACCOUNT_ID"]}.r2.cloudflarestorage.com', REGION 'auto', URL_STYLE 'path')""")
    return c


def objets():
    d = {}
    for p in r2().get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE):
        for o in p.get("Contents", []):
            m = re.fullmatch(MOTIF, o["Key"])
            if m:
                d.setdefault(m[1], {})[m[2]] = (o["Size"], o["LastModified"].strftime("%d.%m"))
    return d


cols = lambda c, f: {x[0]: x[1] for x in c.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall()}
forme = lambda x: f"regexp_replace(regexp_replace(CAST({x} AS VARCHAR), '[0-9]', '9', 'g'), '\\p{{L}}', 'A', 'g')"
ACT = r"(?i)activ|nace|naf|naics|sic|secteur|branche|industr|ateco|cnae|ciiu|okved|nic_?code|isic|anzsic"


def individuelle(k, cc):
    return ("coalesce(TRY_CAST(individuelle AS BOOLEAN), false)" if "individuelle" in k else "false") + (" OR coalesce(forme_brute, '') = 'ENK'" if cc == "no" and "forme_brute" in k else "")


def inventaire(i, n):
    D, c = objets(), ouvrir()
    un = lambda q: c.execute(q).fetchone()
    L = []
    for cc in sorted(D, key=lambda k: -sum(x[0] for x in D[k].values()))[int(i)::int(n)]:
        base = "entreprises.parquet" in D[cc]
        if base:
            f = f"{S3}{cc}/entreprises.parquet"; k = cols(c, f)
            c.execute(f"CREATE OR REPLACE TABLE b AS SELECT CAST(numero AS VARCHAR) numero, {'statut' if 'statut' in k else 'NULL'} statut, {individuelle(k, cc)} ind, CAST(id AS VARCHAR) id FROM '{f}'")
            t = un("SELECT count(*), count(DISTINCT numero), count_if(statut = 'actif'), count_if(ind), count_if(id = ?||':'||numero) FROM b".replace("?", f"'{cc}'"))
            fm = c.execute(f"SELECT {forme('numero')} m, count(*) FROM b GROUP BY 1 ORDER BY 2 DESC LIMIT 3").fetchall()
            act = {x: un(f"""SELECT count(nullif(CAST("{x}" AS VARCHAR), '')) FROM '{f}'""")[0] for x in k if re.search(ACT, x)}
            print("BASE", cc, f"lignes {t[0]}, numéros {t[1]}, actives {t[2]}, individuelles {t[3]}, id=cc:numero {t[4]} ; maj {D[cc]['entreprises.parquet'][1]} ; formats {fm} ; activité {act} ; colonnes {' '.join(k)}", flush=True)
            L.append((cc, "entreprises", t[0], t[1], t[1], D[cc]["entreprises.parquet"][1]))
        for nom, (taille, le) in sorted(D[cc].items()):
            if nom == "entreprises.parquet":
                continue
            f = f"{S3}{cc}/{nom}"; k = cols(c, f); cle = next((x for x in ("numero", "lei", "id", "fiche") if x in k), None); r = None
            t = un(f"SELECT count(*), {f'count(DISTINCT {cle})' if cle else 'NULL'} FROM '{f}'")
            fiche = next((x for x in ("numero_fiche", "fiche") if x in k), None)
            if fiche:
                r = un(f"SELECT count(DISTINCT {cle}) FROM '{f}' WHERE {fiche} IS NOT NULL")[0]
            elif base and cle in ("numero", "id"):
                r = un(f"SELECT count(*) FROM (SELECT DISTINCT CAST({cle} AS VARCHAR) x FROM '{f}') WHERE x IN (SELECT {cle} FROM b)")[0]
            print("  ", cc, nom[:-8], f"lignes {t[0]}, sociétés {t[1]}, reliées {r}", f"{r / t[1]:.0%}" if r is not None and t[1] else "", le, "; colonnes", " ".join(k) if nom not in ("comptes.parquet",) else "", flush=True)
            L.append((cc, nom[:-8], t[0], t[1], r, le))
    json.dump(L, open("/tmp/inv.json", "w"))
    r2().put_object(Bucket=SEAU, Key=f"{RACINE}monde/complements/monde-inventaire-{i}_stats.json", Body=json.dumps(L).encode())
    print("total bases :", sum(x[2] for x in L if x[1] == "entreprises"), "lignes ; fichiers :", len(L), flush=True)


def sonde_lei():
    """Formats des numéros nationaux du LEI et des numéros de TVA de CORDIS, par pays qui a une base."""
    D, c = objets(), ouvrir(); pays = sorted(k for k in D if "entreprises.parquet" in D[k])
    print("pays avec base", len(pays), pays, flush=True)
    f = f"{S3}monde/complements/monde-lei.parquet"
    print("LEI", c.execute(f"SELECT count(*), count(DISTINCT lower(juridiction)), count(nullif(numero_national, '')) FROM '{f}'").fetchone())
    print("sans base :", c.execute(f"SELECT lower(juridiction) j, count(*) FROM '{f}' WHERE j NOT IN (SELECT unnest({pays})) GROUP BY 1 ORDER BY 2 DESC LIMIT 40").fetchall(), flush=True)
    for r in c.execute(f"""WITH a AS (SELECT lower(juridiction) j, registre, {forme('numero_national')} m, count(*) n FROM '{f}' WHERE j IN (SELECT unnest({pays})) GROUP BY ALL)
        SELECT j, registre, sum(n) s, list((m, n) ORDER BY n DESC)[1:3] FROM a GROUP BY ALL HAVING s > 100 ORDER BY 1, 3 DESC""").fetchall():
        print("RA", *r, flush=True)
    for x, p in (("cordis", "pays_code"), ("ted", "pays"), ("sanctions", "pays_code")):
        f = f"{S3}monde/complements/monde-{x}.parquet"; print(x, cols(c, f))
        print(c.execute(f"SELECT {p}, count(*) n, mode({forme('numero')}) FROM '{f}' GROUP BY 1 ORDER BY 2 DESC LIMIT 70").fetchall(), flush=True)


if __name__ == "__main__":
    globals()[sys.argv[1]](*sys.argv[2:])

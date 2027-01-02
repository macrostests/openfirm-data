"""Relie les fichiers fédéraux des États-Unis (us/complements/*.parquet) aux registres des États (us-xx/entreprises.parquet), stockage privé.

Un lien n'est gardé que si le nom légal, forme comprise, est identique après mise en forme, dans le même État, et s'il n'appartient qu'à une seule société
active du registre et à un seul numéro du fichier fédéral. Sociétés seulement : un nom sans forme de société est laissé de côté.
Sortie : _state/europe/us/liens_etats.parquet (jeu, numero, etat, fiche). Le journal ne montre que des totaux."""
import json, os, re, time
import duckdb
from complements import FORME_US, RACINE, SEAU, r2

JEUX = ["us-effectifs", "us-plans", "us-associations", "us-transport", "us-prets"]
PLUSIEURS = {"us-prets"}    # le numéro y est celui du prêt : une société peut en avoir deux


def propre(x):
    y = f"' ' || trim(regexp_replace(replace(replace(replace(upper({x}), '&', ' AND '), '''', ''), '.', ''), '[^A-Z0-9]+', ' ', 'g')) || ' '"
    for a, b in (("LIMITED LIABILITY COMPANY", "LLC"), ("LIMITED LIABILITY CO", "LLC"), ("L L C", "LLC"), ("INCORPORATED", "INC"), ("CORPORATION", "CORP"), ("COMPANY", "CO"), ("LIMITED PARTNERSHIP", "LP"), ("L P", "LP"), ("LIMITED", "LTD")):
        y = f"replace({y}, ' {a} ', ' {b} ')"
    return f"regexp_replace(trim({y}), '^THE ', '')"


def charger(c, jeux):
    """r : jeu, numero, etat, k ; une ligne par nom et par État, seulement quand le nom désigne un seul numéro."""
    c.execute("CREATE TABLE r (jeu VARCHAR, numero VARCHAR, etat VARCHAR, k VARCHAR)")
    for jeu, f in jeux.items():
        c.execute(f"""INSERT INTO r WITH d AS (SELECT DISTINCT CAST(numero AS VARCHAR) numero, upper(trim(etat)) etat, {propre('nom')} k FROM '{f}' WHERE length(trim(etat)) = 2 AND regexp_matches(upper(nom), '{FORME_US}'))
            SELECT '{jeu}', numero, etat, k FROM d WHERE length(k) > 5 {'' if jeu in PLUSIEURS else 'QUALIFY count(*) OVER (PARTITION BY etat, k) = 1'}""")
        print(jeu, "noms à relier :", c.execute(f"SELECT count(*), count(DISTINCT numero) FROM r WHERE jeu = '{jeu}'").fetchone(), flush=True)


def relier(c, etat, f):
    cols = {x[0] for x in c.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall()}
    actif = "coalesce(statut, '') <> 'radie'" if "statut" in cols else "true"
    c.execute(f"""INSERT INTO liens SELECT r.jeu, r.numero, r.etat, 'us-{etat.lower()}:' || u.numero FROM r JOIN
        (SELECT {propre('nom')} k, any_value(CAST(numero AS VARCHAR)) numero FROM '{f}' WHERE {actif} AND nom IS NOT NULL AND {propre('nom')} IN (SELECT k FROM r WHERE etat = '{etat}') GROUP BY 1 HAVING count(DISTINCT numero) = 1) u
        USING (k) WHERE r.etat = '{etat}'""")
    if "forme" in cols and etat in ("NY", "TX", "PA", "CO", "IL", "NJ"):    # contrôle : une association doit tomber sur une forme sans but lucratif
        print(etat, "formes des associations reliées :", c.execute(f"SELECT forme, count(*) FROM '{f}' WHERE 'us-{etat.lower()}:' || CAST(numero AS VARCHAR) IN (SELECT fiche FROM liens WHERE jeu = 'us-associations') GROUP BY 1 ORDER BY 2 DESC LIMIT 8").fetchall(), flush=True)
    if etat == "NJ":
        print("NJ statuts :", c.execute(f"SELECT statut, count(*) FROM '{f}' GROUP BY 1 LIMIT 6").fetchall() if "statut" in cols else "sans statut", flush=True)
    return c.execute(f"SELECT count(*) FROM '{f}' WHERE {actif}").fetchone()[0]


def main():
    s3, c = r2(), duckdb.connect("/tmp/us.duckdb")
    c.execute("SET memory_limit='11GB'; SET temp_directory='/tmp/t'; SET preserve_insertion_order=false")
    jeux = {}
    for j in JEUX:
        s3.download_file(SEAU, f"{RACINE}us/complements/{j}.parquet", f"/tmp/{j}.parquet"); jeux[j] = f"/tmp/{j}.parquet"
    charger(c, jeux)
    c.execute("CREATE TABLE liens (jeu VARCHAR, numero VARCHAR, etat VARCHAR, fiche VARCHAR)")
    absents, st = [], {"lu_le": time.strftime("%Y-%m-%d"), "etats": {}}
    for (etat,) in c.execute("SELECT etat FROM r GROUP BY 1 HAVING count(*) > 50 ORDER BY 1").fetchall():
        if not re.fullmatch("[A-Z]{2}", etat):
            continue
        try:
            s3.download_file(SEAU, f"{RACINE}us-{etat.lower()}/entreprises.parquet", "/tmp/e.parquet")
        except Exception as e:
            if getattr(e, "response", {}).get("Error", {}).get("Code") not in ("404", "NoSuchKey"):
                raise
            absents.append(etat); continue
        n = relier(c, etat, "/tmp/e.parquet"); os.remove("/tmp/e.parquet")
        a, b = c.execute(f"SELECT (SELECT count(*) FROM r WHERE etat = '{etat}'), (SELECT count(*) FROM liens WHERE etat = '{etat}')").fetchone()
        st["etats"][etat] = {"actives": n, "noms": a, "relies": b}
        print(etat, "actives", n, ": noms", a, "reliés", b, f"{b / a:.0%}", flush=True)
    st["sans_registre"] = absents
    st["par_jeu"] = {j: {"relies": a, "fiches": b} for j, a, b in c.execute("SELECT jeu, count(DISTINCT numero), count(DISTINCT fiche) FROM liens GROUP BY 1").fetchall()}
    st["lignes"], st["fiches"] = c.execute("SELECT count(*), count(DISTINCT fiche) FROM liens").fetchone()
    print(json.dumps({k: v for k, v in st.items() if k != "etats"}, ensure_ascii=False, indent=1), flush=True)
    if not st["lignes"]:
        raise RuntimeError("aucun lien : rien n'est écrit")
    c.execute("COPY (SELECT DISTINCT * FROM liens ORDER BY fiche, jeu) TO '/tmp/l.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/l.parquet", SEAU, f"{RACINE}us/liens_etats.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}us/liens_etats_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print("écrit : us/liens_etats.parquet", flush=True)


if __name__ == "__main__":
    main()

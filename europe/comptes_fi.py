"""OpenFirm Monde — comptes annuels numériques de Finlande (PRH, données ouvertes, CC BY 4.0), 30.12.2026.

1. liste des dépôts, par mois d'enregistrement ; 2. chaque compte : seulement les montants (aucun texte, donc aucun nom de signataire).
Sortie brute, reprise possible : _state/europe/fi/comptes_brut/<lot>.parquet. Journal : totaux seulement.
"""
import collections, concurrent.futures as cf, datetime, json, os, re, time, urllib.request
import xml.etree.ElementTree as ET
import duckdb
from comptes import RACINE, SEAU, UA, finir, r2

B, BRUT = "https://avoindata.prh.fi/opendata-xbrl-api/v3/", f"{RACINE}fi/comptes_brut/"
COLS = {"numero": "VARCHAR", "cloture": "DATE", "depose": "DATE", "element": "VARCHAR", "membre": "VARCHAR", "autres": "VARCHAR", "debut": "DATE", "fin": "DATE", "unite": "VARCHAR", "valeur": "DOUBLE"}
refus, debut = collections.Counter(), time.time()


pause = 0.2    # la liste passe sans refus ; les comptes, plus lourds, demandent 1,5 s


def lire(u):
    """Une demande à la fois. Le serveur bloque quand on va trop vite : à chaque refus on attend, puis on ralentit."""
    global pause
    for i in range(8):
        time.sleep(pause)
        try:
            return urllib.request.urlopen(urllib.request.Request(B + u, headers=UA), timeout=30).read()
        except OSError as e:
            refus[getattr(e, "code", type(e).__name__)] += 1
            if i == 7 or getattr(e, "code", 500) in (400, 403, 404):
                raise
            if getattr(e, "code", 0) == 429:
                pause = min(pause * 1.25, 10)
            time.sleep(min(30 * 2 ** i, 300))


def un(x):
    n, d = x["businessId"], x["financialDate"]
    r = ET.fromstring(lire(f"financial?businessId={n}&financialDate={d}")); ctx, L = {}, []
    for e in r.iter("{http://www.xbrl.org/2003/instance}context"):
        dims = {(m.get("dimension") or "").split(":")[-1]: (m.text or "").strip().split(":")[-1] for m in e.iter() if m.tag.endswith("}explicitMember")}
        p = {m.tag.split("}")[1]: (m.text or "").strip()[:10] for m in e.iter() if m.tag.split("}")[1] in ("startDate", "endDate", "instant")}
        ctx[e.get("id")] = (dims, p)
    for e in r:
        if not e.get("contextRef") or not e.get("unitRef"):    # sans unité : du texte ou une date, pas gardé
            continue
        try:
            v = float(e.text)
        except (TypeError, ValueError):
            continue
        dims, p = ctx.get(e.get("contextRef"), ({}, {})); dims = dict(dims)
        L.append((n, d, x.get("registrationDate"), e.tag.split("}")[1], dims.pop("MCY", None), ";".join(f"{k}={w}" for k, w in sorted(dims.items())) or None,
                  p.get("startDate"), p.get("endDate") or p.get("instant"), e.get("unitRef"), v))
    return L


s3, c = r2(), duckdb.connect("/tmp/fi.duckdb")
c.execute("CREATE TABLE brut (" + ", ".join(f"{k} {v}" for k, v in COLS.items()) + ")")
faits = set()
for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=BRUT):
    for o in p.get("Contents", []):
        s3.download_file(SEAU, o["Key"], "/tmp/k.parquet")
        faits |= set(c.execute("SELECT DISTINCT numero, CAST(cloture AS VARCHAR) FROM '/tmp/k.parquet'").fetchall())
liste, j = {}, datetime.date(2023, 7, 1)    # le registre n’accepte pas de date plus ancienne
while j < datetime.date.today():
    f = (j.replace(day=28) + datetime.timedelta(days=4)).replace(day=1); page = 1; dernier = min(f - datetime.timedelta(days=1), datetime.date.today())
    while True:
        d = json.loads(lire(f"all_financial_statements?registeredDateStart={j}&registeredDateEnd={dernier}&page={page}"))
        for x in d["financials"]:
            liste[(x["businessId"], x["financialDate"])] = x
        if len(d["financials"]) < 100:
            break
        page += 1
    j = f
print("dépôts :", len(liste), "; sociétés :", len({k[0] for k in liste}), "; déjà lus :", len(faits), "; reprises", dict(refus), flush=True)
# Chaque compte donne aussi l'exercice précédent : le dernier dépôt de chaque société d'abord, puis un sur deux, puis le reste
rang, vus_n = {}, collections.Counter()
for k in sorted(liste, key=lambda k: k[1], reverse=True):
    rang[k] = vus_n[k[0]]; vus_n[k[0]] += 1
suite, rates = [liste[k] for k in sorted((k for k in liste if k not in faits), key=lambda k: ((0, 0) if rang[k] == 0 else (1, rang[k]) if rang[k] % 2 == 0 else (2, rang[k]), k))], 0
print("à lire :", len(suite), "dont une par société", sum(rang[(x["businessId"], x["financialDate"])] == 0 for x in suite), flush=True)
pause = max(pause, 1.5); lecture = time.time()
with cf.ThreadPoolExecutor(1) as pool:
    for i in range(0, len(suite), 100):
        if time.time() - lecture > int(os.environ.get("MINUTES") or 300) * 60:
            print("temps écoulé, suite au prochain passage"); break
        lot = []
        for t in [pool.submit(un, x) for x in suite[i:i + 100]]:
            try:
                lot += t.result()
            except Exception:
                rates += 1
        with open("/tmp/l.jsonl", "w") as g:
            g.writelines(json.dumps(dict(zip(COLS, x))) + "\n" for x in lot)
        c.execute(f"CREATE OR REPLACE TABLE lot AS SELECT * FROM read_json('/tmp/l.jsonl', format='newline_delimited', columns={COLS})")
        c.execute("COPY lot TO '/tmp/t.parquet' (FORMAT parquet, COMPRESSION zstd)")
        s3.upload_file("/tmp/t.parquet", SEAU, f"{BRUT}{time.strftime('%Y%m%d-%H%M%S')}.parquet")
        print(f"lus {min(i + 100, len(suite))}, ratés {rates}, reprises {dict(refus)}, pause {pause:.1f} s, {(time.time() - debut) / 60:.0f} min", flush=True)
        if rates > 0.3 * (i + 100):
            raise RuntimeError("trop d'échecs")

# Sens des codes, retrouvé sur un compte public complet et vérifié par les additions (30.12.2026) : actif = passif (x360 = x481),
# actif circulant x435 = créances + titres + trésorerie x399, capitaux propres x376 + dettes x424 = passif, résultat x740 = compte de résultat = résultat au bilan x2895.
E = {"chiffre_affaires": "x673", "ebit": "x689", "resultat_net": "x740", "total_actif": "x360", "capitaux_propres": "x376", "tresorerie": "x399"}
d = duckdb.connect("/tmp/comptes.duckdb")
for i, o in enumerate(o for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=BRUT) for o in p.get("Contents", [])):
    s3.download_file(SEAU, o["Key"], "/tmp/k.parquet")
    d.execute(("CREATE TABLE b AS " if not i else "INSERT INTO b ") + "SELECT * FROM '/tmp/k.parquet'")
v = lambda k: f"CASE WHEN count(DISTINCT valeur) FILTER (membre = '{k}') = 1 THEN max(valeur) FILTER (membre = '{k}') END"
d.execute(f"""CREATE TABLE a AS SELECT numero, cloture, CASE WHEN autres IS NULL THEN false ELSE true END precedent, max(depose) depose, min(debut) debut, max(fin) FILTER (debut IS NOT NULL) fin_p, any_value(unite) unite,
    {", ".join(f"{v(k)} {n}" for n, k in E.items())}, {v("x481")} passif FROM b WHERE (autres IS NULL OR autres IN ('REF=x4', 'REF=x53')) GROUP BY ALL""")
print("actif et passif égaux :", d.execute("SELECT count(*) FILTER (abs(total_actif - passif) < 2), count(*) FILTER (total_actif IS NOT NULL AND passif IS NOT NULL) FROM a").fetchone(),
      "; unités :", d.execute("SELECT unite, count(*) FROM a GROUP BY 1").fetchall(), flush=True)
# L'exercice précédent est pris dans le dépôt suivant, daté un an plus tôt ; le dépôt de l'année elle-même prime dans finir (date de dépôt)
d.execute(f"""CREATE TABLE t AS SELECT 'fi' pays, numero, CASE WHEN NOT precedent THEN debut END debut, CASE WHEN precedent THEN CAST(cloture - INTERVAL 1 YEAR AS DATE) ELSE cloture END fin, false consolide, 'EUR' devise,
    {", ".join(E)}, NULL::DOUBLE ebitda, NULL::DOUBLE effectif, NULL::DOUBLE endettement_pct, false resultat_confidentiel, CASE WHEN NOT precedent THEN depose END depose_le,
    'PRH, tilinpäätökset (avoindata.prh.fi)' AS source, 'CC BY 4.0' licence FROM a WHERE unite LIKE '%EUR%' AND total_actif IS NOT NULL""")
d.execute("DROP TABLE b; DROP TABLE a")
finir(d, "fi")

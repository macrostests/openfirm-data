"""OpenFirm Europe — comptes consolidés des groupes cotés (30.12.2026).

esef : filings.xbrl.org (XBRL International), rapports annuels officiels au format européen ESEF, en JSON. Numéro : le LEI.
br   : CVM, « DFP » des sociétés cotées du Brésil (données ouvertes, ODbL), au numéro CNPJ.
Montants seulement, jamais un nom de personne. Sorties R2 : _state/europe/monde/comptes_lei.parquet ; _state/europe/br/comptes.parquet.
Usage : python europe/comptes_cotees.py esef|br
"""
import collections, concurrent.futures as cf, datetime, gzip, json, os, re, sys, time, urllib.request, zipfile
import duckdb
from comptes import RACINE, SEAU, UA, finir, r2, telecharger

SITE = "https://filings.xbrl.org"
CONCEPTS = {"Revenue": ("chiffre_affaires", 0), "RevenueFromContractsWithCustomers": ("chiffre_affaires", 1), "ProfitLoss": ("resultat_net", 0),
            "ProfitLossFromOperatingActivities": ("ebit", 0), "Assets": ("total_actif", 0), "Equity": ("capitaux_propres", 0),
            "CashAndCashEquivalents": ("tresorerie", 0), "AverageNumberOfEmployees": ("effectif", 0), "NumberOfEmployees": ("effectif", 1)}
K = ["chiffre_affaires", "resultat_net", "ebit", "total_actif", "capitaux_propres", "tresorerie", "effectif"]
COLS = {"lei": "VARCHAR", "pays_depot": "VARCHAR", "debut": "DATE", "fin": "DATE", "devise": "VARCHAR", **{k: "DOUBLE" for k in K}, "exercice_du_depot": "BOOLEAN", "depot": "VARCHAR"}


refus = collections.Counter()


def lire(u, t=180):
    for i in range(6):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, "Accept-Encoding": "gzip"}), timeout=t) as r:    # 17 fois moins d'octets à demander au site
                b = r.read()
                return gzip.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b
        except (OSError, EOFError) as e:
            refus[getattr(e, "code", type(e).__name__)] += 1
            if i == 5 or getattr(e, "code", 500) in (403, 404):
                raise
            time.sleep(8 * 2 ** i)


def jour(x):
    """Période OIM : la fin est l'instant 0 h du lendemain."""
    d = datetime.datetime.fromisoformat(x.replace("Z", ""))
    return (d - datetime.timedelta(days=1) if d.time() == datetime.time() and "T" in x else d).date()


def un(f):
    a = f["attributes"]; lei = a["fxo_id"][:20]
    faits, periodes, devises = {}, {}, {}
    for x in json.loads(lire(SITE + a["json_url"]))["facts"].values():
        d = x["dimensions"]; c = CONCEPTS.get(d.get("concept", "").split(":")[-1])
        if not c or not d["concept"].startswith("ifrs") or set(d) - {"concept", "entity", "period", "unit", "language"}:
            continue
        try:
            v = float(x["value"])
        except (TypeError, ValueError):
            continue
        p = d["period"].split("/"); fin = jour(p[-1])
        if len(p) == 2:
            debut = datetime.datetime.fromisoformat(p[0].replace("Z", "")).date()
            if not 80 <= (fin - debut).days <= 550:
                continue
            periodes.setdefault(fin, set()).add(debut)
        faits.setdefault(fin, {}).setdefault(c[0], {}).setdefault(c[1], set()).add(v)
        if c[0] != "effectif":
            devises.setdefault(fin, set()).add(d.get("unit", "").split(":")[-1])
    r = []
    for fin, g in faits.items():
        if len(devises.get(fin, ())) > 1 or len(periodes.get(fin, ())) > 1 or fin not in periodes:
            continue
        u = {k: (lambda s: next(iter(s)) if len(s) == 1 else None)(w[min(w)]) for k, w in g.items()}
        r.append(dict(zip(COLS, (lei, a["country"], str(min(periodes[fin])), str(fin), next(iter(devises.get(fin, [None]))), *(u.get(k) for k in K), str(fin) == a["period_end"], a["fxo_id"]))))
    return r


def esef():
    debut, s3, brut = time.time(), r2(), f"{RACINE}monde/comptes_lei_brut/"
    # Le catalogue est long à lire : gardé dix jours
    cat = f"{RACINE}monde/comptes_lei_catalogue.json"
    try:
        o = s3.get_object(Bucket=SEAU, Key=cat)
        F = json.loads(o["Body"].read()) if time.time() - o["LastModified"].timestamp() < 10 * 86400 else []
    except s3.exceptions.NoSuchKey:
        F = []
    if not F:
        page = 1
        while True:
            d = json.loads(lire(f"{SITE}/api/filings?page%5Bsize%5D=200&page%5Bnumber%5D={page}"))
            F += [{"attributes": {k: f["attributes"].get(k) for k in ("country", "json_url", "fxo_id", "period_end", "date_added")}} for f in d["data"]]
            if not d["data"] or not (d.get("links") or {}).get("next"):
                break
            page += 1
        s3.put_object(Bucket=SEAU, Key=cat, Body=json.dumps(F).encode())
    print("dépôts au catalogue :", len(F), "; par pays", collections.Counter(f["attributes"]["country"] for f in F).most_common(40), flush=True)
    c = duckdb.connect("/tmp/cotees.duckdb")
    c.execute("CREATE TABLE brut (" + ", ".join(f"{k} {v}" for k, v in COLS.items()) + ")")
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=brut):
        for o in p.get("Contents", []):
            s3.download_file(SEAU, o["Key"], "/tmp/k.parquet"); c.execute("INSERT INTO brut BY NAME SELECT * FROM '/tmp/k.parquet'")
    lus = {x[0] for x in c.execute("SELECT DISTINCT depot FROM brut").fetchall()}
    # Une société dépose parfois le même exercice en plusieurs langues : un seul dépôt par société et clôture, le dernier
    der = {}
    for f in F:
        a = f["attributes"]
        if a.get("json_url") and re.match(r"[0-9A-Z]{18}\d\d-", a["fxo_id"]):
            k = (a["fxo_id"][:20], a["period_end"])
            if k not in der or a["date_added"] > der[k]["attributes"]["date_added"]:
                der[k] = f
    # Chaque dépôt donne aussi l'exercice précédent : un dépôt sur deux suffit. L'Ukraine est déjà lue par son propre fichier.
    par, choisis = {}, []
    for (lei, fin), f in sorted(der.items(), key=lambda x: x[0], reverse=True):
        if f["attributes"]["country"] != "UA" and (lei not in par or int(par[lei]) - int(fin[:4]) >= 2):
            par[lei] = fin[:4]; choisis.append(f)
    suite = sorted((f for f in choisis if f["attributes"]["fxo_id"] not in lus), key=lambda f: f["attributes"]["period_end"], reverse=True)
    print("exercices à lire :", len(suite), "sur", len(choisis), "; au catalogue", len(der), flush=True)
    rates, faits = 0, 0
    with cf.ThreadPoolExecutor(4) as pool:
        for i in range(0, len(suite), 200):
            if time.time() - debut > 300 * 60:
                print("temps écoulé, le reste au prochain passage"); break
            lot = []
            for t in [pool.submit(un, f) for f in suite[i:i + 200]]:
                try:
                    lot += t.result(); faits += 1
                except Exception:
                    rates += 1
            with open("/tmp/l.jsonl", "w") as g:
                g.writelines(json.dumps(x) + "\n" for x in lot)
            c.execute(f"CREATE OR REPLACE TABLE lot AS SELECT * FROM read_json('/tmp/l.jsonl', format='newline_delimited', columns={COLS})")
            c.execute("COPY lot TO '/tmp/t.parquet' (FORMAT parquet, COMPRESSION zstd)"); c.execute("INSERT INTO brut SELECT * FROM lot")
            s3.upload_file("/tmp/t.parquet", SEAU, f"{brut}{time.strftime('%Y%m%d-%H%M%S')}.parquet")
            print(f"lus {faits}, ratés {rates}, reprises {dict(refus)}, {(time.time() - debut) / 60:.0f} min", flush=True)
            if rates > 0.3 * (faits + rates):
                raise RuntimeError("trop d'échecs")
    # Le dépôt de l'exercice prime sur la colonne comparative du suivant
    c.execute("""COPY (SELECT * EXCLUDE (depot), depot, 'filings.xbrl.org (rapports ESEF officiels)' AS source FROM brut QUALIFY row_number() OVER (PARTITION BY lei, fin ORDER BY exercice_du_depot DESC, depot DESC) = 1
        ORDER BY lei, fin) TO '/tmp/f.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    # Erreurs d'échelle dans les rapports eux-mêmes : la ligne reste, marquée « suspect », pour ne jamais l'afficher sans relecture
    c.execute('''COPY (WITH f AS (SELECT * FROM '/tmp/f.parquet'), m AS (SELECT lei, median(total_actif) m, count(total_actif) n FROM f GROUP BY 1)
        SELECT f.*, coalesce((n >= 3 AND total_actif > 0 AND (total_actif > 100 * m OR total_actif < m / 100)) OR (total_actif > 0 AND chiffre_affaires > 200 * total_actif)
            OR (devise IN ('EUR', 'USD', 'GBP', 'CHF', 'DKK', 'SEK', 'NOK', 'PLN') AND greatest(coalesce(total_actif, 0), coalesce(chiffre_affaires, 0)) > 2e13), false) AS suspect
        FROM f JOIN m USING (lei) ORDER BY lei, fin) TO '/tmp/g.parquet' (FORMAT parquet, COMPRESSION zstd)''')
    os.replace("/tmp/g.parquet", "/tmp/f.parquet")
    print("lignes, suspectes :", c.execute("SELECT count(*), count_if(suspect) FROM '/tmp/f.parquet'").fetchone())
    print("comptes, groupes, avec chiffre d'affaires, avec actif :", c.execute("SELECT count(*), count(DISTINCT lei), count(DISTINCT CASE WHEN chiffre_affaires IS NOT NULL THEN lei END), count(DISTINCT CASE WHEN total_actif IS NOT NULL THEN lei END) FROM '/tmp/f.parquet'").fetchone())
    s3.upload_file("/tmp/f.parquet", SEAU, f"{RACINE}monde/comptes_lei.parquet")


def bresil():
    c = duckdb.connect("/tmp/comptes.duckdb")
    p = "https://dados.cvm.gov.br/dados/CIA_ABERTA/DOC/DFP/DADOS/"
    c.execute("CREATE TABLE s (cnpj VARCHAR, versao INT, moeda VARCHAR, escala VARCHAR, ordem VARCHAR, debut DATE, fin DATE, conta VARCHAR, ds VARCHAR, v DOUBLE, con BOOLEAN)")
    for an in range(2010, datetime.date.today().year + 1):
        try:
            telecharger(f"{p}dfp_cia_aberta_{an}.zip", "/tmp/a.zip")
        except OSError as e:    # en début d'année, le fichier de l'année n'existe pas encore
            if getattr(e, "code", 0) == 404 and an == datetime.date.today().year:
                print("pas encore de fichier", an, flush=True); continue
            raise
        with zipfile.ZipFile("/tmp/a.zip") as z:
            for m in z.namelist():
                g = re.search(r"_(BPA|BPP|DRE)_(con|ind)_", m)
                if not g:
                    continue
                z.extract(m, "/tmp/br")
                deb = "TRY_CAST(DT_INI_EXERC AS DATE)" if g[1] == "DRE" else "NULL"
                c.execute(f"""INSERT INTO s SELECT CNPJ_CIA, TRY_CAST(VERSAO AS INT), MOEDA, ESCALA_MOEDA, ORDEM_EXERC, {deb}, TRY_CAST(DT_FIM_EXERC AS DATE), CD_CONTA, DS_CONTA, TRY_CAST(VL_CONTA AS DOUBLE), {g[2] == 'con'}
                    FROM read_csv('/tmp/br/{m}', delim=';', header=true, all_varchar=true, encoding='latin-1', quote='')
                    WHERE CD_CONTA IN ('1', '1.01.01', '3.01', '3.05') OR (length(CD_CONTA) = 4 AND regexp_matches(DS_CONTA, '(?i)^(patrim.nio l.quido( consolidado)?|(lucro|preju).*do per.odo|lucro ou preju.zo l.quido( consolidado)? do per.odo)$'))""")
                os.remove("/tmp/br/" + m)
    print("comptes repérés :", c.execute("SELECT left(conta, 4), ds, count(*) FROM s GROUP BY ALL ORDER BY 3 DESC LIMIT 25").fetchall(), flush=True)
    print("échelles :", c.execute("SELECT moeda, escala, count(*) FROM s GROUP BY ALL").fetchall(), flush=True)
    c.execute("""CREATE TABLE u AS SELECT regexp_replace(cnpj, '[^0-9]', '', 'g') n, fin, con, versao, starts_with(upper(ordem), 'ÚLT') ou, debut, conta, ds, v * CASE upper(escala) WHEN 'MIL' THEN 1000 WHEN 'UNIDADE' THEN 1 END v
        FROM s QUALIFY versao = max(versao) OVER (PARTITION BY cnpj, fin, con, ordem)""")
    x = lambda w: f"CASE WHEN count(DISTINCT v) FILTER ({w}) = 1 THEN max(v) FILTER ({w}) END"
    c.execute(f"""CREATE TABLE g AS SELECT n, fin, con, ou, max(debut) debut, {x("conta = '3.01'")} ca, {x("starts_with(conta, '3.') AND regexp_matches(ds, '(?i)do per.odo')")} rn, {x("conta = '3.05'")} ebit,
        {x("conta = '1'")} actif, {x("starts_with(conta, '2.') AND regexp_matches(ds, '(?i)^patrim')")} cp, {x("conta = '1.01.01'")} tr FROM u GROUP BY ALL""")
    import tempfile
    r2().download_file(SEAU, f"{RACINE}br/entreprises.parquet", "/tmp/b0.parquet")
    lg = c.execute("SELECT mode(length(CAST(numero AS VARCHAR))) FROM '/tmp/b0.parquet'").fetchone()[0]
    print("longueur du numéro dans la base :", lg, flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT 'br' pays, {'left(n, 8)' if lg == 8 else 'n'} numero, debut, fin, con consolide, 'BRL' devise, ca chiffre_affaires, rn resultat_net, NULL::DOUBLE ebitda, ebit, actif total_actif,
        cp capitaux_propres, tr tresorerie, NULL::DOUBLE effectif, NULL::DOUBLE endettement_pct, false resultat_confidentiel, CASE WHEN ou THEN fin END depose_le,
        'CVM, demonstrações financeiras padronizadas (dados.cvm.gov.br)' AS source, 'ODbL' licence FROM g""")
    finir(c, "br")


if __name__ == "__main__":
    {"esef": esef, "br": bresil}[sys.argv[1]]()

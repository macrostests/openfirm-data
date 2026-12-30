"""OpenFirm Europe — comptes annuels des sociétés (28.12.2026).

Sources ouvertes seulement. Sortie dans R2 : _state/europe/<cc>/comptes.parquet et comptes_stats.json (jamais servis par le Worker).
Les bases des registres (entreprises.parquet) sont lues, jamais modifiées. Le journal (dépôt public) ne montre que des totaux.
Un compte par société, date de clôture et périmètre (social ou consolidé) : le dernier déposé.
Montants dans la monnaie du dépôt, à l'unité.
Usage : python europe/comptes.py fr|lv|ee
"""
import json, os, re, sys, time, urllib.request
import duckdb, boto3

UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}
SEAU, RACINE = "openfirm-site", "_state/europe/"
COLONNES = ["id", "pays", "numero", "debut", "fin", "consolide", "devise", "chiffre_affaires", "resultat_net", "ebitda", "ebit",
            "total_actif", "capitaux_propres", "tresorerie", "effectif", "endettement_pct", "resultat_confidentiel", "suspect", "depose_le",
            "source", "licence"]


def r2():
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                        region_name="auto")


def telecharger(url, chemin, essais=4):
    for i in range(essais):
        try:
            return _telecharger(url, chemin)
        except (OSError, RuntimeError) as e:
            print(f"téléchargement {i + 1} : {type(e).__name__} {getattr(e, 'code', '')}", flush=True)
            if i == essais - 1:
                raise
            time.sleep(15 * (i + 1))


def _telecharger(url, chemin):
    with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=600) as r, open(chemin, "wb") as f:
        attendu, recu = r.headers.get("Content-Length"), 0
        while b := r.read(1 << 22):
            f.write(b); recu += len(b)
    if attendu and recu != int(attendu):
        raise RuntimeError(f"téléchargement coupé : {recu} octets sur {attendu}")
    if chemin.endswith(".parquet"):
        with open(chemin, "rb") as f:
            f.seek(-4, 2)
            if f.read() != b"PAR1":
                raise RuntimeError("fichier parquet incomplet")
    print(f"téléchargé : {recu / 1e6:.0f} Mo", flush=True)


def france(c):
    """Ratios BCE / INPI. Compte de résultat confidentiel (tout ce qui n'est pas « Public ») : ses montants ne sont pas gardés."""
    telecharger("https://data.economie.gouv.fr/api/explore/v2.1/catalog/datasets/ratios_inpi_bce/exports/parquet", "/tmp/fr-c.parquet")
    c.execute("""CREATE TABLE t AS SELECT
        'fr' pays, lpad(CAST(siren AS VARCHAR), 9, '0') numero, NULL::DATE debut, TRY_CAST(date_cloture_exercice AS DATE) fin,
        type_bilan = 'K' consolide, 'EUR' devise,
        CASE WHEN confidentiality = 'Public' THEN TRY_CAST(chiffre_d_affaires AS DOUBLE) END chiffre_affaires,
        CASE WHEN confidentiality = 'Public' THEN TRY_CAST(resultat_net AS DOUBLE) END resultat_net,
        CASE WHEN confidentiality = 'Public' THEN TRY_CAST(ebe AS DOUBLE) END ebitda,
        CASE WHEN confidentiality = 'Public' THEN TRY_CAST(ebit AS DOUBLE) END ebit,
        NULL::DOUBLE total_actif, NULL::DOUBLE capitaux_propres, NULL::DOUBLE tresorerie, NULL::DOUBLE effectif,
        TRY_CAST(taux_d_endettement AS DOUBLE) endettement_pct,
        confidentiality IS DISTINCT FROM 'Public' resultat_confidentiel, NULL::DATE depose_le,
        'Ratios financiers BCE / INPI (data.economie.gouv.fr)' AS source, 'Licence Ouverte 2.0' licence
        FROM read_parquet('/tmp/fr-c.parquet')""")


def lettonie(c):
    """Uzņēmumu reģistrs, comptes annuels complets (CC0), mis à jour chaque jour. Montants en milliers ramenés à l'unité."""
    d = json.loads(urllib.request.urlopen(urllib.request.Request(
        "https://data.gov.lv/dati/api/3/action/package_show?id=8d31b878-536a-44aa-a013-8bc6b669d477", headers=UA), timeout=120).read())["result"]
    if "CC0" not in (d.get("license_title") or "") and "cc-zero" not in (d.get("license_id") or "").lower():
        raise RuntimeError(f"licence changée : {d.get('license_title')}")
    for nom in ("financial_statements", "balance_sheets", "income_statements"):
        url = [x["url"] for x in d["resources"] if x["url"].endswith(nom + ".csv")][0]
        telecharger(url, f"/tmp/{nom}.csv")
        c.execute(f"CREATE TABLE {nom} AS SELECT * FROM read_csv('/tmp/{nom}.csv', delim=';', header=true, all_varchar=true)")
    print("arrondis :", c.execute("SELECT rounded_to_nearest, currency, count(*) FROM financial_statements GROUP BY ALL ORDER BY 3 DESC").fetchall())
    print("types :", c.execute("SELECT source_type, count(*) FROM financial_statements GROUP BY ALL ORDER BY 2 DESC").fetchall())
    inconnus = c.execute("SELECT count(*) FROM financial_statements WHERE rounded_to_nearest NOT IN ('ONES','THOUSANDS','MILLIONS')").fetchone()[0]
    if inconnus:
        print(f"{inconnus} comptes à l'arrondi inconnu, écartés", flush=True)
    c.execute("""CREATE TABLE t AS WITH f AS (SELECT *, CASE rounded_to_nearest WHEN 'ONES' THEN 1 WHEN 'THOUSANDS' THEN 1000 WHEN 'MILLIONS' THEN 1000000 END m
            FROM financial_statements)
        SELECT 'lv' pays, legal_entity_registration_number numero, TRY_CAST(year_started_on AS DATE) debut, TRY_CAST(year_ended_on AS DATE) fin,
        f.source_type LIKE '%K%' consolide, currency devise,
        TRY_CAST(i.net_turnover AS DOUBLE) * m chiffre_affaires, TRY_CAST(i.net_income AS DOUBLE) * m resultat_net,
        NULL::DOUBLE ebitda, NULL::DOUBLE ebit, TRY_CAST(b.total_assets AS DOUBLE) * m total_actif, TRY_CAST(b.equity AS DOUBLE) * m capitaux_propres,
        TRY_CAST(b.cash AS DOUBLE) * m tresorerie, TRY_CAST(f.employees AS DOUBLE) effectif, NULL::DOUBLE endettement_pct,
        false resultat_confidentiel, TRY_CAST(f.created_at AS TIMESTAMP)::DATE depose_le,
        'Uzņēmumu reģistrs, comptes annuels (data.gov.lv)' AS source, 'CC0 1.0' licence
        FROM f LEFT JOIN balance_sheets b ON b.statement_id = f.id LEFT JOIN income_statements i ON i.statement_id = f.id WHERE m IS NOT NULL""")


def estonie(c):
    """RIK, rapports annuels : fichier général + un fichier d'éléments par année (lus dans la page officielle, CC BY 4.0).
    Le registre ne donne ici que les chiffres non consolidés."""
    import zipfile
    base = "https://avaandmed.ariregister.rik.ee"
    page = urllib.request.urlopen(urllib.request.Request(base + "/en/downloading-open-data", headers=UA), timeout=120).read().decode("utf-8", "replace")
    liens = sorted(set(re.findall(r'href="([^"]+\.zip)"', page)))
    general = [u for u in liens if "aruannete_yldandmed" in u]
    elements = [u for u in liens if "aruannete_elemendid" in u]
    if len(general) != 1 or len(elements) < 5:
        raise RuntimeError(f"fichiers non reconnus : {len(general)} général, {len(elements)} éléments")

    def csv_de(u, nom):
        telecharger(u if u.startswith("http") else base + u, "/tmp/e.zip")
        with zipfile.ZipFile("/tmp/e.zip") as z:
            m = [x for x in z.namelist() if x.endswith(".csv")][0]
            z.extract(m, "/tmp/ee"); os.replace("/tmp/ee/" + m, f"/tmp/{nom}.csv")
        os.remove("/tmp/e.zip")
        return f"read_csv('/tmp/{nom}.csv', delim=';', header=true, all_varchar=true, quote='\"')"
    c.execute(f"CREATE TABLE g AS SELECT * FROM {csv_de(general[0], 'g')}")
    c.execute("CREATE TABLE v (report_id VARCHAR, k VARCHAR, x DOUBLE)")
    # Seulement les états principaux (bilan, compte de résultat, effectif) : pas les annexes ni les flux
    for u in elements:
        c.execute(f"""INSERT INTO v SELECT report_id, elemendi_nimetus, TRY_CAST(vaartus AS DOUBLE) FROM {csv_de(u, 'x')}
            WHERE (tabel LIKE 'Bilanss%' AND elemendi_nimetus IN ('Assets','Equity','NetAssets','CashAndCashEquivalents'))
               OR ((tabel LIKE 'Kasumiaruanne%' OR tabel LIKE 'Tulemiaruanne%') AND elemendi_nimetus IN
                   ('Revenue','TotalRevenue','TotalProfitLoss','TotalAnnualPeriodProfitLoss','NetSurplusDeficitForPeriod'))
               OR (tabel LIKE 'Lisa: Tööjõukulud%' AND elemendi_nimetus = 'AverageNumberOfEmployeesInFullTimeEquivalentUnits')""")
        os.remove("/tmp/x.csv")
    # Deux valeurs différentes pour le même élément du même rapport : on ne choisit pas, la valeur reste vide
    c.execute("CREATE TABLE p AS SELECT report_id, k, CASE WHEN min(x) = max(x) THEN max(x) END x FROM v GROUP BY ALL")
    print("éléments ambigus :", c.execute("SELECT count(*) FROM p WHERE x IS NULL").fetchone()[0], flush=True)
    val = lambda *k: "coalesce(" + ",".join(f"max(CASE WHEN k = '{a}' THEN x END)" for a in k) + ")"
    c.execute(f"""CREATE TABLE q AS SELECT report_id, {val('Revenue', 'TotalRevenue')} ca, {val('TotalAnnualPeriodProfitLoss', 'NetSurplusDeficitForPeriod')} rn,
        {val('TotalProfitLoss')} ebit, {val('Assets')} actif, {val('Equity', 'NetAssets')} cp, {val('CashAndCashEquivalents')} tr,
        {val('AverageNumberOfEmployeesInFullTimeEquivalentUnits')} eff FROM p GROUP BY report_id""")
    print("rapports sans éléments :", c.execute("SELECT count(*), count(DISTINCT registrikood) FROM g ANTI JOIN q USING (report_id)").fetchone(), flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'ee' pays, registrikood numero, TRY_CAST(try_strptime(period_start, '%d.%m.%Y') AS DATE) debut,
        TRY_CAST(try_strptime(period_end, '%d.%m.%Y') AS DATE) fin, false consolide, 'EUR' devise,
        ca chiffre_affaires, rn resultat_net, NULL::DOUBLE ebitda, q.ebit, actif total_actif, cp capitaux_propres, tr tresorerie, eff effectif,
        NULL::DOUBLE endettement_pct, false resultat_confidentiel, TRY_CAST(try_strptime(esitatud_kpv, '%d.%m.%Y') AS DATE) depose_le,
        'e-Äriregister (RIK), rapports annuels' AS source, 'CC BY 4.0' licence
        FROM g JOIN q USING (report_id)""")


def equateur(c):
    """Superintendencia de Compañías, classement officiel des sociétés : un exercice par ligne, en dollars, depuis 2008. Le serveur n'accepte qu'un ancien chiffrement ; son certificat est vérifié."""
    import shutil, ssl
    x = ssl.create_default_context(); x.set_ciphers("ALL:@SECLEVEL=0"); x.minimum_version = ssl.TLSVersion.TLSv1; x.options |= 0x4
    for f in ("bi_compania", "bi_ranking"):
        for i in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://appscvsmovil.supercias.gob.ec/ranking/recursos/{f}.csv", headers=UA), timeout=300, context=x) as a, open(f"/tmp/{f}.csv", "wb") as b:
                    shutil.copyfileobj(a, b); n = int(a.headers.get("Content-Length") or 0)
                if n and os.path.getsize(f"/tmp/{f}.csv") != n:
                    raise OSError("fichier incomplet")
                break
            except OSError:
                if i == 3:
                    raise
                time.sleep(20)
        c.execute(f"CREATE TABLE {f} AS SELECT * FROM read_csv('/tmp/{f}.csv', header=true, all_varchar=true, ignore_errors=true, encoding='{'utf-8' if est_utf8(f'/tmp/{f}.csv') else 'latin-1'}')")
        print(f, c.execute(f"SELECT count(*) FROM {f}").fetchone()[0], "lignes", [y[0] for y in c.execute(f"DESCRIBE {f}").fetchall()], flush=True)
    s3 = r2(); s3.download_file(SEAU, f"{RACINE}ec/entreprises.parquet", "/tmp/b0.parquet")
    c.execute("CREATE TABLE n AS SELECT DISTINCT CAST(numero AS VARCHAR) n FROM '/tmp/b0.parquet'")
    k = {y: c.execute(f'SELECT count(DISTINCT n) FROM bi_compania JOIN n ON n = trim("{y}")').fetchone()[0] for y in ("ruc", "expediente") if y in {z[0] for z in c.execute("DESCRIBE bi_compania").fetchall()}}
    cle = max(k, key=k.get); print("clé :", k, flush=True)
    v = lambda y: f"TRY_CAST(replace(r.{y}, ',', '.') AS DOUBLE)"
    c.execute(f"""CREATE TABLE t AS SELECT 'ec' pays, trim(p."{cle}") numero, make_date(CAST(r.anio AS INT), 1, 1) debut, make_date(CAST(r.anio AS INT), 12, 31) fin, false consolide, 'USD' devise, {v('ingresos_ventas')} chiffre_affaires, NULL::DOUBLE ebitda, NULL::DOUBLE ebit,
        {v('utilidad_neta')} resultat_net, {v('n_empleados')} effectif, {v('activos')} total_actif, {v('patrimonio')} capitaux_propres, NULL::DOUBLE tresorerie, NULL::DOUBLE endettement_pct, false resultat_confidentiel, NULL::DATE depose_le,
        'Superintendencia de Compañías, Valores y Seguros (Équateur)' AS source, 'Publication officielle, licence à confirmer' licence
        FROM bi_ranking r JOIN (SELECT DISTINCT ON (expediente) * FROM bi_compania) p USING (expediente) WHERE TRY_CAST(r.anio AS INT) BETWEEN 2000 AND {time.gmtime().tm_year} AND ({v('activos')} <> 0 OR {v('ingresos_ventas')} <> 0)""")


def est_utf8(f):
    try:
        with open(f, encoding="utf-8") as a:
            while a.read(1 << 22):
                pass
        return True
    except UnicodeDecodeError:
        return False


def russie(c):
    """RFSD (Université européenne de Saint-Pétersbourg, CC BY 4.0) : comptes déposés auprès de Rosstat et du fisc russe, 2011 à 2025, en milliers de roubles.
    Les valeurs reconstituées par les auteurs (« imputed ») sont écartées : seuls les comptes réellement déposés sont gardés."""
    s3 = r2(); s3.download_file(SEAU, f"{RACINE}ru/entreprises.parquet", "/tmp/b0.parquet")
    c.execute("CREATE TABLE n AS SELECT DISTINCT CAST(numero AS VARCHAR) n FROM '/tmp/b0.parquet'")
    an, k = 2011, None
    while an <= time.gmtime().tm_year:
        try:
            telecharger(f"https://huggingface.co/datasets/irlspbru/RFSD/resolve/main/RFSD/year={an}/part-0.parquet", "/tmp/a.parquet")
        except urllib.error.HTTPError as e:
            print(an, "absent", e.code, flush=True); an += 1; continue
        if not k:
            r = {x: c.execute(f"SELECT count(DISTINCT {x}) FROM '/tmp/a.parquet' JOIN n ON n = {x}").fetchone()[0] for x in ("inn", "ogrn")}; k = max(r, key=r.get); print("clé :", r, flush=True)
        m = lambda x: f"CASE WHEN abs({x}) < 1e13 THEN {x} * 1000 END"
        v = "(line_2110 IS NOT NULL OR line_2400 IS NOT NULL OR line_1600 IS NOT NULL)"
        print(an, "déposés, reconstitués, extrêmes :", c.execute(f"SELECT count(*) FILTER (filed = 1), count(*) FILTER (imputed = 1), count(*) FILTER (outlier = 1) FROM '/tmp/a.parquet' WHERE {v}").fetchone(), flush=True)
        c.execute(("INSERT INTO t " if an > 2011 else "CREATE TABLE t AS ") + f"""SELECT 'ru' pays, {k} numero, DATE '{an}-01-01' debut, DATE '{an}-12-31' fin, false consolide, 'RUB' devise, {m('line_2110')} chiffre_affaires, NULL::DOUBLE ebitda, {m('line_2200')} ebit,
            {m('line_2400')} resultat_net, NULL::DOUBLE effectif, {m('line_1600')} total_actif, {m('line_1300')} capitaux_propres, {m('line_1250')} tresorerie, NULL::DOUBLE endettement_pct, false resultat_confidentiel, NULL::DATE depose_le,
            'RFSD, d’après Rosstat et le Service fiscal russe' AS source, 'CC BY 4.0' licence FROM '/tmp/a.parquet' WHERE {v} AND coalesce(imputed, 0) = 0 AND filed = 1 AND coalesce(outlier, 0) = 0""")
        os.remove("/tmp/a.parquet"); an += 1


def finir(c, cc, part_reliee=0.5, formes_individuelles=()):
    s3 = r2()
    c.execute(f"""CREATE TABLE f AS SELECT pays || ':' || numero AS id, * FROM t WHERE numero IS NOT NULL AND fin IS NOT NULL
        AND fin BETWEEN DATE '1990-01-01' AND current_date
        QUALIFY row_number() OVER (PARTITION BY numero, fin, consolide ORDER BY depose_le DESC NULLS LAST, chiffre_affaires IS NULL, resultat_confidentiel) = 1""")
    un = lambda q: c.execute(q).fetchone()
    # Un résultat de 0 avec un chiffre d'affaires veut dire « absent » dans les fichiers français : la valeur est retirée
    zeros = un("SELECT count(*) FROM f WHERE resultat_net = 0 AND chiffre_affaires <> 0")[0]
    c.execute("UPDATE f SET resultat_net = NULL WHERE resultat_net = 0 AND chiffre_affaires <> 0 AND pays = 'fr'")
    # Montant plus de 500 fois inférieur au plus grand de la même société : erreur d'unité possible, à ne pas afficher
    c.execute("""CREATE OR REPLACE TABLE f AS SELECT *, coalesce(
        (max(abs(chiffre_affaires)) OVER w >= 1e7 AND chiffre_affaires <> 0 AND abs(chiffre_affaires) < max(abs(chiffre_affaires)) OVER w / 500)
        OR (max(abs(resultat_net)) OVER w >= 1e8 AND resultat_net <> 0 AND abs(resultat_net) < max(abs(resultat_net)) OVER w / 500)
        OR (devise IN ('EUR', 'GBP', 'USD', 'CHF') AND abs(chiffre_affaires) > 7e11)
        OR (devise = 'RUB' AND greatest(abs(chiffre_affaires), abs(resultat_net)) > 1.2e13), false) suspect
        FROM f WINDOW w AS (PARTITION BY numero, consolide)""")
    # Second contrôle du 30.12.2026 : aucune société n'emploie ces effectifs dans nos registres, la valeur est une erreur de saisie
    c.execute("UPDATE f SET effectif = NULL WHERE effectif > 1e6 OR effectif < 0")
    print("résultats à 0 avec un chiffre d'affaires :", zeros, "; comptes suspects :", un("SELECT count(*) FROM f WHERE suspect")[0], flush=True)
    lus, (gardes, societes) = un("SELECT count(*) FROM t")[0], un("SELECT count(*), count(DISTINCT numero) FROM f")
    s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/base.parquet")
    # Norvège et Danemark : la colonne « individuelle » est vide, la forme juridique la remplace
    forme = "OR forme_brute IN (" + ", ".join(f"'{x}'" for x in formes_individuelles) + ")" if formes_individuelles else ""
    # Royaume-Uni : le registre ne contient que des sociétés, la colonne « individuelle » n'existe pas
    ind = "individuelle" if "individuelle" in {x[0] for x in c.execute("DESCRIBE SELECT * FROM read_parquet('/tmp/base.parquet')").fetchall()} else "false"
    c.execute(f"""CREATE TABLE b AS SELECT DISTINCT ON (id) CAST(numero AS VARCHAR) numero, statut,
        coalesce(coalesce(TRY_CAST({ind} AS BOOLEAN), false) {forme}, false) ind FROM read_parquet('/tmp/base.parquet')""")
    # Une entreprise individuelle est une personne : ses comptes ne sont pas gardés
    individuelles = un("SELECT count(DISTINCT numero) FROM f JOIN b USING (numero) WHERE ind")[0]
    c.execute("DELETE FROM f WHERE numero IN (SELECT numero FROM b WHERE ind)")
    reliees, actives = un("SELECT count(DISTINCT numero), count(DISTINCT CASE WHEN statut = 'actif' THEN numero END) FROM f JOIN b USING (numero)")
    st = {"pays": cc, "lu_le": time.strftime("%Y-%m-%d"), "comptes_lus": lus, "comptes_dates_uniques": gardes, "societes_avant_filtre": societes,
          "individuelles_ecartees": individuelles, "comptes": un("SELECT count(*) FROM f")[0], "societes": un("SELECT count(DISTINCT numero) FROM f")[0],
          "reliees_a_une_fiche": reliees, "dont_actives": actives, "actives_dans_la_base": un("SELECT count(*) FROM b WHERE statut = 'actif' AND NOT ind")[0]}
    for k in ("chiffre_affaires", "resultat_net", "total_actif", "effectif"):
        st["societes_avec_" + k] = un(f"SELECT count(DISTINCT numero) FROM f WHERE {k} IS NOT NULL")[0]
    st["societes_resultat_toujours_confidentiel"] = un("SELECT count(*) FROM (SELECT numero FROM f GROUP BY 1 HAVING bool_and(resultat_confidentiel))")[0]
    st["par_annee"] = {str(a): n for a, n in c.execute("SELECT year(fin), count(*) FROM f GROUP BY 1 ORDER BY 1 DESC LIMIT 12").fetchall()}
    print(json.dumps(st, ensure_ascii=False, indent=1), flush=True)
    # Garde-fou : une lecture incomplète ne remplace pas les comptes déjà gardés
    from botocore.exceptions import ClientError
    try:
        avant = json.loads(s3.get_object(Bucket=SEAU, Key=f"{RACINE}{cc}/comptes_stats.json")["Body"].read())["comptes"]
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("NoSuchKey", "404"):
            raise
        avant = 0
    if st["comptes"] < 0.8 * avant or reliees < part_reliee * st["societes"]:
        raise RuntimeError(f"{cc} : {st['comptes']} comptes contre {avant} avant, {reliees} sociétés reliées ; rien n'est écrit")
    c.execute(f"COPY (SELECT {', '.join(COLONNES)} FROM f ORDER BY numero, fin) TO '/tmp/comptes.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/comptes.parquet", SEAU, f"{RACINE}{cc}/comptes.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}{cc}/comptes_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print(f"écrit : {RACINE}{cc}/comptes.parquet, {os.path.getsize('/tmp/comptes.parquet') / 1e6:.0f} Mo", flush=True)


if __name__ == "__main__":
    cc = sys.argv[1]
    con = duckdb.connect("/tmp/comptes.duckdb")
    con.execute("SET memory_limit='10GB'")
    {"fr": france, "lv": lettonie, "ee": estonie, "ru": russie, "ec": equateur}[cc](con)
    finir(con, cc, 0.4 if cc == "ru" else 0.5)    # Russie : la moitié des sociétés qui ont déposé depuis 2011 n'existent plus et n'ont pas de fiche

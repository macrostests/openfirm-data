"""OpenFirm Europe — informations complémentaires par société (30.12.2026).

Effectifs, impôts payés, tranches de chiffre d'affaires, marchés publics, labels, sanctions, codes ISIN : fichiers officiels ouverts, un par fonction.
Tout reste privé : R2, _state/europe/<cc>/complements/<jeu>.parquet et _stats.json. Louis choisit ensuite ce qui s'affiche.
Seules les lignes reliées à une société de notre base sont gardées ; les entreprises individuelles, les noms de personnes, adresses, téléphones et courriels sont retirés.
Le journal (public) ne montre que des totaux et des noms de colonnes.
Usage : python europe/complements.py <jeu>
"""
import io, json, os, re, sys, time, urllib.error, urllib.parse, urllib.request, zipfile
import duckdb
from comptes import RACINE, SEAU, UA, r2, telecharger

JETER = r"(?i)adres|address|postcode|postal|telef|phone|epost|e-?mail|mobil|contact|responsible|birth|naiss|nom_usage|prenom|sigle|street|geoloc"
norm = lambda x: f"ltrim(upper(regexp_replace(CAST({x} AS VARCHAR), '[^0-9A-Za-z]', '', 'g')), '0')"


def sans_donnees(t, v, tb):
    """Le journal est public : le texte d'une erreur de lecture peut contenir une ligne du fichier."""
    n = tb
    while n and n.tb_next:
        n = n.tb_next
    print("ERREUR", t.__name__, str(v)[:300] if t is RuntimeError else str(v).split("\n")[0][:160] if "InvalidInput" in t.__name__ else "(message non montré)", "ligne", tb and tb.tb_lineno, "/", n and n.tb_lineno, flush=True)


sys.excepthook = sans_donnees


def page(u, t=180):
    for i in range(5):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
        except OSError as e:
            if i == 4 or getattr(e, "code", 500) in (403, 404):
                raise
            time.sleep(15 * 2 ** i)


def encodage(chemin):
    import codecs, gzip
    d = codecs.getincrementaldecoder("utf-8")()
    with (gzip.open if chemin.endswith(".gz") else open)(chemin, "rb") as f:
        try:
            while b := f.read(1 << 22):
                d.decode(b)
            d.decode(b"", True)
        except UnicodeDecodeError:
            return "latin-1"
    return "utf-8"


def lire_csv(c, table, chemin, **o):
    """CSV tout en texte. Le nombre de lignes refusées est montré, jamais leur contenu ; plus de 1 % : la lecture s'arrête."""
    enc = encodage(chemin)
    if enc != "utf-8":    # réécrit en UTF-8 : presque tout en UTF-8 avec quelques octets abîmés, ou Windows-1252
        with open(chemin, "rb") as f:
            debut = f.read(1 << 20).decode("utf-8", "replace")
        abime = debut.count("\ufffd") < 0.2 * sum(x > "\x7f" for x in debut)
        with open(chemin, encoding="utf-8" if abime else "cp1252", errors="replace", newline="") as f, open(chemin + ".u", "w", encoding="utf-8", newline="") as g:
            while b := f.read(1 << 22):
                g.write(b)
        os.replace(chemin + ".u", chemin); enc = "utf-8 abîmé" if abime else "cp1252"
    refus = 0
    for essai in (0, 1):
        opt = ", ".join(f"{k}={v!r}" if isinstance(v, str) else f"{k}={str(v).lower()}" for k, v in {"header": True, **o}.items() if k != "ignore_errors")
        try:
            c.execute(f"CREATE OR REPLACE TABLE {table} AS SELECT * FROM read_csv('{chemin}', all_varchar=true, store_rejects=true, rejects_table='rj', rejects_scan='rs', {opt})")
            break
        except duckdb.InvalidInputException:
            if essai:
                raise
            # DuckDB ne reconnaît pas le format : relu avec le lecteur CSV de Python, lignes de longueur différente écartées et comptées
            import csv
            for x in ("rj", "rs"):
                c.execute(f"DROP TABLE IF EXISTS {x}")
            with open(chemin, encoding="utf-8", newline="") as f, open(chemin + ".p", "w", encoding="utf-8", newline="") as g:
                r = csv.reader(f, delimiter=o.get("delim", ","), quotechar=o.get("quote") or None, quoting=csv.QUOTE_MINIMAL if o.get("quote") else csv.QUOTE_NONE)
                w = csv.writer(g, quoting=csv.QUOTE_ALL); e = [x.strip() for x in next(r)]; w.writerow(e); L = {}
                for l in r:
                    L[len(l)] = L.get(len(l), 0) + 1
                    l = l[:-1] if len(l) == len(e) + 1 and not l[-1] else l
                    if len(l) == len(e):
                        w.writerow(l)
                    elif l:
                        refus += 1
            print("lecteur Python ; colonnes de l'en-tête", len(e), "; lignes par nombre de colonnes", L, flush=True)
            os.replace(chemin + ".p", chemin); o = {"delim": ",", "quote": '"', "escape": '"'}
    rejets, n = c.execute("SELECT (SELECT count(*) FROM rj), count(*) FROM " + table).fetchone(); rejets += refus
    c.execute("DROP TABLE rj; DROP TABLE rs")
    print(f"{table} : {n} lignes, {rejets} refusées, {enc}, colonnes {colonnes(c, table)}", flush=True)
    if rejets > 0.01 * max(n, 1):
        raise RuntimeError("trop de lignes refusées")


def colonnes(c, t):
    return [x[0] for x in c.execute(f"DESCRIBE {t}").fetchall()]


def garder(c, t):
    """Colonnes gardées : tout sauf ce qui touche à une personne ou à une adresse."""
    return ", ".join(f'"{x}"' for x in colonnes(c, t) if not re.search(JETER, x))


def ressources(jeu, motif):
    j = json.loads(page(f"https://www.data.gouv.fr/api/1/datasets/{jeu}/"))
    r = [x["url"] for x in j["resources"] if re.search(motif, x["url"])]
    if not r:
        raise RuntimeError("fichier introuvable dans le jeu")
    return r[0]


def fr_sirene(c):
    telecharger(ressources("base-sirene-des-entreprises-et-de-leurs-etablissements-siren-siret", r"stockunitelegale-parquet\.parquet$"), "/tmp/a.parquet")
    c.execute("""CREATE TABLE t AS SELECT siren numero, trancheEffectifsUniteLegale tranche_effectif, anneeEffectifsUniteLegale annee_effectif, categorieEntreprise categorie,
        anneeCategorieEntreprise annee_categorie, economieSocialeSolidaireUniteLegale ess, societeMissionUniteLegale mission, caractereEmployeurUniteLegale employeur,
        activitePrincipaleUniteLegale activite, nicSiegeUniteLegale nic_siege FROM '/tmp/a.parquet'
        WHERE statutDiffusionUniteLegale = 'O' AND categorieJuridiqueUniteLegale <> 1000""")


def fr_annuaire(c):
    telecharger(ressources("667ebdd4547ab9bd6e4682d3", r"unites?-?_?legales?.*parquet"), "/tmp/a.parquet")
    c.execute("""CREATE TABLE t AS SELECT siren numero, nombre_etablissements, nombre_etablissements_ouverts, egapro_renseignee, est_achats_responsables, est_alim_confiance, est_association,
        est_entrepreneur_spectacle, est_patrimoine_vivant, est_ess, est_organisme_formation, est_qualiopi, est_administration, est_societe_mission, liste_idcc, est_siae, type_siae, a_aide_ademe
        FROM '/tmp/a.parquet' WHERE statut_diffusion = 'O' AND NOT est_entrepreneur_individuel""")


def fr_egapro(c):
    import openpyxl, csv
    telecharger("https://egapro.travail.gouv.fr/index-egalite-fh.xlsx", "/tmp/a.xlsx")
    f = openpyxl.load_workbook("/tmp/a.xlsx", read_only=True).worksheets[0]
    f.reset_dimensions()
    with open("/tmp/a.csv", "w", newline="") as g:
        csv.writer(g).writerows(f.iter_rows(values_only=True))
    lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"')
    siren = next(x for x in colonnes(c, "s") if x.strip().upper() == "SIREN")
    c.execute(f'CREATE TABLE t AS SELECT "{siren}" numero, {garder(c, "s")} FROM s')


def fr_marches(c):
    telecharger(ressources("donnees-essentielles-de-la-commande-publique-consolidees-format-tabulaire", r"/decp\.parquet$"), "/tmp/a.parquet")
    k = {x[0]: x[1] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/a.parquet'").fetchall()}
    print("colonnes :", k, flush=True)
    actuel = 'WHERE "donneesActuelles"' if "donneesActuelles" in k else ""
    c.execute(f"""CREATE TABLE t AS SELECT left(CAST(titulaire_id AS VARCHAR), 9) numero, count(DISTINCT uid) marches, sum(TRY_CAST(montant AS DOUBLE)) FILTER (TRY_CAST(montant AS DOUBLE) BETWEEN 0 AND 1e9) montant_total_brut,
        median(TRY_CAST(montant AS DOUBLE)) montant_median, max(TRY_CAST(dateNotification AS DATE)) dernier_marche, count(DISTINCT acheteur_id) acheteurs
        FROM '/tmp/a.parquet' {actuel} GROUP BY 1""")


def no_unites(c):
    telecharger("https://data.brreg.no/enhetsregisteret/api/enheter/lastned/csv", "/tmp/a.csv.gz")
    lire_csv(c, "s", "/tmp/a.csv.gz", delim=",", quote='"', compression="gzip")
    c.execute(f'CREATE TABLE t AS SELECT organisasjonsnummer numero, {garder(c, "s")} FROM s WHERE "organisasjonsform.kode" <> \'ENK\'')
    c.execute("ALTER TABLE t DROP COLUMN organisasjonsnummer")


def co_grandes(c):
    open("/tmp/a.csv", "wb").write(page("https://www.datos.gov.co/resource/6cat-2gcs.csv?$limit=500000"))
    lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"')
    c.execute(f'CREATE TABLE t AS SELECT split_part(nit, \'.\', 1) numero, {garder(c, "s")} FROM s')


def co_niif(c):
    """États financiers IFRS déposés à la Superintendencia de Sociedades : les lignes principales, format long, exercice et comparatif."""
    f = {"prwj-nzxa": "starts_with(concepto, 'Ingresos de actividades ordinarias') OR starts_with(concepto, 'Ganancia (p') OR concepto = 'Ganancia bruta'",
         "pfdp-zks5": "concepto IN ('Total de activos', 'Total pasivos', 'Patrimonio total', 'Efectivo y equivalentes al efectivo')"}
    for i, (jeu, ou) in enumerate(f.items()):
        q = urllib.parse.urlencode({"$select": "nit,concepto,valor,periodo,fecha_corte,punto_entrada", "$where": ou, "$limit": 50000000})
        telecharger(f"https://www.datos.gov.co/resource/{jeu}.csv?{q}", "/tmp/a.csv")
        lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"')
        c.execute(("CREATE TABLE t AS " if not i else "INSERT INTO t ") + f"SELECT split_part(nit, '.', 1) numero, '{jeu}' jeu, concepto, TRY_CAST(valor AS DOUBLE) valor, periodo, fecha_corte, punto_entrada FROM s")
        os.remove("/tmp/a.csv")
    print("lignes par concept :", c.execute("SELECT concepto, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC LIMIT 14").fetchall())


def lv_impots(c):
    b = "https://data.gov.lv/dati/dataset/5ed74664-b49d-4b28-aacb-040931646e9b/resource/a42d6e8c-1768-4939-ba9b-7700d4f1dd3a/download/pdb_nm_komersantu_samaksato_nodoklu_kopsumas_odata.csv"
    telecharger(b, "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"')
    x = lambda k: f"TRY_CAST(replace(\"{k}\", ',', '.') AS DOUBLE)"
    c.execute(f"""CREATE TABLE t AS SELECT Registracijas_kods numero, Taksacijas_gads annee, {x('Samaksato_VID_administreto_nodoklu_kopsumma_tukst_EUR')} * 1000 impots_payes_eur,
        {x('Taja_skaita_IIN')} * 1000 impot_revenu_salaries_eur, {x('Taja_skaita_VSAOI')} * 1000 cotisations_sociales_eur, {x('Videjais_nodarbinato_personu_skaits_cilv')} effectif,
        Pamatdarbibas_NACE_kods nace FROM s""")


def fi_impots(c):
    p = page("https://www.vero.fi/avoindata").decode()
    L = [x for x in dict.fromkeys(re.findall(r'(?:href|src)="([^"]+\.csv)[^"]*"', p, re.I)) if "muutos" not in x]
    print("fichiers :", len(L))
    c.execute("CREATE TABLE t (numero VARCHAR, annee VARCHAR, revenu_imposable DOUBLE, impot DOUBLE)")
    x = lambda n: f"TRY_CAST(replace(replace({n}, ' ', ''), ',', '.') AS DOUBLE)"
    for u in L:
        telecharger(u if u.startswith("http") else "https://www.vero.fi" + u, "/tmp/a.csv"); print(u.rsplit("/", 1)[-1], open("/tmp/a.csv", "rb").read(4).hex(), flush=True)
        lire_csv(c, "s", "/tmp/a.csv", delim=";", quote='"')
        k = colonnes(c, "s"); f = lambda m: '"' + next(y for y in k if m in y) + '"'
        c.execute(f"INSERT INTO t SELECT {f('Y-tunnus')}, {f('Verovuosi')}, {x(f('Verotettava tulo'))}, {x(f('Maksuunpannut'))} FROM s")


def ee_impots(c):
    p = page("https://www.emta.ee/en/business-client/board-news-and-contact/news-press-information-statistics/statistics-and-open-data").decode()
    for i, m in enumerate(("kaesolev", "varasemad")):
        u = re.search(r'href="(https://ncfailid[^"]+tasutud_maksud_' + m + r'[^"]+\.csv)"', p)
        if not u:
            raise RuntimeError("fichier des impôts introuvable")
        telecharger(u.group(1), "/tmp/a.csv")
        d = max(";,\t", key=open("/tmp/a.csv", encoding="utf-8", errors="replace").readline().count)
        lire_csv(c, f"s{i}", "/tmp/a.csv", delim=d, quote='"')
        k = colonnes(c, f"s{i}"); code = next(x for x in k if re.search(r"(?i)code|kood", x))
        c.execute(("CREATE TABLE t AS " if not i else "INSERT INTO t BY NAME ") + f"""SELECT "{code}" numero, '{m}' fichier, {garder(c, f's{i}')} FROM s{i}""")


def cl_sii(c):
    p = "https://www.sii.cl/estadisticas/nominas/"
    c.execute("""CREATE TABLE t (numero VARCHAR, annee VARCHAR, tranche_ventes VARCHAR, salaries DOUBLE, tranche_capital_positif VARCHAR, tranche_capital_negatif VARCHAR,
        type_contribuable VARCHAR, sous_type VARCHAR, debut VARCHAR, fin_activite VARCHAR, secteur VARCHAR, activite VARCHAR)""")
    for z in ("PUB_EMPRESAS_PJ_2020_A_2024.zip", "PUB_EMPRESAS_PJ_2025.zip"):
        telecharger(p + z, "/tmp/a.zip")
        with zipfile.ZipFile("/tmp/a.zip") as a:
            for m in [x for x in a.namelist() if x.endswith(".txt")]:
                a.extract(m, "/tmp/cl"); f = "/tmp/cl/" + m
                lire_csv(c, "s", f, delim="\t", quote="", strict_mode=False, null_padding=True)
                k = colonnes(c, "s")
                c.execute(f"""INSERT INTO t SELECT trim("{k[1]}") || trim("{k[2]}"), "{k[0]}", "{k[4]}", TRY_CAST(replace("{k[5]}", '.', '') AS DOUBLE), "{k[12]}", "{k[13]}",
                    "{k[10]}", "{k[11]}", "{k[6]}", "{k[7]}", "{k[14]}", "{k[16]}" FROM s""")
                os.remove(f)


def ie_depots(c):
    j = json.loads(page("https://opendata.cro.ie/api/3/action/package_show?id=financial-statements"))["result"]["resources"]
    c.execute("CREATE TABLE d (n VARCHAR, cloture VARCHAR, recu VARCHAR)")
    for x in j:
        telecharger(x["url"], "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"')
        c.execute("INSERT INTO d SELECT company_num, submissions_accounts_to_date, submission_rec_date FROM s")
    c.execute("CREATE TABLE t AS SELECT n numero, max(cloture) derniers_comptes, max(recu) dernier_depot, count(*) depots FROM d GROUP BY 1")


def gb_egalite(c):
    for i, a in enumerate(range(2017, 2027)):
        try:
            telecharger(f"https://gender-pay-gap.service.gov.uk/viewing/download-data/{a}", "/tmp/a.csv")
        except urllib.error.HTTPError as e:
            print(a, "absent", e.code); continue
        lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"')
        existe = c.execute("SELECT count(*) FROM duckdb_tables() WHERE table_name = 't'").fetchone()[0]
        c.execute(("INSERT INTO t BY NAME " if existe else "CREATE TABLE t AS ") + f"""SELECT CompanyNumber numero, '{a}' annee, EmployerSize tranche_effectif, DiffMeanHourlyPercent ecart_moyen_pct,
            DiffMedianHourlyPercent ecart_median_pct FROM s WHERE CompanyNumber IS NOT NULL""")


def tw_bourse(c):
    """Sociétés cotées (bourse principale et marché de gré à gré) : dernier chiffre d'affaires mensuel et cumulé, en milliers de dollars taïwanais."""
    for i, m in enumerate("LO"):
        for k, n in (("a", "03"), ("b", "05")):
            open("/tmp/a.csv", "wb").write(page(f"https://mopsfin.twse.com.tw/opendata/t187ap{n}_{m}.csv")); lire_csv(c, k, "/tmp/a.csv", delim=",", quote='"')
        k = colonnes(c, "a"); cote = next((x for x in k if re.search("上市日期|上櫃日期", x)), None)
        c.execute(("CREATE TABLE t AS " if not i else "INSERT INTO t BY NAME ") + f"""SELECT a."營利事業統一編號" numero, '{m}' marche, a."公司代號" code_bourse, {f'a."{cote}"' if cote else "NULL"} cote_depuis,
            a."實收資本額" capital, a."網址" site, b."資料年月" mois, b."營業收入-當月營收" ventes_mois_milliers, b."累計營業收入-當月累計營收" ventes_cumul_milliers FROM a LEFT JOIN b USING ("公司代號")""")


def monde_isin(c):
    u = json.loads(page("https://isinmapping.gleif.org/api/v2/isin-lei/latest"))["data"]["attributes"]["downloadLink"]
    telecharger(u, "/tmp/a.zip")
    with zipfile.ZipFile("/tmp/a.zip") as z:
        z.extract(z.namelist()[0], "/tmp/isin"); f = "/tmp/isin/" + z.namelist()[0]
    lire_csv(c, "s", f, delim=",", quote='"')
    c.execute("CREATE TABLE t AS SELECT LEI numero, count(*) titres, list(ISIN ORDER BY ISIN)[1:50] isin FROM s GROUP BY 1")


def monde_lei(c):
    """GLEIF, copie de référence (CC0) : lien entre le LEI et le numéro du registre national. Entreprises individuelles écartées."""
    u = json.loads(page("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest"))["data"]["lei2"]["full_file"]["csv"]["url"]
    telecharger(u, "/tmp/a.zip")
    with zipfile.ZipFile("/tmp/a.zip") as z:
        z.extract(z.namelist()[0], "/tmp/lei"); f = "/tmp/lei/" + z.namelist()[0]
    c.execute(f"""CREATE TABLE t AS SELECT LEI numero, "Entity.LegalName" nom, "Entity.LegalJurisdiction" juridiction, "Entity.RegistrationAuthority.RegistrationAuthorityID" registre,
        "Entity.RegistrationAuthority.RegistrationAuthorityEntityID" numero_national, "Entity.EntityCategory" categorie, "Entity.EntityStatus" statut, "Registration.RegistrationStatus" statut_lei,
        "Registration.LastUpdateDate" maj FROM read_csv('{f}', all_varchar=true, header=true, delim=',', quote='"', escape='"')
        WHERE coalesce("Entity.EntityCategory", '') <> 'SOLE_PROPRIETOR'""")


def monde_groupes(c):
    """GLEIF niveau 2 (CC0) : maison mère directe et ultime déclarées par la société elle-même."""
    u = json.loads(page("https://goldencopy.gleif.org/api/v2/golden-copies/publishes/latest"))["data"]["rr"]["full_file"]["csv"]["url"]
    telecharger(u, "/tmp/a.zip")
    with zipfile.ZipFile("/tmp/a.zip") as z:
        z.extract(z.namelist()[0], "/tmp/rr"); f = "/tmp/rr/" + z.namelist()[0]
    lire_csv(c, "s", f, delim=",", quote='"', escape='"')
    print("relations :", c.execute('SELECT "Relationship.RelationshipType", "Relationship.RelationshipStatus", count(*) FROM s GROUP BY ALL ORDER BY 3 DESC').fetchall())
    c.execute("""CREATE TABLE t AS SELECT "Relationship.StartNode.NodeID" numero, "Relationship.EndNode.NodeID" lei_mere, "Relationship.RelationshipType" relation, "Registration.LastUpdateDate" maj
        FROM s WHERE "Relationship.RelationshipStatus" = 'ACTIVE'""")


def monde_wikidata(c):
    """Wikidata (CC0) : site officiel, logo, date de création, effectif et code boursier des organisations qui ont un LEI. Aucune personne."""
    import csv
    c.execute("CREATE TABLE d (e VARCHAR, lei VARCHAR, champ VARCHAR, v VARCHAR)")
    for champ, p in {"lei": "P1278", "site": "P856", "logo": "P154", "creation": "P571", "effectif": "P1128", "isin": "P946"}.items():
        q = f"SELECT ?e ?l ?v WHERE {{ ?e wdt:P1278 ?l. ?e wdt:{p} ?v. }}"
        b = page("https://query.wikidata.org/sparql?" + urllib.parse.urlencode({"query": q, "format": "json"}))
        L = [(x["e"]["value"].rsplit("/", 1)[-1], x["l"]["value"], champ, x["v"]["value"]) for x in json.loads(b)["results"]["bindings"]]
        print(champ, len(L), flush=True)
        with open("/tmp/w.csv", "w", newline="", encoding="utf-8") as f:
            csv.writer(f, quoting=csv.QUOTE_ALL).writerows(L)
        c.execute("INSERT INTO d SELECT * FROM read_csv('/tmp/w.csv', header=false, auto_detect=false, delim=',', quote='\"', escape='\"', columns={'a':'VARCHAR','b':'VARCHAR','c':'VARCHAR','d':'VARCHAR'})")
        time.sleep(10)
    c.execute("CREATE TABLE t AS SELECT lei numero, any_value(e) wikidata, " + ", ".join(f"max(v) FILTER (champ = '{k}') {k}" for k in ("site", "logo", "creation", "effectif", "isin")) + " FROM d GROUP BY 1")


def monde_cordis(c):
    """Fonds européens de recherche : montants reçus par organisme (Horizon 2020 et Horizon Europe)."""
    c.execute("CREATE TABLE d (tva VARCHAR, nom VARCHAR, pays_code VARCHAR, programme VARCHAR, projet VARCHAR, montant DOUBLE, pme VARCHAR, site VARCHAR)")
    for p, u in (("Horizon Europe", "https://cordis.europa.eu/data/cordis-HORIZONprojects-csv.zip"), ("Horizon 2020", "https://cordis.europa.eu/data/cordis-h2020projects-csv.zip")):
        telecharger(u, "/tmp/a.zip")
        with zipfile.ZipFile("/tmp/a.zip") as z:
            m = next(x for x in z.namelist() if x.endswith("organization.csv")); z.extract(m, "/tmp/co")
        lire_csv(c, "s", "/tmp/co/" + m, delim=";", quote='"', escape='"', strict_mode=False)
        c.execute(f"INSERT INTO d SELECT vatNumber, name, country, '{p}', projectID, TRY_CAST(replace(ecContribution, ',', '.') AS DOUBLE), SME, organizationURL FROM s")
    c.execute("""CREATE TABLE t AS SELECT tva numero, any_value(nom) nom, any_value(pays_code) pays_code, count(DISTINCT projet) projets, sum(montant) montant_eur, any_value(pme) pme,
        any_value(site) site FROM d WHERE coalesce(tva, '') <> '' GROUP BY 1""")


def monde_sanctions(c):
    """Listes officielles de sanctions : sociétés et organisations seulement, jamais les personnes."""
    import csv, xml.etree.ElementTree as ET
    L = []
    for r in csv.reader(io.StringIO(page("https://www.treasury.gov/ofac/downloads/sdn.csv").decode("latin-1"))):
        if len(r) > 3 and r[2].strip() == "-0-":
            L.append(("OFAC (États-Unis)", r[0].strip(), r[1].strip(), r[3].strip(), None, None))
    x = page("https://sanctionslist.fcdo.gov.uk/docs/UK-Sanctions-List.csv").decode("utf-8-sig", "replace").split("\n", 1)[1]
    for r in csv.DictReader(io.StringIO(x)):
        if (r.get("Name type") or "").strip().lower() and "Entity" in (r.get("Designation Type") or r.get("Individual, Entity, Ship") or "" ) + (r.get("Type of entity") or ""):
            L.append(("Royaume-Uni", r["Unique ID"], r["Name 6"], r["Regime Name"], r["Date Designated"], r.get("Address Country")))
    for e in ET.fromstring(page("https://scsanctions.un.org/resources/xml/en/consolidated.xml")).iter("ENTITY"):
        L.append(("ONU", e.findtext("REFERENCE_NUMBER"), e.findtext("FIRST_NAME"), e.findtext("UN_LIST_TYPE"), e.findtext("LISTED_ON"), None))
    c.execute("CREATE TABLE t (liste VARCHAR, numero VARCHAR, nom VARCHAR, regime VARCHAR, depuis VARCHAR, pays_code VARCHAR)")
    c.executemany("INSERT INTO t VALUES (?, ?, ?, ?, ?, ?)", L)
    print("par liste :", c.execute("SELECT liste, count(*), count(DISTINCT numero) FROM t GROUP BY 1").fetchall())


def monde_ted(c):
    """Marchés publics européens attribués : numéro national du gagnant, relié ensuite aux bases ; rien d'autre n'est gardé."""
    c.execute("CREATE TABLE d (cc VARCHAR, n VARCHAR, avis VARCHAR, valeur DOUBLE, le DATE)")
    for u in ("ted-contract-award-notices-2018-2023",):
        telecharger(f"https://data.europa.eu/api/hub/store/data/{u}.zip", "/tmp/a.zip")
        with zipfile.ZipFile("/tmp/a.zip") as z:
            for m in [x for x in z.namelist() if x.endswith(".csv")]:
                z.extract(m, "/tmp/ted")
                lire_csv(c, "s", "/tmp/ted/" + m, delim=",", quote='"', escape='"', strict_mode=False, ignore_errors=True)
                k = colonnes(c, "s"); v = next((x for x in k if re.match(r"AWARD_VALUE_EURO(_FIN_1)?$", x)), None)
                c.execute(f"""INSERT INTO d SELECT lower(WIN_COUNTRY_CODE), WIN_NATIONALID, ID_NOTICE_CAN, {f'TRY_CAST("{v}" AS DOUBLE)' if v else 'NULL'},
                    TRY_CAST(coalesce(try_strptime(DT_DISPATCH, '%d-%b-%y'), try_strptime(DT_DISPATCH, '%d/%m/%y'), try_strptime(DT_DISPATCH, '%d/%m/%Y'), try_strptime(DT_DISPATCH, '%Y-%m-%d')) AS DATE) FROM s WHERE coalesce(WIN_NATIONALID, '') <> '' AND length(WIN_COUNTRY_CODE) = 2""")
                os.remove("/tmp/ted/" + m)
    s3, c0 = r2(), {"uk": "gb", "el": "gr"}
    c.execute("CREATE TABLE t (id VARCHAR, numero VARCHAR, pays VARCHAR, avis BIGINT, valeur_lots_eur DOUBLE, dernier DATE)")
    c.execute(f"CREATE TABLE e AS SELECT cc, {norm('n')} k, avis, valeur, le FROM d")
    for (cc, n) in c.execute("SELECT cc, count(*) FROM e GROUP BY 1 HAVING count(*) > 200 ORDER BY 2 DESC").fetchall():
        b = c0.get(cc, cc)
        try:
            s3.download_file(SEAU, f"{RACINE}{b}/entreprises.parquet", "/tmp/b.parquet")
        except Exception:
            print(cc, n, "pas de base"); continue
        base(c, "/tmp/b.parquet")
        cle = {"fr": "CASE WHEN length(k) = 14 THEN left(k, 9) WHEN k LIKE 'FR%' THEN ltrim(right(k, 9), '0') ELSE k END"}.get(b, f"CASE WHEN k LIKE '{cc.upper()}%' THEN ltrim(substr(k, 3), '0') ELSE k END")
        c.execute(f"""INSERT INTO t SELECT '{b}:' || b.numero, b.numero, '{b}', count(DISTINCT avis), sum(valeur) FILTER (valeur < 5e9), max(le) FROM (SELECT *, {cle} kk FROM e WHERE cc = '{cc}') x JOIN b ON b.k = x.kk
            WHERE NOT b.ind GROUP BY ALL""")
        print(cc, n, "attributions avec numéro ;", c.execute("SELECT count(*), sum(avis) FROM t WHERE pays = ?", [b]).fetchone(), "sociétés reliées", flush=True)


def extraire(url, motif, sortie, lecture=telecharger):
    """Télécharge un zip et en sort le premier fichier dont le nom convient."""
    import shutil
    lecture(url, "/tmp/z.zip")
    with zipfile.ZipFile("/tmp/z.zip") as z:
        m = next(x for x in z.namelist() if re.search(motif, x))
        with z.open(m) as a, open(sortie, "wb") as b:
            shutil.copyfileobj(a, b)
    os.remove("/tmp/z.zip")


# États-Unis : un nom sans forme de société peut être celui d'une personne ; il n'est gardé que si la source dit qu'il s'agit d'une organisation
FORME_US = r"(?i)(^|[^A-Z])(INC|INCORPORATED|LLC|L ?L ?C|CORP|CORPORATION|CO|COMPANY|LTD|LIMITED|LP|L ?P|LLP|LLLP|PLLC|PLC|PC|P ?C|PA|P ?A|SC|NA|BANK|GROUP|HOLDINGS?|ASSOCIATION|ASSOC|FOUNDATION|TRUST|UNIVERSITY|COLLEGE|SCHOOLS?|HOSPITAL|CITY|COUNTY|CHURCH|UNION|PARTNERS|PARTNERSHIP|INDUSTRIES|SERVICES|ENTERPRISES)([^A-Z]|$)"
FORME_STRICTE = r"(^|[^A-Z])(INC|INCORPORATED|L ?L ?C|CORP|CORPORATION|COMPANY|CO|LTD|LIMITED|LLP|LLLP|L ?P|PLLC)[^A-Z]*$"
ein = lambda x: f"CASE WHEN length(regexp_replace({x}, '[^0-9]', '', 'g')) BETWEEN 7 AND 9 AND NOT regexp_matches(regexp_replace({x}, '[^0-9]', '', 'g'), '^(0+|1+|9+|123456789)$') THEN lpad(regexp_replace({x}, '[^0-9]', '', 'g'), 9, '0') END"


def us_effectifs(c):
    """OSHA, formulaire 300A : effectif moyen annuel de chaque établissement, additionné par numéro fiscal d'employeur (EIN)."""
    f = "https://www.osha.gov/sites/default/"
    L = [(f + "files/ITA-data-cy2022.zip", 2022), (f + "files/ITA_300A_Summary_Data_2023_through_12-31-2024.zip", 2023), (f + "files/ITA_300A_Summary_Data_2024_through_12-31-2025.zip", 2024),
         (f + "largefiles/ITA_300A_Summary_Data_2025_through_08-31-2026.csv", 2025)]    # liens de la page « Injury Tracking Application Data », lus le 30.12.2026
    print("fichiers :", [a for _, a in L], flush=True)
    c.execute("CREATE TABLE d (an INT, numero VARCHAR, nom VARCHAR, naics VARCHAR, etat VARCHAR, n DOUBLE, etablissement VARCHAR)")
    def lent(u, f):    # robots.txt autorise ces fichiers et demande dix secondes entre deux lectures
        time.sleep(10)
        with urllib.request.urlopen(urllib.request.Request(u, headers={"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}), timeout=300) as r, open(f, "wb") as g:
            while b := r.read(1 << 22):
                g.write(b)
    for u, an in L:
        if u.endswith(".zip"):
            extraire(u, r"(?i)\.csv$", "/tmp/a.csv", lent)
        else:
            lent(u, "/tmp/a.csv")
        lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
        c.execute(f"""INSERT INTO d SELECT {an}, {ein('ein')}, upper(coalesce(nullif(trim(company_name), ''), establishment_name)), naics_code, state, TRY_CAST(replace(annual_average_employees, ',', '') AS DOUBLE), upper(establishment_name) || zip_code FROM s""")
    c.execute("DELETE FROM d WHERE numero IS NULL OR n IS NULL OR n <= 0 OR n > 150000")    # un seul établissement : au-delà, erreur de saisie
    c.execute("CREATE TABLE e AS SELECT DISTINCT ON (an, numero, etablissement) * FROM d ORDER BY n DESC")
    c.execute(f"""CREATE TABLE t AS SELECT numero, an annee, mode(nom) nom, mode(naics) naics, mode(etat) etat, sum(n) effectif_declare, count(*) etablissements, max(n) plus_grand
        FROM e GROUP BY 1, 2 HAVING sum(n) >= 20 OR regexp_matches(mode(nom), '{FORME_US}')""")


def us_plans(c):
    """Ministère du Travail, formulaire 5500 : participants actifs aux plans de retraite ou de santé de l'employeur. Donne un ordre de grandeur de l'effectif."""
    c.execute("CREATE TABLE d (an INT, numero VARCHAR, nom VARCHAR, activite VARCHAR, etat VARCHAR, actifs DOUBLE, total DOUBLE)")
    for an in range(time.gmtime().tm_year - 3, time.gmtime().tm_year + 1):
        for g in ("F_5500", "F_5500_SF"):
            try:
                extraire(f"https://askebsa.dol.gov/FOIA%20Files/{an}/Latest/{g}_{an}_Latest.zip", r"(?i)\.csv$", "/tmp/a.csv")
            except urllib.error.HTTPError as e:
                print(g, an, "absent", e.code); continue
            lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
            k = colonnes(c, "s"); q = lambda *m: next((f'"{x}"' for y in m for x in k if x.upper() == y), "NULL")
            c.execute(f"""INSERT INTO d SELECT {an}, {ein(q('SPONS_DFE_EIN', 'SF_SPONS_EIN'))}, upper({q('SPONSOR_DFE_NAME', 'SF_SPONSOR_NAME')}), {q('BUSINESS_CODE', 'SF_BUSINESS_CODE')},
                {q('SPONS_DFE_MAIL_US_STATE', 'SF_SPONS_US_STATE')}, TRY_CAST({q('TOT_ACTIVE_PARTCP_CNT', 'SF_TOT_ACT_PARTCP_EOY_CNT', 'SF_TOT_ACT_PARTCP_BOY_CNT')} AS DOUBLE), TRY_CAST({q('TOT_ACT_RTD_SEP_BENEF_CNT', 'SF_TOT_PARTCP_EOY_CNT', 'TOT_PARTCP_BOY_CNT')} AS DOUBLE) FROM s""")
            os.remove("/tmp/a.csv")
    c.execute(f"""CREATE TABLE t AS SELECT numero, an annee, mode(nom) nom, mode(activite) naics, mode(etat) etat, max(actifs) participants_actifs, max(total) participants, count(*) plans
        FROM d WHERE numero IS NOT NULL AND coalesce(actifs, total) > 0 AND regexp_matches(nom, '{FORME_US}') AND nom NOT LIKE '%@%' GROUP BY 1, 2""")


def us_associations(c):
    """IRS, organisations exonérées (domaine public) : actifs et recettes de la dernière déclaration. La personne de contact (« ICO ») et l'adresse ne sont pas gardées."""
    for i in range(1, 5):
        telecharger(f"https://www.irs.gov/pub/irs-soi/eo{i}.csv", "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
        c.execute(("CREATE TABLE t AS " if i == 1 else "INSERT INTO t ") + f"""SELECT {ein('EIN')} numero, NAME nom, STATE etat, SUBSECTION categorie, NTEE_CD activite, RULING reconnue_en, TAX_PERIOD exercice,
            TRY_CAST(ASSET_AMT AS BIGINT) actif_usd, TRY_CAST(INCOME_AMT AS BIGINT) entrees_usd, TRY_CAST(REVENUE_AMT AS BIGINT) recettes_usd FROM s""")


def us_banques(c):
    """FDIC : banques assurées, bilan et résultat du dernier trimestre, en milliers de dollars."""
    ch = "NAME,CERT,FED_RSSD,ASSET,DEP,NETINC,ROA,ROE,EQ,OFFICES,ESTYMD,ACTIVE,ENDEFYMD,WEBADDR,REPDTE,STALP,NAMEHCR,RSSDHCR"
    L, o = [], 0
    while True:
        d = json.loads(page(f"https://api.fdic.gov/banks/institutions?fields={ch}&limit=5000&offset={o}&sort_by=CERT&format=json"))["data"]
        L += [x["data"] for x in d]; o += 5000
        if len(d) < 5000:
            break
    open("/tmp/a.json", "w").write("\n".join(json.dumps(x) for x in L))
    c.execute("CREATE TABLE s AS SELECT * FROM read_json('/tmp/a.json', format='newline_delimited')")
    c.execute("CREATE TABLE t AS SELECT CAST(CERT AS VARCHAR) numero, * EXCLUDE (CERT) FROM s")


def us_transport(c):
    """Transporteurs routiers inscrits (USDOT, domaine public) : flotte et chauffeurs. Entreprises individuelles écartées par le registre lui-même."""
    q = urllib.parse.urlencode({"$select": "dot_number,legal_name,business_org_desc,phy_state,power_units,total_drivers,add_date,mcs150_mileage,mcs150_mileage_year,status_code", "$limit": "9000000"})
    telecharger("https://data.transportation.gov/resource/az4n-8mr2.csv?" + q, "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
    print("formes :", c.execute("SELECT business_org_desc, status_code, count(*) FROM s GROUP BY ALL ORDER BY 3 DESC LIMIT 20").fetchall(), flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT dot_number numero, legal_name nom, business_org_desc forme, phy_state etat, TRY_CAST(power_units AS INT) vehicules, TRY_CAST(total_drivers AS INT) chauffeurs, add_date inscrit_le,
        mcs150_mileage miles, mcs150_mileage_year miles_annee, status_code statut FROM s WHERE regexp_matches(upper(legal_name), '{FORME_STRICTE}')
        OR (regexp_matches(coalesce(business_org_desc, ''), 'CORP|PARTN') AND regexp_matches(upper(legal_name), '{FORME_US}'))""")


def us_prets(c):
    """SBA, prêts PPP de 150 000 dollars et plus (2020-2021) : emplois déclarés et montant. Indépendants et entreprises individuelles écartés."""
    p = page("https://data.sba.gov/dataset/ppp-foia").decode("utf-8", "replace")
    telecharger(sorted(re.findall(r'https?://[^"\s]+150k_plus[^"\s]*[.]csv', p))[-1], "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
    print("formes :", c.execute("SELECT BusinessType, count(*) FROM s GROUP BY 1 ORDER BY 2 DESC").fetchall(), flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT LoanNumber numero, upper(BorrowerName) nom, BorrowerState etat, NAICSCode naics, BusinessType forme, DateApproved accorde_le, TRY_CAST(JobsReported AS INT) emplois_declares,
        TRY_CAST(CurrentApprovalAmount AS DOUBLE) montant_usd, TRY_CAST(ForgivenessAmount AS DOUBLE) remis_usd, LoanStatus statut FROM s
        WHERE NOT regexp_matches(coalesce(BusinessType, ''), '(?i)sole|self|independent|individual') AND regexp_matches(upper(BorrowerName), '{FORME_US}')""")


def ru_comptes(c):
    """Service fiscal russe, données ouvertes : recettes et dépenses, effectif moyen, impôts payés. Personnes morales seulement (numéro fiscal à 10 chiffres)."""
    import xml.etree.ElementTree as ET, csv
    def lire(jeu, genre):
        p = page(f"https://www.nalog.gov.ru/opendata/7707329152-{jeu}/").decode("utf-8", "replace")
        L = {}
        for u in sorted(set(re.findall(r'https?://[^"\s<>]+/data-20\d{6}-[^"\s<>]+[.]zip', p))):
            L[re.search(r"/data-(20\d\d)", u)[1]] = u    # le dernier fichier de chaque année
        print(jeu, sorted(L), flush=True)
        for an, u in sorted(L.items()):
            try:
                telecharger(u, "/tmp/r.zip")
            except urllib.error.HTTPError as e:
                print(an, "absent", e.code); continue
            n = 0
            with zipfile.ZipFile("/tmp/r.zip") as z, open("/tmp/r.csv", "w", newline="", encoding="utf-8") as g:
                w = csv.writer(g, quoting=csv.QUOTE_ALL)
                for m in z.namelist():
                    if not m.endswith(".xml"):
                        continue
                    for d in ET.fromstring(z.read(m)).iter("Документ"):
                        x = d.find("СведНП")
                        if x is None or len(x.get("ИННЮЛ") or "") != 10:
                            continue
                        a = d.find("СведДохРасх"); b = d.find("СведССЧР"); n += 1
                        if genre == "impots":
                            v = (sum(float(y.get("СумУплНал") or 0) for y in d.iter("СвУплСумНал")), None)
                        else:
                            v = (a.get("СумДоход"), a.get("СумРасход")) if a is not None else (b.get("КолРаб") if b is not None else None, None)
                        w.writerow([genre, x.get("ИННЮЛ"), x.get("НаимОрг"), d.get("ДатаСост"), *("" if y is None else y for y in v)])
            c.execute("INSERT INTO d SELECT * FROM read_csv('/tmp/r.csv', header=false, all_varchar=true, delim=',', quote='\"', escape='\"')")
            print(jeu, an, n, "lignes", flush=True)
    c.execute("CREATE TABLE d (genre VARCHAR, numero VARCHAR, nom VARCHAR, le VARCHAR, a VARCHAR, b VARCHAR)")
    lire("revexp", "comptes"); lire("sshr2019", "effectif"); lire("paytax", "impots")
    print("dates d'état :", c.execute("SELECT genre, right(le, 4), count(*) FROM d GROUP BY ALL ORDER BY 1, 2").fetchall(), flush=True)
    m = lambda g, k: f"max(TRY_CAST({k} AS DOUBLE)) FILTER (genre = '{g}')"
    c.execute(f"""CREATE TABLE t AS SELECT numero, max(nom) nom, right(le, 4) annee_etat, {m('comptes', 'a')} recettes_rub, {m('comptes', 'b')} depenses_rub, {m('effectif', 'a')} effectif, {m('impots', 'a')} impots_payes_rub
        FROM d GROUP BY numero, right(le, 4)""")


def mx_effectifs(c):
    """INEGI, DENUE (conditions de libre usage) : tranche d'effectif de chaque établissement de la base. Nom de la personne, adresse et contacts non gardés."""
    for i, x in enumerate("11 21 22 23 31-33 43 46111 46112-46311 46321-46531 46591-46911 48-49 51 52 53 54 55 56 61 62 71 72_1 72_2 81_1 81_2 93".split()):
        try:
            extraire(f"https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_{x}_csv.zip", r"conjunto_de_datos/.*[.]csv$", "/tmp/a.csv")
        except urllib.error.HTTPError as e:
            print(x, "absent", e.code); continue
        lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"'); k = {y.upper(): y for y in colonnes(c, "s")}
        existe = c.execute("SELECT count(*) FROM duckdb_tables() WHERE table_name = 't'").fetchone()[0]
        c.execute(("INSERT INTO t " if existe else "CREATE TABLE t AS ") + f"""SELECT "{k['ID']}" numero, "{k['CLEE']}" etablissement, "{k['PER_OCU']}" tranche_effectif, "{k['FECHA_ALTA']}" inscrit_le FROM s WHERE coalesce("{k['RAZ_SOCIAL']}", '') <> ''""")
        os.remove("/tmp/a.csv")
    print("tranches :", c.execute("SELECT tranche_effectif, count(*) FROM t GROUP BY 1 ORDER BY 2 DESC").fetchall(), flush=True)


def ca_associations(c):
    """Agence du revenu du Canada (licence du gouvernement ouvert) : recettes, dépenses, actif et salariés des organismes de bienfaisance. Les administrateurs ne sont pas lus."""
    n = 0
    for an in range(time.gmtime().tm_year - 4, time.gmtime().tm_year + 1):
        r = json.loads(page("https://open.canada.ca/data/api/3/action/package_search?rows=5&q=" + urllib.parse.quote(f'title:"{an} List of charities"')))["result"]["results"]
        r = next((p["resources"] for p in r if p["title"].startswith(str(an))), [])
        u = lambda m: next((urllib.parse.urljoin("https://open.canada.ca", x["url"]) for x in r if re.search(m, x["url"])), None)
        L = {"i": u(r"/ident_"), "f": u(r"/financial_d_"), "p": u("/schedule_3_comp")}
        if not all(L.values()):
            print(an, "incomplet", [k for k, v in L.items() if not v]); continue
        k = {}
        for t, x in L.items():
            telecharger(x, "/tmp/a.csv"); lire_csv(c, t, "/tmp/a.csv", delim=",", quote='"', escape='"'); k[t] = colonnes(c, t)
        q = lambda t, m: next((f'{t}."{x}"' for x in k[t] if re.search(m, x)), "NULL")
        bn = {t: q(t, r"(?i)^bn|registration") for t in L}; fin = {t: q(t, r"(?i)fpe|fiscal.*end") for t in L}
        c.execute(("CREATE TABLE t AS " if not n else "INSERT INTO t ") + f"""SELECT {bn['i']} numero, '{an}' annee, any_value({q('i', '(?i)legal|account.*name')}) nom, any_value({q('i', '(?i)^category')}) categorie, max({fin['f']}) exercice,
            max(TRY_CAST(replace({q('f', '4700')}, ',', '') AS DOUBLE)) recettes_cad, max(TRY_CAST(replace({q('f', '5100')}, ',', '') AS DOUBLE)) depenses_cad, max(TRY_CAST(replace({q('f', '4200')}, ',', '') AS DOUBLE)) actif_cad,
            max(TRY_CAST({q('p', '(^|[^0-9])300($|[^0-9])')} AS INT)) temps_plein, max(TRY_CAST({q('p', '(^|[^0-9])370($|[^0-9])')} AS INT)) temps_partiel
            FROM i LEFT JOIN f ON {bn['f']} = {bn['i']} LEFT JOIN p ON {bn['p']} = {bn['i']} GROUP BY 1"""); n += 1
    c.execute("DROP TABLE f; DROP TABLE i; DROP TABLE p")


def gb_associations(c):
    """Charity Commission (Open Government Licence) : recettes, dépenses et salariés des associations qui sont aussi des sociétés. Les administrateurs ne sont pas lus."""
    base = "https://ccewuksprdoneregsadata1.blob.core.windows.net/data/json/publicextract."
    def lire(nom, table, champs):
        extraire(f"{base}{nom}.zip", r"\.json$", "/tmp/a.json")
        with open("/tmp/a.json", encoding="utf-8-sig") as f:
            d = json.load(f)
        print(nom, len(d), sorted(d[0]) if nom != "charity" else [x for x in sorted(d[0]) if x in champs], flush=True)
        with open("/tmp/b.json", "w") as g:
            g.writelines(json.dumps({k: x.get(k) for k in champs}) + "\n" for x in d)
        c.execute(f"CREATE TABLE {table} AS SELECT * FROM read_json('/tmp/b.json', format='newline_delimited', columns={{{', '.join(f'{k}: VARCHAR' for k in champs)}}})")
    lire("charity", "a", ["organisation_number", "registered_charity_number", "linked_charity_number", "charity_company_registration_number", "charity_registration_status", "date_of_registration", "latest_acc_fin_period_end_date", "latest_income", "latest_expenditure"])
    lire("charity_annual_return_partb", "p", ["organisation_number", "latest_fin_period_submitted_ind", "count_employees", "assets_total_assets_and_liabilities", "income_total_income_and_endowments"])
    c.execute("""CREATE TABLE t AS SELECT charity_company_registration_number numero, registered_charity_number numero_association, charity_registration_status statut, date_of_registration[1:10] inscrite_le,
        latest_acc_fin_period_end_date[1:10] exercice, TRY_CAST(latest_income AS DOUBLE) recettes_gbp, TRY_CAST(latest_expenditure AS DOUBLE) depenses_gbp, TRY_CAST(count_employees AS DOUBLE) salaries, TRY_CAST(assets_total_assets_and_liabilities AS DOUBLE) actif_net_gbp
        FROM a LEFT JOIN (SELECT * FROM p WHERE lower(latest_fin_period_submitted_ind) IN ('true', '1') QUALIFY row_number() OVER (PARTITION BY organisation_number) = 1) USING (organisation_number)
        WHERE coalesce(charity_company_registration_number, '') <> '' AND coalesce(linked_charity_number, '0') = '0' AND charity_registration_status = 'Registered'""")


def fr_cessions(c):
    """BODACC, ventes et cessions de fonds : date, prix, acheteur et vendeur quand ce sont des sociétés de la base. Le texte libre et les noms ne sont pas gardés."""
    q = urllib.parse.urlencode({"select": "id,registre,dateparution,acte,listeetablissements,listeprecedentproprietaire,listeprecedentexploitant", "where": 'familleavis="vente"'})
    telecharger("https://bodacc-datadila.opendatasoft.com/api/explore/v2.1/catalog/datasets/annonces-commerciales/exports/parquet?" + q, "/tmp/a.parquet")
    c.execute("CREATE TABLE s AS SELECT * FROM '/tmp/a.parquet'")
    print("annonces :", c.execute("SELECT count(*), count(acte), count(listeetablissements), count(listeprecedentproprietaire) FROM s").fetchone(), flush=True)
    for x in ("acte", "listeprecedentproprietaire"):    # structure seulement
        print(x, c.execute(f"SELECT json_structure(TRY_CAST({x} AS JSON)) j, count(*) FROM s GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), flush=True)
    siren = lambda x: f"nullif(regexp_extract(replace(CAST({x} AS VARCHAR), ' ', ''), '(^|[^0-9])([0-9]{{9}})([^0-9]|$)', 2), '')"
    # Le prix est écrit dans l'origine du fonds : « au prix stipulé de 120000 EUR »
    c.execute(f"""CREATE TABLE v AS SELECT id annonce, TRY_CAST(dateparution AS DATE) parution, {siren('registre')} numero, {siren('listeprecedentproprietaire')} vendeur,
        json_extract_string(TRY_CAST(acte AS JSON), '$.dateCommencementActivite') debut_activite, coalesce(json_extract_string(TRY_CAST(acte AS JSON), '$.vente.categorieVente'), json_extract_string(TRY_CAST(acte AS JSON), '$.descriptif')[1:0]) categorie,
        TRY_CAST(regexp_replace(regexp_replace(regexp_extract(CAST(listeetablissements AS VARCHAR), '(?i)prix[^0-9]{{0,40}}([0-9][0-9 .,]*)', 1), '[.,][0-9]{{1,2}}[ .,]*$', ''), '[^0-9]', '', 'g') AS DOUBLE) prix_eur FROM s""")
    s3 = r2(); s3.download_file(SEAU, f"{RACINE}fr/entreprises.parquet", "/tmp/v.parquet")
    c.execute("CREATE TABLE soc AS SELECT DISTINCT CAST(numero AS VARCHAR) numero FROM '/tmp/v.parquet' WHERE NOT coalesce(individuelle, false)")
    print("prix lus :", c.execute("SELECT count(prix_eur), median(prix_eur), quantile_cont(prix_eur, 0.99), max(prix_eur) FROM v").fetchone(), flush=True)
    c.execute("""CREATE TABLE t AS SELECT v.numero, annonce, parution, categorie, CASE WHEN prix_eur BETWEEN 1 AND 5e9 THEN prix_eur END prix_eur, CASE WHEN x.numero IS NOT NULL THEN 'fr:' || x.numero END vendeur_id
        FROM v LEFT JOIN soc x ON x.numero = v.vendeur AND v.vendeur <> v.numero WHERE v.numero IN (SELECT numero FROM soc)""")


TAILLE_CZ = dict(zip("110 120 130 210 220 230 240 310 320 330 340 410 420 430 440 450 460 470 510".split(),
    [(0, 0), (1, 5), (6, 9), (10, 19), (20, 24), (25, 49), (50, 99), (100, 199), (200, 249), (250, 499), (500, 999), (1000, 1499), (1500, 1999), (2000, 2499), (2500, 2999), (3000, 3999), (4000, 4999), (5000, 9999), (10000, None)]))


def cz_effectifs(c):
    """ČSÚ, registre RES (données ouvertes) : tranche d'effectif (liste 579) et activité principale. Nom et adresse non gardés ; indépendants écartés par la base."""
    telecharger("https://opendata.csu.gov.cz/soubory/od/od_org03/res_data.csv", "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
    print("tranches :", c.execute("SELECT KATPO, count(*) FROM s GROUP BY 1 ORDER BY 2 DESC").fetchall(), flush=True)
    c.execute("CREATE TABLE k (code VARCHAR, effectif_min INT, effectif_max INT)"); c.executemany("INSERT INTO k VALUES (?, ?, ?)", [(a, *b) for a, b in TAILLE_CZ.items()])
    s3 = r2(); s3.download_file(SEAU, f"{RACINE}cz/entreprises.parquet", "/tmp/b0.parquet")
    c.execute("""CREATE TABLE t AS SELECT lpad(trim(ICO), 8, '0') numero, effectif_min, effectif_max, NACE nace, NACE2025 nace_2025 FROM s LEFT JOIN k ON code = KATPO
        WHERE coalesce(DDATZAN, '') = '' AND lpad(trim(ICO), 8, '0') IN (SELECT lpad(CAST(numero AS VARCHAR), 8, '0') FROM '/tmp/b0.parquet')""")


def nz_associations(c):
    """Charities Services (Nouvelle-Zélande) : recettes, dépenses, actif et salariés des associations qui ont un numéro NZBN. Responsables, adresses et contacts non demandés."""
    def tout(entite, champs, cle):
        n, d = 0, []
        while True:
            x = json.loads(page(f"http://www.odata.charities.govt.nz/{entite}?$format=json&$orderby={cle}&$top=1000&$skip={n}&$select={','.join(champs)}"))["d"]
            x = x if isinstance(x, list) else x["results"]
            d += [{k: y.get(k) for k in champs} for y in x]; n += len(x)
            if not x or n > 1_000_000:
                break
            time.sleep(0.5)
        print(entite, len(d), flush=True)
        with open("/tmp/b.json", "w") as g:
            g.writelines(json.dumps(y) + "\n" for y in d)
        c.execute(f"CREATE TABLE {entite} AS SELECT * FROM read_json('/tmp/b.json', format='newline_delimited', columns={{{', '.join(f'{k}: VARCHAR' for k in champs)}}})")
    tout("Organisations", ["OrganisationId", "Name", "CharityRegistrationNumber", "NZBNNumber", "CompaniesOfficeNumber", "DateRegistered", "DeregistrationDate"], "OrganisationId")
    tout("AnnualReturn", ["AnnualReturnId", "OrganisationId", "YearEnded", "TotalGrossIncome", "TotalExpenditure", "TotalAssets", "TotalLiabilities", "NumberOfFulltimeEmployees", "NumberOfParttimeEmployees"], "AnnualReturnId")
    jour = lambda x: f"CASE WHEN {x} LIKE '/Date(%' THEN CAST(epoch_ms(CAST(regexp_extract({x}, '-?[0-9]+') AS BIGINT)) AS DATE) ELSE TRY_CAST({x}[1:10] AS DATE) END"
    nb = lambda x: f"TRY_CAST({x} AS DOUBLE)"
    c.execute(f"""CREATE TABLE t AS SELECT trim(NZBNNumber) numero, Name nom, CharityRegistrationNumber numero_association, CompaniesOfficeNumber numero_registre, {jour('DateRegistered')} inscrite_le, {jour('YearEnded')} exercice,
        {nb('TotalGrossIncome')} recettes_nzd, {nb('TotalExpenditure')} depenses_nzd, {nb('TotalAssets')} actif_nzd, {nb('TotalLiabilities')} dettes_nzd, CASE WHEN {nb('NumberOfFulltimeEmployees')} < 1e5 THEN {nb('NumberOfFulltimeEmployees')} END temps_plein, CASE WHEN {nb('NumberOfParttimeEmployees')} < 1e5 THEN {nb('NumberOfParttimeEmployees')} END temps_partiel
        FROM Organisations JOIN AnnualReturn USING (OrganisationId) WHERE regexp_full_match(trim(NZBNNumber), '[0-9]{{13}}') AND coalesce(DeregistrationDate, '') = ''""")
    print("exercices :", c.execute("SELECT year(exercice), count(*) FROM t GROUP BY 1 ORDER BY 1 DESC LIMIT 8").fetchall(), flush=True)


def gb_paiements(c):
    """Délais de paiement déclarés par les grandes sociétés (Open Government Licence) : jours moyens et part payée en retard, tous les semestres."""
    telecharger("https://check-payment-practices.service.gov.uk/export/csv/", "/tmp/a.csv"); lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
    n = lambda x: f'TRY_CAST("{x}" AS DOUBLE)'
    c.execute(f"""CREATE TABLE t AS SELECT "Company number" numero, "Report Id" rapport, "Start date" debut, "End date" fin, "Filing date" depose_le, {n('Average time to pay')} jours_moyens, {n('% Invoices paid within 30 days')} pct_30_jours,
        {n('% Invoices paid later than 60 days')} pct_plus_60_jours, {n('% Invoices not paid within agreed terms')} pct_hors_delai, {n('Shortest (or only) standard payment period')} delai_standard_jours, "URL" lien FROM s""")


def gb_devoir(c):
    """Registre des déclarations sur l'esclavage moderne (Open Government Licence) : politiques, contrôles et tranche de ventes. Signataire et courriel non gardés."""
    n = 0
    for an in range(2020, time.gmtime().tm_year + 2):
        try:
            telecharger(f"https://downloads.modern-slavery-statement-registry.service.gov.uk/publicdownloads/StatementSummaries{an}.csv", "/tmp/a.csv")
        except urllib.error.HTTPError as e:
            print(an, "absent", e.code); continue
        if os.path.getsize("/tmp/a.csv") < 3000:
            continue
        lire_csv(c, "s", "/tmp/a.csv", delim=",", quote='"', escape='"')
        c.execute(("INSERT INTO t " if n else "CREATE TABLE t AS ") + """SELECT CompanyNumber numero, StatementYear annee, SectorType secteur, Turnover tranche_ventes, GroupSubmission groupe, StatementIncludesPolicies politiques, StatementIncludesRisksAssessment risques,
            StatementIncludesDueDiligence controles, StatementIncludesTraining formation, StatementSummaryURL lien FROM s WHERE coalesce(CompanyNumber, '') <> ''"""); n += 1


def fr_emissions(c):
    """ADEME, bilans d'émissions de gaz à effet de serre publiés (Licence Ouverte 2.0). Responsable du suivi, téléphone et courriel non gardés."""
    import csv
    u, L = "https://data.ademe.fr/data-fair/api/v1/datasets/9nd9avrbto3l14md-wkode4o/lines?size=1000", []
    while u:
        r = json.loads(page(u)); L += r["results"]; u = r.get("next")
        if not r["results"]:
            break
    k = sorted({x for l in L for x in l if re.fullmatch(r"emissions_publication_p\d\d", x)}); print(len(L), "bilans ; postes", k, flush=True)
    def somme(l, m):
        v = [float(l[x]) for x in k if re.search(m, x) and isinstance(l.get(x), (int, float))]
        return sum(v) if v else ""
    with open("/tmp/b.csv", "w", newline="") as g:
        w = csv.writer(g, quoting=csv.QUOTE_ALL); w.writerow("numero bilan publie_le annee methode salaries consolidation scope_1_t scope_2_t total_t".split())
        for l in L:
            w.writerow([re.sub(r"\D", "", str(l.get("siren_principal") or ""))[:9], l.get("id"), l.get("date_de_publication"), l.get("annee_de_reporting"), l.get("methode_beges_v4v5"),
                        l.get("nombre_de_salariesdagents_de_lensemble_des_siren_declares_sur_ce_bilan_lors_de_lannee_de_reporting_du_bilan"), l.get("mode_de_consolidation"), somme(l, "_p1"), somme(l, "_p2"), somme(l, "_p")])
    c.execute("CREATE TABLE t AS SELECT * REPLACE (TRY_CAST(scope_1_t AS DOUBLE) AS scope_1_t, TRY_CAST(scope_2_t AS DOUBLE) AS scope_2_t, TRY_CAST(total_t AS DOUBLE) AS total_t) FROM read_csv('/tmp/b.csv', header=true, all_varchar=true) WHERE length(numero) = 9")


def co_marches(c):
    """SECOP II (datos.gov.co, CC BY-SA 4.0) : contrats publics par fournisseur ayant un NIT. Représentants légaux non demandés."""
    c.execute("CREATE TABLE d (numero VARCHAR, contrats DOUBLE, valeur DOUBLE, dernier VARCHAR, acheteurs DOUBLE)"); n = 0
    while True:
        q = urllib.parse.urlencode({"$select": "documento_proveedor,count(id_contrato) as n,sum(valor_del_contrato) as v,max(fecha_de_firma) as d,count(distinct nit_entidad) as a", "$where": "tipodocproveedor='NIT'",
                                    "$group": "documento_proveedor", "$order": "documento_proveedor", "$limit": 50000, "$offset": n})
        r = json.loads(page("https://www.datos.gov.co/resource/jbjy-vk9h.json?" + q, 600)); n += len(r)
        c.executemany("INSERT INTO d VALUES (?, ?, ?, ?, ?)", [(re.sub(r"\D", "", x.get("documento_proveedor") or "")[:9], x.get("n"), x.get("v"), (x.get("d") or "")[:10], x.get("a")) for x in r] or [(None,) * 5])
        if len(r) < 50000:
            break
    c.execute("CREATE TABLE t AS SELECT numero, sum(contrats) contrats, sum(valeur) valeur_cop, max(dernier) dernier_contrat, max(acheteurs) acheteurs FROM d WHERE length(numero) = 9 GROUP BY 1")


def br_dettes(c):
    """PGFN, dette fiscale active de l'État (données ouvertes) : total par société, débiteur principal seulement. Les personnes physiques ne sont jamais rangées."""
    b = "https://dadosabertos.pgfn.gov.br/"; lire = lambda u: page(u).decode("latin-1")
    t = sorted(re.findall(r'href="(20\d\d_trimestre_\d\d)/"', lire(b)))[-1]
    z = [x for x in re.findall(r'href="([^"?]+[.]zip)"', lire(f"{b}{t}/"))]; print(t, z, flush=True)
    c.execute("CREATE TABLE d (numero VARCHAR, genre VARCHAR, inscriptions BIGINT, montant DOUBLE, ajuizado DOUBLE, premiere DATE, derniere DATE)")
    import shutil
    for x in z:
        telecharger(f"{b}{t}/{x}", "/tmp/z.zip"); genre = "FGTS" if "FGTS" in x.upper() else "fiscale" if "SIDA" in x.upper() or "NAO" in x.upper() else "sociale"
        with zipfile.ZipFile("/tmp/z.zip") as f:
            for m in f.namelist():
                with f.open(m) as a, open("/tmp/a.csv", "wb") as g:
                    shutil.copyfileobj(a, g)
                c.execute(f"""INSERT INTO d SELECT left(regexp_replace(CPF_CNPJ, '[^0-9]', '', 'g'), 8), '{genre}', count(*), sum(v), sum(v) FILTER (upper(INDICADOR_AJUIZADO) = 'SIM'), min(j), max(j)
                    FROM (SELECT *, TRY_CAST(CASE WHEN contains(VALOR_CONSOLIDADO, ',') THEN replace(replace(VALOR_CONSOLIDADO, '.', ''), ',', '.') ELSE VALOR_CONSOLIDADO END AS DOUBLE) v, TRY_CAST(try_strptime(DATA_INSCRICAO, '%d/%m/%Y') AS DATE) j
                        FROM read_csv('/tmp/a.csv', delim=';', header=true, all_varchar=true, encoding='latin-1', ignore_errors=true))
                    WHERE length(regexp_replace(CPF_CNPJ, '[^0-9]', '', 'g')) = 14 AND CPF_CNPJ NOT LIKE '%X%' AND upper(TIPO_PESSOA) LIKE '%JUR%' AND upper(TIPO_DEVEDOR) LIKE 'PRINCIPAL%' GROUP BY 1""")
        print(x, c.execute("SELECT count(*), sum(inscriptions) FROM d").fetchone(), flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT numero, '{t}' etat_au, sum(inscriptions) inscriptions, sum(montant) montant_brl, sum(ajuizado) en_justice_brl, sum(montant) FILTER (genre = 'fiscale') fiscale_brl, sum(montant) FILTER (genre = 'sociale') sociale_brl,
        sum(montant) FILTER (genre = 'FGTS') fgts_brl, min(premiere) premiere, max(derniere) derniere FROM d GROUP BY numero""")


def us_marches(c):
    """USAspending (domaine public) : montant des contrats fédéraux des douze derniers mois, par fournisseur ayant un numéro UEI. Un nom sans forme de société est écarté."""
    L, p = [], 1
    while True:
        rq = urllib.request.Request("https://api.usaspending.gov/api/v2/recipient/", headers={**UA, "Content-Type": "application/json"}, data=json.dumps({"order": "desc", "sort": "amount", "page": p, "limit": 1000, "award_type": "contracts"}).encode())
        for i in range(5):
            try:
                r = json.loads(urllib.request.urlopen(rq, timeout=180).read()); break
            except OSError:
                if i == 4:
                    raise
                time.sleep(15 * 2 ** i)
        L += [{"numero": x["uei"], "nom": x["name"], "niveau": x["recipient_level"], "contrats_12_mois_usd": x["amount"], "lien": "https://www.usaspending.gov/recipient/" + x["id"] + "/latest"} for x in r["results"] if x.get("uei")]
        if not r["page_metadata"]["hasNext"] or p > 1000:
            break
        p += 1; time.sleep(0.3)
    open("/tmp/a.json", "w").write("\n".join(json.dumps(x) for x in L))
    c.execute(f"CREATE TABLE t AS SELECT * FROM read_json('/tmp/a.json', format='newline_delimited') WHERE regexp_matches(upper(nom), '{FORME_US}')")


def sk_marches(c):
    """CRZ, registre central des contrats publics (Slovaquie) : contrats des douze derniers mois par société fournisseur. Texte, signataires et adresses non gardés."""
    import concurrent.futures, csv, datetime as D, io, xml.etree.ElementTree as ET
    def jour(d):
        try:
            z = zipfile.ZipFile(io.BytesIO(page(f"https://www.crz.gov.sk/export/{d}.zip")))
        except (urllib.error.HTTPError, zipfile.BadZipFile):
            return []
        R = []
        for m in z.namelist():
            b = re.sub(rb"[\x00-\x08\x0b\x0c\x0e-\x1f]|&#(x[0-8bcBCefEF]|x1[0-9a-fA-F]|[0-8]|1[124-9]|2\d|3[01]);", b"", z.read(m))
            try:
                r = ET.fromstring(b)
            except ET.ParseError as e:
                print(d, "jour illisible, code", e.code, flush=True); continue
            R += [[re.sub(r"\D", "", x.findtext(k) or "") for k in ("ico", "ico1")] + [x.findtext(k) or "" for k in ("suma_spolu", "suma_zmluva", "datum_zverejnene", "ID")] for x in r]
        return R
    h = D.date.today(); J = [str(h - D.timedelta(i)) for i in range(1, 366)]
    with open("/tmp/b.csv", "w", newline="") as g, concurrent.futures.ThreadPoolExecutor(3) as x:
        w = csv.writer(g, quoting=csv.QUOTE_ALL); w.writerow("ico ico1 total contrat le ref".split()); n = 0
        for r in x.map(jour, J):
            w.writerows(r); n += bool(r)
    print("jours lus", n, flush=True)
    c.execute("CREATE TABLE s AS SELECT * FROM read_csv('/tmp/b.csv', header=true, all_varchar=true)")
    a, b, t = c.execute("SELECT count(DISTINCT ico), count(DISTINCT ico1), count(*) FROM s").fetchone(); print("numéros distincts : ico", a, "ico1", b, "contrats", t, flush=True)
    f, o = ("ico", "ico1") if a > b else ("ico1", "ico")    # les acheteurs publics sont bien moins nombreux que les fournisseurs
    v = "CASE WHEN coalesce(TRY_CAST(total AS DOUBLE), 0) > 0 THEN TRY_CAST(total AS DOUBLE) ELSE TRY_CAST(contrat AS DOUBLE) END"
    c.execute(f"""CREATE TABLE t AS SELECT {f} numero, count(*) contrats_12_mois, sum(v) FILTER (v BETWEEN 0 AND 1e10) valeur_eur, count(DISTINCT {o}) acheteurs, max(le[1:10]) dernier_contrat
        FROM (SELECT *, {v} v FROM s QUALIFY row_number() OVER (PARTITION BY ref ORDER BY le DESC) = 1) WHERE length({f}) = 8 GROUP BY 1""")


def br_sanctions(c):
    """Portail de la transparence (Brésil) : sociétés exclues des marchés publics (CEIS) ou punies pour corruption (CNEP). Personnes physiques jamais lues."""
    import datetime as D
    n = 0
    for reg in ("ceis", "cnep"):
        for i in range(1, 12):
            d = (D.date.today() - D.timedelta(i)).strftime("%Y%m%d")
            try:
                extraire(f"https://portaldatransparencia.gov.br/download-de-dados/{reg}/{d}", r"(?i)[.]csv$", "/tmp/a.csv"); break
            except (urllib.error.HTTPError, zipfile.BadZipFile):
                continue
        else:
            raise RuntimeError(reg + " introuvable")
        lire_csv(c, "s", "/tmp/a.csv", delim=";", quote='"', escape='"')
        k = colonnes(c, "s"); q = lambda m: next((f'"{x}"' for x in k if re.search(m, x.upper())), "NULL::VARCHAR")
        c.execute(("INSERT INTO t " if n else "CREATE TABLE t AS ") + f"""SELECT left(regexp_replace({q('CPF OU CNPJ|CNPJ OU CPF')}, '[^0-9]', '', 'g'), 8) numero, '{reg.upper()}' registre, {q('CATEGORIA')} sanction, {q('DATA IN.CIO')} debut, {q('DATA FINAL')} fin,
            {q('^.RG.O SANC|^ORGAO SANC|SANCIONADOR')} autorite, {q('VALOR DA MULTA')} amende FROM s WHERE length(regexp_replace({q('CPF OU CNPJ|CNPJ OU CPF')}, '[^0-9]', '', 'g')) = 14 AND {q('TIPO DE PESSOA')} LIKE 'J%'"""); n += 1


def ocds(c, depart, numero):
    """Marchés attribués, format OCDS : une ligne par marché et fournisseur. Ni nom, ni contact, ni adresse gardés."""
    import csv
    u, n, vus = depart, 0, 0
    with open("/tmp/b.csv", "a", newline="") as g:
        w = csv.writer(g, quoting=csv.QUOTE_ALL)
        while u and n < 6000:
            d = json.loads(page(u)); n += 1; vus += len(d["releases"])
            for r in d["releases"]:
                P = {p.get("id"): p for p in r.get("parties", [])}; sf = [numero(p) for p in P.values() if "supplier" in p.get("roles", [])]
                sf = {x for x in sf if x}; k = r.get("contracts") or r.get("awards") or []
                v = [float(x["value"]["amount"]) for x in k if isinstance(x.get("value"), dict) and x["value"].get("amount")]
                a = next((p.get("id") for p in P.values() if "buyer" in p.get("roles", []) or "procuringEntity" in p.get("roles", [])), "")
                for x in sf:
                    w.writerow([x, r.get("ocid"), (r.get("date") or "")[:10], sum(v) if len(sf) == 1 and v else "", a, len(sf)])
            x = d.get("links", {}).get("next"); u = x if x != u and d["releases"] else None
            time.sleep(0.4)
    print(depart.split("/")[2], n, "pages", vus, "avis", flush=True)


def marches_groupes(c, devise):
    c.execute(f"""CREATE TABLE t AS SELECT numero, count(*) marches_12_mois, sum(TRY_CAST(v AS DOUBLE)) FILTER (TRY_CAST(v AS DOUBLE) BETWEEN 0 AND 5e9) valeur_{devise}, count(DISTINCT acheteur) acheteurs, max(le) dernier_marche
        FROM (SELECT * FROM read_csv('/tmp/b.csv', header=false, all_varchar=true, names=['numero', 'ocid', 'le', 'v', 'acheteur', 'fournisseurs']) QUALIFY row_number() OVER (PARTITION BY numero, ocid ORDER BY le DESC) = 1) GROUP BY 1""")


def gb_marches(c):
    """Contracts Finder et Find a Tender (Open Government Licence) : marchés gagnés sur douze mois, sociétés identifiées par leur numéro Companies House."""
    import datetime as D
    a, b = D.date.today() - D.timedelta(365), D.date.today()
    def num(p):
        i = p.get("identifier") or {}; x = re.sub(r"\s", "", str(i.get("id") or "")).upper()
        return x.zfill(8) if i.get("scheme") == "GB-COH" and re.fullmatch(r"\d{6,8}|[A-Z]{2}\d{6}", x) else None
    ocds(c, f"https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?limit=100&stages=award&publishedFrom={a}T00:00:00Z&publishedTo={b}T00:00:00Z", num)
    ocds(c, f"https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?limit=100&stages=award&updatedFrom={a}T00:00:00&updatedTo={b}T00:00:00", num)
    marches_groupes(c, "gbp")


def au_marches(c):
    """AusTender (CC BY 3.0 AU) : contrats fédéraux publiés sur douze mois, par numéro ABN dont la clé est vérifiée."""
    import datetime as D
    P = (10, 1, 3, 5, 7, 9, 11, 13, 15, 17, 19)
    def num(p):
        x = next((re.sub(r"\D", "", str(i.get("id") or "")) for i in p.get("additionalIdentifiers") or [] if i.get("scheme") == "AU-ABN"), "")
        return x if len(x) == 11 and (sum(int(e) * k for e, k in zip(x, P)) - 10) % 89 == 0 else None
    h = D.date.today()
    for i in range(12, 0, -1):    # mois par mois
        ocds(c, f"https://api.tenders.gov.au/ocds/findByDates/contractPublished/{h - D.timedelta(30 * i)}T00:00:00Z/{h - D.timedelta(30 * (i - 1))}T00:00:00Z", num)
    marches_groupes(c, "aud")


def pl_impots(c):
    """Ministère des Finances de Pologne : recettes, résultat fiscal et impôt des sociétés de plus de 50 millions d'euros et des groupes fiscaux, depuis 2012."""
    import xlrd, openpyxl, io
    B, vus, pages, A = "https://www.gov.pl", set(), ["/web/finanse/indywidualne-dane-podatnikow-cit"], {}
    while pages and len(vus) < 25:
        u = pages.pop(0)
        if u in vus:
            continue
        vus.add(u); m = page(B + u).decode("utf-8", "replace")
        for a, b in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', m[m.find("<main"):m.find("</main")], re.S):
            if a.startswith("/web/finanse/") and re.search(r"cit|20\d\d", a, re.I) and not re.search("jst|uslugi", a):
                pages.append(a)
            f = re.search(r"(20\d\d)-(pgk|pod|nier)-(20[\d-]+)", b)
            if "/attachment/" in a and f:
                k = (f[1], f[2]); d = [int(y) for y in re.findall(r"\d+", f[3])]
                if k not in A or d > A[k][0]:
                    A[k] = (d, a)    # la dernière édition de chaque année
    print("fichiers :", sorted(A), flush=True)
    c.execute("CREATE TABLE d (nip VARCHAR, nom VARCHAR, annee INT, liste VARCHAR, recettes DOUBLE, couts DOUBLE, benefice DOUBLE, perte DOUBLE, impot DOUBLE)"); montre = set()
    for (an, liste), (_, a) in sorted(A.items()):
        x = page(B + a)
        L = [[y.value for y in r] for w in [xlrd.open_workbook(file_contents=x).sheet_by_index(0)] for r in w.get_rows()] if x[:2] != b"PK" else [list(r) for r in openpyxl.load_workbook(io.BytesIO(x), read_only=True).worksheets[0].iter_rows(values_only=True)]
        e = next((i for i, r in enumerate(L[:40]) if any("NIP" in str(y).upper() for y in r)), None)
        if e is None:
            print(an, liste, "en-tête introuvable", flush=True); continue
        h = [re.sub(r"\s+", " ", " ".join(str(L[i][j]) for i in range(e, min(e + 1, len(L))) if L[i][j])).lower() for j in range(len(L[e]))]
        if tuple(h) not in montre:
            montre.add(tuple(h)); print(an, liste, "colonnes :", h, flush=True)
        q = lambda m, h=h: next((j for j, y in enumerate(h) if re.search(m, y)), None)
        K = [q(m) for m in (r"^nip|\bnip\b|numer identyfikacji", "przych", "koszt", r"doch[oó]d", "strat", "podatek nale|należn")]
        # Chaque montant tient sur plusieurs colonnes : la ligne suivante dit laquelle est le total
        sous = [str(y or "").lower().strip() for y in L[e + 1]]; fins = [j for j, y in enumerate(h) if y] + [len(h)]
        if tuple(sous) not in montre:
            montre.add(tuple(sous)); print(an, liste, "sous-colonnes :", [re.sub(r"\s+", " ", y)[:60] for y in sous], [re.sub("[0-9]", "9", str(y))[:22] if j != 1 else "nom" for j, y in enumerate(L[e + 4])] if len(L) > e + 4 else "", flush=True)
        for n, k0 in enumerate(K):
            if n and k0 is not None:
                f = next(x for x in fins if x > k0); K[n] = next((j for j in range(k0, f) if re.search("suma|łącz|razem|ogół|kwota", sous[j])), k0)
        nom = q("nazwa")
        def nb(y):
            try:
                return float(re.sub(r"[\s\u00a0]", "", str(y)).replace(",", ".")) if y not in (None, "") else None
            except ValueError:
                return None
        R = [(re.sub(r"\D", "", str(int(r[K[0]]) if isinstance(r[K[0]], float) else r[K[0]] or "")).zfill(10), str(r[nom]), int(an), liste, *(nb(r[k]) if k is not None else None for k in K[1:])) for r in L[e + 1:]]
        R = [r for r in R if len(r[0]) == 10 and r[0] != "0" * 10]
        c.executemany("INSERT INTO d VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?)", R); print(an, liste, len(R), "sociétés", flush=True)
    # Notre base polonaise n'a pas le numéro NIP : relié seulement si le nom légal complet, forme comprise, est identique et unique des deux côtés
    s3 = r2(); s3.download_file(SEAU, f"{RACINE}pl/entreprises.parquet", "/tmp/b0.parquet")
    n = lambda x: f"""regexp_replace(replace(replace(replace(replace(regexp_replace(strip_accents(upper({x})), '\\s+', ' ', 'g'), 'Ł', 'L'), 'SP. Z O.O.', 'SPOLKA Z OGRANICZONA ODPOWIEDZIALNOSCIA'), 'SP. Z O. O.', 'SPOLKA Z OGRANICZONA ODPOWIEDZIALNOSCIA'), 'S.A.', 'SPOLKA AKCYJNA'), '[^0-9A-Z]', '', 'g')"""
    c.execute(f"CREATE TABLE bn AS SELECT {n('nom')} x, any_value(CAST(numero AS VARCHAR)) numero_fiche FROM '/tmp/b0.parquet' GROUP BY 1 HAVING count(*) = 1 AND length(x) > 6")
    c.execute(f"CREATE TABLE dn AS SELECT x, any_value(nip) nip FROM (SELECT DISTINCT nip, {n('nom')} x FROM d) GROUP BY 1 HAVING count(DISTINCT nip) = 1")
    c.execute("CREATE TABLE l AS SELECT nip, any_value(numero_fiche) numero_fiche FROM dn JOIN bn USING (x) GROUP BY 1 HAVING count(DISTINCT numero_fiche) = 1")
    print("base :", c.execute("SELECT count(*), count(DISTINCT source), any_value(regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g')) FROM '/tmp/b0.parquet'").fetchone(), "; NIP reliés :", c.execute("SELECT count(*), count(DISTINCT numero_fiche) FROM l").fetchone(), flush=True)
    c.execute("CREATE TABLE t AS SELECT d.nip numero, l.numero_fiche, d.* EXCLUDE (nip) FROM d LEFT JOIN l USING (nip)")


def base(c, f):
    cols = {x[0] for x in c.execute(f"DESCRIBE SELECT * FROM '{f}'").fetchall()}
    ind = "coalesce(TRY_CAST(individuelle AS BOOLEAN), false)" if "individuelle" in cols else "false"
    cle = norm("numero")
    c.execute(f"""CREATE OR REPLACE TABLE b AS SELECT {cle} k, any_value(CAST(numero AS VARCHAR)) numero, any_value({"statut" if "statut" in cols else "'actif'"}) statut, bool_or({ind}) ind
        FROM '{f}' WHERE numero IS NOT NULL GROUP BY 1 HAVING count(DISTINCT numero) = 1""")


# Registre mondial des marchés publics (data.open-contracting.org) : publications dont la licence permet la réutilisation, et forme du numéro d'une société (les particuliers sont écartés dès la lecture)
OCDS = {"br": (157, "CC BY 4.0", r"[0-9]{14}"), "bg": (162, "CC0", r"[0-9]{9}([0-9]{4})?"), "cl": (144, "CC0", r"[5-9][0-9]{7}[0-9K]"), "ec": (110, "CC BY 3.0 EC", r"[0-9]{2}[69][0-9]{7}001"),
        "gr": (161, "CC BY 4.0", r"(EL)?(09|8[0-9]|9[4-9])[0-9]{7}"), "it": (117, "CC BY 4.0", r"(IT)?[0-9]{11}"), "md": (34, "ouverte, à confirmer", r"1[0-9]{12}"), "py": (63, "CC BY 4.0", r"80[0-9]{6}-?[0-9]"), "pe": (135, "CC BY 4.0", r"20[0-9]{9}"),
        "hn": (122, "CC BY 4.0", r"[0-9]{14}"), "uy": (43, "données ouvertes Uruguay", r"R?2[0-9]{11}"), "zm": (3, "CC BY 4.0", r"[0-9]{5,12}")}


def marches_monde(c, cc):
    """Marchés publics gagnés depuis deux ans, par société, par an et par monnaie. Ni nom, ni contact, ni adresse gardés."""
    import collections, csv, datetime as D, gzip
    details = collections.Counter(); pub, licence, forme = OCDS[cc]; n = gardes = ecartes = 0
    with open("/tmp/b.csv", "w", newline="") as g:
        w = csv.writer(g, quoting=csv.QUOTE_ALL)
        for an in range(D.date.today().year - 2, D.date.today().year + 1):
            try:
                telecharger(f"https://data.open-contracting.org/en/publication/{pub}/download?name={an}.jsonl.gz", "/tmp/o.gz")
            except urllib.error.HTTPError as e:
                if e.code != 404:
                    raise
                print(an, "pas de fichier", flush=True); continue
            with gzip.open("/tmp/o.gz", "rt", encoding="utf-8") as f:
                for l in f:
                    r = json.loads(l); r = r.get("compiledRelease") or r; n += 1
                    ids = {}
                    for p in r.get("parties") or []:
                        for i in [p.get("identifier") or {}, *(p.get("additionalIdentifiers") or []), {"id": p.get("id")}]:
                            x = re.sub(r"[^0-9A-Z-]", "", str(i.get("id") or "").upper()); x = re.sub(r"^[A-Z]{2}-[A-Z]+-", "", x); x = re.sub(r"(?<=[0-9]{13})-[0-9]+$", "", x) if cc == "ec" else x
                            x = x if re.fullmatch(forme, x) else x.replace("-", "")
                            if re.fullmatch(forme, x) and "PERSON" not in str(i.get("scheme")):
                                ids[p.get("id")] = re.sub("^(EL|IT|R)", "", x) if cc in ("gr", "it", "uy") else x[:8] if cc == "py" else x; break    # Paraguay : notre base n'a pas le chiffre de contrôle
                    a = (r.get("buyer") or {}).get("id") or ((r.get("tender") or {}).get("procuringEntity") or {}).get("id") or ""
                    for z in ("contracts", "awards"):    # l'Équateur laisse parfois une entrée vide dans la liste
                        r[z] = [x for x in r.get(z) or [] if isinstance(x, dict)]
                    k = {}    # certains pays ne donnent le montant que sur le contrat
                    for x in r.get("contracts") or []:
                        if isinstance(x.get("value"), dict) and x["value"].get("amount") is not None:
                            k.setdefault(str(x.get("awardID")), []).append(x["value"])
                    for x in r.get("awards") or []:
                        if cc == "md" and x.get("statusDetails"):    # Moldavie : la décision est dans statusDetails, « status » reste en attente
                            details[x["statusDetails"]] += 1; x["status"] = "active" if x["statusDetails"] == "active" else "pending"
                        if str(x.get("status") or "").lower() in ("cancelled", "unsuccessful", "pending"):
                            continue
                        S = {y.get("id") for y in x.get("suppliers") or []}; v = x["value"] if isinstance(x.get("value"), dict) else {}; q = k.get(str(x.get("id"))) or ([y for z in k.values() for y in z] if len(r["awards"]) == 1 else None)
                        if v.get("amount") is None and q and len({y.get("currency") for y in q}) == 1:
                            v = {"amount": sum(float(y["amount"]) for y in q), "currency": q[0].get("currency")}
                        for y in S:
                            if y not in ids:
                                ecartes += 1; continue
                            gardes += 1; w.writerow([ids[y], r.get("ocid"), x.get("id"), str(x.get("date") or r.get("date") or "")[:10], v.get("amount") if len(S) == 1 else "", v.get("currency") or "", a])
            os.remove("/tmp/o.gz"); print(an, "procédures", n, ": lots gardés", gardes, ", écartés (particulier ou sans numéro)", ecartes, dict(details), flush=True)
    num = "left(numero, 8)" if cc == "br" else "numero"
    c.execute(f"""CREATE TABLE t AS SELECT {num} numero, year(TRY_CAST(le AS DATE)) annee, nullif(devise, '') devise, count(DISTINCT ocid) marches, sum(x) FILTER (x > 0 AND x < 1e13) valeur, count(DISTINCT acheteur) acheteurs, max(TRY_CAST(le AS DATE)) dernier, coalesce(bool_or(x > 200 * haut OR x > 1000 * haut99), false) suspect, '{licence}' licence
        FROM (SELECT *, quantile_cont(x, 0.999) OVER (PARTITION BY devise) haut, quantile_cont(x, 0.99) OVER (PARTITION BY devise) haut99 FROM (SELECT DISTINCT * EXCLUDE (v), TRY_CAST(v AS DOUBLE) x FROM read_csv('/tmp/b.csv', header=false, all_varchar=true, names=['numero', 'ocid', 'lot', 'le', 'v', 'devise', 'acheteur'])))
        WHERE TRY_CAST(le AS DATE) BETWEEN DATE '2000-01-01' AND current_date GROUP BY ALL""")
    print("montants :", c.execute("SELECT annee, devise, count(*), median(valeur), max(valeur) FROM t WHERE NOT suspect GROUP BY 1, 2 ORDER BY 3 DESC LIMIT 6").fetchall(), "; suspects :", c.execute("SELECT count(*) FROM t WHERE suspect").fetchone()[0], flush=True)


for _cc in OCDS:
    globals()[f"{_cc}_marches"] = (lambda x: lambda c: marches_monde(c, x))(_cc)


SANS_LIEN = {"pl-impots", "gr-marches"}    # Grèce : numéro fiscal, notre base n'a que le numéro GEMI
SANS_BASE = {"monde", "us", "ca"}    # numéro d’une autre famille que nos fiches : rangé tel quel

GARDER_TOUT = {"ru": ("numero",), "nz": ("numero", "numero_registre")}    # tout est gardé, avec le numéro de notre fiche quand elle existe (dissoutes, associations hors registre)


def finir(c, jeu):
    s3, cc = r2(), jeu.split("-")[0]
    un = lambda q: c.execute(q).fetchone()
    st = {"jeu": jeu, "lu_le": time.strftime("%Y-%m-%d"), "lignes_lues": un("SELECT count(*) FROM t")[0], "numeros_lus": un("SELECT count(DISTINCT numero) FROM t")[0]}
    if cc in SANS_BASE or jeu in SANS_LIEN:
        c.execute("CREATE TABLE f AS SELECT * FROM t WHERE numero IS NOT NULL")
    elif cc in GARDER_TOUT:
        s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet"); base(c, "/tmp/b.parquet")
        c.execute("CREATE TABLE l (numero VARCHAR, numero_fiche VARCHAR, ind BOOLEAN)")
        for x in GARDER_TOUT[cc]:
            c.execute(f"""INSERT INTO l SELECT t.numero, min(b.numero), bool_or(b.ind) FROM t JOIN b ON b.k = {norm('t.' + x)} WHERE t.numero NOT IN (SELECT numero FROM l) GROUP BY 1 HAVING count(DISTINCT b.numero) = 1""")
            print("reliées après", x, ":", un("SELECT count(*) FROM l")[0], flush=True)
        c.execute("CREATE TABLE f AS SELECT t.*, l.numero_fiche FROM t LEFT JOIN l USING (numero) WHERE t.numero IS NOT NULL AND NOT coalesce(l.ind, false)")
        st["reliees_a_une_fiche"] = un("SELECT count(DISTINCT numero) FROM f WHERE numero_fiche IS NOT NULL")[0]
        st["longueurs_de_numeros"] = c.execute("SELECT length(numero), count(*) FROM b GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall()
    else:
        s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/b.parquet"); base(c, "/tmp/b.parquet")
        c.execute(f"""CREATE TABLE f AS SELECT '{cc}:' || b.numero AS id, b.numero, t.* EXCLUDE (numero) FROM t JOIN b ON b.k = {norm('t.numero')} WHERE NOT b.ind""")
        st["individuelles_ecartees"] = un(f"SELECT count(DISTINCT b.numero) FROM t JOIN b ON b.k = {norm('t.numero')} WHERE b.ind")[0]
        st["sans_fiche"] = un(f"SELECT count(DISTINCT t.numero) FROM t WHERE NOT EXISTS (SELECT 1 FROM b WHERE b.k = {norm('t.numero')})")[0]
        st["actives_dans_la_base"] = un("SELECT count(*) FROM b WHERE statut = 'actif' AND NOT ind")[0]
    st["lignes"], st["societes"] = un("SELECT count(*), count(DISTINCT numero) FROM f")
    st["remplissage"] = {x: un(f'SELECT count("{x}") FROM f')[0] for x in colonnes(c, "f")}
    print(json.dumps(st, ensure_ascii=False, indent=1), flush=True)
    try:
        avant = json.loads(s3.get_object(Bucket=SEAU, Key=f"{RACINE}{cc}/complements/{jeu}_stats.json")["Body"].read())["lignes"]
    except s3.exceptions.NoSuchKey:
        avant = 0
    if not st["lignes"] or st["lignes"] < 0.7 * avant or (cc not in SANS_BASE and jeu not in SANS_LIEN and st["societes"] < 0.3 * st["numeros_lus"]):
        if cc not in SANS_BASE and jeu not in SANS_LIEN:
            print("longueurs, base :", c.execute("SELECT length(k), count(*) FROM b GROUP BY 1 ORDER BY 2 DESC LIMIT 6").fetchall(), "; fichier :", c.execute(f"SELECT length({norm('numero')}), count(DISTINCT numero) FROM t GROUP BY 1 ORDER BY 2 DESC LIMIT 6").fetchall(), "; colonnes de la base :", colonnes(c, "SELECT * FROM '/tmp/b.parquet'"), flush=True)
        raise RuntimeError(f"{jeu} : {st['societes']} sociétés reliées sur {st['numeros_lus']} ; rien n'est écrit")
    c.execute("COPY (SELECT * FROM f ORDER BY numero) TO '/tmp/f.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/f.parquet", SEAU, f"{RACINE}{cc}/complements/{jeu}.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}{cc}/complements/{jeu}_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print(f"écrit : {cc}/complements/{jeu}.parquet, {os.path.getsize('/tmp/f.parquet') / 1e6:.1f} Mo", flush=True)


if __name__ == "__main__":
    con = duckdb.connect("/tmp/complements.duckdb")
    con.execute("SET memory_limit='11GB'; SET preserve_insertion_order=false")
    globals()[sys.argv[1].replace("-", "_")](con)
    finir(con, sys.argv[1])

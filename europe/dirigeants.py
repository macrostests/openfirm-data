"""OpenFirm Europe — dirigeants et associés publiés par les registres (28.12.2026).

Seulement les pays dont la loi a été lue et le permet. Sortie privée dans R2 : _state/europe/<cc>/dirigeants.parquet et
dirigeants_stats.json (jamais servis par le Worker). Le journal (dépôt public) ne montre que des totaux et des libellés de fonction.
Gardé : nom, fonction, date d'entrée. Jamais lu ni gardé : numéro personnel (même masqué), naissance, tranche d'âge, adresse, contact.
Écartés : mineurs quand le registre permet de les voir, entreprises individuelles (la fiche est déjà une personne).
Deux personnes du même nom ne sont pas rapprochées.
Usage : python europe/dirigeants.py ee|br|cz|co|us-ny|us-ct|ar|ec|tw|gb|us-pa
"""
import base64, json, os, re, shutil, subprocess, sys, time, urllib.error, urllib.request, zipfile
import duckdb
from comptes import RACINE, SEAU, UA, r2, telecharger


def erreur_sans_donnees(genre, e, trace):
    """Le message d'une erreur de lecture peut citer une ligne du fichier, donc un nom : le journal public n'en montre que le type et l'endroit."""
    import traceback
    for x in traceback.extract_tb(trace):
        print(f"  {os.path.basename(x.filename)}:{x.lineno} {x.name}", file=sys.stderr)
    # Nos propres messages (RuntimeError) ne contiennent que des totaux
    print(f"{genre.__name__}{' : ' + str(e) if genre is RuntimeError else ''}", file=sys.stderr, flush=True)


sys.excepthook = erreur_sans_donnees
# Dans un nom de personne : quatre chiffres de suite, une date ou une adresse de courriel ne sont pas un nom
SUSPECT = "[0-9]{4}|[0-9]{1,2}[./-][0-9]{1,2}[./-][0-9]{2}|@"
COLONNES = "id, pays, numero, type, nom, numero_lie, role_brut, depuis, source, licence"


def estonie(c):
    """RIK, personnes inscrites sur la carte du registre (CC BY 4.0). Les associés et les bénéficiaires ne sont pas pris."""
    import ijson, csv
    telecharger("https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__kaardile_kantud_isikud.json.zip", "/tmp/ee.zip")
    champs, types, n = {}, {}, 0
    with zipfile.ZipFile("/tmp/ee.zip") as z, open("/tmp/ee.csv", "w", newline="", encoding="utf-8") as s:
        w = csv.writer(s, quoting=csv.QUOTE_ALL)
        with z.open([x for x in z.namelist() if x.endswith(".json")][0]) as f:
            for e in ijson.items(f, "item"):
                for p in e.get("kaardile_kantud_isikud") or []:
                    n += 1
                    for k in p:
                        champs[k] = champs.get(k, 0) + 1
                    types[p.get("isiku_tyyp")] = types.get(p.get("isiku_tyyp"), 0) + 1
                    if p.get("lopp_kpv"):
                        continue
                    soc = p.get("isiku_tyyp") == "J"
                    nom = " ".join(" ".join(x.split()) for x in ((None if soc else p.get("eesnimi")), p.get("nimi_arinimi")) if x and x.strip())
                    w.writerow([e.get("ariregistri_kood"), "societe" if soc else "personne", nom,
                                p.get("isikukood_registrikood") if soc else None, p.get("isiku_roll_tekstina"), p.get("algus_kpv")])
    print(f"{n} inscriptions ; types {types} ; champs {sorted(champs)}", flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'ee' pays, a numero, b AS type, d nom, nullif(e, '') numero_lie, g role_brut,
        coalesce(TRY_CAST(try_strptime(h, '%d.%m.%Y') AS DATE), TRY_CAST(h AS DATE)) depuis,
        'e-Äriregister (RIK), personnes inscrites' AS source, 'CC BY 4.0' licence
        FROM read_csv('/tmp/ee.csv', header=false, auto_detect=false, delim=',', quote='"', escape='"', columns={'a':'VARCHAR','b':'VARCHAR','d':'VARCHAR','e':'VARCHAR','g':'VARCHAR','h':'VARCHAR'})""")


def bresil(c):
    """Receita Federal, fichiers Socios du CNPJ. Le numéro masqué, la tranche d'âge et le représentant légal ne sont pas gardés."""
    base = "https://arquivos.receitafederal.gov.br/public.php/webdav/"
    h = {**UA, "Authorization": "Basic " + base64.b64encode(b"YggdBLfdninEJX9:").decode()}   # jeton public du partage officiel
    a, m = time.gmtime()[:2]
    for _ in range(4):
        mois = f"{a}-{m:02d}"
        try:
            urllib.request.urlopen(urllib.request.Request(f"{base}{mois}/Socios0.zip", headers=h, method="HEAD"), timeout=60); break
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise
            a, m = (a, m - 1) if m > 1 else (a - 1, 12)
    else:
        raise RuntimeError("aucun mois trouvé")
    print("mois :", mois, flush=True)

    def fichier(nom):
        z, s = "/tmp/" + nom, "/tmp/" + nom.replace(".zip", ".csv")
        for essai in range(10):
            deja = os.path.getsize(z) if os.path.exists(z) else 0
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{base}{mois}/{nom}", headers={**h, "Range": f"bytes={deja}-"}), timeout=600) as r, \
                        open(z, "ab" if r.status == 206 else "wb") as f:
                    while b := r.read(1 << 22):
                        f.write(b)
                if zipfile.is_zipfile(z):
                    break
            except urllib.error.HTTPError as e:
                if e.code == 416 and zipfile.is_zipfile(z):
                    break
                print(f"{nom} : {e.code}, reprise", flush=True)
            except OSError as e:
                print(f"{nom} : {type(e).__name__}, reprise", flush=True)
            time.sleep(5)
        else:
            raise RuntimeError(f"{nom} : téléchargement incomplet")
        subprocess.run(f"set -o pipefail; unzip -p {z} | (iconv -f CP1252 -t UTF-8 -c || true) > {s}", shell=True, executable="/bin/bash", check=True)
        os.remove(z)
        return s

    lire = lambda s: f"read_csv('{s}', delim=';', header=false, quote='\"', all_varchar=true, ignore_errors=true)"
    c.execute(f"CREATE TABLE q AS SELECT column0 code, column1 libelle FROM {lire(fichier('Qualificacoes.zip'))}")
    c.execute("CREATE TABLE s (numero VARCHAR, genre VARCHAR, nom VARCHAR, lie VARCHAR, code VARCHAR, depuis VARCHAR)")
    mineurs = 0
    for i in range(10):
        s = fichier(f"Socios{i}.zip")
        cols = [x[0] for x in c.execute(f"DESCRIBE SELECT * FROM {lire(s)}").fetchall()]
        if len(cols) != 11:
            raise RuntimeError(f"Socios{i} : {len(cols)} colonnes au lieu de 11")
        k = lambda j: cols[j]
        # Tranche d'âge 1 et 2 : moins de 21 ans, écartés
        mineurs += c.execute(f"SELECT count(*) FROM {lire(s)} WHERE {k(10)} IN ('1','2')").fetchone()[0]
        c.execute(f"""INSERT INTO s SELECT {k(0)}, {k(1)}, {k(2)}, CASE WHEN {k(1)} = '1' THEN {k(3)} END, {k(4)}, {k(5)}
            FROM {lire(s)} WHERE {k(10)} IS NULL OR {k(10)} NOT IN ('1','2')""")
        os.remove(s)
        print(f"lot {i} : {c.execute('SELECT count(*) FROM s').fetchone()[0]} lignes", flush=True)
    print("moins de 21 ans écartés :", mineurs, "; genres :", c.execute("SELECT genre, count(*) FROM s GROUP BY 1 ORDER BY 1").fetchall(), flush=True)
    # Un entrepreneur individuel associé d'une société porte souvent son numéro fiscal personnel (11 chiffres) dans son nom : retiré
    print("noms avec un numéro à 11 chiffres :", c.execute("SELECT genre, count(*) FROM s WHERE regexp_matches(nom, '(^|[^0-9])[0-9]{3}[.]?[0-9]{3}[.]?[0-9]{3}[-]?[0-9]{2}($|[^0-9])') GROUP BY 1").fetchall(), flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT 'br' pays, numero, CASE WHEN genre = '1' THEN 'societe' ELSE 'personne' END AS type,
        trim(regexp_replace(nom, '(^|[^0-9])[0-9]{{3}}[.]?[0-9]{{3}}[.]?[0-9]{{3}}[-]?[0-9]{{2}}($|[^0-9])', ' ', 'g')) nom, lie numero_lie, coalesce(q.libelle, 'código ' || s.code) role_brut,
        TRY_CAST(try_strptime(depuis, '%Y%m%d') AS DATE) depuis,
        'Receita Federal do Brasil (dados abertos CNPJ, {mois})' AS source, 'ODbL (dados.gov.br)' licence
        FROM s LEFT JOIN q ON TRY_CAST(q.code AS INT) = TRY_CAST(s.code AS INT)""")


def socrata(c, domaine, ident, colonnes, table="s", ou=None):
    """Export d'un jeu Socrata : seulement les colonnes demandées (jamais une adresse ni un numéro personnel)."""
    import urllib.parse
    q = {"$select": ",".join(colonnes), "$limit": "50000000"} | ({"$where": ou} if ou else {})
    telecharger(f"https://{domaine}/resource/{ident}.csv?" + urllib.parse.urlencode(q), "/tmp/s.csv")
    lignes = ", ".join(f"'{x}': 'VARCHAR'" for x in colonnes)
    c.execute(f"""CREATE TABLE {table} AS SELECT * FROM read_csv('/tmp/s.csv', header=true, auto_detect=false, delim=',', quote='"', escape='"',
        columns={{{lignes}}}, max_line_size=10000000)""")
    os.remove("/tmp/s.csv")
    n = c.execute(f"SELECT count(*) FROM {table}").fetchone()[0]
    print(f"{ident} : {n} lignes", flush=True)
    if n >= 50000000:
        raise RuntimeError("limite de lignes atteinte")


def new_york(c):
    """Department of State, sociétés actives : le jeu ne nomme que le directeur général (chairman_name)."""
    socrata(c, "data.ny.gov", "n9v6-gdp6", ["dos_id", "chairman_name"], ou="chairman_name IS NOT NULL")
    c.execute("""CREATE TABLE t AS SELECT 'us-ny' pays, dos_id numero, 'personne' AS type, trim(chairman_name) nom, NULL::VARCHAR numero_lie,
        'Chief Executive Officer' role_brut, NULL::DATE depuis, 'New York Department of State (Active Corporations, data.ny.gov)' AS source,
        'données publiques de l''État de New York' licence FROM s""")


def connecticut(c):
    """Secretary of the State, table Principals (domaine public) : l'adresse du domicile y figure, elle n'est pas demandée."""
    socrata(c, "data.ct.gov", "ka36-64k6", ["business_id", "name__c", "firstname", "middlename", "lastname", "suffix", "designation"])
    socrata(c, "data.ct.gov", "n7gp-d28j", ["id", "accountnumber"], "m")
    print("lignes sans société :", c.execute("SELECT count(*) FROM s ANTI JOIN m ON m.id = s.business_id").fetchone()[0], flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'us-ct' pays, m.accountnumber numero, CASE WHEN coalesce(lastname, '') = '' THEN 'societe' ELSE 'personne' END AS type,
        CASE WHEN coalesce(lastname, '') = '' THEN trim(name__c) ELSE concat_ws(' ', nullif(trim(firstname), ''), nullif(trim(middlename), ''),
            trim(lastname), nullif(trim(suffix), '')) END nom, NULL::VARCHAR numero_lie, designation role_brut, NULL::DATE depuis,
        'Connecticut Secretary of the State (Business Registry, Principals, data.ct.gov)' AS source, 'domaine public' licence
        FROM s JOIN m ON m.id = s.business_id""")


def pennsylvanie(c):
    """Department of State (US Government Works) : une ligne par personne liée à l'entreprise. Les noms fictifs sont souvent des indépendants : écartés."""
    socrata(c, "data.pa.gov", "xvd7-5r2c", ["filing_number", "typeofbusinessregistration", "party_type", "first_name", "middle_name", "last_name"])
    print("rôles :", c.execute("SELECT party_type, count(*) FROM s GROUP BY 1 ORDER BY 2 DESC LIMIT 30").fetchall(), flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'us-pa' pays, filing_number numero, CASE WHEN coalesce(first_name, '') = '' THEN 'societe' ELSE 'personne' END AS type,
        concat_ws(' ', nullif(trim(first_name), ''), nullif(trim(middle_name), ''), nullif(trim(last_name), '')) nom, NULL::VARCHAR numero_lie,
        party_type role_brut, NULL::DATE depuis, 'Pennsylvania Department of State (Registered Businesses in PA, data.pa.gov)' AS source,
        'données publiques (US Government Works)' licence FROM s WHERE upper(coalesce(typeofbusinessregistration, '')) NOT LIKE '%FICTITIOUS%'""")


def colombie(c):
    """RUES (Confecámaras) : le représentant légal des sociétés. Son numéro d'identité n'est pas demandé."""
    socrata(c, "www.datos.gov.co", "c82u-588k", ["numero_identificacion", "clase_identificacion_rl", "representante_legal"],
            ou="representante_legal IS NOT NULL AND organizacion_juridica NOT LIKE '%NATURAL%'")
    print("pièces :", c.execute("SELECT clase_identificacion_rl, count(*) FROM s GROUP BY 1 ORDER BY 2 DESC LIMIT 12").fetchall(), flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'co' pays, numero_identificacion numero, CASE WHEN upper(clase_identificacion_rl) LIKE '%NIT%' THEN 'societe' ELSE 'personne' END AS type,
        trim(regexp_replace(representante_legal, '\\s+', ' ', 'g')) nom, NULL::VARCHAR numero_lie, 'Representante legal' role_brut, NULL::DATE depuis,
        'Confecámaras, Registro Único Empresarial y Social (datos.gov.co)' AS source, 'CC BY-SA 4.0' licence FROM s
        WHERE coalesce(clase_identificacion_rl, '') NOT IN ('TARJETA DE IDENTIDAD', 'REGISTRO CIVIL DE NACIMIENTO')""")   # pièces d'identité de mineurs


def tchequie(c):
    """Ministère de la Justice, registre public (dataor.justice.cz), état actuel de la dernière année. Fonctions d'organe seulement, pas les associés.
    La date de naissance et l'adresse sont dans le fichier : elles ne sont pas lues."""
    import csv, gzip
    import xml.etree.ElementTree as ET
    formes = {"as", "sro", "ks", "vos", "dr", "evrspol", "evrdrspol", "evrhzs", "sp", "np", "oz"}
    roles = {"STATUTARNI_ORGAN_CLEN", "PROKURA_OSOBA", "LIKVIDATOR_OSOBA", "DOZORCI_RADA_CLEN", "OZ_VEDOUCI"}
    jeux = json.loads(urllib.request.urlopen(urllib.request.Request("https://dataor.justice.cz/api/3/action/package_list", headers=UA), timeout=120).read())["result"]
    an = max(x.rsplit("-", 1)[-1] for x in jeux)
    jeux = sorted(x for x in jeux if "-actual-" in x and x.endswith("-" + an) and x.split("-")[0] in formes)
    print(f"année {an}, {len(jeux)} fichiers", flush=True)
    sujets = 0
    with open("/tmp/cz.csv", "w", newline="", encoding="utf-8") as s:
        w = csv.writer(s, quoting=csv.QUOTE_ALL)
        for x in jeux:
            for essai in range(4):
                try:
                    telecharger(f"https://dataor.justice.cz/api/file/{x}.xml.gz", "/tmp/cz.xml.gz"); break
                except (OSError, RuntimeError) as e:
                    if essai == 3:
                        raise RuntimeError(f"{x} : {type(e).__name__}")
                    time.sleep(10)
            with gzip.open("/tmp/cz.xml.gz") as f:
                racine = None
                for ev, e in ET.iterparse(f, events=("start", "end")):
                    if racine is None:
                        racine = e
                    if ev == "start" or e.tag != "Subjekt":
                        continue
                    ico = e.findtext("ico")
                    if ico and not e.findtext("vymazDatum"):
                        sujets += 1
                        for u in e.iter("Udaj"):
                            code = u.findtext("udajTyp/kod")
                            o = u.find("osoba")
                            if code not in roles or o is None or u.findtext("vymazDatum"):
                                continue
                            soc = not o.findtext("prijmeni")
                            nom = o.findtext("nazev") if soc else " ".join(v for v in (o.findtext("jmeno"), o.findtext("prijmeni")) if v)
                            w.writerow([ico, "societe" if soc else "personne", " ".join((nom or "").split()), (o.findtext("ico") or "") if soc else "",
                                        u.findtext("udajTyp/nazev") if not u.findtext("funkce") else f"{u.findtext('udajTyp/nazev')} : {u.findtext('funkce')}",
                                        u.findtext("clenstviOd") or u.findtext("funkceOd") or u.findtext("zapisDatum") or ""])
                    racine.clear()
            os.remove("/tmp/cz.xml.gz")
    print(f"{sujets} sociétés inscrites lues", flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'cz' pays, lpad(a, 8, '0') numero, b AS type, d nom, nullif(e, '') numero_lie, g role_brut,
        TRY_CAST(h[1:10] AS DATE) depuis, 'Ministerstvo spravedlnosti, veřejný rejstřík (dataor.justice.cz)' AS source,
        'à confirmer' licence FROM read_csv('/tmp/cz.csv', header=false, auto_detect=false, delim=',', quote='"', escape='"',
        columns={'a':'VARCHAR','b':'VARCHAR','d':'VARCHAR','e':'VARCHAR','g':'VARCHAR','h':'VARCHAR'})""")


def taiwan(c):
    """Ministère de l'Économie, administrateurs et surveillants (licence ouverte v1). Le nombre d'actions d'une personne n'est pas gardé."""
    telecharger("https://data.gcis.nat.gov.tw/od/file?oid=7E5201D9-CAD2-494E-8920-5319D66F66A1", "/tmp/tw.csv")
    c.execute("CREATE TABLE s AS SELECT * FROM read_csv('/tmp/tw.csv', header=true, all_varchar=true, delim=',', quote='\"', escape='\"', null_padding=true, ignore_errors=true)")
    cols = [x[0] for x in c.execute("DESCRIBE s").fetchall()]
    manque = {"統一編號", "職稱", "姓名"} - set(cols)
    if manque:
        raise RuntimeError(f"colonnes absentes : {sorted(manque)}")
    c.execute("""CREATE TABLE t AS SELECT 'tw' pays, lpad(trim("統一編號"), 8, '0') numero, 'personne' AS type, trim("姓名") nom, NULL::VARCHAR numero_lie,
        trim("職稱") role_brut, NULL::DATE depuis, '經濟部商業發展署 (董監事資料集, data.gov.tw)' AS source, 'Open Government Data License v1 (Taïwan)' licence FROM s""")


def royaume_uni(c):
    """Companies House, registre PSC : les personnes qui contrôlent une société, contrôle en cours. La loi lue permet le nom, pas l'adresse ni la naissance.
    L'année de naissance sert seulement à écarter les moins de 18 ans, elle n'est pas gardée."""
    import csv, io, re
    base, an = "https://download.companieshouse.gov.uk/", time.gmtime().tm_year
    lire = lambda u: urllib.request.urlopen(urllib.request.Request(base + u, headers=UA), timeout=300).read()
    liens = sorted(set(re.findall(r'href="(psc-snapshot-[^"]+_\d+of(\d+)\.zip)"', lire("en_pscdata.html").decode())))
    if not liens or len(liens) != int(liens[0][1]):
        raise RuntimeError(f"{len(liens)} parties trouvées, liste incomplète")
    jeunes = sans_age = 0
    with open("/tmp/gb.csv", "w", newline="", encoding="utf-8") as s:
        w = csv.writer(s, quoting=csv.QUOTE_ALL)
        for u, _ in liens:
            with zipfile.ZipFile(io.BytesIO(lire(u))) as z, z.open(z.namelist()[0]) as f:
                for l in f:
                    if b'"individual-person-with-significant-control"' not in l:
                        continue
                    r = json.loads(l); d = r["data"]
                    if d.get("kind") != "individual-person-with-significant-control" or d.get("ceased_on"):
                        continue
                    a = (d.get("date_of_birth") or {}).get("year")
                    if a and an - int(a) <= 18:
                        jeunes += 1; continue
                    sans_age += not a
                    n = d.get("name_elements") or {}
                    nom = " ".join(x for x in (n.get("forename"), n.get("middle_name"), n.get("surname")) if x) or d.get("name") or ""
                    w.writerow([r.get("company_number"), " ".join(nom.split()), ";".join(d.get("natures_of_control") or []), d.get("notified_on") or ""])
    print(f"moins de 18 ans écartés : {jeunes} ; année de naissance absente : {sans_age}", flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'gb' pays, a numero, 'personne' AS type, b nom, NULL::VARCHAR numero_lie, 'PSC : ' || d role_brut,
        TRY_CAST(e AS DATE) depuis, 'Companies House, PSC' AS source, 'Open Government Licence v3.0' licence
        FROM read_csv('/tmp/gb.csv', header=false, auto_detect=false, delim=',', quote='"', escape='"',
        columns={'a':'VARCHAR','b':'VARCHAR','d':'VARCHAR','e':'VARCHAR'})""")


def argentine(c):
    """IGJ, sociétés inscrites à Buenos Aires (CC BY 4.0) : le dernier lot semestriel. Le numéro du document et le genre ne sont pas lus.
    Le lien avec la fiche passe par le CUIT de la société, donné dans la table des entités."""
    p = json.loads(urllib.request.urlopen(urllib.request.Request("https://datos.jus.gob.ar/api/3/action/package_show"
        "?id=entidades-constituidas-en-la-inspeccion-general-de-justicia-igj", headers=UA), timeout=200).read())["result"]
    lot = max((x for x in p["resources"] if x["format"].upper() == "ZIP" and "semestre" in x["name"]), key=lambda x: x["name"])
    print("lot :", lot["name"], flush=True)
    telecharger(lot["url"], "/tmp/ar.zip")
    trouves = {}

    def fouiller(chemin, n=0):
        with zipfile.ZipFile(chemin) as z:
            for i in sorted(z.infolist(), key=lambda i: i.filename):
                bas = i.filename.lower()
                if bas.endswith(".zip") and n < 3:
                    f = f"/tmp/ar-{n}-{len(trouves)}.zip"
                    with z.open(i) as a, open(f, "wb") as b:
                        shutil.copyfileobj(a, b)
                    fouiller(f, n + 1); os.remove(f)
                elif bas.endswith(".csv"):
                    with z.open(i) as a:
                        tete = a.readline().decode("utf-8-sig", "replace").lower()
                    genre = "autorites" if "apellido_nombre" in tete else ("entites" if "cuit" in tete and "numero_correlativo" in tete else None)
                    print("  ", i.filename, i.file_size // 1_000_000, "Mo", genre, flush=True)
                    if genre:   # le dernier dans l'ordre des noms (mois le plus récent)
                        with z.open(i) as a, open(f"/tmp/ar-{genre}.csv", "wb") as b:
                            shutil.copyfileobj(a, b)
                        trouves[genre] = i.filename
    fouiller("/tmp/ar.zip")
    if len(trouves) != 2:
        raise RuntimeError(f"tables trouvées : {trouves}")
    lire = lambda g: f"read_csv('/tmp/ar-{g}.csv', header=true, all_varchar=true, delim=',', quote='\"', escape='\"', normalize_names=true, ignore_errors=true)"
    print("fonctions :", c.execute(f"SELECT descripcion_tipo_administrador, count(*) FROM {lire('autorites')} GROUP BY 1 ORDER BY 2 DESC LIMIT 25").fetchall(), flush=True)
    print("radiation :", c.execute(f"SELECT dada_de_baja, count(*), count(nullif(cuit, '')) FROM {lire('entites')} GROUP BY 1").fetchall(), flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT 'ar' pays, e.cuit numero, 'personne' AS type, trim(a.apellido_nombre) nom, NULL::VARCHAR numero_lie,
        trim(a.descripcion_tipo_administrador) role_brut, NULL::DATE depuis, 'Inspección General de Justicia (datos.jus.gob.ar)' AS source, 'CC BY 4.0' licence
        FROM {lire('autorites')} a JOIN (SELECT DISTINCT numero_correlativo, regexp_replace(cuit, '[^0-9]', '', 'g') cuit FROM {lire('entites')}) e
        USING (numero_correlativo) WHERE length(e.cuit) = 11
        AND coalesce(a.descripcion_tipo_administrador, '') <> 'SOCIO'""")   # associés : loi pas encore lue pour eux


def equateur(c):
    """Superintendencia de Compañías, annuaire des sociétés : le représentant légal et sa fonction. Rue et téléphone ne sont pas gardés."""
    import csv, unicodedata, openpyxl
    telecharger("https://mercadodevalores.supercias.gob.ec/reportes/excel/directorio_companias.xlsx", "/tmp/ec.xlsx")
    norme = lambda x: unicodedata.normalize("NFD", str(x or "")).encode("ascii", "ignore").decode().strip().upper()
    f = openpyxl.load_workbook("/tmp/ec.xlsx", read_only=True, data_only=True).worksheets[0]
    f.reset_dimensions()   # la taille écrite dans le fichier peut être fausse
    pos, n = None, 0
    with open("/tmp/ec.csv", "w", newline="", encoding="utf-8") as s:
        w = csv.writer(s, quoting=csv.QUOTE_ALL)
        for ligne in f.iter_rows(values_only=True):
            if pos is None:
                t = [norme(x) for x in ligne]
                if "RUC" in t and "REPRESENTANTE" in t:
                    pos = [t.index("RUC"), t.index("REPRESENTANTE"), t.index("CARGO") if "CARGO" in t else None]
                    print(len(t), "colonnes, en-tête trouvé", flush=True)
                continue
            v = [" ".join(str(ligne[i]).split()) if i is not None and i < len(ligne) and ligne[i] is not None else "" for i in pos]
            n += 1
            if v[1]:
                w.writerow(v)
    if pos is None:
        raise RuntimeError("en-tête non trouvé")
    print(n, "lignes", flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'ec' pays, CASE WHEN length(a) = 12 THEN '0' || a ELSE a END numero, 'personne' AS type, b nom, NULL::VARCHAR numero_lie,
        coalesce(nullif(d, ''), 'Representante legal') role_brut, NULL::DATE depuis,
        'Superintendencia de Compañías, Valores y Seguros (directorio de compañías)' AS source, 'à confirmer' licence
        FROM read_csv('/tmp/ec.csv', header=false, auto_detect=false, delim=',', quote='"', escape='"', columns={'a':'VARCHAR','b':'VARCHAR','d':'VARCHAR'})""")


# Pays rangés à part : aucun affichage avant une vérification du droit local (dirigeants_a_decider.parquet, jamais lu par le site).
A_DECIDER = {"no", "sk", "cy", "ua"}


def ecrire_csv(c, lignes, cc, source, licence):
    """lignes : (numéro, type, nom, numéro lié, fonction, depuis)."""
    import csv
    n = 0
    with open("/tmp/z.csv", "w", newline="", encoding="utf-8") as f:
        w = csv.writer(f, quoting=csv.QUOTE_ALL)
        for x in lignes:
            w.writerow(x); n += 1
    print("lignes extraites :", n, flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT '{cc}' pays, a numero, b AS type, trim(regexp_replace(d, '\\s+', ' ', 'g')) nom, nullif(e, '') numero_lie, g role_brut, TRY_CAST(left(h, 10) AS DATE) depuis,
        '{source}' AS source, '{licence}' licence
        FROM read_csv('/tmp/z.csv', header=false, auto_detect=false, delim=',', quote='"', escape='"', columns={{'a':'VARCHAR','b':'VARCHAR','d':'VARCHAR','e':'VARCHAR','g':'VARCHAR','h':'VARCHAR'}})""")


def norvege(c):
    """Brønnøysund, rôles inscrits. La date de naissance est dans le fichier : elle n'est pas gardée. Direction, conseil et réviseur ; ni propriétaires ni contacts."""
    import gzip, ijson
    telecharger("https://data.brreg.no/enhetsregisteret/api/roller/totalbestand", "/tmp/no.gz")
    garde, vus = {"DAGL", "LEDE", "NEST", "MEDL", "VARA", "OBS", "BOBE", "REVI", "REGN"}, {}

    def lignes():
        with gzip.open("/tmp/no.gz") as f:
            for e in ijson.items(f, "item"):
                num = e.get("organisasjonsnummer") or (re.search(r"/enheter/(\d{9})", json.dumps(e.get("_links") or {})) or [None, None])[1]
                for g in e.get("rollegrupper") or []:
                    for r in g.get("roller") or []:
                        k = (r.get("type") or {}).get("kode"); vus[k] = vus.get(k, 0) + 1
                        if k not in garde or r.get("fratraadt") or r.get("avregistrert") or not num:
                            continue
                        p, u = r.get("person"), r.get("enhet")
                        if p and not p.get("erDoed"):
                            n = p.get("navn") or {}
                            yield num, "personne", " ".join(x for x in (n.get("fornavn"), n.get("mellomnavn"), n.get("etternavn")) if x), None, r["type"].get("beskrivelse"), None
                        elif u and not u.get("erSlettet"):
                            n = u.get("navn")
                            yield num, "societe", " ".join(x for x in n if x) if isinstance(n, list) else n, u.get("organisasjonsnummer"), r["type"].get("beskrivelse"), None
    ecrire_csv(c, lignes(), "no", "Brønnøysundregistrene, roller", "NLOD 2.0, conditions propres aux personnes")
    print("rôles :", vus, flush=True)


def slovaquie(c):
    """Registre des personnes morales (RPO) : organes statutaires en fonction. Ni adresse, ni associés."""
    import gzip
    base = "https://frkqbrydxwdp.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/susr-rpo/"
    lire = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
    cles = re.findall(r"<Key>(batch-init/init_[^<]+\.json\.gz)</Key>", lire(base).decode("utf-8", "replace"))
    der = max(k.split("_")[1] for k in cles); champs = {}

    def valeur(x):
        x = [e for e in x or [] if isinstance(e, dict) and not e.get("validTo")] if isinstance(x, list) else [x] if x else []
        x = x[-1] if x else None
        return x.get("value") if isinstance(x, dict) else x

    def lignes():
        for k in sorted(k for k in cles if k.split("_")[1] == der):
            b = gzip.decompress(lire(base + k))
            try:
                d = json.loads(b)
            except ValueError:
                d = [json.loads(l) for l in b.splitlines() if l.strip()]
            if isinstance(d, dict):
                d = next(v for v in d.values() if isinstance(v, list))
            for e in d:
                num = valeur(e.get("identifiers"))
                for m in e.get("statutoryBodies") or []:
                    for x in m:
                        champs[x] = champs.get(x, 0) + 1
                    if m.get("validTo") or not num:
                        continue
                    p, soc = m.get("personName") or {}, m.get("fullName")
                    nom = p.get("formatedName") or " ".join([*(p.get("givenNames") or []), *(p.get("familyNames") or [])])
                    role = m.get("statutoryBodyMember") or m.get("stakeholderType") or {}
                    yield num, "personne" if nom else "societe", nom or soc, None, role.get("value") if isinstance(role, dict) else role, m.get("validFrom")
    ecrire_csv(c, lignes(), "sk", "Štatistický úrad SR, RPO", "CC BY 4.0, conditions propres aux personnes")
    print("champs des organes :", champs, flush=True)


def chypre(c):
    """Registrar of Companies (data.gov.cy) : fichier des responsables."""
    m = json.dumps(json.loads(urllib.request.urlopen(urllib.request.Request("https://data.gov.cy/el/dataset/1026/dcat-ap-2.0/json", headers=UA), timeout=120).read()))
    u = sorted(x for x in set(re.findall(r'https?://[^"\s]+\.csv', m)) if "official" in x.lower())
    print("fichiers :", [x.rsplit("/", 1)[-1] for x in u], flush=True)
    telecharger(u[-1], "/tmp/cy.csv")
    c.execute("CREATE TABLE s AS SELECT * FROM read_csv('/tmp/cy.csv', header=true, all_varchar=true, delim=',', quote='\"', escape='\"', strict_mode=false, normalize_names=true)")
    k = [x[0] for x in c.execute("DESCRIBE s").fetchall()]; f = lambda *m: next(x for x in k if any(y in x for y in m))
    print("colonnes :", k, flush=True)
    r2().download_file(SEAU, f"{RACINE}cy/entreprises.parquet", "/tmp/b0.parquet")
    print("numéros de la base, formes :", c.execute("SELECT regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g') m, count(*) FROM '/tmp/b0.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 8").fetchall(),
          "; du fichier :", c.execute(f"SELECT regexp_replace({f('registration_no')}, '[0-9]', '9', 'g') m, {f('type_code', 'type')}, count(*) FROM s GROUP BY ALL ORDER BY 3 DESC LIMIT 12").fetchall(), flush=True)
    c.execute(f"""CREATE TABLE t AS SELECT 'cy' pays, {f('registration_no')} numero, CASE WHEN regexp_matches({f('person')}, '(?i)(ltd|limited|λτδ|λιμιτεδ|λιμιτεντ|secretarial|services|nominees|corp|s\\.a\\.|llc|inc\\.?$)') THEN 'societe' ELSE 'personne' END AS type,
        trim({f('person')}) nom, NULL::VARCHAR numero_lie, {f('position')} role_brut, NULL::DATE depuis, 'Registrar of Companies (data.gov.cy)' AS source, 'à confirmer' licence FROM s
        WHERE organisation_type_code = 'C' AND NOT starts_with(coalesce({f('position')}, ''), 'Ιδιοκτ')""")    # le même numéro sert aussi à des noms commerciaux et à des sociétés de personnes : sociétés seulement


def ukraine(c):
    """Ministère de la Justice, EDR (personnes morales) : signataires avec leur fonction. Ni fondateurs, ni bénéficiaires, ni adresse."""
    import xml.etree.ElementTree as ET
    j = json.loads(urllib.request.urlopen(urllib.request.Request("https://data.gov.ua/api/3/action/package_show?id=03cc1239-3988-4451-aa0d-aadb77448714", headers=UA), timeout=180).read())["result"]
    telecharger(next(r["url"] for r in j["resources"] if r["url"].lower().endswith("/uo.zip")), "/tmp/ua.zip")
    formes, n = {}, [0]

    def lignes():
        with zipfile.ZipFile("/tmp/ua.zip") as z:
            for m in [x for x in z.namelist() if x.lower().endswith(".xml")]:
                with z.open(m) as f:
                    pile = []
                    for ev, el in ET.iterparse(f, events=("start", "end")):
                        if ev == "start":
                            pile.append(el); continue
                        pile.pop()
                        if len(pile) != 1:
                            continue
                        num = el.findtext("EDRPOU")
                        for s in el.iter():
                            if s.tag.upper() not in ("SIGNER", "BOSS") or not num:
                                continue
                            t = " ".join((s.text or "").split())
                            if n[0] < 200000:    # forme du texte, lettres masquées
                                g = re.sub(r"\w+", "x", t)[:40]; formes[g] = formes.get(g, 0) + 1; n[0] += 1
                            x = re.match(r"([^\d,;()]{5,80}?)\s*(?:\s[-–—]\s|,|;|\(|\d|$)\s*(.*)", t)
                            if x and 2 <= len(x[1].split()) <= 5:
                                role = "керівник" if "керівник" in x[2].lower() else "підписант"
                                yield num, "personne", x[1].strip(), None, role, None
                        el.clear(); pile[0].clear()
    ecrire_csv(c, lignes(), "ua", "Єдиний державний реєстр (data.gov.ua)", "CC BY, conditions propres aux personnes")
    print("formes :", sorted(formes.items(), key=lambda t: -t[1])[:12], flush=True)


def finir(c, cc):
    s3 = r2()
    fichier = "dirigeants_a_decider" if cc in A_DECIDER else "dirigeants"
    un = lambda q: c.execute(q).fetchone()
    s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/base.parquet")
    cols = {x[0] for x in c.execute("DESCRIBE SELECT * FROM read_parquet('/tmp/base.parquet')").fetchall()}
    print("colonnes de la base :", sorted(cols), flush=True)
    ind = "coalesce(TRY_CAST(individuelle AS BOOLEAN), false)" if "individuelle" in cols else "false"
    if "forme_brute" in cols:    # Norvège : « individuelle » est vide, la forme ENK la remplace
        ind = f"({ind} OR coalesce(forme_brute, '') = 'ENK')"
    c.execute(f"""CREATE TABLE b AS SELECT DISTINCT ON (numero) CAST(numero AS VARCHAR) numero, {"statut" if "statut" in cols else "'actif' statut"}, {ind} ind
        FROM read_parquet('/tmp/base.parquet')""")
    # Contacts, teneurs de registre et agents de réception : ce ne sont pas des dirigeants
    c.execute("""DELETE FROM t WHERE role_brut IN ('Kontaktisik', 'Osade registripidaja', 'Aktsiaraamatu pidaja',
        'Menetlusdokumentide kättesaamiseks pädev isik', 'Kõrgemalseisev asutus', '訴訟代理人及非訴訟代理人')""")
    # Associés mineurs ou sous protection, dits par le registre lui-même (Brésil) : jamais gardés
    proteges = un("SELECT count(*) FROM t WHERE regexp_matches(role_brut, 'Menor|Incapaz')")[0]
    c.execute("DELETE FROM t WHERE regexp_matches(role_brut, 'Menor|Incapaz')")
    lus = un("SELECT count(*) FROM t")[0]
    # Un nom de personne avec une longue suite de chiffres contient sans doute un numéro personnel : la ligne n'est pas gardée
    chiffres = un(f"SELECT count(*) FROM t WHERE type = 'personne' AND regexp_matches(nom, '{SUSPECT}')")[0]
    c.execute(f"""CREATE TABLE f AS SELECT DISTINCT t.pays || ':' || t.numero AS id, t.*, b.statut FROM t JOIN b USING (numero)
        WHERE NOT b.ind AND coalesce(nom, '') <> '' AND NOT (type = 'personne' AND regexp_matches(nom, '{SUSPECT}'))""")
    st = {"pays": cc, "lu_le": time.strftime("%Y-%m-%d"), "lignes_lues": lus, "mineurs_ou_proteges_ecartes": proteges, "noms_avec_numero_ecartes": chiffres,
          "sans_fiche": un("SELECT count(*) FROM t ANTI JOIN b USING (numero)")[0],
          "entreprises_individuelles_ecartees": un("SELECT count(*) FROM t JOIN b USING (numero) WHERE ind")[0]}
    st["lignes"], st["societes"], st["societes_actives"], st["personnes_lignes"], st["societes_liees_lignes"] = un("""SELECT count(*),
        count(DISTINCT numero), count(DISTINCT CASE WHEN statut = 'actif' THEN numero END), count_if(type = 'personne'), count_if(type = 'societe') FROM f""")
    st["actives_dans_la_base"] = un("SELECT count(*) FROM b WHERE statut = 'actif' AND NOT ind")[0]
    st["fonctions"] = {str(a): n for a, n in c.execute("SELECT role_brut, count(*) FROM f GROUP BY 1 ORDER BY 2 DESC LIMIT 25").fetchall()}
    print(json.dumps(st, ensure_ascii=False, indent=1), flush=True)
    from botocore.exceptions import ClientError
    try:
        avant = json.loads(s3.get_object(Bucket=SEAU, Key=f"{RACINE}{cc}/{fichier}_stats.json")["Body"].read())["lignes"]
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("NoSuchKey", "404"):
            raise
        avant = 0
    if not st["lignes"] or st["lignes"] < 0.7 * avant or st["sans_fiche"] > 0.7 * lus:
        raise RuntimeError(f"{cc} : {st['lignes']} lignes contre {avant} avant, {st['sans_fiche']} sans fiche ; rien n'est écrit")
    c.execute(f"COPY (SELECT {COLONNES} FROM f ORDER BY numero) TO '/tmp/dirigeants.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/dirigeants.parquet", SEAU, f"{RACINE}{cc}/{fichier}.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}{cc}/{fichier}_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print(f"écrit : {RACINE}{cc}/{fichier}.parquet, {os.path.getsize('/tmp/dirigeants.parquet') / 1e6:.0f} Mo", flush=True)


if __name__ == "__main__":
    cc = sys.argv[1]
    con = duckdb.connect("/tmp/dirigeants.duckdb")
    con.execute("SET memory_limit='10GB'")
    {"ee": estonie, "br": bresil, "cz": tchequie, "co": colombie, "us-ny": new_york, "us-ct": connecticut, "ec": equateur, "ar": argentine, "tw": taiwan, "gb": royaume_uni, "us-pa": pennsylvanie, "no": norvege, "sk": slovaquie, "cy": chypre, "ua": ukraine}[cc](con)
    finir(con, cc)

"""OpenFirm Europe — comptes déposés en iXBRL : Royaume-Uni et Suède (30.12.2026).

Royaume-Uni : Companies House, fichiers de comptes du jour (gardés 7 jours seulement en ligne depuis le 08.12.2026) et du mois précédent
(mis en ligne pendant les 8 premiers jours du mois, gardé 7 jours). Les archives plus anciennes ne sont plus proposées (constaté le 02.01.2027) :
ce qui n'est pas lu à temps est perdu. Passer au moins deux fois par semaine.
Suède : Bolagsverket, årsredovisningar, une archive par semaine (règlement UE 2023/138) ; le serveur refuse les lectures automatiques (30.12.2026 et 02.01.2027).
Seuls les montants sont lus : aucun nom (dirigeant, signataire, réviseur) n'est ni lu ni gardé.
Sortie R2 : _state/europe/<cc>/comptes_brut/<archive>.parquet, puis comptes.parquet par finir(). Une archive déjà lue n'est pas reprise.
Lecture 2 (02.01.2027) : les dépôts au nom prolongé (_CIC, _GROUP_UK, _revised_…) sont lus aussi ; son fichier s'ajoute (~2) à celui de la lecture 1.
Un dépôt en paquet peut contenir les comptes de la société mère : seul un document au numéro de la société elle-même est lu.
Usage : python europe/comptes_ixbrl.py gb|se lire <tranche> <tranches>   puis   gb|se assembler
"""
import calendar, datetime, http.client, io, json, multiprocessing as mp, os, re, sys, time, urllib.parse, urllib.request, zipfile
import duckdb
from botocore.exceptions import ClientError
from lxml import etree
from comptes import RACINE, SEAU, UA, finir, r2

SUEDE = "https://vardefulla-datamangder.bolagsverket.se/arsredovisningar-bulkfiler"
GB = "https://download.companieshouse.gov.uk/"
CHAMPS = ["chiffre_affaires", "resultat_net", "ebit", "total_actif", "capitaux_propres", "tresorerie", "effectif"]
# Par pays : élément officiel -> (champ, rang) ; le rang le plus bas gagne si plusieurs éléments sont donnés
ELEMENTS = {
    "gb": {"TurnoverRevenue": ("chiffre_affaires", 0), "Turnover": ("chiffre_affaires", 1), "TurnoverGrossOperatingRevenue": ("chiffre_affaires", 1),
           "ProfitLoss": ("resultat_net", 0), "ProfitLossForPeriod": ("resultat_net", 1), "OperatingProfitLoss": ("ebit", 0),
           "Equity": ("capitaux_propres", 0), "ShareholderFunds": ("capitaux_propres", 1), "NetAssetsLiabilities": ("capitaux_propres", 2),
           "CashBankOnHand": ("tresorerie", 0), "CashBankInHand": ("tresorerie", 1), "CashCashEquivalents": ("tresorerie", 2),
           "AverageNumberEmployeesDuringPeriod": ("effectif", 0)},
    "se": {"Nettoomsattning": ("chiffre_affaires", 0), "AretsResultat": ("resultat_net", 0), "Rorelseresultat": ("ebit", 0), "Tillgangar": ("total_actif", 0),
           "EgetKapital": ("capitaux_propres", 0), "KassaBank": ("tresorerie", 0), "MedelantaletAnstallda": ("effectif", 0)}}
COLS = "numero VARCHAR, debut DATE, fin DATE, devise VARCHAR, " + ", ".join(f"{x} DOUBLE" for x in CHAMPS) + ", document VARCHAR"


def nombre(e):
    """Valeur d'un ix:nonFraction : format (virgule ou point décimal), échelle et signe."""
    f, s = (e.get("format") or "").split(":")[-1].lower(), "".join(e.itertext())
    if e.get("{http://www.w3.org/2001/XMLSchema-instance}nil") in ("true", "1"):
        return None
    s = re.sub(r"[\s\u00a0\u202f\u2009']", "", s).replace("\u2212", "-")
    if "zero" in f or "nocontent" in f or s in ("-", "\u2013", "\u2014"):
        return 0.0
    virgule = f in ("numcommadecimal", "numspacecomma", "numdotcomma", "num-comma-decimal", "numcomma")
    s = s.replace(".", "").replace(",", ".") if virgule else s.replace(",", "")
    if not re.fullmatch(r"-?\d+(\.\d+)?", s):
        return None
    v = float(s) * 10 ** int(e.get("scale") or 0)
    return -v if e.get("sign") == "-" else v


def extraire(b, cc, numero, document, exiger=False):
    racine = etree.fromstring(b, etree.XMLParser(recover=True, huge_tree=True, resolve_entities=False, no_network=True))
    if racine is None:
        return []
    if exiger:
        ids = {re.sub(r"\W", "", x.text or "").upper().zfill(8) for x in racine.iter("{*}identifier")}
        if ids != {numero}:
            return []
    ctx, unites, faits = {}, {}, {}
    for e in racine.iter("{*}context"):
        t = {}
        dims = 0
        for x in e.iter():
            if not isinstance(x.tag, str):
                continue
            n = x.tag.rsplit("}", 1)[-1]
            if n in ("explicitMember", "typedMember"):
                dims += 1
            elif n in ("startDate", "endDate", "instant"):
                t[n] = (x.text or "").strip()[:10]
            elif n == "identifier" and cc == "se" and not numero:
                numero = re.sub(r"\D", "", x.text or "")[-10:]
        if not dims:
            ctx[e.get("id")] = (t.get("startDate"), t.get("endDate") or t.get("instant"))
    for e in racine.iter("{*}unit"):
        unites[e.get("id")] = next(((x.text or "").strip().split(":")[-1] for x in e.iter("{*}measure")), None)
    periodes, devises = {}, {}
    for e in racine.iter("{*}nonFraction"):
        k, c = ELEMENTS[cc].get((e.get("name") or "").split(":")[-1]), ctx.get(e.get("contextRef"))
        if not k or not c or not c[1]:
            continue
        v = nombre(e)
        if v is None:
            continue
        if c[0]:
            try:
                j = (datetime.date.fromisoformat(c[1]) - datetime.date.fromisoformat(c[0])).days
            except ValueError:
                continue
            if not 25 <= j <= 550:
                continue
            periodes.setdefault(c[1], set()).add(c[0])
        faits.setdefault(c[1], {}).setdefault(k[0], {}).setdefault(k[1], set()).add(v)
        if k[0] != "effectif" and unites.get(e.get("unitRef")):
            devises.setdefault(c[1], set()).add(unites[e.get("unitRef")])
    r = []
    for fin, f in faits.items():
        if len(periodes.get(fin, ())) > 1 or len(devises.get(fin, ())) > 1:
            continue    # deux périodes ou deux monnaies pour la même clôture : on ne choisit pas
        u = {k: (lambda s: next(iter(s)) if len(s) == 1 else None)(d[min(d)]) for k, d in f.items()}
        if not any(x is not None for x in u.values()):
            continue
        r.append((numero, next(iter(periodes.get(fin, [None]))), fin, next(iter(devises.get(fin, [None]))), *(u.get(x) for x in CHAMPS), document))
    return r


VERSION = "~2"    # lecture 2 : voir en tête
_z = {}


def un(a):
    """Un dépôt de l'archive : (lignes, 1 si illisible)."""
    chemin, nom, cc = a
    try:
        if chemin not in _z:
            _z.clear(); _z[chemin] = zipfile.ZipFile(chemin)
        b, numero = _z[chemin].read(nom), None
        if cc == "gb":
            m = re.search(r"_([0-9A-Z]{8})_(\d{8})(?:_\w+)?\.\w+$", nom)
            numero = m.group(1) if m else None
            if not numero:
                return [], 1
        docs, paquet = [b], nom.lower().endswith(".zip")
        if paquet:
            with zipfile.ZipFile(io.BytesIO(b)) as z:
                docs = [z.read(n) for n in z.namelist() if n.lower().endswith((".xhtml", ".html", ".htm"))]
        # Plusieurs documents dans un dépôt (comptes, rapport du réviseur) : celui qui porte le plus de montants
        r = max((extraire(d, cc, numero, os.path.basename(chemin) + ("~revise" if "_revised" in nom else ""), paquet and cc == "gb") for d in docs), key=len, default=[])
        return [x for x in r if x[0]], 0
    except Exception:
        return [], 1


def ouvrir(u, essais=5):
    for i in range(essais):
        try:
            return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300)
        except OSError as e:
            if i == essais - 1 or getattr(e, "code", 500) in (403, 404):
                raise
            time.sleep(10 * 2 ** i)


def telecharger(u, chemin):
    """Une coupure reprend là où elle s'est arrêtée (Range) ; l'archive doit être complète et lisible."""
    if os.path.exists(chemin):
        os.remove(chemin)
    for i in range(8):
        deja = os.path.getsize(chemin) if os.path.exists(chemin) else 0
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA | ({"Range": f"bytes={deja}-"} if deja else {})), timeout=300) as r, \
                    open(chemin, "ab" if r.status == 206 else "wb") as f:
                while b := r.read(1 << 22):
                    f.write(b)
            if zipfile.is_zipfile(chemin):
                return
        except (OSError, http.client.HTTPException) as e:
            code = getattr(e, "code", None)
            print(f"téléchargement {i + 1} : {type(e).__name__} {code or ''}", flush=True)
            if code in (403, 404, 429):
                raise
            if code == 416:
                os.remove(chemin)
        time.sleep(min(15 * 2 ** i, 300))
    raise RuntimeError("archive illisible après huit essais")


def archives(cc):
    if cc == "gb":
        noms = set()
        for p in ("en_accountsdata.html", "en_monthlyaccountsdata.html", "historicmonthlyaccountsdata.html"):
            noms |= set(re.findall(r'href="([^"]*Accounts_[\w-]+\.zip)"', ouvrir(GB + p).read().decode("utf-8", "replace")))
        return [(n.split("/")[-1], n if n.startswith("http") else GB + n) for n in sorted(noms)]
    r, marque = [], ""
    while True:
        x = ouvrir(f"{SUEDE}?prefix={urllib.parse.quote('arsredovisningar/', safe='')}&marker={urllib.parse.quote(marque, safe='')}").read().decode()
        cles = re.findall(r"<Key>([^<]+)</Key>", x)
        r += [k for k in cles if k.endswith(".zip")]
        if "<IsTruncated>true</IsTruncated>" not in x or not cles or cles[-1] == marque:
            break
        marque = cles[-1]
    return [(k.split("/", 1)[1].replace("/", "_"), f"{SUEDE}/{urllib.parse.quote(k)}") for k in sorted(set(r))]


def lire(cc, tranche, tranches):
    debut, s3, brut = time.time(), r2(), f"{RACINE}{cc}/comptes_brut/"
    faits = {o["Key"][len(brut):-8] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=brut) for o in p.get("Contents", [])}
    toutes = archives(cc)
    suite = [x for i, x in enumerate(toutes) if i % tranches == tranche and x[0] + VERSION not in faits]
    echecs = []
    print(f"archives : {len(toutes)}, {toutes[0][0] if toutes else ''} à {toutes[-1][0] if toutes else ''}, déjà lues {len(faits)}, à lire ici {len(suite)}", flush=True)
    for nom, url in suite:
        if time.time() - debut > 300 * 60:
            print("temps écoulé, le reste au prochain passage"); break
        try:
            telecharger(url, "/tmp/a.zip")
        except (OSError, RuntimeError) as e:
            echecs.append(nom)
            if getattr(e, "code", None) in (403, 429):
                print("le serveur refuse : on s'arrête"); break
            continue
        with zipfile.ZipFile("/tmp/a.zip") as z:
            membres = [n for n in z.namelist() if n.lower().endswith((".html", ".xhtml", ".htm", ".zip"))]
            autres = len(z.namelist()) - len(membres)
        lignes, rates = [], 0
        os.replace("/tmp/a.zip", f"/tmp/{nom}")
        with mp.Pool(4) as pool:
            for l, k in pool.imap_unordered(un, [(f"/tmp/{nom}", m, cc) for m in membres], chunksize=100):
                lignes += l; rates += k
        os.remove(f"/tmp/{nom}")
        print(f"{nom} : {len(membres)} dépôts, {autres} autres fichiers, {rates} illisibles, {len({x[0] for x in lignes})} sociétés avec montants", flush=True)
        if membres and (rates > 0.2 * len(membres) or not lignes):
            print(f"{nom} : lecture incomplète, rien n'est écrit", flush=True); echecs.append(nom)
            continue
        with open("/tmp/l.jsonl", "w") as f:
            noms = [x.split()[0] for x in COLS.split(", ")]
            f.writelines(json.dumps(dict(zip(noms, x))) + "\n" for x in lignes)
        types = "{" + ", ".join(f"'{x.split()[0]}': '{x.split()[1]}'" for x in COLS.split(", ")) + "}"
        duckdb.sql(f"COPY (SELECT * FROM read_json('/tmp/l.jsonl', format='newline_delimited', columns={types}, ignore_errors=true)) TO '/tmp/l.parquet' (FORMAT parquet, COMPRESSION zstd)")
        s3.upload_file("/tmp/l.parquet", SEAU, f"{brut}{nom}{VERSION}.parquet")
    if echecs:
        raise RuntimeError(f"archives non lues : {echecs}")


def premier_du_mois(document):
    m = re.search(r"-([A-Z][a-z]+)(20\d\d)", document or "")
    return datetime.date(int(m.group(2)), list(calendar.month_name).index(m.group(1)), 1) if m and m.group(1) in calendar.month_name else None


def assembler(cc):
    s3, c = r2(), duckdb.connect("/tmp/comptes.duckdb")
    os.makedirs("/tmp/brut", exist_ok=True)
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=f"{RACINE}{cc}/comptes_brut/"):
        for o in p.get("Contents", []):
            s3.download_file(SEAU, o["Key"], "/tmp/brut/" + o["Key"].split("/")[-1])
    source, licence, defaut = {"gb": ("Companies House, comptes déposés (iXBRL)", "registre public, réutilisation libre", "GBP"),
                               "se": ("Bolagsverket, årsredovisningar (iXBRL)", "données de forte valeur (UE 2023/138)", "SEK")}[cc]
    c.create_function("premier_du_mois", premier_du_mois, ["VARCHAR"], "DATE", null_handling="special")
    c.execute("""CREATE TABLE brut AS SELECT *, coalesce(TRY_CAST(regexp_extract(document, '[0-9]{4}-[0-9]{2}-[0-9]{2}') AS DATE), premier_du_mois(document)) rang,
        document LIKE '%~revise' revise, filename LIKE '%~2.parquet' lecture FROM read_parquet('/tmp/brut/*.parquet', filename=true)""")
    print("par archive (fichier, sociétés) :", c.execute("SELECT parse_filename(filename), count(DISTINCT numero) FROM brut GROUP BY 1 ORDER BY 1").fetchall(), flush=True)
    # Contrôle de la lecture 2 : sociétés que la lecture 1 de la même archive avait et qu'elle n'a plus (comptes de la société mère écartés)
    print("lecture 1 sans lecture 2, même archive :", c.execute("""WITH a AS (SELECT DISTINCT numero, split_part(document, '~', 1) d, lecture FROM brut)
        SELECT count(*) FROM a WHERE NOT lecture AND d IN (SELECT d FROM a WHERE lecture) AND (numero, d) NOT IN (SELECT (numero, d) FROM a WHERE lecture)""").fetchone()[0], flush=True)
    # Fichier du mois : pas de date de dépôt connue ; il passe après les fichiers du jour du même mois et devant les mois précédents
    # Date de dépôt : celle du nom de l'archive ; elle sert à garder le dernier dépôt
    c.execute(f"""CREATE TABLE t AS SELECT '{cc}' pays, numero, debut, fin, NULL::BOOLEAN consolide, coalesce(devise, '{defaut}') devise, chiffre_affaires, resultat_net,
        NULL::DOUBLE ebitda, ebit, total_actif, capitaux_propres, tresorerie, effectif, NULL::DOUBLE endettement_pct, false resultat_confidentiel,
        TRY_CAST(regexp_extract(document, '[0-9]{{4}}-[0-9]{{2}}-[0-9]{{2}}') AS DATE) depose_le, '{source}' AS source, '{licence}' licence
        FROM brut QUALIFY row_number() OVER (PARTITION BY numero, fin ORDER BY rang DESC, revise DESC, lecture DESC, chiffre_affaires IS NULL) = 1""")
    # Aucune société déjà gardée ne doit disparaître
    try:
        s3.download_file(SEAU, f"{RACINE}{cc}/comptes.parquet", "/tmp/avant.parquet")
        avant, perdues = c.execute("SELECT count(DISTINCT numero), count(DISTINCT CASE WHEN numero NOT IN (SELECT numero FROM t) THEN numero END) FROM read_parquet('/tmp/avant.parquet')").fetchone()
        print(f"sociétés déjà gardées : {avant}, absentes du nouvel assemblage : {perdues}", flush=True)
        if perdues:
            raise RuntimeError("des sociétés déjà lues manquent ; rien n'est écrit")
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("NoSuchKey", "404"):
            raise
    finir(c, cc)


if __name__ == "__main__":
    lire(sys.argv[1], int(sys.argv[3]), int(sys.argv[4])) if sys.argv[2] == "lire" else assembler(sys.argv[1])

"""OpenFirm Europe — administrateurs des sociétés espagnoles, lus dans le BORME (28.12.2026).

Le BORME publie chaque jour les nominations, réélections et cessations. L'API ouverte du BOE donne le sommaire et les PDF.
  python europe/dirigeants_es.py lire 2024-3    -> _state/europe/es/dirigeants_brut/2024-3.parquet (un trimestre, privé)
  python europe/dirigeants_es.py assembler      -> _state/europe/es/dirigeants.parquet (fonctions en cours, privé)
Gardé : organes de la société seulement (administrateurs, conseil, liquidateurs). Pas les fondés de pouvoir, ni les auditeurs, ni l'associé unique.
Journal (public) : totaux seulement, jamais un nom.
"""
import datetime, io, json, re, subprocess, sys, time, urllib.error, urllib.request
import dirigeants   # pose aussi le filtre qui empêche une erreur de citer une ligne lue
from comptes import RACINE, SEAU, UA, r2

BRUT = RACINE + "es/dirigeants_brut/"
ENTREE = re.compile(r"(?ms)^\s*(\d{1,7}) - (.+?)\.\s*$\n(.*?)(?=^\s*\d{1,7} - |\Z)")
HOJA = re.compile(r"\bH\s+([A-Z]{1,3})\s*[- ]?\s*(\d{1,7})\b")
ENTREES, SORTIES = ("Nombramientos", "Reelecciones"), ("Ceses/Dimisiones", "Revocaciones", "Cancelaciones de oficio de nombramientos")
TITRES = ENTREES + SORTIES + ("Constitución", "Datos registrales", "Disolución", "Extinción", "Cambio de denominación social", "Cambio de domicilio social",
    "Cambio de objeto social", "Ampliación de capital", "Reducción de capital", "Ampliación del objeto social", "Modificaciones estatutarias",
    "Transformación de sociedad", "Fusión por absorción", "Fusión por unión", "Escisión total", "Escisión parcial", "Declaración de unipersonalidad",
    "Pérdida del carácter de unipersonalidad", "Sociedad unipersonal", "Situación concursal", "Reactivación de la sociedad", "Otros conceptos",
    "Cierre provisional hoja registral", "Reapertura hoja registral", "Desembolso de dividendos pasivos", "Emisión de obligaciones", "Fe de erratas",
    "Página web de la sociedad", "Articulo 378", "Empresario Individual", "Primera sucursal de sociedad extranjera", "Segregación", "Cesión global de activo y pasivo",
    "Suspensión de pagos", "Quiebra", "Acuerdo de ampliación de capital social sin ejecutar", "Crédito incobrable", "Anotación preventiva", "Depósito de cuentas")
TITRE = re.compile(r"(?:(?<=^)|(?<=[.\s]))(" + "|".join(map(re.escape, TITRES)) + r")\s*[.:]")
ROLE = re.compile(r"(?:^|(?<=\. )|(?<=\.))\s*([A-Z][A-Za-zÁÉÍÓÚáéíóúñÑº./ ]{1,28}?):\s")
ORGANE = re.compile(r"^(adm|cons|con\.|c\.?del|pres|vicep|vpres|secr|vsec|liq|miem|represent)", re.I)
ECART = re.compile(r"^(apo|aud)", re.I)
SOCIETE = re.compile(r"\b(S\.?L\.?U?|S\.?A\.?U?|S\.?L\.?P\.?|S\.?C\.?R\.?|S\.?L\.?L\.?|S\.?COOP|AIE|LTD|LIMITED|GMBH|B\.?V\.?|S\.?A\.?R\.?L\.?|S\.?P\.?A\.?|INC|LLC|SOCIEDAD LIMITADA|SOCIEDAD ANONIMA)\.?$")


def mouvements(corps):
    """(sens, fonction, nom) de chaque ligne d'organe ; sens = +1 nommé ou réélu, -1 parti."""
    t = " ".join(corps.split()); m = list(TITRE.finditer(t)); out, inconnues = [], 0
    for i, x in enumerate(m):
        if x.group(1) not in ENTREES + SORTIES:
            continue
        s = t[x.end():m[i + 1].start() if i + 1 < len(m) else len(t)].strip()
        r = list(ROLE.finditer(s))
        for k, y in enumerate(r):
            role = " ".join(y.group(1).split())
            if ECART.match(role):
                continue
            if not ORGANE.match(role):
                inconnues += 1; continue
            for nom in s[y.end():r[k + 1].start() if k + 1 < len(r) else len(s)].strip().rstrip(".").split(";"):
                nom = " ".join(nom.split()).strip(" .")
                if 3 < len(nom) < 120 and nom == nom.upper() and not re.search(r"\d{5}", nom):
                    out.append((1 if x.group(1) in ENTREES else -1, role, nom))
                elif nom:
                    inconnues += 1
    return out, inconnues


def get(u):
    for i in range(9):   # le BOE s'est tu environ 25 minutes le 28.12 au soir
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={**UA, "Accept": "application/json, application/pdf"}), timeout=120) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
        except OSError:
            pass
        time.sleep(min(600, 10 * 2 ** i))
    raise RuntimeError("BOE sans réponse")


def sommaire(j):
    b = get(f"https://boe.es/datosabiertos/api/borme/sumario/{j:%Y%m%d}")
    liste = lambda x: x if isinstance(x, list) else ([x] if x else [])
    out = []
    for d in liste((((json.loads(b) if b else {}).get("data") or {}).get("sumario") or {}).get("diario")):
        for s in liste(d.get("seccion")):
            if str(s.get("codigo")) == "A":
                for it in liste(s.get("item")):
                    u = it.get("url_pdf"); u = u.get("texto") if isinstance(u, dict) else u
                    if u:
                        out.append(u)
    return out


def lire(trimestre):
    import pandas as pd
    from botocore.exceptions import ClientError
    s3, (a, q) = r2(), map(int, trimestre.split("-"))
    debut = datetime.date(a, 3 * q - 2, 1); fin = min(datetime.date(a + q // 4, 3 * q % 12 + 1, 1), datetime.date.today())
    if fin <= debut:
        print("trimestre à venir"); return
    cle, fini = f"{BRUT}{trimestre}.parquet", (datetime.date.today() - fin).days > 0
    try:
        if fini and s3.head_object(Bucket=SEAU, Key=cle)["Metadata"].get("complet") == "oui":
            print("déjà lu en entier"); return
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("404", "NoSuchKey"):
            raise
    L, jours, pdf, actes, inconnues, illisibles, j, t0 = [], 0, 0, 0, 0, 0, debut, time.time()
    while j < fin:
        for u in (sommaire(j) if j.weekday() < 5 else []):
            b = get(u); pdf += 1; time.sleep(0.3)
            try:
                t = subprocess.run(["pdftotext", "-layout", "-", "-"], input=b or b"", capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
            except subprocess.TimeoutExpired:
                illisibles += 1; continue
            for m in ENTREE.finditer(t):
                h = HOJA.search(m.group(3)); actes += 1
                if h:
                    mv, i = mouvements(m.group(3)); inconnues += i
                    L += [(j, f"{h.group(1)}-{h.group(2)}", *x) for x in mv]
        jours += 1; j += datetime.timedelta(days=1)
        if jours % 15 == 0:
            print(f"{trimestre} : {jours} jours, {pdf} PDF, {actes} actes, {len(L)} mouvements, {inconnues} non reconnus, {(time.time() - t0) / 60:.0f} min", flush=True)
    d = pd.DataFrame(L, columns=["jour", "numero", "sens", "role", "nom"]).drop_duplicates()
    print(f"{trimestre} : {pdf} PDF ({illisibles} illisibles), {actes} actes, {len(d)} mouvements, {inconnues} non reconnus", flush=True)
    print("fonctions :", d["role"].str.lower().value_counts().head(20).to_dict(), flush=True)
    if actes and len(d) < 0.05 * actes:
        raise RuntimeError("trop peu de mouvements : lecture à revoir, rien n'est écrit")
    d.to_parquet("/tmp/es.parquet", index=False, compression="zstd")
    s3.upload_file("/tmp/es.parquet", SEAU, cle, ExtraArgs={"Metadata": {"complet": "oui" if fini else "non"}})
    print("écrit", flush=True)


def assembler():
    import duckdb
    s3, c, n = r2(), duckdb.connect("/tmp/es.duckdb"), 0
    c.execute("SET memory_limit='10GB'"); c.execute("CREATE TABLE m (jour DATE, numero VARCHAR, sens INT, role VARCHAR, nom VARCHAR)")
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=BRUT):
        for o in p.get("Contents", []):
            s3.download_file(SEAU, o["Key"], "/tmp/x.parquet"); n += 1
            c.execute("INSERT INTO m SELECT CAST(jour AS DATE), numero, sens, role, nom FROM read_parquet('/tmp/x.parquet')")
    voulus = (datetime.date.today().year - 2009) * 4 + (datetime.date.today().month + 2) // 3
    print(f"{n} trimestres sur {voulus}", flush=True)
    if n < voulus:   # il manquerait des départs : des personnes parties seraient montrées en fonction
        print("trimestres manquants : rien n'est écrit"); return
    # Le dernier mouvement pour la même société, le même nom et la même fonction ; le même jour, le départ passe avant la nomination
    c.create_function("est_societe", lambda x: bool(SOCIETE.search(x)), ["VARCHAR"], "BOOLEAN")
    c.execute("""CREATE TABLE t AS SELECT 'es' pays, numero, CASE WHEN est_societe(nom) THEN 'societe' ELSE 'personne' END AS type, nom, NULL::VARCHAR numero_lie,
        role role_brut, jour depuis, 'BORME (Registro Mercantil, API ouverte du BOE)' AS source, 'réutilisation libre des données du BOE' licence
        FROM (SELECT * FROM m QUALIFY row_number() OVER (PARTITION BY numero, nom, regexp_replace(lower(role), '[^a-z]', '', 'g') ORDER BY jour DESC, sens DESC) = 1)
        WHERE sens = 1""")
    dirigeants.finir(c, "es")


if __name__ == "__main__":
    lire(sys.argv[2]) if sys.argv[1] == "lire" else assembler()

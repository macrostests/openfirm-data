"""OpenFirm Europe — qui contrôle qui au Royaume-Uni (Companies House, registre PSC), 28.12.2026.

Seulement les contrôles exercés par une société ou une entité : les personnes ne sont ni gardées ni comptées dans la sortie.
Sortie (R2) : _state/europe/gb/detentions.parquet et detentions_stats.json. Journal : totaux seulement.
detenteur_id est rempli seulement si le numéro britannique donné existe dans la base du registre (jamais d'après le nom).
"""
import io, json, re, sys, time, urllib.request, zipfile
from concurrent.futures import ThreadPoolExecutor
import duckdb, pandas as pd
from comptes import r2, SEAU, RACINE, UA

BASE = "https://download.companieshouse.gov.uk/"
GENRES = {b"corporate-entity-person-with-significant-control", b"legal-person-person-with-significant-control",
          b"corporate-entity-beneficial-owner", b"legal-person-beneficial-owner"}
RU = re.compile(r"ENGLAND|WALES|SCOTLAND|UNITED KINGDOM|\bUK\b|NORTHERN IRELAND|GREAT BRITAIN|COMPANIES HOUSE", re.I)


def ouvrir(u):
    return urllib.request.urlopen(urllib.request.Request(BASE + u, headers=UA), timeout=300).read()


def numero_gb(n):
    n = re.sub(r"[^A-Z0-9]", "", n.upper()) if isinstance(n, str) else ""   # absent : NaN dans pandas
    return n.zfill(8) if n.isdigit() and len(n) <= 8 else (n if re.fullmatch(r"[A-Z]{2}\d{6}", n) else None)


def partie(u):
    z = zipfile.ZipFile(io.BytesIO(ouvrir(u))); L = []
    for l in z.open(z.namelist()[0]):
        m = re.search(rb'"kind":"([^"]+)"', l)
        if not m or m.group(1) not in GENRES:
            continue
        r = json.loads(l); d = r["data"]; i = d.get("identification") or {}
        lieu = " ".join(str(i.get(k) or "") for k in ("country_registered", "place_registered"))
        L.append({"societe": r.get("company_number"), "detenteur": d.get("name"), "detenteur_numero_brut": i.get("registration_number"),
                  "detenteur_pays_brut": i.get("country_registered"), "detenteur_forme": i.get("legal_form"),
                  "britannique": bool(RU.search(lieu)), "nature": ";".join(d.get("natures_of_control") or []),
                  "depuis": d.get("notified_on"), "fin": d.get("ceased_on"), "genre": d["kind"]})
    return L


page = ouvrir("en_pscdata.html").decode()
liens = sorted(set(re.findall(r'href="(psc-snapshot-[^"]+_\d+of(\d+)\.zip)"', page)))
if not liens or len(liens) != int(liens[0][1]):
    raise RuntimeError(f"{len(liens)} parties trouvées, liste incomplète")
with ThreadPoolExecutor(3) as p:
    d = pd.DataFrame([x for L in p.map(partie, [u for u, _ in liens]) for x in L])
d["candidat"] = [numero_gb(n) if b else None for n, b in zip(d["detenteur_numero_brut"], d["britannique"])]
s3 = r2(); s3.download_file(SEAU, RACINE + "gb/entreprises.parquet", "/tmp/gb.parquet")
c = duckdb.connect(); c.register("d", d)
c.execute("CREATE TABLE b AS SELECT DISTINCT CAST(numero AS VARCHAR) numero FROM '/tmp/gb.parquet'")
c.execute("""CREATE TABLE f AS SELECT 'gb:' || societe AS id, detenteur, CASE WHEN b.numero IS NOT NULL THEN 'gb:' || b.numero END detenteur_id,
    detenteur_numero_brut, detenteur_pays_brut, detenteur_forme, nature, TRY_CAST(depuis AS DATE) depuis, TRY_CAST(d.fin AS DATE) fin, genre,
    societe IN (SELECT numero FROM b) societe_dans_la_base, 'Companies House, PSC' AS source, 'Open Government Licence v3.0' licence
    FROM d LEFT JOIN b ON b.numero = d.candidat AND d.candidat <> d.societe""")
un = lambda q: c.execute(q).fetchone()[0]
st = {"lu_le": time.strftime("%Y-%m-%d"), "parties": len(liens), "liens": un("SELECT count(*) FROM f"), "en_cours": un("SELECT count(*) FROM f WHERE fin IS NULL"),
      "en_cours_societe_dans_la_base": un("SELECT count(*) FROM f WHERE fin IS NULL AND societe_dans_la_base"),
      "en_cours_deux_fiches_reliees": un("SELECT count(*) FROM f WHERE fin IS NULL AND societe_dans_la_base AND detenteur_id IS NOT NULL"),
      "societes_controlees_en_cours": un("SELECT count(DISTINCT id) FROM f WHERE fin IS NULL AND societe_dans_la_base")}
print(json.dumps(st, indent=1), flush=True)
if st["liens"] < 800000:
    raise RuntimeError("moins de liens que prévu, rien n'est écrit")
c.execute("COPY (SELECT * FROM f ORDER BY id) TO '/tmp/det.parquet' (FORMAT parquet, COMPRESSION zstd)")
s3.upload_file("/tmp/det.parquet", SEAU, RACINE + "gb/detentions.parquet")
s3.put_object(Bucket=SEAU, Key=RACINE + "gb/detentions_stats.json", Body=json.dumps(st).encode())
print("écrit")

"""OpenFirm Europe — comptes annuels du Danemark (28.12.2026).

Source : index officiel des comptes publiés (Erhvervsstyrelsen, distribution.virk.dk, ouvert sans compte), puis le fichier XBRL de chaque dépôt.
Le dernier dépôt de chaque société est lu ; il donne l'exercice et le précédent. Les noms (dirigeant, réviseur) ne sont ni lus ni gardés.
Conditions d'usage : page du registre illisible depuis ici, à confirmer avant tout affichage.
Sortie R2 : _state/europe/dk/comptes_brut/<date>-<heure>.parquet, puis comptes.parquet par finir(). La récolte reprend où elle s'est arrêtée.
Usage : python europe/comptes_dk.py <minutes>
"""
import concurrent.futures, datetime, gzip, json, sys, time, urllib.request
import xml.etree.ElementTree as ET
import duckdb
from comptes import RACINE, SEAU, UA, finir, r2

INDEX, BRUT, FILS = "http://distribution.virk.dk/offentliggoerelser/_search", f"{RACINE}dk/comptes_brut/", 6
CHAMPS = [("numero", "VARCHAR"), ("debut", "DATE"), ("fin", "DATE"), ("consolide", "BOOLEAN"), ("devise", "VARCHAR"), ("chiffre_affaires", "DOUBLE"),
          ("resultat_net", "DOUBLE"), ("ebit", "DOUBLE"), ("total_actif", "DOUBLE"), ("capitaux_propres", "DOUBLE"), ("tresorerie", "DOUBLE"),
          ("effectif", "DOUBLE"), ("depose_le", "DATE"), ("document", "VARCHAR")]
ELEMENTS = {"Revenue": "chiffre_affaires", "ProfitLoss": "resultat_net", "ProfitLossFromOrdinaryOperatingActivities": "ebit", "Assets": "total_actif",
            "Equity": "capitaux_propres", "CashAndCashEquivalents": "tresorerie", "AverageNumberOfEmployees": "effectif"}
nom = lambda e: e.tag.split("}")[-1]


def lire(url, corps=None):
    for essai in range(4):
        try:
            q = urllib.request.Request(url, data=json.dumps(corps).encode() if corps else None,
                                       headers={**UA, **({"Content-Type": "application/json"} if corps else {})})
            with urllib.request.urlopen(q, timeout=90) as r:
                b = r.read()
            return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        except OSError as e:
            if essai == 3 or getattr(e, "code", 500) in (403, 404, 410):
                raise
            time.sleep(5 * 3 ** essai)


def extraire(xml, cvr, depose, document):
    """Faits sans dimension (comptes sociaux) ou avec la seule dimension « consolidé ». Deux valeurs différentes pour un même fait : laissé vide."""
    racine, contextes, unites = ET.fromstring(xml), {}, {}
    for e in racine:
        if nom(e) == "context":
            dims = [(x.get("dimension", "").split(":")[-1], (x.text or "").strip().split(":")[-1]) for x in e.iter() if nom(x) in ("explicitMember", "typedMember")]
            if any(d != "ConsolidatedSoloDimension" for d, _ in dims):
                continue
            t = {nom(x): (x.text or "").strip()[:10] for x in e.iter() if nom(x) in ("startDate", "endDate", "instant")}
            contextes[e.get("id")] = (t.get("startDate"), t.get("endDate") or t.get("instant"), any(m == "ConsolidatedMember" for _, m in dims))
        elif nom(e) == "unit":
            unites[e.get("id")] = next(((x.text or "").split(":")[-1] for x in e.iter() if nom(x) == "measure"), None)
    faits, periodes, devises = {}, {}, {}
    for e in racine:
        k, ctx = ELEMENTS.get(nom(e)), contextes.get(e.get("contextRef"))
        if not k or not ctx or not ctx[1]:
            continue
        try:
            v = float((e.text or "").strip())
        except ValueError:
            continue
        cle = ctx[1:]
        # Un compte couvre 25 à 550 jours : un cumul plus long ou un trimestre isolé n'est pas un exercice
        if ctx[0]:
            jours = (datetime.date.fromisoformat(ctx[1]) - datetime.date.fromisoformat(ctx[0])).days
            if not 25 <= jours <= 550:
                continue
            periodes.setdefault(cle, set()).add(ctx[0])
        faits.setdefault(cle, {}).setdefault(k, set()).add(v)
        if k != "effectif" and unites.get(e.get("unitRef")):
            devises.setdefault(cle, set()).add(unites[e.get("unitRef")])
    r = []
    for cle, f in faits.items():
        if len(periodes.get(cle, ())) != 1 or len(devises.get(cle, ())) != 1:
            continue    # bilan d'ouverture sans exercice, ou période et monnaie ambiguës
        u = {k: next(iter(v)) if len(v) == 1 else None for k, v in f.items()}
        r.append((cvr, min(periodes[cle]), cle[0], cle[1], next(iter(devises[cle])), *(u.get(x) for x, _ in CHAMPS[5:12]), depose, document))
    return r or [(cvr,) + (None,) * 11 + (depose, document)]


def lister(depuis):
    """Dernier dépôt XBRL de chaque société, jour par jour (moins de 10 000 dépôts par page, suite par search_after)."""
    derniers, jour = {}, depuis
    while jour <= datetime.date.today():
        suite, lus = None, 0
        while True:
            q = {"size": 3000, "track_total_hits": True, "_source": ["cvrNummer", "offentliggoerelsesTidspunkt", "dokumenter"],
                 "query": {"range": {"offentliggoerelsesTidspunkt": {"gte": f"{jour}T00:00:00.000Z", "lt": f"{jour + datetime.timedelta(1)}T00:00:00.000Z"}}},
                 "sort": [{"offentliggoerelsesTidspunkt": "asc"}, {"_id": "asc"}]}
            if suite:
                q["search_after"] = suite
            d = json.loads(lire(INDEX, q))["hits"]
            for h in d["hits"]:
                s = h["_source"]
                x = [y["dokumentUrl"] for y in s.get("dokumenter", []) if y.get("dokumentMimeType") == "application/xml" and y.get("dokumentType") == "AARSRAPPORT"]
                if x and s.get("cvrNummer"):
                    derniers[f"{int(s['cvrNummer']):08d}"] = (s["offentliggoerelsesTidspunkt"][:10], x[0])
            lus += len(d["hits"])
            if not d["hits"] or lus >= (d["total"]["value"] if isinstance(d["total"], dict) else d["total"]):
                break
            suite = d["hits"][-1]["sort"]
        jour += datetime.timedelta(1)
    return derniers


def main(minutes):
    limite, s3, c = time.time() + minutes * 60, r2(), duckdb.connect()
    c.execute(f"CREATE TABLE brut ({', '.join(' '.join(x) for x in CHAMPS)})")
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=BRUT):
        for o in p.get("Contents", []):
            s3.download_file(SEAU, o["Key"], "/tmp/k.parquet")
            c.execute("INSERT INTO brut BY NAME SELECT * FROM '/tmp/k.parquet'")
    lus = {x[0] for x in c.execute("SELECT DISTINCT document FROM brut").fetchall()}
    derniers = lister(datetime.date.today() - datetime.timedelta(550))
    suite = [(n, d, u) for n, (d, u) in derniers.items() if u not in lus]
    print("sociétés avec un compte XBRL depuis 18 mois :", len(derniers), "; à lire :", len(suite), flush=True)
    echecs, faits = {}, 0

    def un(x):
        if time.time() > limite:
            return None
        return extraire(lire(x[2]), x[0], x[1], x[2])
    with concurrent.futures.ThreadPoolExecutor(FILS) as pool:
        for i in range(0, len(suite), 3000):
            if time.time() > limite or sum(echecs.values()) > 0.2 * max(faits, 1000):
                break
            lot = []
            for f in [pool.submit(un, x) for x in suite[i:i + 3000]]:
                try:
                    r = f.result()
                    if r:
                        lot += r; faits += 1
                except (OSError, ET.ParseError, ValueError) as e:
                    k = f"{type(e).__name__} {getattr(e, 'code', '')}"; echecs[k] = echecs.get(k, 0) + 1
            if lot:
                c.execute(f"CREATE OR REPLACE TABLE lot ({', '.join(' '.join(x) for x in CHAMPS)})")
                c.executemany(f"INSERT INTO lot VALUES ({', '.join('?' * len(CHAMPS))})", lot)
                c.execute("COPY lot TO '/tmp/t.parquet' (FORMAT parquet, COMPRESSION zstd)"); c.execute("INSERT INTO brut SELECT * FROM lot")
                s3.upload_file("/tmp/t.parquet", SEAU, f"{BRUT}{time.strftime('%Y%m%d-%H%M%S')}.parquet")
    print("documents lus :", faits, "; échecs :", echecs, "; sans chiffres :", c.execute("SELECT count(*) FROM brut WHERE fin IS NULL").fetchone()[0], flush=True)
    # La base danoise vient du LEI : son « numero » est le LEI, le numéro CVR est dans « numero_registre »
    s3.download_file(SEAU, f"{RACINE}dk/entreprises.parquet", "/tmp/dk.parquet")
    c.execute("""CREATE TABLE lien AS SELECT lpad(CAST(numero_registre AS VARCHAR), 8, '0') cvr, min(CAST(numero AS VARCHAR)) fiche
        FROM '/tmp/dk.parquet' WHERE regexp_full_match(CAST(numero_registre AS VARCHAR), '[0-9]{7,8}') GROUP BY 1 HAVING count(DISTINCT numero) = 1""")
    c.execute("""CREATE TABLE t AS SELECT 'dk' pays, coalesce(fiche, numero) numero, debut, fin, consolide, devise, chiffre_affaires, resultat_net, NULL::DOUBLE ebitda, ebit, total_actif,
        capitaux_propres, tresorerie, effectif, NULL::DOUBLE endettement_pct, false resultat_confidentiel, depose_le,
        'Erhvervsstyrelsen, comptes publiés (XBRL)' AS source, 'à confirmer' licence FROM brut LEFT JOIN lien ON cvr = numero WHERE fin IS NOT NULL""")
    # Notre base danoise est partielle (le registre complet demande un compte) : les comptes sans fiche sont gardés, jamais affichables seuls
    finir(c, "dk", part_reliee=0.05, formes_individuelles=("FUKI", "Enkeltmandsvirksomhed"))


if __name__ == "__main__":
    main(float(sys.argv[1]))

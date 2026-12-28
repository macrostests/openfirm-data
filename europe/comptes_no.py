"""OpenFirm Europe — comptes annuels de Norvège (28.12.2026).

Source : API « nøkkeltall » du Regnskapsregisteret (NLOD), les trois derniers exercices d'une société par appel.
Limites écrites par le registre, par adresse : 30 appels par 30 s, 300 par 10 min, 15 000 par 12 h ; il conseille un appel toutes les 3 s environ.
On fait un seul appel à la fois, avec 3,2 s entre deux débuts d'appel. La récolte avance donc par tranches et reprend où elle s'est arrêtée.
Sortie R2 : _state/europe/no/comptes_brut/<date>-<heure>.parquet, puis comptes.parquet par finir(). Aucune personne n'est gardée.
Usage : python europe/comptes_no.py <minutes>
"""
import datetime, json, sys, time, urllib.error, urllib.request
import duckdb
from comptes import RACINE, SEAU, UA, finir, r2

URL = "https://data.brreg.no/regnskapsregisteret/regnskap/"
PAUSE, BRUT = 3.2, f"{RACINE}no/comptes_brut/"
CHAMPS = [("numero", "VARCHAR"), ("debut", "DATE"), ("fin", "DATE"), ("consolide", "BOOLEAN"), ("devise", "VARCHAR"), ("chiffre_affaires", "DOUBLE"),
          ("resultat_net", "DOUBLE"), ("ebit", "DOUBLE"), ("total_actif", "DOUBLE"), ("capitaux_propres", "DOUBLE"), ("tresorerie", "DOUBLE"), ("lu_le", "DATE")]


def val(o, *chemin):
    for k in chemin:
        o = o.get(k) if isinstance(o, dict) else None
    return o


def lignes(numero, comptes, jour):
    """Une ligne par exercice ; une société sans compte garde une ligne vide, pour ne pas être redemandée tout de suite."""
    r = []
    for x in comptes:
        res = x.get("resultatregnskapResultat") or {}
        r.append((numero, val(x, "regnskapsperiode", "fraDato"), val(x, "regnskapsperiode", "tilDato"), x.get("regnskapstype") == "KONSERN", x.get("valuta"),
                  val(res, "driftsresultat", "driftsinntekter", "sumDriftsinntekter"), res.get("aarsresultat"), val(res, "driftsresultat", "driftsresultat"),
                  val(x, "eiendeler", "sumEiendeler"), val(x, "egenkapitalGjeld", "egenkapital", "sumEgenkapital"),
                  val(x, "eiendeler", "sumBankinnskuddOgKontanter"), jour))
    return r or [(numero,) + (None,) * 10 + (jour,)]


def refusees_ok(refusees, nouvelles, jour):
    for n in refusees:
        nouvelles += lignes(n, [], jour)
    return []


def main(minutes):
    s3, c, jour = r2(), duckdb.connect(), datetime.date.today().isoformat()
    s3.download_file(SEAU, f"{RACINE}no/entreprises.parquet", "/tmp/no.parquet")
    fichiers = [o["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=BRUT) for o in p.get("Contents", [])]
    c.execute(f"CREATE TABLE brut ({', '.join(' '.join(x) for x in CHAMPS)})")
    for k in fichiers:
        s3.download_file(SEAU, k, "/tmp/k.parquet")
        c.execute("INSERT INTO brut BY NAME SELECT * FROM '/tmp/k.parquet'")
    # Sociétés tenues de déposer (AS, ASA et sociétés européennes) d'abord ; relues après onze mois
    suite = [x[0] for x in c.execute("""SELECT CAST(numero AS VARCHAR) n FROM '/tmp/no.parquet' WHERE statut = 'actif' 
        AND forme_brute IN ('ASA', 'AS', 'SE') AND n NOT IN (SELECT numero FROM brut WHERE lu_le > current_date - 330)
        ORDER BY forme_brute = 'AS', hash(n)""").fetchall()]
    formes = c.execute("SELECT forme_brute, count(*) FROM '/tmp/no.parquet' WHERE statut = 'actif' GROUP BY 1 ORDER BY 2 DESC LIMIT 6").fetchall()
    print("formes :", formes, "; restent à lire :", len(suite), flush=True)
    if not suite and not fichiers:
        raise RuntimeError("aucune société à lire : forme juridique non reconnue")
    fin, nouvelles, etats, erreurs, refusees = time.time() + minutes * 60, [], {}, 0, []
    for n in suite:
        if time.time() > fin:
            break
        t = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(URL + n, headers={**UA, "Accept": "application/json"}), timeout=60) as r:
                nouvelles += lignes(n, json.loads(r.read()), jour); e = 200
            erreurs, refusees = 0, refusees_ok(refusees, nouvelles, jour)
        except urllib.error.HTTPError as x:
            e = x.code
            if e == 404:
                nouvelles += lignes(n, [], jour); erreurs = 0
            elif e == 429:
                print("limite atteinte : arrêt", flush=True); etats[e] = 1; break
            else:
                # Le registre répond toujours 500 pour certaines sociétés (les banques et assurances ne sont pas dans cette API) : gardées vides si l'appel suivant marche
                erreurs += 1; refusees += [n] if e == 500 else []
        except (OSError, ValueError) as x:
            e, erreurs = type(x).__name__, erreurs + 1
        etats[e] = etats.get(e, 0) + 1
        if erreurs >= 30:
            print("trente échecs de suite : arrêt", flush=True); break
        time.sleep(max(0, PAUSE - (time.time() - t)))
    print("appels :", etats, flush=True)
    if nouvelles:
        c.executemany(f"INSERT INTO brut VALUES ({', '.join('?' * len(CHAMPS))})", nouvelles)
        c.execute(f"COPY (SELECT * FROM brut WHERE lu_le = DATE '{jour}' AND numero IN (SELECT unnest(?))) TO '/tmp/t.parquet' (FORMAT parquet, COMPRESSION zstd)",
                  [sorted({x[0] for x in nouvelles})])
        s3.upload_file("/tmp/t.parquet", SEAU, f"{BRUT}{time.strftime('%Y%m%d-%H%M%S')}.parquet")
    print("sociétés déjà lues :", c.execute("SELECT count(DISTINCT numero), count(DISTINCT CASE WHEN fin IS NOT NULL THEN numero END) FROM brut").fetchone(), flush=True)
    c.execute("""CREATE TABLE t AS SELECT 'no' pays, numero, debut, fin, consolide, devise, chiffre_affaires, resultat_net, NULL::DOUBLE ebitda, ebit, total_actif,
        capitaux_propres, tresorerie, NULL::DOUBLE effectif, NULL::DOUBLE endettement_pct, false resultat_confidentiel, NULL::DATE depose_le,
        'Regnskapsregisteret (Brønnøysundregistrene)' AS source, 'NLOD 2.0' licence FROM brut WHERE fin IS NOT NULL""")
    finir(c, "no", formes_individuelles=("ENK",))


if __name__ == "__main__":
    main(float(sys.argv[1]))

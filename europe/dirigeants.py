"""OpenFirm Europe — dirigeants et associés publiés par les registres (28.12.2026).

Seulement les pays dont la loi a été lue et le permet. Sortie privée dans R2 : _state/europe/<cc>/dirigeants.parquet et
dirigeants_stats.json (jamais servis par le Worker). Le journal (dépôt public) ne montre que des totaux et des libellés de fonction.
Gardé : nom, fonction, date d'entrée. Jamais lu ni gardé : numéro personnel (même masqué), naissance, tranche d'âge, adresse, contact.
Écartés : mineurs quand le registre permet de les voir, entreprises individuelles (la fiche est déjà une personne).
Deux personnes du même nom ne sont pas rapprochées.
Usage : python europe/dirigeants.py ee|br
"""
import base64, json, os, subprocess, sys, time, urllib.error, urllib.request, zipfile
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
    c.execute(f"""CREATE TABLE t AS SELECT 'br' pays, numero, CASE WHEN genre = '1' THEN 'societe' ELSE 'personne' END AS type,
        trim(nom) nom, lie numero_lie, coalesce(q.libelle, 'código ' || s.code) role_brut,
        TRY_CAST(try_strptime(depuis, '%Y%m%d') AS DATE) depuis,
        'Receita Federal do Brasil (dados abertos CNPJ, {mois})' AS source, 'ODbL (dados.gov.br)' licence
        FROM s LEFT JOIN q ON TRY_CAST(q.code AS INT) = TRY_CAST(s.code AS INT)""")


def finir(c, cc):
    s3 = r2()
    un = lambda q: c.execute(q).fetchone()
    lus = un("SELECT count(*) FROM t")[0]
    s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/base.parquet")
    c.execute("""CREATE TABLE b AS SELECT DISTINCT ON (numero) CAST(numero AS VARCHAR) numero, statut, coalesce(TRY_CAST(individuelle AS BOOLEAN), false) ind
        FROM read_parquet('/tmp/base.parquet')""")
    # Un nom de personne avec une longue suite de chiffres contient sans doute un numéro personnel : la ligne n'est pas gardée
    chiffres = un("SELECT count(*) FROM t WHERE type = 'personne' AND regexp_matches(nom, '[0-9]{5}')")[0]
    c.execute(f"""CREATE TABLE f AS SELECT DISTINCT t.pays || ':' || t.numero AS id, t.*, b.statut FROM t JOIN b USING (numero)
        WHERE NOT b.ind AND coalesce(nom, '') <> '' AND NOT (type = 'personne' AND regexp_matches(nom, '[0-9]{{5}}'))""")
    st = {"pays": cc, "lu_le": time.strftime("%Y-%m-%d"), "lignes_lues": lus, "noms_avec_numero_ecartes": chiffres,
          "sans_fiche": un("SELECT count(*) FROM t ANTI JOIN b USING (numero)")[0],
          "entreprises_individuelles_ecartees": un("SELECT count(*) FROM t JOIN b USING (numero) WHERE ind")[0]}
    st["lignes"], st["societes"], st["societes_actives"], st["personnes_lignes"], st["societes_liees_lignes"] = un("""SELECT count(*),
        count(DISTINCT numero), count(DISTINCT CASE WHEN statut = 'actif' THEN numero END), count_if(type = 'personne'), count_if(type = 'societe') FROM f""")
    st["actives_dans_la_base"] = un("SELECT count(*) FROM b WHERE statut = 'actif' AND NOT ind")[0]
    st["fonctions"] = {str(a): n for a, n in c.execute("SELECT role_brut, count(*) FROM f GROUP BY 1 ORDER BY 2 DESC LIMIT 25").fetchall()}
    print(json.dumps(st, ensure_ascii=False, indent=1), flush=True)
    from botocore.exceptions import ClientError
    try:
        avant = json.loads(s3.get_object(Bucket=SEAU, Key=f"{RACINE}{cc}/dirigeants_stats.json")["Body"].read())["lignes"]
    except ClientError as e:
        if e.response["Error"]["Code"] not in ("NoSuchKey", "404"):
            raise
        avant = 0
    if not st["lignes"] or st["lignes"] < 0.8 * avant or st["sans_fiche"] > 0.5 * lus:
        raise RuntimeError(f"{cc} : {st['lignes']} lignes contre {avant} avant, {st['sans_fiche']} sans fiche ; rien n'est écrit")
    c.execute(f"COPY (SELECT {COLONNES} FROM f ORDER BY numero) TO '/tmp/dirigeants.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/dirigeants.parquet", SEAU, f"{RACINE}{cc}/dirigeants.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}{cc}/dirigeants_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print(f"écrit : {RACINE}{cc}/dirigeants.parquet, {os.path.getsize('/tmp/dirigeants.parquet') / 1e6:.0f} Mo", flush=True)


if __name__ == "__main__":
    cc = sys.argv[1]
    con = duckdb.connect("/tmp/dirigeants.duckdb")
    con.execute("SET memory_limit='10GB'")
    {"ee": estonie, "br": bresil}[cc](con)
    finir(con, cc)

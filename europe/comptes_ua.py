"""OpenFirm Europe — comptes annuels des sociétés d'Ukraine (30.12.2026).

Source : service fiscal, « Фінансова звітність підприємств » (data.gov.ua, CC BY) : un fichier XML par dépôt, formes 1 et 2 et formes simplifiées.
Seuls le numéro de la société (8 chiffres), l'année et les lignes chiffrées sont lus : ni directeur, ni comptable, ni adresse, ni téléphone.
Lignes officielles : 1300 total du bilan, 1495 capitaux propres, 1165 trésorerie, 2000 chiffre d'affaires, 2190/2195 résultat d'exploitation, 2350/2355 résultat net. Milliers de hryvnias.
Usage : python europe/comptes_ua.py
"""
import json, multiprocessing as mp, os, re, sys, time, urllib.request, zipfile
import duckdb
from comptes import UA, finir, telecharger

JEU = "https://data.gov.ua/api/3/action/package_show?id=7436ae83-dfc1-4836-9962-8af3e831c522"
LIGNE = re.compile(rb"<([AB])(\d{4})(?:_([3456]))?(?:\s[^>]*)?>\s*(-?\(?[\d.,\s]+\)?)\s*</")
VOULU = {b"1300", b"1495", b"1165", b"2000", b"2190", b"2195", b"2350", b"2355"}
_z = {}


def valeur(b):
    s = re.sub(rb"[\s()]", b"", b).replace(b",", b".")
    try:
        return float(s) * (-1 if b.strip().startswith(b"(") else 1)
    except ValueError:
        return None


def un(a):
    chemin, nom = a
    try:
        if chemin not in _z:
            _z.clear(); _z[chemin] = zipfile.ZipFile(chemin)
        x = _z[chemin].read(nom)
        t = lambda k: (re.search(rb"<" + k + rb"(?:\s[^>]*)?>\s*([^<]*?)\s*<", x) or [None, b""])[1]
        n = t(b"FIRM_EDRPOU") or t(b"TIN")
        if not re.fullmatch(rb"\d{8}", n):
            return [], b"numero"    # 10 chiffres : une personne, jamais gardée
        if t(b"PERIOD_MONTH") not in (b"12", b""):
            return [], b"mois"
        an, bilan, resultat = int(t(b"PERIOD_YEAR") or 0), {}, {}
        lignes = [(c, k, s, valeur(v)) for c, k, s, v in LIGNE.findall(x) if k in VOULU]
        r = []
        codes = {k for _, k, _, _ in lignes}
        entier = set(re.findall(rb"<[AB](\d{4})", x))
        if b"1300" in codes and b"1900" in entier:
            for c, k, s, v in lignes:
                if k[:1] == b"1":    # bilan : colonne A ou 3 = début d'année, colonne B ou 4 = fin d'année
                    bilan.setdefault(an if (s or (b"4" if c == b"B" else b"3")) == b"4" else an - 1, {})[k] = v
        if b"2000" in entier and b"2290" in entier or b"2350" in codes:
            for c, k, s, v in lignes:
                if k[:1] == b"2":    # résultat : colonne A ou 3 = l'année, colonne B ou 4 = la précédente
                    resultat.setdefault(an if (s or (b"3" if c == b"A" else b"4")) == b"3" else an - 1, {})[k] = v
        for y in set(bilan) | set(resultat):
            d = {**bilan.get(y, {}), **resultat.get(y, {})}
            perte = lambda p, m: d[p] if d.get(p) else (-abs(d[m]) if d.get(m) else d.get(p))
            r.append((n.decode(), y, y == an, d.get(b"2000"), perte(b"2350", b"2355"), perte(b"2190", b"2195"), d.get(b"1300"), d.get(b"1495"), d.get(b"1165")))
        return r, t(b"C_DOC") + t(b"C_DOC_SUB")
    except Exception:
        return [], b"illisible"


def main():
    c = duckdb.connect("/tmp/comptes.duckdb"); c.execute("SET memory_limit='10GB'")
    c.execute("CREATE TABLE l (numero VARCHAR, an INT, direct BOOLEAN, ca DOUBLE, rn DOUBLE, ebit DOUBLE, actif DOUBLE, cp DOUBLE, tr DOUBLE)")
    j = json.loads(urllib.request.urlopen(urllib.request.Request(JEU, headers=UA), timeout=180).read())["result"]
    if not (j.get("license_id") or "").startswith("cc-by"):
        raise RuntimeError("licence changée")
    # Formes 3 à 6 (flux, capital, annexes) : pas lues
    L = [x["url"] for x in j["resources"] if re.search(r"/(f-i_|f-ii_|f-i-m|f-i-ms|fin_zvit)[^/]*\.zip$", x["url"])]
    print("archives :", len(L), "sur", len(j["resources"]), flush=True)
    for u in L:
        telecharger(u, "/tmp/u.zip")
        with zipfile.ZipFile("/tmp/u.zip") as z:
            noms = z.namelist()
            if any(n.lower().endswith(".zip") for n in noms):
                lots = []
                for i, n in enumerate(noms):
                    if n.lower().endswith(".zip") and not re.search(r"S010(03|04|05|06|33)\d+\.zip$", n):
                        with z.open(n) as e, open(f"/tmp/i{i}.zip", "wb") as s:
                            while b := e.read(1 << 22):
                                s.write(b)
                        lots.append(f"/tmp/i{i}.zip")
            else:
                lots = ["/tmp/u.zip"]
        docs, L2 = {}, 0
        for p in lots:
            with zipfile.ZipFile(p) as z:
                m = [x for x in z.namelist() if x.lower().endswith(".xml")]
            with mp.Pool(4) as pool, open("/tmp/l.csv", "w") as s:
                for r, k in pool.imap_unordered(un, [(p, x) for x in m], chunksize=500):
                    docs[k.decode("latin-1")] = docs.get(k.decode("latin-1"), 0) + 1
                    for x in r:
                        s.write(",".join("" if v is None else str(v) for v in x) + "\n"); L2 += 1
            if os.path.getsize("/tmp/l.csv"):    # une archive sans bilan ni résultat (annexes) ne donne aucune ligne
                c.execute("INSERT INTO l SELECT * FROM read_csv('/tmp/l.csv', header=false, auto_detect=false, delim=',', nullstr='', columns={'a':'VARCHAR','b':'INT','c':'BOOLEAN','d':'DOUBLE','e':'DOUBLE','f':'DOUBLE','g':'DOUBLE','h':'DOUBLE','i':'DOUBLE'})")
            os.remove(p)
        print(u.rsplit("/", 1)[-1], ": dépôts par forme", dict(sorted(docs.items(), key=lambda t: -t[1])[:12]), "; lignes", L2, flush=True)
    # Contrôle du sens des colonnes : le début d'année d'un bilan doit égaler la fin d'année du bilan d'avant
    print("bilans comparables d'une année à l'autre, dont égaux :", c.execute("""SELECT count(*), count_if(abs(a.actif - b.actif) <= 0.01 * abs(a.actif)) FROM l a JOIN l b USING (numero, an)
        WHERE a.direct AND NOT b.direct AND a.actif > 0 AND b.actif IS NOT NULL""").fetchone())
    print("chiffres d'affaires comparables, dont égaux :", c.execute("""SELECT count(*), count_if(abs(a.ca - b.ca) <= 0.01 * abs(a.ca)) FROM l a JOIN l b USING (numero, an)
        WHERE a.direct AND NOT b.direct AND a.ca > 0 AND b.ca IS NOT NULL""").fetchone(), flush=True)
    # Le dépôt de l'année prime sur la colonne comparative ; deux valeurs directes différentes : la plus grande forme n'est pas devinée, la valeur reste vide
    v = lambda k: f"CASE WHEN count({k}) FILTER (direct) > 0 THEN CASE WHEN min({k}) FILTER (direct) = max({k}) FILTER (direct) THEN max({k}) FILTER (direct) END WHEN min({k}) = max({k}) THEN max({k}) END * 1000"
    c.execute(f"""CREATE TABLE t AS SELECT 'ua' pays, numero, make_date(an, 1, 1) debut, make_date(an, 12, 31) fin, NULL::BOOLEAN consolide, 'UAH' devise, {v('ca')} chiffre_affaires, {v('rn')} resultat_net,
        NULL::DOUBLE ebitda, {v('ebit')} ebit, {v('actif')} total_actif, {v('cp')} capitaux_propres, {v('tr')} tresorerie, NULL::DOUBLE effectif, NULL::DOUBLE endettement_pct,
        false resultat_confidentiel, NULL::DATE depose_le, 'Service fiscal d''Ukraine, états financiers des entreprises (data.gov.ua)' AS source, 'CC BY' licence
        FROM l WHERE an BETWEEN 2015 AND 2026 GROUP BY numero, an""")
    finir(c, "ua")


if __name__ == "__main__":
    main()

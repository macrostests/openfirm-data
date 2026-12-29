"""Carte du monde automatique (21.12.2026, demande de Louis : « tous les pays, de manière automatique »).

Assemble, pour CHAQUE pays récolté, les points de la carte 3D : registre national quand il existe, sinon socle GLEIF (LEI).
Entrées : europe/villes/*.json (villes et nombre de sociétés actives), europe/villes/resume.json, europe/formes/resume.json,
europe/cadence.json. Sortie : europe/carte/monde.json (comptes et coordonnées seulement, aucun nom de personne).
Lancé chaque nuit après les récoltes (europe-carte.yml) ; rien n'est publié sur le site."""
import datetime, glob, json, math, os, re

GRANDES = [("Tokyo", 139.69, 35.69), ("Osaka", 135.50, 34.69), ("Nagoya", 136.91, 35.18), ("Yokohama", 139.64, 35.44),
           ("Sapporo", 141.35, 43.06), ("Fukuoka", 130.40, 33.59), ("New York", -73.97, 40.71), ("Tel Aviv", 34.78, 32.08),
           ("Buenos Aires", -58.38, -34.60), ("Londres", -0.12, 51.51), ("Mexico", -99.13, 19.43), ("Toronto", -79.38, 43.65)]
# cadres des États américains récoltés : un point hors de son État vient d'une ville homonyme mal reliée
ETATS = {"ca-on": (-95.2, 41.6, -74.3, 56.9), "ca-nt": (-136.6, 59.9, -101.9, 78.8), "ca-ab": (-120.1, 48.9, -109.9, 60.1), "ca-bc": (-139.1, 48.2, -114.0, 60.1), "us-ny": (-79.8, 40.4, -71.8, 45.1), "us-co": (-109.1, 36.9, -102.0, 41.1), "us-or": (-124.7, 41.9, -116.4, 46.3),
         "us-nj": (-75.6, 38.9, -73.9, 41.4), "us-id": (-117.3, 41.9, -111.0, 49.1), "us-ct": (-73.8, 40.9, -71.7, 42.1), "us-ia": (-96.7, 40.3, -90.1, 43.6),
         "us-tx": (-106.7, 25.8, -93.5, 36.6), "us-pa": (-80.6, 39.7, -74.6, 42.4), "us-ak": (-180.0, 51.0, -129.9, 71.5), "us-de": (-75.8, 38.4, -75.0, 39.9),
         "us-al": (-88.6, 30.1, -84.8, 35.1), "us-az": (-114.9, 31.2, -108.9, 37.1), "us-ar": (-94.7, 32.9, -89.5, 36.6), "us-ca": (-124.6, 32.4, -114.0, 42.1), "us-fl": (-87.7, 24.3, -79.9, 31.1), "us-ga": (-85.7, 30.3, -80.7, 35.1), "us-hi": (-160.4, 18.8, -154.7, 22.4), "us-il": (-91.6, 36.9, -87.4, 42.6), "us-in": (-88.2, 37.7, -84.7, 41.9), "us-ks": (-102.2, 36.9, -94.5, 40.1), "us-ky": (-89.7, 36.4, -81.9, 39.2), "us-la": (-94.2, 28.8, -88.7, 33.1), "us-me": (-71.2, 42.9, -66.8, 47.6), "us-md": (-79.6, 37.8, -74.9, 39.8), "us-ma": (-73.6, 41.1, -69.8, 43.0), "us-mi": (-90.5, 41.6, -82.3, 48.4), "us-mn": (-97.4, 43.4, -89.4, 49.5), "us-ms": (-91.8, 30.0, -88.0, 35.1), "us-mo": (-95.9, 35.9, -89.0, 40.7), "us-mt": (-116.2, 44.3, -103.9, 49.1), "us-ne": (-104.2, 39.9, -95.2, 43.1), "us-nv": (-120.1, 34.9, -113.9, 42.1), "us-nh": (-72.7, 42.6, -70.5, 45.4), "us-nm": (-109.2, 31.2, -102.9, 37.1), "us-nc": (-84.5, 33.7, -75.3, 36.7), "us-nd": (-104.2, 45.8, -96.4, 49.1), "us-oh": (-84.9, 38.3, -80.4, 42.1), "us-ok": (-103.1, 33.5, -94.3, 37.1), "us-ri": (-72.0, 41.0, -71.0, 42.1), "us-sc": (-83.5, 32.0, -78.4, 35.3), "us-sd": (-104.2, 42.4, -96.3, 46.0), "us-tn": (-90.5, 34.9, -81.5, 36.8), "us-ut": (-114.2, 36.9, -108.9, 42.1), "us-vt": (-73.6, 42.6, -71.4, 45.1), "us-va": (-83.8, 36.4, -75.1, 39.6), "us-wa": (-124.9, 45.4, -116.8, 49.1), "us-wv": (-82.8, 37.1, -77.6, 40.7), "us-wi": (-93.0, 42.4, -86.7, 47.2), "us-wy": (-111.2, 40.9, -103.9, 45.1)}
NOMS = {"Žabovřesky": "Brno", "Blanchardstown": "Dublin"}
# villes homonymes mal placées, repérées à la main (coordonnées corrigées)
CORR = {("us", "Wilmington"): (-75.55, 39.74)}
GARDER = 400


def dist_km(a, b):
    return math.hypot((a[0] - b[0]) * 111 * math.cos(math.radians(b[1])), (a[1] - b[1]) * 111)


def points(cc, noms):
    d = []
    for n in noms:
        x = json.load(open(f"europe/villes/{n}.json"))
        if n in ETATS:
            a, b, c, e = ETATS[n]
            x = [v for v in x if a <= v[1] <= c and b <= v[2] <= e]
        d += x
    agg = {}
    for nom, lon, lat, n in d:
        nom = re.sub(r"^(Paris|Lyon|Marseille) \d+(er|e) Arrondissement$", r"\1", nom)
        nom = NOMS.get(nom, nom)
        if (cc, nom) in CORR:
            lon, lat = CORR[(cc, nom)]
        a = agg.setdefault(nom, [nom, 0.0, 0.0, 0])
        a[1] += lon * n; a[2] += lat * n; a[3] += n
    d = sorted(([k, a[1] / a[3], a[2] / a[3], a[3]] for k, a in agg.items() if a[3] > 0), key=lambda x: -x[3])
    res = []
    for x in d:   # lieux à moins de 10 km : un seul point
        for y in res:
            if dist_km((x[1], x[2]), (y[1], y[2])) < 10:
                y[3] += x[3]; break
        else:
            res.append(list(x))
    for r in res:
        for nom, lo, la in GRANDES:
            if dist_km((r[1], r[2]), (lo, la)) < 15:
                r[0] = nom; break
    fus = {}
    for r in res:
        if r[0] in fus:
            fus[r[0]][3] += r[3]
        else:
            fus[r[0]] = list(r)
    res = sorted(fus.values(), key=lambda x: -x[3])
    return [[r[0], round(r[1], 4), round(r[2], 4), int(r[3])] for r in res[:GARDER]]


def main():
    cad = json.load(open("europe/cadence.json"))
    nationaux = {k[:2] for k in cad if not k.startswith("_") and k != "monde"} | {"es", "pl", "do"}
    nationaux |= {c for v in cad.values() if isinstance(v, dict) for c in v.get("donne", [])}   # 23.12 : une récolte peut donner plusieurs territoires
    # 23.12 : listes de fournisseurs, marchés publics, bâtiment et Banque mondiale : ce n'est pas un registre national, la carte ne doit pas le dire
    listes = re.compile(r"(?i)marchés publics|fournisseurs|soumissionnaires|bâtiment|banque mondiale")
    vrais = {c for k, v in cad.items() if isinstance(v, dict) and not listes.search(v.get("registre", "")) for c in (v.get("donne") or [k[:2]])}
    nationaux -= {c for v in cad.items() if isinstance(v[1], dict) and listes.search(v[1].get("registre", "")) for c in (v[1].get("donne") or [v[0][:2]])} - vrais
    nationaux -= {c for v in cad.values() if isinstance(v, dict) for c in v.get("partiels", [])}   # Wallis-et-Futuna : part INSEE seulement
    vres = json.load(open("europe/villes/resume.json")) if os.path.exists("europe/villes/resume.json") else {}
    fres = json.load(open("europe/formes/resume.json")) if os.path.exists("europe/formes/resume.json") else {}
    par = {}
    for f in sorted(glob.glob("europe/villes/*.json")):
        n = os.path.basename(f)[:-5]
        if n != "resume":
            par.setdefault(n[:2], []).append(n)
    out = {}
    for cc, noms in sorted(par.items()):
        if any("-" in n for n in noms):   # États américains : on additionne les États, pas le socle LEI « us »
            noms = [n for n in noms if "-" in n]
        pts = points(cc, noms)
        if not pts:
            continue
        src = "national" if cc in nationaux else "lei"
        actives = None
        if cc in fres and fres[cc].get("actives_par_categorie"):
            actives = int(sum(fres[cc]["actives_par_categorie"].values()))
        elif cc in vres:
            actives = int(vres[cc].get("sieges_actifs") or 0) or None
        elif all(n in vres for n in noms):
            actives = int(sum(vres[n].get("sieges_actifs") or 0 for n in noms)) or None
        out[cc] = {"source": src, "actives": actives, "places": int(sum(p[3] for p in pts)), "points": pts}
    doc = {"maj": datetime.date.today().isoformat(), "pays": len(out),
           "nationaux": sum(1 for v in out.values() if v["source"] == "national"),
           "lei": sum(1 for v in out.values() if v["source"] == "lei"), "carte": out}
    os.makedirs("europe/carte", exist_ok=True)
    json.dump(doc, open("europe/carte/monde.json", "w"), ensure_ascii=False, separators=(",", ":"))
    print(f"carte : {doc['pays']} pays ({doc['nationaux']} registres nationaux, {doc['lei']} socle LEI)", flush=True)


if __name__ == "__main__":
    main()

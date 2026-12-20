"""Points de la vidéo v2 : toutes les villes récoltées (registres nationaux + socle LEI), monde entier."""
import json, glob, math
ETATS = {"us-ny": (-79.8, 40.4, -71.8, 45.1), "us-co": (-109.1, 36.9, -102.0, 41.1), "us-or": (-124.7, 41.9, -116.4, 46.3),
         "us-ct": (-73.8, 40.9, -71.7, 42.1), "us-ia": (-96.7, 40.3, -90.1, 43.6)}
par = {}
for f in sorted(glob.glob('/home/claude/openfirm-data/europe/villes/*.json')):
    n = f.split('/')[-1][:-5]
    if n == 'resume': continue
    par.setdefault(n[:2], []).append(n)
out = []; pays = {}
for cc, noms in par.items():
    if any('-' in n for n in noms): noms = [n for n in noms if '-' in n]
    tot = 0
    for n in noms:
        x = json.load(open('/home/claude/openfirm-data/europe/villes/%s.json' % n))
        if n in ETATS:
            a, b, c, e = ETATS[n]; x = [v for v in x if a <= v[1] <= c and b <= v[2] <= e]
        for nom, lon, lat, k in x:
            if k > 0 and -180 <= lon <= 180 and -90 <= lat <= 90:
                out.append((round(lon, 4), round(lat, 4), int(k), cc)); tot += k
    pays[cc] = tot
# la Suisse (registre d'origine d'OpenFirm) : les 2 109 communes de la carte 3D, 798 979 sociétés actives
out = [x for x in out if x[3] != 'ch']
for nom, lon, lat, k in json.load(open('/home/claude/carte3d/communes.json')):
    if k > 0:
        out.append((round(lon, 4), round(lat, 4), int(k), 'ch'))
json.dump(out, open('points.json', 'w'), separators=(',', ':'))
print(len(out), 'points', len(pays), 'pays', sum(pays.values()), 'entrées placées')

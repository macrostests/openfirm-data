"""Vidéo OpenFirm Monde (20.12.2026) : vrais liens société mère -> filiale (GLEIF niveau 2, CC0), agrégés par paire de villes.
Sortie : europe/video_liens.json (comptes et coordonnées de villes seulement, aucun nom)."""
import glob, json, math, os, unicodedata
import boto3, pandas as pd

cli = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                   aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                   region_name="auto")
for f in ("lei", "liens_lei"):
    cli.download_file("openfirm-site", f"_state/europe/monde/{f}.parquet", f"/tmp/{f}.parquet")
lei = pd.read_parquet("/tmp/lei.parquet", columns=["LEI", "Entity.LegalAddress.Country", "Entity.LegalAddress.City"])
r = pd.read_parquet("/tmp/liens_lei.parquet")
r = r[r["Relationship.RelationshipType"] == "IS_DIRECTLY_CONSOLIDATED_BY"]
if "Relationship.RelationshipStatus" in r:
    r = r[r["Relationship.RelationshipStatus"].fillna("ACTIVE") == "ACTIVE"]

def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower().strip()
    return " ".join(s.replace("-", " ").split())

coords, grande = {}, {}
for f in glob.glob("europe/villes/*.json"):
    cc = os.path.basename(f)[:2].upper()
    for nom, lon, lat, n in json.load(open(f)):
        k = (cc, norm(nom))
        if k not in coords or n > coords[k][2]:
            coords[k] = (lon, lat, n)
        if cc not in grande or n > grande[cc][2]:
            grande[cc] = (lon, lat, n)
pos = {}
for l, cc, ville in zip(lei["LEI"], lei["Entity.LegalAddress.Country"], lei["Entity.LegalAddress.City"]):
    c = coords.get((cc, norm(ville))) or grande.get(cc)
    if c:
        pos[l] = (round(c[0], 2), round(c[1], 2))
paires, total, places = {}, 0, 0
for a, b in zip(r["Relationship.StartNode.NodeID"], r["Relationship.EndNode.NodeID"]):
    total += 1
    pa, pb = pos.get(b), pos.get(a)      # mère (b) -> filiale (a)
    if not pa or not pb:
        continue
    places += 1
    d = math.hypot((pa[0] - pb[0]) * math.cos(math.radians(pa[1])), pa[1] - pb[1]) * 111
    if d < 150:
        continue
    paires[(pa, pb)] = paires.get((pa, pb), 0) + 1
top = sorted(paires.items(), key=lambda x: -x[1])[:1500]
out = {"source": "GLEIF niveau 2 (CC0), relations IS_DIRECTLY_CONSOLIDATED_BY actives", "liens_directs": total, "places": places,
       "paires_distantes": len(paires), "liens_distants": sum(paires.values()),
       "paires": [[a[0], a[1], b[0], b[1], n] for (a, b), n in top]}
json.dump(out, open("europe/video_liens.json", "w"), separators=(",", ":"))
print({k: v for k, v in out.items() if k != "paires"}, flush=True)

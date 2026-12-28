"""Colonnes et taille des jeux ouverts qui nomment des dirigeants. Noms de colonnes et totaux seulement, jamais une valeur."""
import gzip, io, json, re, urllib.request
import xml.etree.ElementTree as ET
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def lire(u, n=None):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
        return r.read(n) if n else r.read()


for cc, dom, i in (("us-ny", "data.ny.gov", "n9v6-gdp6"), ("us-ct", "data.ct.gov", "ka36-64k6"), ("us-or", "data.oregon.gov", "tckn-sxa6"),
                   ("us-pa", "data.pa.gov", "xvd7-5r2c"), ("co", "www.datos.gov.co", "c82u-588k")):
    try:
        j = json.loads(lire(f"https://{dom}/api/views/{i}.json"))
        print(cc, "|", j.get("name"), "|", (j.get("license") or {}).get("name"), j.get("licenseId"), "|", j.get("rowsUpdatedAt"), flush=True)
        print("  ", [c.get("fieldName") for c in j.get("columns", [])])
        print("   lignes :", lire(f"https://{dom}/resource/{i}.json?$select=count(*)").decode()[:80], flush=True)
    except Exception as e:
        print(cc, type(e).__name__, str(e)[:120], flush=True)

for q in ("autoridades igj", "entidades constituidas igj", "registro nacional sociedades"):
    try:
        j = json.loads(lire("https://datos.jus.gob.ar/api/3/action/package_search?rows=5&q=" + q.replace(" ", "+")))["result"]
        for p in j["results"]:
            print("ar |", p["name"], "|", p.get("license_id"), "|", [(r.get("name"), r.get("format")) for r in p["resources"]][:12], flush=True)
    except Exception as e:
        print("ar", type(e).__name__, str(e)[:120], flush=True)

try:
    l = json.loads(lire("https://dataor.justice.cz/api/3/action/package_list"))["result"]
    actuels = [x for x in l if "-actual-" in x]
    print("cz |", len(l), "jeux,", len(actuels), "actuels, formes", sorted({x.split("-")[0] for x in l}), "années", sorted({x.rsplit("-", 1)[-1] for x in l}), flush=True)
    j = json.loads(lire("https://dataor.justice.cz/api/3/action/package_show?id=" + [x for x in actuels if x.startswith("as-")][-1]))["result"]
    print("  ", j.get("license_id"), j.get("license_title"), [(r.get("format"), r.get("url")) for r in j["resources"]], flush=True)
    u = [r["url"] for r in j["resources"] if r["url"].endswith(".xml.gz") or r["url"].endswith(".xml")][0]
    b = lire(u); b = gzip.decompress(b) if u.endswith(".gz") else b
    chemins, pile, types = {}, [], {}
    for ev, e in ET.iterparse(io.BytesIO(b), events=("start", "end")):
        if ev == "start":
            pile.append(e.tag); k = "/".join(pile[1:]); chemins[k] = chemins.get(k, 0) + 1
        else:
            if pile[-2:] == ["udajTyp", "kod"]:
                types[e.text] = types.get(e.text, 0) + 1
            pile.pop()
    print("   Mo :", len(b) // 1_000_000, "; types :", sorted(types.items(), key=lambda x: -x[1])[:60])
    print("   chemins :", sorted(chemins.items(), key=lambda x: -x[1])[:90], flush=True)
except Exception as e:
    print("cz", type(e).__name__, str(e)[:150], flush=True)

"""Données publiques pour les estimations d'emplois et de chiffre d'affaires (sociétés seulement).
1) OFS, STATENT : établissements et emplois par canton, division économique (NOGA) et classe de taille (pxweb).
2) Wikidata : sociétés avec un IDE suisse (P4829) et un nombre d'employés (P1128) ou un chiffre d'affaires (P2139),
   pour mesurer l'erreur des estimations. Licence CC0. Aucune donnée de personne."""
import csv, io, json, os, sys, time, requests
S = requests.Session(); S.headers["User-Agent"] = "OpenFirm/1.0 (https://openfirm.ch ; estimations, donnees publiques)"
OUT = "estimations/"
# 1) STATENT (tables 101 : canton × division ; 107 et 109 : classes de taille), dernière année seulement
for T in ("px-x-0602010000_101", "px-x-0602010000_107", "px-x-0602010000_109"):
    U = "https://www.pxweb.bfs.admin.ch/api/v1/fr/%s/%s.px" % (T, T)
    r = S.get(U, timeout=60)
    print(T, "méta", r.status_code)
    if r.status_code != 200:
        continue
    meta = r.json()
    json.dump(meta, open(OUT + T + "_meta.json", "w"), ensure_ascii=False, indent=1)
    q = []
    for v in meta["variables"]:
        codes = v["values"]
        if v.get("time") or v["code"].lower() in ("jahr", "année", "anno", "year"):
            codes = codes[-1:]
        q.append({"code": v["code"], "selection": {"filter": "item", "values": codes}})
        print("  ", v["code"], "|", v["text"], "|", len(v["values"]), "->", len(codes), v["valueTexts"][:3])
    for fmt in ("csv", "json-stat2"):
        r = S.post(U, json={"query": q, "response": {"format": fmt}}, timeout=180)
        print("  données", fmt, r.status_code, len(r.content))
        if r.status_code == 200:
            open(OUT + T + (".csv" if fmt == "csv" else ".json"), "wb").write(r.content)
            break
        time.sleep(5)
# 2) Wikidata
if os.path.exists(OUT + "wikidata.json"): sys.exit(0)

Q = """SELECT ?e ?ide ?emp ?empDate ?ca ?caDate ?unit WHERE {
  ?e wdt:P4829 ?ide .
  OPTIONAL { ?e p:P1128 ?s1 . ?s1 ps:P1128 ?emp . OPTIONAL { ?s1 pq:P585 ?empDate } }
  OPTIONAL { ?e p:P2139 ?s2 . ?s2 psv:P2139 ?v2 . ?v2 wikibase:quantityAmount ?ca ; wikibase:quantityUnit ?unit . OPTIONAL { ?s2 pq:P585 ?caDate } }
  FILTER(BOUND(?emp) || BOUND(?ca))
}"""
for essai in range(3):
    r = S.get("https://query.wikidata.org/sparql", params={"query": Q, "format": "json"}, timeout=180,
              headers={"Accept": "application/sparql-results+json"})
    if r.status_code == 200: break
    time.sleep(20)
print("Wikidata", r.status_code, len(r.content))
rows = [{k: b[k]["value"] for k in b} for b in r.json()["results"]["bindings"]] if r.status_code == 200 else []
json.dump(rows, open(OUT + "wikidata.json", "w"), ensure_ascii=False)
print("lignes Wikidata", len(rows), "entités", len({x["e"] for x in rows}))

"""Données publiques pour les estimations d'emplois et de chiffre d'affaires (sociétés seulement).
1) OFS, STATENT : établissements et emplois par canton, division économique (NOGA) et classe de taille (pxweb).
2) Wikidata : sociétés avec un IDE suisse (P4829) et un nombre d'employés (P1128) ou un chiffre d'affaires (P2139),
   pour mesurer l'erreur des estimations. Licence CC0. Aucune donnée de personne."""
import csv, io, json, sys, time, requests
S = requests.Session(); S.headers["User-Agent"] = "OpenFirm/1.0 (https://openfirm.ch ; estimations, donnees publiques)"
OUT = "estimations/"
# 1) STATENT
T = "px-x-0602050000_102"
U = "https://www.pxweb.bfs.admin.ch/api/v1/fr/%s/%s.px" % (T, T)
meta = S.get(U, timeout=60).json()
json.dump(meta, open(OUT + "statent_meta.json", "w"), ensure_ascii=False, indent=1)
q = []
for v in meta["variables"]:
    codes = v["values"]
    if v.get("time") or "nn" in v["code"].lower() or "jahr" in v["code"].lower() or "year" in v["text"].lower() or "année" in v["text"].lower():
        codes = codes[-1:]
    q.append({"code": v["code"], "selection": {"filter": "item", "values": codes}})
    print(v["code"], v["text"], len(v["values"]), "->", len(codes))
r = S.post(U, json={"query": q, "response": {"format": "csv"}}, timeout=180)
print("STATENT", r.status_code, len(r.content))
open(OUT + "statent.csv", "wb").write(r.content)
# 2) Wikidata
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

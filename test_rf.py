"""Test (aucune donnée gardée) : quelles rubriques d'amtsblattportal publient des acquisitions d'immeubles
(art. 970a CC), dans quels cantons, combien par jour. Sortie : codes, libellés de rubrique et comptes seulement."""
import collections, datetime as dt, json, sys, time
import requests
S = requests.Session(); S.headers["User-Agent"] = "OpenFirm-test/0.1 (comptage de rubriques)"
B = "https://amtsblattportal.ch/api/v1"
def get(u, p=None):
    for a in range(5):
        r = S.get(u, params=p, headers={"Accept": "application/json"}, timeout=90)
        if r.status_code == 200: return r.json()
        print("HTTP", r.status_code, u, file=sys.stderr); time.sleep(3 * 2 ** a)
    return None
# 1) libellés des rubriques
lib = {}
for path in ("/rubrics", "/rubrics?tenant=kabs", "/tenants"):
    j = get(B + path)
    print("##", path, "->", type(j).__name__, (len(j) if isinstance(j, (list, dict)) else ""))
    if isinstance(j, list):
        for x in j[:400]:
            if isinstance(x, dict) and x.get("code"):
                n = x.get("name") or x.get("title") or {}
                lib[x["code"]] = n.get("fr") or n.get("de") if isinstance(n, dict) else str(n)
                for s in x.get("subRubrics") or []:
                    if isinstance(s, dict) and s.get("code"):
                        m = s.get("name") or s.get("title") or {}
                        lib[s["code"]] = m.get("fr") or m.get("de") if isinstance(m, dict) else str(m)
print("libellés connus :", len(lib))
mots = ("grund", "immob", "immeub", "foncier", "handänd", "eigentum", "fondi", "propriet", "transfert", "erwerb", "acquisi")
for k, v in sorted(lib.items()):
    if v and any(m in v.lower() for m in mots): print("RUBRIQUE", k, "=", v)
# 2) comptes sur 10 jours ouvrables, toutes rubriques
cpt = collections.Counter(); cant = collections.defaultdict(collections.Counter)
j0 = dt.date(2026, 11, 23)
for i in range(14):
    d = (j0 + dt.timedelta(days=i)).isoformat(); page = 0
    while True:
        j = get(B + "/publications", [("publicationStates", "PUBLISHED"), ("publicationDate.start", d), ("publicationDate.end", d),
                                      ("pageRequest.size", "200"), ("pageRequest.page", str(page))])
        if not j: break
        for c in j.get("content", []):
            m = c["meta"]; k = "%s/%s" % (m.get("rubric"), m.get("subRubric"))
            cpt[k] += 1
            for ca in m.get("cantons") or ["?"]: cant[k][ca] += 1
        page += 1
        if page * 200 >= j.get("total", 0) or not j.get("content"): break
    time.sleep(0.3)
print("## rubrique/sous-rubrique : publications sur 14 jours (23.11–6.12.2026) ; cantons")
for k, n in cpt.most_common(120):
    r, s = k.split("/")
    print(k, n, lib.get(s) or lib.get(r) or "", dict(cant[k].most_common(8)))

"""Sonde : forme des marchés de Moldavie et d'Équateur (champs et formats seulement)."""
import json, gzip, re, collections, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
f = lambda x: re.sub("[0-9]", "9", re.sub("[A-Za-z]", "A", str(x)))[:44]
for i in (34, 110):
    z = gzip.GzipFile(fileobj=urllib.request.urlopen(urllib.request.Request(f"https://data.open-contracting.org/en/publication/{i}/download?name=2026.jsonl.gz", headers=UA), timeout=60))
    st, cle, ex, n = collections.Counter(), collections.Counter(), [], 0
    for l in z:
        r = json.loads(l); n += 1
        if n > 4000: break
        for a in r.get("awards") or []:
            st[a.get("status")] += 1; cle.update(a.keys())
            if len(ex) < 4 and a.get("suppliers"): ex.append([f(y.get("id")) for y in a["suppliers"]][:2] + [[f(p.get("id")), p.get("roles"), (p.get("identifier") or {}).get("scheme"), f((p.get("identifier") or {}).get("id"))] for p in r["parties"] if "supplier" in p.get("roles", [])][:2])
        for k in r.get("contracts") or []: cle["c:" + ",".join(sorted(k))[:150]] += 1
    print("##", i, n, st.most_common(6), cle.most_common(22), ex)

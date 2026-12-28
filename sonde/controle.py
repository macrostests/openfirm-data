"""Sonde du Danemark : volumes par an, éléments XBRL des comptes récents, conditions d'usage. Totaux et noms d'éléments seulement."""
import collections, gzip, json, re, sys, time, urllib.request
import xml.etree.ElementTree as ET
sys.path.insert(0, "europe")
from comptes import UA
U = "http://distribution.virk.dk/offentliggoerelser/_search"


def lire(url, corps=None):
    r = urllib.request.Request(url, data=json.dumps(corps).encode() if corps else None, headers={**UA, **({"Content-Type": "application/json"} if corps else {})})
    with urllib.request.urlopen(r, timeout=90) as x: b = x.read()
    return gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b


for a in ("2026-07-01", "2026-01-01", "2025-07-01", "2025-01-01", "2024-01-01"):
    d = json.loads(lire(U, {"size": 0, "track_total_hits": True, "query": {"bool": {"must": [{"range": {"offentliggoerelsesTidspunkt": {"gte": a}}}, {"match": {"dokumenter.dokumentMimeType": "xml"}}]}}}))
    print("## depuis", a, d["hits"]["total"], flush=True)
for u in ("https://datacvr.virk.dk/artikel/vilkaar-og-betingelser", "https://datacvr.virk.dk/artikel/system-til-system-adgang-til-regnskabsdata"):
    try: t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", lire(u).decode("utf8", "replace")))); print("##", u, len(t), t[:6000])
    except Exception as e: print("##", u, repr(e))
n, types, mimes, dims, unites, t0 = collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), collections.Counter(), time.time()
d = json.loads(lire(U, {"size": 120, "query": {"range": {"offentliggoerelsesTidspunkt": {"gte": "2026-06-01", "lte": "2026-07-15"}}}, "_source": ["dokumenter", "offentliggoerelsestype"]}))
lus = 0
for h in d["hits"]["hits"]:
    types[h["_source"].get("offentliggoerelsestype")] += 1
    for x in h["_source"]["dokumenter"]: mimes[(x["dokumentMimeType"], x["dokumentType"])] += 1
    x = [x for x in h["_source"]["dokumenter"] if x["dokumentMimeType"] == "application/xml"]
    if not x or lus >= 60: continue
    r = ET.fromstring(lire(x[0]["dokumentUrl"])); lus += 1
    for e in {e.tag.split("}")[-1] for e in r if e.get("contextRef")}: n[e] += 1
    for e in r.iter():
        if e.tag.endswith("explicitMember"): dims[(e.get("dimension") or "").split(":")[-1]] += 1
        if e.tag.endswith("}measure"): unites[e.text] += 1
print("## lus", lus, f"{lus / (time.time() - t0):.1f}/s", types, mimes); print("## dimensions", dims.most_common(12)); print("## unités", unites.most_common(8))
print("## éléments", [k for k in n.most_common(400) if re.search(r"^(Revenue|ProfitLoss|Assets|Equity|Cash|AverageNumber|GrossProfit|GrossResult|ProfitLossFromOrd|IdentificationNumber|ReportingPeriod|Liabilit)", k[0])])

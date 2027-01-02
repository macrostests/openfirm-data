# Hawaï : sources ouvertes de l'État, des comtés et listes fédérales (le registre de l'État n'est pas lu)
import io, json, re, urllib.parse


def sonde(R):
    P = R.Poli(); pd = R.pd
    def j(u, **k):
        c, e, b = P.lire(u, **k); return c, b
    def essai(f, *a):
        try:
            f(*a)
        except Exception as x:
            print("  !", a[:1], type(x).__name__, str(x)[:160], flush=True)
    def soc(h, i):
        c, b = j(f"https://{h}/api/views/{i}.json"); v = json.loads(b); print(i, c, v.get("name"), v.get("assetType"), v.get("license"), v.get("rowsUpdatedAt"), [(x["fieldName"], (x.get("cachedContents") or {}).get("non_null")) for x in v.get("columns", [])][:40], str(v.get("metadata", {}).get("accessPoints"))[:200])
        c, b = j(f"https://{h}/resource/{i}.csv?$limit=3"); print(c, b[:900].decode("utf-8", "replace"))
    essai(lambda h: soc(h, "9k54-ztb8"), "data.honolulu.gov")
    def cat(d, q):
        c, b = j("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": d, "q": q, "limit": 40})); print(d, q, c, [(x["resource"]["id"], x["resource"]["name"][:50], x["resource"]["type"][:4], str(x["resource"].get("updatedAt"))[:7]) for x in json.loads(b)["results"]])
    for q in ("business", "license", "vendor", "contractor"):
        essai(cat, "data.honolulu.gov", q)
    def ck(q):
        c, b = j("https://opendata.hawaii.gov/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 40})); r = json.loads(b)["result"]; print("CKAN", q, r["count"], [(x["name"][:55], str(x.get("metadata_modified"))[:7], [y.get("format") for y in x["resources"]][:3]) for x in r["results"]])
    for q in ("business", "license", "vendor", "company", "contractor", "facility permit", "liquor", "food establishment"):
        essai(ck, q)
    def ag(q):
        c, b = j("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q, "num": 30, "f": "json"})); r = json.loads(b); print("ArcGIS", q, r.get("total"), [(x["id"], x["title"][:50], x["owner"][:20], x.get("url", "") and x["url"][:110]) for x in r.get("results", [])])
    for q in ('(honolulu OR hawaii OR maui OR kauai) AND (businesses OR "business license" OR "liquor license") AND type:"Feature Service"', '(title:hawaii OR title:honolulu OR title:maui) title:business type:"Feature Service"'):
        essai(ag, q)

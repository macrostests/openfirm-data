# Nouveau-Mexique : sources ouvertes des villes et de l'État, et listes fédérales (le registre de l'État n'est pas lu)
import io, json, re, urllib.parse


def sonde(R):
    P = R.Poli(); pd = R.pd
    def essai(f, *a):
        try:
            f(*a)
        except Exception as x:
            print("  !", a[:1], type(x).__name__, str(x)[:160], flush=True)
    def page(u):
        c, e, b = P.lire(u, maxi=300000); h = b.decode("utf-8", "replace"); print(u, c, e.get("Content-Type"), e.get("Content-Length"), e.get("Last-Modified"), len(b), list(dict.fromkeys(re.findall(r'href="([^"]+)"', h)))[:40] if "<a" in h else h[:700], flush=True)
    for u in ("https://data.cabq.gov/business/busregistration/", "https://data.cabq.gov/business/", "https://data.cabq.gov/government/vendorcheckbook/", "https://data.cabq.gov/business/foodinspections/", "https://albuquerquenm-cc.connect.socrata.com/", "https://www.cabq.gov/abq-data/abq-data-disclaimer-1"):
        essai(page, u)
    def cat(d, q):
        c, e, b = P.lire("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({**({"domains": d} if d else {}), "q": q, "limit": 40})); r = json.loads(b); print(d, q, c, r.get("resultSetSize"), [(x["metadata"]["domain"], x["resource"]["id"], x["resource"]["name"][:50], str(x["resource"].get("updatedAt"))[:7]) for x in r.get("results", [])], flush=True)
    for d, q in (("albuquerquenm-cc.connect.socrata.com", "business"), ("", "new mexico business"), ("", "albuquerque business"), ("", "santa fe business license"), ("", "las cruces business")):
        essai(cat, d, q)
    def ag(q):
        c, e, b = P.lire("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q, "num": 40, "f": "json"})); r = json.loads(b); print("ArcGIS", q, r.get("total"), [(x["id"], x["title"][:50], x["owner"][:20], (x.get("url") or "")[:110]) for x in r.get("results", [])], flush=True)
    for q in ('("new mexico" OR albuquerque OR "santa fe" OR "las cruces" OR "rio rancho") AND ("business license" OR "business registration" OR businesses) AND type:"Feature Service"', '(title:albuquerque OR title:"las cruces" OR title:"santa fe" OR title:"new mexico") title:business type:"Feature Service"', '"new mexico" AND ("liquor license" OR cannabis OR contractors) AND type:"Feature Service"'):
        essai(ag, q)
    def ck(u):
        c, e, b = P.lire(u); r = json.loads(b)["result"]; print(u, r["count"], [(x["name"][:60], str(x.get("metadata_modified"))[:7]) for x in r["results"]], flush=True)
    for q in ("business", "license", "vendor"):
        essai(ck, "https://opendata.nm.gov/api/3/action/package_search?rows=30&q=" + q)

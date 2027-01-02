import io, json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def voir(u, **k):
        try:
            c, e, b = P.lire(u, **k); print("==", c, len(b), e.get("Content-Type"), u[:150], flush=True); return c, b
        except Exception as x:
            print("==", type(x).__name__, str(x)[:200], u[:150], flush=True); return 0, b""
    for u in ("https://dor.georgia.gov/active-tobacco-licenses", "https://dor.georgia.gov/alcohol-tobacco", "https://dor.georgia.gov/node/26916"):
        c, b = voir(u); t = b.decode("utf-8", "replace")
        print([(h[-110:], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:70]) for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S) if re.search("download|licen|active|report|list", h)][:30])
    for i in ("covid-19-eidl", "covid-19-eidl-advance", "7-a-504-foia"):
        c, b = voir("https://data.sba.gov/api/3/action/package_show?id=" + i)
        try:
            d = json.loads(b)["result"]; print(d.get("license_title"), d.get("metadata_modified")); [print("  ", r["name"][:80], r["format"], r.get("size"), r["url"]) for r in d["resources"]]
        except Exception as x:
            print(type(x).__name__)
    vus = set()
    for q in ("business license Georgia", "occupational tax certificate", "business licenses Atlanta", "businesses Gwinnett", "business license Savannah", "business licenses Cobb County", "business license DeKalb County", "business license Augusta Georgia", "business licenses Columbus Georgia", "Georgia alcohol license", "active businesses Georgia county"):
        c, b = voir("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": f'{q} AND type:"Feature Service" AND access:public', "bbox": "-85.7,30.3,-80.8,35.1", "num": 40, "f": "json"}))
        for r in (json.loads(b).get("results", []) if c == 200 else []):
            if r["id"] not in vus and re.search(r"(?i)busin|licen|occupat|employer|compan", r["title"]):
                vus.add(r["id"]); print("  ", r["title"][:70], "|", r["owner"][:25], "|", r.get("url"))
    for q in ("georgia business", "us companies registry", "business entities secretary of state", "us business registry", "corporations georgia", "state business filings"):
        c, b = voir("https://huggingface.co/api/datasets?" + urllib.parse.urlencode({"search": q, "limit": 30}))
        if c == 200:
            print("  ", [d["id"] for d in json.loads(b)])

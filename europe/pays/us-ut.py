"""Utah : recherche de listes ouvertes d'entreprises (le registre de l'État répond 403)."""
import json, re, urllib.parse


def chercher(R, mots, socles, termes):
    P = R.Poli()
    def j(u):
        try:
            c, e, b = P.lire(u, timeout=60)
            return json.loads(b) if c == 200 else print("  code", c, u[:110])
        except Exception as x:
            print("  ", type(x).__name__, str(x)[:110], u[:90])
    print("== Socrata")
    for d in socles:
        for q in ("business license", "business entity", "corporation", "contractor", "vendor"):
            r = j("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": d, "search_context": d, "q": q, "limit": 12, "only": "dataset"}))
            for x in (r or {}).get("results", []):
                x = x["resource"]; print(d, q, "|", x["id"], x["name"][:70], str(x.get("data_updated_at"))[:10], (x.get("columns_name") or [])[:6])
    print("== ArcGIS"); vu = set()
    for q in mots:
        r = j("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q + ' (type:"Feature Service" OR type:"CSV" OR type:"Microsoft Excel" OR type:"Map Service")', "num": 40, "f": "json"}))
        print("-", q, (r or {}).get("total"))
        for x in (r or {}).get("results", []):
            if x["id"] not in vu:
                vu.add(x["id"]); print(x["id"], x["type"][:9], x["title"][:60], "|", x["owner"][:25], R.time.strftime("%Y-%m", R.time.gmtime(x["modified"] / 1000)), (x.get("url") or "")[-90:])
    print("== HF, GitHub, Zenodo")
    for q in termes:
        for x in j("https://huggingface.co/api/datasets?" + urllib.parse.urlencode({"search": q, "limit": 20})) or []:
            print("hf", q, x["id"])
        for x in (j("https://api.github.com/search/repositories?" + urllib.parse.urlencode({"q": q, "per_page": 15})) or {}).get("items", []):
            print("gh", q, x["full_name"], str(x["description"])[:90], x["size"])
        for x in ((j("https://zenodo.org/api/records?" + urllib.parse.urlencode({"q": f'"{q}"', "size": 8})) or {}).get("hits") or {}).get("hits", []):
            print("zen", q, x["id"], x["metadata"]["title"][:90])


def sonde(R):
    chercher(R, ['"business licenses" utah', '"business license" "salt lake"', "businesses utah county", "businesses provo OR orem OR ogden OR sandy OR lehi OR draper", "employers utah", "utah firmfind"],
             ["opendata.utah.gov", "opendata.slcgov.com", "data.slcgov.com"], ["utah business entities", "utah corporations", "utah business registry"])

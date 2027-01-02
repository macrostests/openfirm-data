"""Nouvelle-Écosse et provinces voisines : recherche de listes ouvertes."""
import json, re, urllib.parse

QS = ("business licence", "business license", "business registry", "corporate registry", "corporations", "companies", "business directory", "contractors", "cooperatives", "suppliers", "payments vendors", "licensed")


def essai(P, t, u, f):
    try:
        c, e, b = P.lire(u, timeout=60)
        if c != 200:
            print(t, "HTTP", c, len(b)); return
        f(b)
    except Exception as x:
        print(t, type(x).__name__, str(x)[:120])


def sonde(R):
    P = R.Poli()
    vus = set()
    for dom in ("data.novascotia.ca", "data.winnipeg.ca", "gnb.socrata.com", "data.princeedwardisland.ca"):
        for q in QS:
            def f(b):
                for r in json.loads(b)["results"]:
                    x = r["resource"]
                    if x["id"] not in vus and x["type"] in ("dataset", "file", "href"):
                        vus.add(x["id"]); print(dom, x["id"], x["type"], x["name"][:80], "|", x.get("updatedAt", "")[:10])
            essai(P, dom, f"https://api.us.socrata.com/api/catalog/v1?domains={dom}&search_context={dom}&limit=12&q=" + urllib.parse.quote(q), f)
    for dom in ("open.yukon.ca",):
        for q in QS[:9]:
            def f(b):
                for r in json.loads(b)["result"]["results"]:
                    if r["id"] not in vus:
                        vus.add(r["id"]); print(dom, r["name"][:80], [(z.get("format"), z.get("url", "")[-60:]) for z in r["resources"]][:2])
            essai(P, dom, f"https://{dom}/data/api/3/action/package_search?rows=10&q=" + urllib.parse.quote(q), f)
    for q in ("manitoba business licence", "saskatchewan business licence", "saskatoon business", "regina business licence", "halifax business", "newfoundland business directory", "st. john's business", "moncton business", "fredericton business licence", "saint john business", "whitehorse business licence", "charlottetown business", "brandon business licence"):
        def f(b):
            for r in json.loads(b)["results"]:
                if r["id"] not in vus:
                    vus.add(r["id"]); print("arcgis", r["id"], r["type"], r["title"][:70], "|", r["owner"], "|", (r.get("url") or "")[:110])
        essai(P, "arcgis", "https://www.arcgis.com/sharing/rest/search?f=json&num=12&q=" + urllib.parse.quote(f'{q} type:"Feature Service"'), f)

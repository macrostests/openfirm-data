"""Virginie : listes officielles de l'État et des villes (le registre de la SCC refuse les robots)."""
import json, re, urllib.parse


def essai(P, u, maxi=None, **k):
    try:
        c, e, b = P.lire(u, maxi=maxi, **k); print(c, len(b), e.get("Content-Type"), u[:150]); return b if c == 200 else b""
    except Exception as x:
        print("ERR", type(x).__name__, str(x)[:120], u[:150]); return b""


def sonde(R):
    P = R.Poli(); vus = set()
    for q in ("business license", "businesses", "eVA procurement", "vendor", "corporation", "licensee", "contractors", "ABC license", "SWaM", "new business", "payments"):
        b = essai(P, "https://data.virginia.gov/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 25}))
        try:
            r = json.loads(b)["result"]
        except Exception:
            continue
        print("##", q, r["count"])
        for p in r["results"]:
            if p["id"] in vus:
                continue
            vus.add(p["id"]); print(" ", p["title"][:80], "|", (p.get("organization") or {}).get("title", "")[:35], "|", p.get("license_title"), "|", p.get("metadata_modified", "")[:10], "|", [(x.get("format"), x["url"][:130]) for x in p["resources"][:1]], len(p["resources"]))
    for u in ("https://www.dpor.virginia.gov/RegulantLists", "https://www.dpor.virginia.gov/Records-and-Documents/Regulant-List", "https://www.norfolk.gov/4022/New-Business-Listings-By-Month", "https://directory.sbsd.virginia.gov/", "https://www.abc.virginia.gov/licenses"):
        h = essai(P, u).decode("utf-8", "replace"); L = re.findall(r'href="([^"]+)"[^>]*>([^<]{2,80})', h)
        print([(a[:110], t.strip()[:45]) for a, t in L if re.search(r"(?i)\.(txt|csv|xlsx?|zip|pdf)|list|director|download|DocumentCenter", a + t)][:45])
    for q in ("virginia business license", "business licenses norfolk", "fairfax business", "loudoun business", "chesapeake business license", "virginia beach business license"):
        b = essai(P, "https://hub.arcgis.com/api/v3/datasets?" + urllib.parse.urlencode({"q": q, "page[size]": 20}))
        try:
            for d in json.loads(b)["data"]:
                a = d["attributes"]; print("  ", str(a.get("name"))[:60], "|", str(a.get("source"))[:40], "|", a.get("recordCount"), "|", a.get("url"))
        except Exception as x:
            print(type(x).__name__)

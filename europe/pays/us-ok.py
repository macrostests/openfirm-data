"""Oklahoma : sources ouvertes de l'État et des villes (le fichier du registre est payant)."""
import json, re, urllib.parse


def _voir(P, R, t, u, n=300, maxi=3000000, **k):
    try:
        c, e, b = P.lire(u, maxi=maxi, timeout=60, **k); print("##", t, c, e.get("Content-Type"), e.get("Content-Length"), len(b), flush=True); return b
    except R.Refus as x:
        print("##", t, "REFUS", x)
    except Exception as x:
        print("##", t, type(x).__name__, str(x)[:150])


def _liens(b, u, m):
    for a in dict.fromkeys(re.findall(r'href="([^"]+)"', (b or b"").decode("utf-8", "replace"))):
        if re.search(m, a, re.I):
            print("   ", urllib.parse.urljoin(u, a)[:220])


def sonde(R):
    P = R.Poli()
    for q in ("vendor payments", "license", "business", "permit holders", "contractor"):
        b = _voir(P, R, "ckan " + q, "https://data.ok.gov/api/3/action/package_search?rows=60&q=" + urllib.parse.quote(q))
        try:
            r = json.loads(b)["result"]; print(r["count"])
            for x in r["results"]:
                print("  ", x["name"][:70], x.get("license_title"), x.get("metadata_modified", "")[:10], [(y.get("format"), y["url"][:130]) for y in x["resources"][:2]])
        except Exception as x:
            print("  illisible", type(x).__name__, (b or b"")[:150])
    for u, m in (("https://oklahoma.gov/omma/about/licensing-and-tax-data.html", r"pdf|xls|csv|list|licen"), ("https://oklahoma.gov/omes/newsroom/2026/oklahoma-expands-public-access-to-state-spending-data.html", r"spend|check|data|vendor"),
                 ("https://oktap.tax.ok.gov/OkTAP/Web/?Link=PublicReports", "."), ("https://www.oid.ok.gov/licensing-and-education/list-of-licensees", r"pdf|xls|csv|list"), ("https://data.okc.gov/portal/page/api", "."),
                 ("https://licensing.ok.gov", ".")):
        _liens(_voir(P, R, u, u), u, m)
    for d in ("data.ok.gov", "data.arkansas.gov", "data.littlerock.gov"):
        b = _voir(P, R, "socrata " + d, f"https://api.us.socrata.com/api/catalog/v1?domains={d}&limit=100&only=datasets")
        try:
            for x in json.loads(b)["results"]:
                n = x["resource"]
                if re.search(r"(?i)business|licen|vendor|permit|compan|contract", n["name"]):
                    print("  ", n["id"], n["name"][:80], n["updatedAt"][:10])
        except Exception as x:
            print("  illisible", type(x).__name__)
    for q in ("Oklahoma business licenses", "Oklahoma businesses", "Tulsa business", "Oklahoma marijuana licensed", "Arkansas business licenses", "Arkansas businesses", "Little Rock business", "Fayetteville business license"):
        b = _voir(P, R, "agol " + q, "https://www.arcgis.com/sharing/rest/search?f=json&num=25&q=" + urllib.parse.quote(f'{q} AND type:"Feature Service" AND access:public'))
        try:
            for x in json.loads(b)["results"]:
                print("  ", x["title"][:70], "|", x["owner"][:25], (x.get("url") or "")[:140], (x.get("licenseInfo") or "")[:40])
        except Exception as x:
            print("  illisible", type(x).__name__)

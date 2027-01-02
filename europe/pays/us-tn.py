"""Tennessee : recherche de listes officielles d'entreprises (le registre de l'État n'est pas lu)."""
import json, re, urllib.parse


def essai(P, R, u, maxi=None):
    try:
        c, e, b = P.lire(u, maxi=maxi, timeout=90); print("==", u[:170], c, e.get("Content-Type"), e.get("Content-Length"), len(b), flush=True); return b if c == 200 else b""
    except R.Refus as x:
        print("== REFUS", x, flush=True)
    except Exception as x:
        print("==", u[:150], type(x).__name__, str(x)[:120], flush=True)
    return b""


def sonde(R):
    P = R.Poli()
    for u in ("https://www.tn.gov/commerce/resources-services/downloadable-reports.html", "https://www.tn.gov/transparenttn/finances/checkbook.html"):
        t = essai(P, R, u).decode("utf8", "replace")
        L = [(re.sub(r"<[^>]+>|\s+", " ", x)[:70].strip(), h[:170]) for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S) if re.search(r"(?i)xls|csv|zip|txt|report|download|roster|checkbook|vendor|data\.|tableau", h)]
        for l in list(dict.fromkeys(L))[:45]:
            print("  ", l)
    B = "https://tnmap.tn.gov/arcgis/rest/services/COMMUNITY/TN_GOV_PORTAL_TDCI_BUSINESSES/MapServer"
    try:
        for l in json.loads(essai(P, R, B + "/layers?f=json") or b"{}").get("layers", []):
            n = essai(P, R, f"{B}/{l['id']}/query?where=1%3D1&returnCountOnly=true&f=json")
            print("  couche", l["id"], l["name"], n[:80], [f["name"] for f in l.get("fields") or []][:40])
    except Exception as x:
        print(type(x).__name__, x)
    for q in ('"business license" (Tennessee OR Nashville OR Memphis OR Knoxville OR Chattanooga)', 'businesses (Tennessee OR Nashville OR Memphis OR "Shelby County" OR Knoxville OR Chattanooga OR Clarksville OR Murfreesboro OR Franklin)'):
        b = essai(P, R, "https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q + ' type:"Feature Service"', "f": "json", "num": 40}))
        for r in json.loads(b or b"{}").get("results", []):
            print("  ", r["title"][:60], "|", r["owner"][:25], "|", r.get("url"))
    for dom in ("data.chattanooga.gov", "www.chattadata.org", "data.nashville.gov", "data.memphistn.gov", "data.tn.gov"):
        b = essai(P, R, f"https://{dom}/api/catalog/v1?" + urllib.parse.urlencode({"domains": dom, "search_context": dom, "q": "business", "limit": 25}))
        try:
            for r in json.loads(b or b"{}").get("results", []):
                print("  ", r["resource"]["id"], r["resource"]["name"][:70], r["resource"]["updatedAt"][:10])
        except Exception:
            print("   pas de JSON", re.sub(rb"\s+", b" ", b[:100]))

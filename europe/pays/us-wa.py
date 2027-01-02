"""État de Washington : jeux ouverts de l'État et des villes (numéro UBI)."""
import json, re, urllib.parse


def js(P, u):
    c, e, b = P.lire(u)
    try:
        return json.loads(b)
    except Exception:
        print("non json", c, len(b), u[:120]); return {}


def sonde(R):
    P = R.Poli(); q = urllib.parse.quote
    print("== Socrata")
    vus = set(); M = re.compile(r"(?i)\bubi\b|unified.?business|ubi_?(num|nbr|no)|business.?name|legal.?name|company|licensee|vendor.?name|entity.?name|taxpayer")
    for d in ("data.wa.gov", "data.seattle.gov", "data.kingcounty.gov", "data.everettwa.gov", "data.bellevuewa.gov", "data.lacity.org"[:0]):
        if not d:
            continue
        for t in ("ubi", "unified business identifier", "business license", "contractor", "corporation", "vendor", "employer", "licensee", "reseller", "charity"):
            try:
                j = js(P, f"https://api.us.socrata.com/api/catalog/v1?domains={d}&search_context={d}&only=dataset&limit=60&q={q(t)}")
            except Exception as x:
                print(d, type(x).__name__, str(x)[:80]); break
            for r in j.get("results", []):
                o = r["resource"]; c = o.get("columns_field_name") or []
                if o["id"] in vus or not any(M.search(x) for x in c):
                    continue
                vus.add(o["id"]); ubi = [x for x in c if "ubi" in x.lower() and "public" not in x.lower()]
                print(d[5:12], o["id"], o["name"][:70], str(o.get("data_updated_at"))[:10], "UBI", ubi[:2], [x[:22] for x in c][:9] if ubi else "")
    print("== ArcGIS")
    for t in ('"business license" washington', 'UBI business washington', 'business licenses tacoma', 'business licenses spokane', 'business licenses vancouver wa', 'business licenses bellevue', 'washington businesses DOR', 'businesses "king county"'):
        try:
            j = js(P, f"https://www.arcgis.com/sharing/rest/search?f=json&num=25&q={q(t + ' AND type:\"Feature Service\"')}")
        except Exception as x:
            print(type(x).__name__, str(x)[:80]); break
        for r in j.get("results", []):
            if re.search(r"(?i)business|ubi|licen", r["title"]) and r["id"] not in vus:
                vus.add(r["id"]); print("arcgis", r["id"], r["title"][:60], r["owner"][:25], (r.get("url") or "")[:110])
    print("== divers")
    for u in ("https://huggingface.co/api/datasets?search=washington%20business&limit=30", "https://api.github.com/search/repositories?q=washington+state+ubi+business", "https://zenodo.org/api/records?q=%22washington%20state%22%20business%20registry&size=10"):
        try:
            j = js(P, u); L = j if isinstance(j, list) else j.get("items") or (j.get("hits") or {}).get("hits") or []
            print(u[:40], [str(x.get("id") if "hugging" in u else x.get("full_name") or x.get("title"))[:70] for x in L][:25])
        except Exception as x:
            print(type(x).__name__, str(x)[:80])
    for u in ("https://dor.wa.gov/", "https://secure.dor.wa.gov/gteunauth/_/", "https://lcb.wa.gov/records/frequently-requested-lists", "https://services3.arcgis.com/SCwJH1pD8WSn5T5y/ArcGIS/rest/services/Business_Licenses/FeatureServer?f=json", "https://fortress.wa.gov/"):
        try:
            c, e, b = P.lire(u); print(u, c, len(b), re.findall(r'href="([^"]*\.(?:csv|xlsx?|zip|txt))"', b.decode("utf8", "replace"))[:25], b[:200] if "f=json" in u else "")
        except Exception as x:
            print(u, type(x).__name__, str(x)[:80])

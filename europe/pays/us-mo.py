"""Missouri (us-mo) : données ouvertes de l'État, de Kansas City et de Saint-Louis."""
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def essai(u, **k):
        try:
            c, e, b = P.lire(u, **k); return c, e, b
        except R.Refus as x:
            print("REFUS", str(x)[:150])
        except Exception as x:
            print("ERR", u[:80], type(x).__name__, str(x)[:100])
        return 0, {}, b""
    for dom in ("data.mo.gov", "data.kcmo.org"):
        vus = {}
        for q in ("license", "business", "corporation", "vendor", "tax", "contractor", "employer", "expenditures"):
            c, e, b = essai(f"https://{dom}/api/catalog/v1?" + urllib.parse.urlencode({"domains": dom, "search_context": dom, "q": q, "limit": 60, "only": "datasets"}))
            if c != 200:
                print(dom, q, c, len(b)); continue
            for r in json.loads(b).get("results", []):
                x = r["resource"]; vus[x["id"]] = (x["name"][:65], x["data_updated_at"][:10], len(x["columns_name"]))
        print(dom, len(vus))
        for i, v in vus.items():
            if re.search(r"(?i)licen|business|corp|vendor|contractor|employer|compan|firm|provider|facilit|charit|tax", v[0]):
                print(i, *v)
    for u in ("https://www.stlouis-mo.gov/data/datasets/index.cfm", "https://dor.mo.gov/public-reports/", "https://pr.mo.gov/listings.asp"):
        c, e, b = essai(u); t = b.decode("utf-8", "replace"); L = re.findall(r'href="([^"]+)"[^>]*>\s*([^<]{3,80})', t)
        print(u, c, len(b)); print([(a[-70:], n.strip()[:50]) for a, n in L if re.search(r"(?i)licen|busin|tax|corp|\.txt|\.zip|\.csv|\.xls|download|list|vendor", a + n)][:40])
    c, e, b = essai("https://maps8.stlouis-mo.gov/arcgis/rest/services/SLDC?f=json"); print("SLDC", c, [s["name"] for s in json.loads(b or b"{}").get("services", []) if "icense" in s["name"] or "usiness" in s["name"]])
    for s in ("Business_Licenses_as_of_October_2025", "Business_License_2024", "Business_License_2022"):
        c, e, b = essai(f"https://maps8.stlouis-mo.gov/arcgis/rest/services/SLDC/{s}/MapServer?f=json"); j = json.loads(b or b"{}"); print(s, c, str(j.get("description"))[:200], j.get("copyrightText"), j.get("maxRecordCount"))
        for l in j.get("layers", [])[:2]:
            b0 = f"https://maps8.stlouis-mo.gov/arcgis/rest/services/SLDC/{s}/MapServer/{l['id']}"
            c, e, b = essai(b0 + "?f=json"); print([f["name"] for f in json.loads(b or b"{}").get("fields") or []])
            c, e, b = essai(b0 + "/query?where=1%3D1&returnCountOnly=true&f=json"); print(b[:100])

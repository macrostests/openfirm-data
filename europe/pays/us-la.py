"""Louisiane : listes publiques qui s'ajoutent aux listes fédérales (registre de l'État sous captcha)."""
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def voir(u, maxi=None, n=300):
        try:
            c, e, b = P.lire(u, maxi=maxi, timeout=180); print("==", c, e.get("Content-Type"), e.get("Content-Length"), len(b), u[:150], flush=True); return b
        except Exception as x:
            print("==", type(x).__name__, str(x)[:150], u[:150], flush=True); return b""
    for dom in ("data.nola.gov", "data.brla.gov"):
        vus = set()
        for q in ("business", "license", "permit", "vendor", "contractor", "company"):
            b = voir("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": dom, "search_context": dom, "q": q, "only": "dataset", "limit": 25}))
            for r in (json.loads(b or b"{}").get("results") or []):
                r = r["resource"]
                if r["id"] not in vus:
                    vus.add(r["id"]); print("  ", r["id"], r["name"][:70], r["data_updated_at"][:10], [c for c in r["columns_field_name"] if re.search("name|owner|date|status|type|business", c)][:10])
    for q in ("Louisiana business licenses", "Jefferson Parish business", "Lafayette business license", "Shreveport business", "Louisiana contractors", "Louisiana oil gas operators", "Louisiana alcohol permits", "Louisiana licensed facilities"):
        b = voir("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q + ' (type:"Feature Service" OR type:"CSV" OR type:"Microsoft Excel")', "f": "json", "num": 12}))
        for r in (json.loads(b or b"{}").get("results") or []):
            print("  ", r["title"][:70], "|", r["owner"][:25], "|", (r.get("url") or r["id"])[:130])
    b = voir("https://data.sba.gov/en/dataset/7-a-504-foia"); print(re.findall(rb'href="([^"]+\.(?:csv|xlsx))"', b)[:12])
    for u in ("https://apps.irs.gov/pub/epostcard/data-download-revocation.zip", "https://ordsext.epa.gov/FLA/www3/state_files/state_combined_la.zip", "https://www.irs.gov/pub/irs-soi/eo_la.csv",
              "https://lslbc.louisiana.gov/contractor-search/", "https://atc.louisiana.gov/", "https://checkbook.la.gov/", "https://www.atf.gov/firearms/listing-federal-firearms-licensees", "https://data.louisiana.gov/", "https://www.opportunitylouisiana.gov/"):
        b = voir(u, maxi=400000); print("   ", [x.decode("utf8", "replace")[:140] for x in re.findall(rb'(?i)href="([^"]*(?:\.csv|\.xlsx?|\.zip|download|dataset|vendor|license|permit|search)[^"]*)"', b)][:20] if b[:2] != b"PK" else "zip")

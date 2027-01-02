"""Massachusetts : listes officielles ouvertes (le registre du Secretary of the Commonwealth n'est pas lu)."""
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def j(u):
        try:
            c, e, b = P.lire(u); print("##", u[:150], c, len(b), e.get("content-type"))
            return b
        except Exception as x:
            print("##", u[:150], type(x).__name__, str(x)[:150])
    for u in ("https://www.mass.gov/robots.txt", "https://www.mass.gov/info-details/the-corporations-book"):
        b = j(u)
        if b and "robots" in u: print(b[:1500].decode("utf-8", "replace"))
        elif b:
            for m in re.findall(r'href="([^"]*(?:doc/|download|xls|csv|zip)[^"]*)"', b.decode("utf-8", "replace")): print("  ", m)
    for d in ("cthru.data.socrata.com", "data.cambridgema.gov", "data.somervillema.gov", "educationtocareer.data.mass.gov", "data.mass.gov"):
        b = j(f"https://{d}/api/catalog/v1?domains={d}&search_context={d}&limit=100&only=datasets")
        try:
            for r in json.loads(b)["results"]:
                n = r["resource"]
                if re.search(r"(?i)vendor|business|licen|payment|contract|spend|certif|establish|permit", n["name"]): print("  ", n["id"], n["name"][:70], n["updatedAt"][:10], ",".join(n["columns_field_name"])[:250])
        except Exception as x: print("  ", type(x).__name__)
    for q in ("business", "license", "vendor", "certificate"):
        b = j(f"https://data.boston.gov/api/3/action/package_search?q={q}&rows=40")
        try:
            for r in json.loads(b)["result"]["results"]: print("  ", r["name"], r.get("license_title"), r["metadata_modified"][:10], [(x["format"], x["id"]) for x in r["resources"]][:3])
        except Exception as x: print("  ", type(x).__name__)

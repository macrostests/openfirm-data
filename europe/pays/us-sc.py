"""Caroline du Sud : licences commerciales des villes et listes d'établissements de l'État (données ouvertes), réunies avec la base fédérale.
Le registre du Secretary of State (captcha) n'est pas lu."""
import json, re, urllib.parse


def js(P, R, u, **k):
    try:
        c, e, b = P.lire(u, **k)
        try:
            return json.loads(b)
        except ValueError:
            print("   non JSON", u[:130], c, len(b), b[:100], flush=True)
    except R.Refus as x:
        print("   REFUS", u[:100], x, flush=True)
    except Exception as x:
        print("   ERR", u[:100], type(x).__name__, str(x)[:100], flush=True)


def page(P, R, u, mots):
    try:
        c, e, b = P.lire(u, timeout=60); t = b.decode("utf-8", "replace")
        print(f"== {u[:120]} : HTTP {c}, {len(b)} o, {e.get('Content-Type')}", flush=True)
        L = [x for x in dict.fromkeys(re.findall(r"""(?:href|src|action)=["']([^"']+)""", t)) if re.search(mots, x, re.I)]
        for x in L[:15]:
            print("    ", x[:170], flush=True)
        return t
    except R.Refus as x:
        print("REFUS", u[:100], x, flush=True)
    except Exception as x:
        print("ERR", u[:100], type(x).__name__, str(x)[:100], flush=True)


def couche(P, R, u):
    d = js(P, R, u + "?f=json")
    if d:
        n = js(P, R, u + "/query?f=json&where=1%3D1&returnCountOnly=true") or {}
        print("  couche", u[-90:], "|", d.get("name"), "|", n.get("count"), "|", [f["name"] for f in d.get("fields") or []][:40], "|", str(d.get("copyrightText"))[:80], flush=True)


def sonde(R):
    P = R.Poli(); vus = set()
    for q in ('"business license" "south carolina"', '"business licenses" (charleston OR greenville OR columbia OR spartanburg OR "myrtle beach" OR "rock hill" OR "hilton head" OR summerville OR beaufort)',
              'businesses "south carolina" (licenses OR employers OR companies)', '(DHEC OR SCDES) (facilities OR permits OR food)', '"business license" (horry OR lexington OR berkeley OR dorchester OR aiken OR anderson OR florence OR sumter OR mauldin OR greer)'):
        d = js(P, R, "https://www.arcgis.com/sharing/rest/search?f=json&num=40&q=" + urllib.parse.quote(f'{q} (type:"Feature Service" OR type:"Map Service" OR type:"CSV")')) or {}
        print("##", q[:70], d.get("total"), flush=True)
        for x in d.get("results", []):
            if x["id"] not in vus:
                vus.add(x["id"]); print("  ", x["title"][:60], "|", x["owner"][:25], "|", str(x.get("url"))[:150], flush=True)
    G = "https://citygis.greenvillesc.gov/arcgis/rest/services/InfoHUB"
    d = js(P, R, G + "?f=json") or {}; print("Greenville", [s["name"] for s in d.get("services", []) if re.search("usin|icen", s["name"])], flush=True)
    for s in ("BusinessLicenses", "BusinessLicensesForHUB_2025"):
        m = js(P, R, f"{G}/{s}/MapServer?f=json") or {}
        for l in (m.get("layers") or [])[:4]:
            couche(P, R, f"{G}/{s}/MapServer/{l['id']}")
    t = page(P, R, "https://innovate.charleston-sc.gov/businesses", "json|csv|api|data|busin|terms|js") or ""
    print("   charleston", re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<[^>]+>", " ", t))[:700], flush=True)
    print("   scripts", re.findall(r"(?:ajax|fetch|url)\W{1,6}([^\"' ]{5,150})", t)[:10], flush=True)
    for h in ("https://gis.columbiasc.gov/cola/rest/services", "https://gisccapps.charlestoncounty.org/arcgis/rest/services"):
        d = js(P, R, h + "?f=json") or {}; print(h, d.get("folders"), [s["name"] for s in d.get("services", []) if re.search("(?i)busin|licen|energov", s["name"])], flush=True)
    for u in ("https://data.charleston-sc.gov/api/feed/dcat-us/1.1.json", "https://data.sc.gov/", "https://llr.sc.gov/aboutus/reports.aspx", "https://sos.sc.gov/online-filings/business-entities", "https://scdgs.sc.gov/service/subscriber-services"):
        page(P, R, u, "csv|xls|zip|list|roster|bulk|download")
    for u in ("https://ordsext.epa.gov/FLA/www3/state_files/state_single_sc.zip", "https://ordsext.epa.gov/FLA/www3/state_files/state_combined_sc.zip"):
        try:
            c, e, b = P.lire(u, maxi=2000); print(u, c, e.get("Content-Length"), e.get("Last-Modified"), b[:2], flush=True)
        except Exception as x:
            print("EPA", u[-25:], type(x).__name__, str(x)[:120], flush=True)
    d = js(P, R, "https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/", data=json.dumps({"filters": {"time_period": [{"start_date": "2015-10-01", "end_date": "2026-12-31"}], "recipient_locations": [{"country": "USA", "state": "SC"}]}, "limit": 100, "page": 1}).encode(), entetes={"Content-Type": "application/json"}) or {}
    print("USAspending", {k: v for k, v in d.items() if k != "results"}, len(d.get("results", [])), list((d.get("results") or [{}])[0]), flush=True)
    import pandas as pd
    R.r2().download_file("openfirm-site", "_state/europe/us-sc/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
    print("base", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), flush=True)

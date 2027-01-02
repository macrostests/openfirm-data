"""Alberta : périodique du registre des sociétés (Registrar's Periodical), villes et listes ouvertes."""
import json, re, io, urllib.parse


def sonde(R):
    P = R.Poli()
    def va(u, maxi=None):
        try:
            c, e, b = P.lire(u, maxi=maxi); print("==", c, len(b), e.get("Content-Type"), e.get("Content-Length"), u[:170]); return b
        except Exception as x:
            print("ERR", type(x).__name__, str(x)[:150], u[:150]); return b""
    L = lambda b: [(h, re.sub(r"<[^>]+>|\s+", " ", x).strip()) for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", b.decode("utf-8", "replace"))]
    for u in ("https://www.alberta.ca/the-alberta-gazette", "https://www.alberta.ca/alberta-gazette", "https://kings-printer.alberta.ca/Alberta_Gazette.cfm", "https://kings-printer.alberta.ca/alberta_gazette.cfm"):
        b = va(u)
        for h, x in L(b):
            if re.search(r"(?i)gazette|periodical|registrar|copyright|terms", h + x): print("  ", h[:150], "|", x[:70])
    for q in ("registrar's periodical", "corporate registry", "alberta gazette", "business", "licence holders", "payments vendors"):
        b = va("https://open.alberta.ca/api/3/action/package_search?rows=15&q=" + urllib.parse.quote(q))
        try:
            r = json.loads(b)["result"]; print(q, r["count"])
            for p in r["results"]: print("  ", p["name"][:80], "|", p.get("license_title"), len(p.get("resources", [])), (p["resources"] or [{}])[0].get("url", "")[:120])
        except Exception as x: print(type(x).__name__)
    for s in ("data.calgary.ca", "data.edmonton.ca", "data.strathcona.ca", "data.stalbert.ca"):
        b = va(f"https://{s}/api/catalog/v1?domains={s}&limit=40&q=business%20licen")
        try:
            for r in json.loads(b)["results"]: print("  ", r["resource"]["id"], r["resource"]["type"], r["resource"]["name"], r["resource"]["updatedAt"][:10], r["metadata"].get("license"), r["resource"]["columns_field_name"][:25])
        except Exception as x: print(type(x).__name__)
    for s, i in (("data.calgary.ca", "vdjc-pybd"), ("data.edmonton.ca", "qhi4-bdpu")):
        print(va(f"https://{s}/resource/{i}.json?$select=count(*)")[:200]); print(va(f"https://{s}/resource/{i}.json?$limit=2")[:1200])

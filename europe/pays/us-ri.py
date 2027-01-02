"""Rhode Island : listes publiques qui s'ajoutent aux listes fédérales (registre complet payant)."""
import io, json, re, urllib.parse, zipfile


def sonde(R):
    P = R.Poli()
    def voir(u, maxi=None, texte=0, liens="", data=None):
        try:
            c, e, b = P.lire(u, maxi=maxi, timeout=180, data=data, entetes={"Content-Type": "application/json"} if data else None); print("==", c, e.get("Content-Type"), len(b), u[:170], flush=True)
        except Exception as x:
            print("==", type(x).__name__, str(x)[:150], u[:170], flush=True); return b""
        h = b.decode("utf-8", "replace")
        if texte:
            t = re.sub(r"(?s)<(script|style|header|nav|footer)\b.*?</\1>", " ", h); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)); print("   T", t[:texte])
        if liens:
            print("   L", list(dict.fromkeys(x[:150] for x in re.findall(r'(?i)(?:href|action)="([^"]+)"', h) if re.search(liens, x, re.I)))[:30])
        return b
    W = "https://business.sos.ri.gov/corp/WeeklyCorpExport/"
    b = voir(W + "WeeklyCorpExportList.asp"); f = re.findall(rb'(?i)WeeklyCorpExportFiles/(\d{8})\.txt', b); print("fichiers", len(f), f[:1], f[-1:])
    voir(W + "WeeklyCorpExportHelp.asp", texte=1500); voir(W + "filestructure.htm", texte=2500)
    D = "csv|xls|zip|txt|pdf|download|list|bulk|data"
    voir("https://ri.gov/DLT/bulklicense", texte=1500, liens=".")
    voir("https://health.ri.gov/licensing/licensee-lists", texte=1500, liens=D)
    voir("https://www.maine.gov/sos/corporations-commissions/bulk-data", texte=3000, liens=D)
    voir("https://www.maine.gov/sos/corporations-commissions/incorporating-resources/corporations-commissions/miscellaneous-service-lists-and-bulk-data", texte=2500, liens=D)
    voir("https://www.pfr.maine.gov/almsonline/almsquery/welcome.aspx", texte=1200, liens=".")
    voir("https://vermont.gov/service/professional-licenses-database-downloads-profession", texte=300, liens="http")
    voir("https://spotlight.vermont.gov/node/91", liens="data|csv|http")
    voir("https://sos.vermont.gov/opr/find-a-professional", texte=1000, liens="download|roster|data|lookup")
    voir("https://sos.nh.gov/corporation-ucc-securities/corporation/faqs", texte=3000, liens="data|list|bulk|csv")
    voir("https://www.oplc.nh.gov/", liens="list|roster|download|verif|data")
    for u in ("https://www.maine.gov/dafs/bablo/active_liquor/Active_Licenses.htm", "https://opencheckbook.maine.gov/", "https://www.nh.gov/transparentnh/where-the-money-goes/"):
        voir(u, texte=500, liens=D)
    for d in ("data.vermont.gov", "data.ri.gov", "data.maine.gov", "data.nh.gov"):
        for q in ("business", "license", "vendor", "permit"):
            b = voir("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"domains": d, "search_context": d, "q": q, "only": "dataset", "limit": 20}))
            for r in (json.loads(b or b"{}").get("results") or []):
                r = r["resource"]; print("  ", r["id"], r["name"][:70], r["data_updated_at"][:10], r["columns_field_name"][:12])
    for q in ("Maine licensed", "Maine eating lodging licenses", "Vermont businesses", "Vermont licensed facilities", "New Hampshire businesses", "New Hampshire licensed facilities", "Rhode Island businesses", "Rhode Island liquor licenses"):
        b = voir("https://www.arcgis.com/sharing/rest/search?" + urllib.parse.urlencode({"q": q + ' (type:"Feature Service" OR type:"CSV" OR type:"Microsoft Excel")', "f": "json", "num": 12}))
        for r in (json.loads(b or b"{}").get("results") or []):
            print("  ", r["title"][:60], "|", r["owner"][:25], "|", (r.get("url") or r["id"])[:120])

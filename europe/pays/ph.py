"""Philippines : listes officielles de la SEC (sociétés suspendues, révoquées, en retard de dépôt), rapprochées de la base."""
import json, re, html as H, urllib.parse

MOTS = re.compile(r"(?i)list|suspen|revo|revok|delinq|registered|regist|compan|corporat|xls|csv|active|dissol|licen[cs]|coop|directory")


def page(P, R, u, maxi=40, mots=MOTS):
    try:
        c, e, b = P.lire(u, timeout=60)
        t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print(f"== {u} : HTTP {c}, {len(b)} o, {e.get('Content-Type')} ; {ti.group(1).strip()[:80] if ti else ''}")
        L = {}
        for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", t):
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(x))).strip()
            if mots.search(h + " " + x):
                L[urllib.parse.urljoin(u, h)] = x
        for h, x in list(L.items())[:maxi]:
            print(f"   {h[:200]} | {x[:80]}")
        return t
    except R.Refus as x:
        print("REFUS", u[:80], x)
    except Exception as x:
        print("ERR", u[:100], type(x).__name__, str(x)[:120])


def sonde(R):
    P = R.Poli()
    page(P, R, "https://www.sec.gov.ph/wp-content/uploads/2023/10/2023Notice_List-of-Corporations-for-Revocation-due-to-Non-Use-of-Corporate-Charter-corrected.pdf", 0)
    for u in ("https://www.sec.gov.ph/?p=26917", "https://sec.gov.ph/?p=124727", "https://sec.gov.ph/?p=125408", "https://sec.gov.ph/category/order-revocation-pr-2023"):
        page(P, R, u, 15)
    for q in ("suspended", "suspension", "revocation", "revoked", "delinquent", "list-of-corporations", "ECIP", "registered corporations"):
        try:
            c, e, b = P.lire("https://www.sec.gov.ph/wp-json/wp/v2/media?per_page=100&_fields=source_url,date&search=" + urllib.parse.quote(q))
            L = json.loads(b) if b[:1] == b"[" else []
            print("media", q, c, len(L), e.get("X-WP-Total"))
            for x in L[:60]:
                if re.search(r"(?i)list|susp|revo|corporations", x["source_url"]):
                    print("   ", x["date"][:10], x["source_url"][-150:])
        except Exception as x:
            print("media", q, type(x).__name__, str(x)[:120])
            if isinstance(x, R.Refus):
                break
    for u in ("https://bnrs.dti.gov.ph/", "https://www.cda.gov.ph/", "https://verification.fda.gov.ph/", "https://www.bir.gov.ph/", "https://data.gov.ph/", "https://notices.philgeps.gov.ph/", "https://www.foi.gov.ph/agencies/sec/", "https://www.peza.gov.ph/", "https://boi.gov.ph/", "https://www.bsp.gov.ph/"):
        page(P, R, u, 10)

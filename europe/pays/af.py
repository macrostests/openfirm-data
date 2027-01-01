"""Afghanistan : sources officielles (registre, licences, listes ministérielles)."""
import json, re, urllib.parse


def _txt(b):
    import html
    t = b.decode("utf-8", "replace")
    t = re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def _voir(P, R, u, motif=None, n=400, liens=40):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=3000000)
    except R.Refus as x:
        print("REFUS", u, x); return b""
    except Exception as x:
        print("ERREUR", u, type(x).__name__, str(x)[:150]); return b""
    print("==", c, len(b), e.get("Content-Type"), u)
    if "html" in (e.get("Content-Type") or ""):
        print("   ", _txt(b)[:n])
        h = b.decode("utf-8", "replace")
        for m in re.findall(r"(?s)<form.*?</form>", h)[:4]:
            print("   FORM", re.findall(r"(?:action|method|name)=[\"']([^\"']*)", m)[:20])
        if motif:
            L = []
            for a, t in re.findall(r"(?s)<a [^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", h):
                t = re.sub(r"<[^>]+>", " ", t).strip()
                if re.search(motif, a + " " + t, re.I) and a not in [x[0] for x in L]:
                    L.append((a, t[:90]))
            for x in L[:liens]:
                print("   ", *x)
    return b


def sonde(R):
    P = R.Poli(); J = {"Content-Type": "application/json"}
    for u in ("https://afghanistan.revenuedev.org/", "https://ageops.net/", "https://atra.gov.af/"):
        b = _voir(P, R, u, "."); h = b.decode("utf-8", "replace"); S = re.findall(r"<script[^>]+src=[\"']?([^\"' >]+)", h); print("SCRIPTS", S, h[:300] if len(h) < 300 else "")
        if "revenuedev" in u:
            for s in S[:12]:
                v = urllib.parse.urljoin(u, s)
                if urllib.parse.urlsplit(v).netloc == "afghanistan.revenuedev.org":
                    try:
                        c, e, b = P.lire(v); t = b.decode("utf-8", "replace"); print("JS", c, len(b), v, sorted(set(re.findall(r"https?://[^\"'` )]{6,90}|[\"'`]/?(?:api|data|static|owner|license|dashboard)[/\w.-]{2,80}", t)))[:80])
                    except Exception as x:
                        print("JS", v, type(x).__name__, x)
    f = lambda g, pl, p=1: json.dumps({"filters": {"time_period": [{"start_date": "2007-10-01", "end_date": "2026-09-30"}], "award_type_codes": g, pl: [{"country": "AFG"}]}, "category": "recipient", "limit": 100, "page": p}).encode()
    for g in (["A", "B", "C", "D"], ["02", "03", "04", "05"]):
        for pl in ("recipient_locations", "place_of_performance_locations"):
            for p in (1, 30, 60):
                try:
                    c, e, b = P.lire("https://api.usaspending.gov/api/v2/search/spending_by_category/recipient/", data=f(g, pl, p), entetes=J); j = json.loads(b)
                    print("USA", g, pl, p, c, len(j.get("results", [])), j.get("page_metadata"), j.get("results", [])[:3], j.get("messages"), str(j)[:200] if c != 200 else "")
                except Exception as x:
                    print("USA", g, pl, p, type(x).__name__, x)
    for u in ("https://api.usaspending.gov/api/v2/recipient/count/", ):
        try:
            c, e, b = P.lire(u, data=json.dumps({"keyword": "AFGHAN"}).encode(), entetes=J); print(u, c, b[:200])
        except Exception as x:
            print(u, x)

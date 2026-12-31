"""Arabie saoudite : le registre du commerce est fermé. Base réunie à partir de listes officielles publiques d'établissements."""
import re, html, json, time, urllib.parse


def texte(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", s)))).strip()


def voir(R, P, u, mots=r"xlsx?\b|csv|zip|api|licen|list|open.?data|قائمة|دليل|بيانات|منش", n=25, maxi=6_000_000, timeout=45):
    try:
        c, e, b = P.lire(u, maxi=maxi, timeout=timeout)
    except R.Refus as x:
        print("  REFUS", x, u[:110], flush=True); return None
    except Exception as x:
        P.morts[urllib.parse.urlsplit(u).netloc] = "injoignable"; print("  échec", type(x).__name__, str(x)[:90], u[:110], flush=True); return None
    s = b.decode("utf-8", "replace"); t = re.search(r"(?s)<title[^>]*>(.*?)</title>", s)
    print(f"  {c} {len(b)} {e.get('Content-Type')} {u[:140]} titre {t and texte(t.group(1))[:80]!r} captcha={'captcha' in s.lower()}", flush=True)
    if n and "html" in (e.get("Content-Type") or ""):
        L = {}
        for a, x in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s):
            if re.search(mots, a + " " + texte(x), re.I):
                L.setdefault(a, texte(x)[:50])
        for a, x in list(L.items())[:n]:
            print("     ", a[:150], "|", x)
    return s


def sonde(R):
    P = R.Poli()
    for u in ("https://www.sfda.gov.sa/robots.txt", "https://www.sfda.gov.sa/en/licensed-establishments-list?page=2", "https://www.sfda.gov.sa/en/open-data",
              "https://open.data.gov.sa/robots.txt", "https://open.data.gov.sa/ar/home", "https://open.data.gov.sa/data/api/datasets?page=0&size=5", "https://od.data.gov.sa/",
              "https://balady.gov.sa/ar/open-data", "https://apps.balady.gov.sa/", "https://momah.gov.sa/", "https://contractors.momah.gov.sa/", "https://muqawil.org/ar/contractors",
              "https://www.hrsd.gov.sa/", "https://mim.gov.sa/", "https://modon.gov.sa/", "https://saso.gov.sa/", "https://www.saudiexports.gov.sa/", "https://mt.gov.sa/",
              "https://cma.gov.sa/", "https://www.saudiexchange.sa/", "https://chamber.org.sa/", "https://www.jcci.org.sa/", "https://etimad.sa/", "https://misa.gov.sa/",
              "https://www.moh.gov.sa/", "https://data.moh.gov.sa/", "https://tga.gov.sa/", "https://zatca.gov.sa/ar/Pages/default.aspx", "https://ncnp.gov.sa/", "https://rega.gov.sa/", "https://socpa.org.sa/", "https://www.cst.gov.sa/", "https://mawaridskills.hrsd.gov.sa/", "https://sba.gov.sa/", "https://www.monshaat.gov.sa/"):
        voir(R, P, u, n=20 if "sfda" in u or "open" in u or "od.data" in u else 8)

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
    B = "https://www.sfda.gov.sa/en/licensed-establishments-list"
    for u in (B + "?page=2", B + "?page=2828", B + "?page=2829", B.replace("/en/", "/ar/") + "?page=2"):
        s = voir(R, P, u, n=0)
        if s:
            print("   captcha :", [R.masque(s[m.start() - 60:m.start() + 60]) if 0 else re.sub(r"\d{6,}", "9", s[max(0, m.start() - 60):m.start() + 50]).replace("\n", " ") for m in list(re.finditer("(?i)captcha", s))[:3]])
            print("   th", [texte(x) for x in re.findall(r"(?s)<th[ >].*?</th>", s)], "tr", len(re.findall("<tr", s)))
            t = re.findall(r"(?s)<tr[ >].*?</tr>", s)
            for x in t[1:4]:
                print("   ", [R.masque(texte(c)) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", x)])
                print("   ", [R.masque(c) for c in re.findall(r'href="([^"]*)"', x)], [re.sub(r'(?s)>.*', "", c)[:120] for c in re.findall(r"<td[^>]*>", x)])
            o = re.findall(r"(?s)<select[^>]+name=.([^\"' ]+).*?</select>", s); print("   filtres", o)
            if t[1:]:
                h = re.findall(r'href="([^"]*)"', t[1])
                if h and "page=2828" not in u:
                    d = voir(R, P, urllib.parse.urljoin(u, html.unescape(h[-1])), n=0) or ""
                    k = d.find("<main"); print("   détail th/label", [texte(x)[:40] for x in re.findall(r"(?s)<(?:th|label|dt|strong|b)[ >].*?</(?:th|label|dt|strong|b)>", d)][:50])
    voir(R, P, "https://www.sfda.gov.sa/en/lists-categories", mots="list|/en/", n=90)
    for u, n in (("https://momah.gov.sa/ar/open-data", 40), ("https://momah.gov.sa/opendata", 40), ("https://www.hrsd.gov.sa/knowledge-centre/data-and-statistics/open-data", 40), ("https://misa.gov.sa/resources/open-data/", 40),
              ("https://www.moh.gov.sa/ministry/opendata/pages/default.aspx", 60), ("https://es.ncnp.gov.sa/v5/nonprofits", 30), ("https://rega.gov.sa/organizations", 30), ("https://saso.gov.sa/ar/Pages/default.aspx", 30), ("https://sba.gov.sa/", 40),
              ("https://www.sama.gov.sa/ar-sa/LicenseEntities/Pages/default.aspx", 40), ("https://www.sama.gov.sa/", 40), ("https://cma.gov.sa/Market/Authorized_persons/Pages/default.aspx", 30), ("https://ia.gov.sa/", 30), ("https://saudieng.sa/", 30), ("https://tvtc.gov.sa/", 20), ("https://www.gami.gov.sa/", 20), ("https://bluepages.com.sa/", 10), ("https://ncnp.gov.sa/ar", 10), ("https://mc.gov.sa/ar/OpenData/Pages/Library.aspx", 30), ("https://sidf.gov.sa/", 10), ("https://mewa.gov.sa/", 20), ("https://www.scfhs.org.sa/", 5), ("https://saudibusiness.gov.sa/", 10), ("https://najiz.sa/", 10), ("https://www.spga.gov.sa/", 10), ("https://uqn.gov.sa/", 10)):
        voir(R, P, u, n=n)

"""Égypte : listes officielles d'entreprises."""
import re, html, json, time, urllib.parse, urllib.request, urllib.error

REFUS = set()


def page(R, u, montrer=True, mots=None):
    """Une demande, robots.txt d'abord ; arrêt sur le site au premier refus ou captcha."""
    h = urllib.parse.urlsplit(u).netloc
    if h in REFUS:
        print("  (site arrêté)", u[:120]); return None
    try:
        if not R.permis(u):
            print("  robots.txt interdit ou illisible", u[:140]); return None
        time.sleep(1.1)
        q = urllib.request.Request(u, headers=R.UA)
        with urllib.request.urlopen(q, timeout=45) as x:
            b = x.read(15_000_000); ct = x.headers.get("Content-Type"); f = x.geturl()
    except urllib.error.HTTPError as e:
        print("  HTTP", e.code, u[:140])
        if e.code in (403, 429):
            REFUS.add(h)
        return None
    except Exception as e:
        print("  échec", type(e).__name__, str(e)[:110], u[:140])
        return None
    s = b.decode("utf-8", "replace") if "html" in (ct or "") or "json" in (ct or "") or "xml" in (ct or "") else ""
    print("  200", len(b), ct, u[:140], "->", f[:120] if f != u else "=", "CAPTCHA" if re.search("captcha", s, re.I) else "")
    if s and montrer:
        t = re.search(r"<title[^>]*>(.*?)</title>", s, re.S | re.I); print("    titre", html.unescape(t.group(1)).strip()[:100] if t else None)
        L = [(html.unescape(re.sub(r"<[^>]+>|\s+", " ", b_)).strip()[:50], a) for a, b_ in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s, re.S | re.I)]
        M = mots or r"xls|pdf|csv|director|member|compan|factor|export|import|search|list|register|دليل|شركات|مصانع|قائمة|بحث|أعضاء|سجل|مصدر|استعلام"
        vus = []
        for x in L:
            if re.search(M, " ".join(x), re.I) and x[1] not in [v[1] for v in vus]:
                vus.append(x)
        print("    liens", len(L), *[f"\n      {a} | {b_[:150]}" for a, b_ in vus[:28]])
    return s or b


def sonde(R):
    for u in ("https://www.goeic.gov.eg/", "https://www.eta.gov.eg/", "https://www.eta.gov.eg/ar/e-invoicing", "https://www.gafi.gov.eg/", "https://gafiadmin.gafi.gov.eg/",
              "https://www.investinegypt.gov.eg/", "https://itda.gov.eg/", "https://www.ida.gov.eg/", "https://www.fra.gov.eg/", "https://fra.gov.eg/", "https://www.egx.com.eg/en/ListedStocks.aspx",
              "https://www.fei.org.eg/", "https://tfecb.eg/", "https://www.tasheed.org/", "https://www.capmas.gov.eg/", "https://etenders.gov.eg/", "https://www.edaegypt.gov.eg/",
              "https://www.fedcoc.org.eg/", "https://www.cairochamber.org.eg/", "https://www.alexcham.org/", "https://www.expoegypt.gov.eg/", "https://www.tpegypt.gov.eg/", "https://www.mti.gov.eg/",
              "https://www.nfsa.gov.eg/", "https://www.cbe.org.eg/", "https://www.itida.gov.eg/", "https://msmeda.org.eg/", "https://data.gov.eg/", "https://www.ecs-egypt.com/", "https://www.feda.gov.eg/"):
        page(R, u)

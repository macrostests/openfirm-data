"""Yémen : sources officielles ouvertes (essais)."""
import html, re, urllib.parse

MOTS = re.compile(r"(?i)compan|contract|director|member|regist|licen|tender|award|dataset|\.xls|\.csv|\.pdf|establish|classif|شرك|مقاول|دليل|أعضاء|اعضاء|سجل|ترخيص|مرخص|عطاء|منشآ|تصنيف|بيانات")


def voir(R, P, u, n=45, tout=False):
    try:
        c, e, b = P.lire(u, timeout=45)
    except R.Refus as x:
        print("REFUS", u, str(x)[:150]); return None
    except Exception as x:
        print("ERREUR", u, type(x).__name__, str(x)[:120]); return None
    t = b.decode("utf-8", "replace"); m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"## {u} HTTP {c} {len(b)} o {e.get('Content-Type')} titre={html.unescape(m.group(1)).strip()[:90] if m else None}")
    vus = set()
    for h, x in re.findall(r"""(?is)<a[^>]+href=["']([^"']+)["'][^>]*>(.*?)</a>""", t):
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()[:70]; h = urllib.parse.urljoin(u, html.unescape(h))[:170]
        if h not in vus and len(vus) < n and (tout or MOTS.search(urllib.parse.unquote(h) + " " + x)):
            vus.add(h); print("  ", x, "|", urllib.parse.unquote(h))
    if len(b) < 3000:
        print("   corps", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t))[:300])
    return b


def sonde(R):
    P = R.Poli()
    for u in (
        "https://moit.gov.ye/",
        "https://www.moit.gov.ye/",
        "https://moit-ye.com/",
        "https://www.moit-gov.ye/",
        "https://www.yemenchamber.com/",
        "https://fycci-ye.org/",
        "https://www.fycci.org/",
        "https://sanaacci.org/",
        "https://chambersana.org/",
        "https://www.adenchamber.org/",
        "https://aden-chamber.com/",
        "https://investinyemen.org/",
        "https://www.gia.gov.ye/",
        "https://www.htb.gov.ye/",
        "https://htb.gov.ye/",
        "https://smeps.org.ye/",
        "https://cby-ye.com/",
        "https://www.centralbank.gov.ye/",
        "https://www.taxpedia.gov.ye/",
        "https://www.tax.gov.ye/",
        "https://sbd.gov.ye/",
        "https://data.humdata.org/api/3/action/package_search?q=yemen+companies&rows=20"):
        voir(R, P, u)

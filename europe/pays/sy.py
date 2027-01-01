"""Syrie : sources officielles ouvertes (essais)."""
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


def corps(b, d=0, n=1800):
    t = re.sub(r"(?is)<(script|style|svg)[ >].*?</\1>", "", b.decode("utf-8", "replace")); t = re.sub(r"\s+", " ", t); print("   HTML", t[d:d + n])


def sonde(R):
    P = R.Poli()
    for u in ("https://www.aleppochamber.sy/directory",
        "https://www.aleppochamber.sy/directory?page=2",
        "https://www.aleppochamber.sy/terms",
        "https://mei.gov.sy/",
        "https://sia.gov.sy/",
        "https://dse.sy/reports/company_guide",
        "https://cb.gov.sy/publications/2"):
        b = voir(R, P, u, 60, True)
        if b:
            t = re.sub(r"(?is)<(script|style|svg)[ >].*?</\1>", "", b.decode("utf-8", "replace")); print("   FORMULAIRES", re.findall(r"(?is)<(?:form|select|input|option)[^>]*>", t)[:30]); m = re.search(r"(?i)<(?:main|table|article)", t); corps(t.encode(), m.start() if m else len(t) // 3)

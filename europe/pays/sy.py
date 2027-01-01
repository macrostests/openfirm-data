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


def sonde(R):
    P = R.Poli()
    for u in (
        "https://moe.gov.sy/",
        "https://www.moe.gov.sy/",
        "http://www.syrecon.gov.sy/",
        "https://moct.gov.sy/",
        "http://www.moct.gov.sy/",
        "https://mei.gov.sy/",
        "https://www.aleppochamber.sy/",
        "https://www.aleppochamber.com/",
        "https://www.dcc-sy.com/",
        "https://dcc-sy.com/",
        "http://www.dci-syria.org/",
        "https://www.aleppo-coi.org/",
        "https://scfms.sy/",
        "https://www.scfms.sy/",
        "http://www.dse.gov.sy/",
        "https://dse.sy/",
        "https://syc.gov.sy/",
        "https://cb.gov.sy/",
        "https://homschamber.org.sy/",
        "https://www.fedcommsyr.org/",
        "https://sia.gov.sy/",
        "https://www.syrianbusiness.sy/",
        "https://www.data.gov.sy/",
        "http://www.sycontractors.org/",
        "https://www.egov.sy/"):
        voir(R, P, u)

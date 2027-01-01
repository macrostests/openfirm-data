"""Palestine : sources officielles ouvertes (essais)."""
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
    for u in ("https://www.opendata.ps/dataset/", "https://www.mne.gov.ps/", "http://www.mne.gov.ps/", "https://www.pcu.ps/", "https://pcu.ps/", "https://www.shiraa.gov.ps/", "https://shiraa.gov.ps/",
              "https://web.pex.ps/", "https://www.pex.ps/", "https://www.pma.ps/", "https://www.pcma.ps/", "https://www.paltrade.org/", "https://www.pita.ps/", "https://www.nablus-chamber.org/", "https://www.hebroncci.org/",
              "https://www.ramallahcci.org/", "https://www.gazacham.ps/", "https://www.pal-chambers.org/", "https://www.pfi.ps/", "https://www.bethlehem-chamber.org/", "https://www.tulkarem-chamber.org/", "https://jeninchamber.ps/", "https://www.jcci.org/", "https://www.pipa.ps/", "https://www.palestinecabinet.gov.ps/"):
        voir(R, P, u)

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


def net(b):
    return re.sub(r"\s+", " ", re.sub(r"(?is)<(script|style|svg)[ >].*?</\1>|<option.*?</option>", "", b.decode("utf-8", "replace")))


def bloc(R, P, u, motif, n=1500, data=None, k=1):
    try:
        c, e, b = P.lire(u, data=data, timeout=60)
    except Exception as x:
        print("ERREUR", u[:120], type(x).__name__, str(x)[:120]); return None
    t = net(b); m = list(re.finditer(motif, t)); print(f"## {urllib.parse.unquote(u)[:140]} HTTP {c} {len(b)} o ; motif {len(m)} fois ; page= {sorted(set(re.findall(r'page[=/](\d+)', t)), key=int)[-4:]}")
    for q in m[:k]:
        print("   >", t[q.start():q.start() + n])
    return b


def sonde(R):
    P = R.Poli()
    q = urllib.parse.quote
    F = "https://fycci-ye.org/?act=dalil"
    for f in ("استيراد", "تصدير", "صناعي", "جملة", "تجزئة", "خدمات", "مهني", "استيراد-وتصدير"):
        bloc(R, P, F + "&feaa=" + q(f), r'(?i)<ol>', 3500 if f in ("استيراد", "خدمات") else 300)
    bloc(R, P, F + "&dsearch=" + q("شركة") + "&dfeaa=&gov=", r'(?i)<ol>', 2500)
    for u in ("https://cby-ye.com/pages/14", "https://cby-ye.com/pages/15", "https://cby-ye.com/news/996"):
        b = bloc(R, P, u, r'(?i)<h[1-4]', 1800)
        if b:
            print("   fichiers", [(urllib.parse.unquote(h)[-90:], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:80]) for h, x in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b.decode("utf-8", "replace")) if re.search(r"(?i)pdf|xls|file|upload|storage|pages/", h)][:60])
    bloc(R, P, "https://app.cby-ye.com/", "(?i)<body", 800)

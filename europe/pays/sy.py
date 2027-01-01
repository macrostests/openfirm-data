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
    b = bloc(R, P, "https://www.aleppochamber.sy/directory", "<main", 200)
    if b:
        t = b.decode("utf-8", "replace"); js = sorted(set(re.findall(r'/_next/static/[^"\\ ]+?\.js', t))); print("   js", len(js))
        for j in js:
            try:
                c, e, x = P.lire("https://www.aleppochamber.sy" + j, timeout=60)
            except Exception as z:
                print("   ", type(z).__name__, str(z)[:90]); break
            x = x.decode("utf-8", "replace"); r = sorted(set(re.findall(r'["`](/?api/[^"`]{2,80}|https://[\w.-]*(?:supabase|aleppo|api)[^"`]{0,80})', x)))
            if r or "directory" in x:
                print("   ", j[-60:], len(x), r[:40])
            for m in list(re.finditer(r"directory", x))[:3] if "directory" in j else []:
                print("      ", x[max(0, m.start() - 200):m.start() + 300])
    bloc(R, P, "https://www.aleppochamber.sy/terms", "آخر تحديث", 6000)
    for u in ("https://cb.gov.sy/pages/1372", "https://cb.gov.sy/pages/1373", "https://cb.gov.sy/pages/1374"):
        bloc(R, P, u, "(?i)<h1", 3500)
    bloc(R, P, "https://cb.gov.sy/publications/2", "(?i)<h1", 2500)
    bloc(R, P, "https://dse.sy/issuer-company/index", "issuer-company/view/\\d+[^>]*>(?! ?<table)", 1200); bloc(R, P, "https://dse.sy/company/index", "(?i)company/view", 800)
    bloc(R, P, "https://tarweej.sia.gov.sy/", "(?i)<main|<body", 1500); bloc(R, P, "https://mei.gov.sy/terms", "(?i)<h1", 1500)

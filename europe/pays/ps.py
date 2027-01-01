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
    G = "https://www.gazacham.ps/MembersDirectory"
    b = bloc(R, P, G + "?typeCompany=" + q("شركة_مساهمة_عامة"), r'(?i)<form class="searchSide', 9000)
    if b:
        t = b.decode("utf-8", "replace"); print("   types", sorted(set(urllib.parse.unquote(x) for x in re.findall(r"typeCompany=([^\"'&]+)", t)))); print("   pagination", re.findall(r'<a[^>]+page=\d+[^>]*>', t)[:6])
    bloc(R, P, G + "/index?page=2&typeCompany=" + q("شركة_مساهمة_عامة"), r"(?i)MembersDirectory/Details|class=.card", 1200)
    B = "https://www.bethlehem-chamber.org/members-directory/"
    bloc(R, P, B + "commercial", r'(?i)</form>', 5000); bloc(R, P, B + "construction?page=2", r'(?i)</form>', 2500)
    N = "https://www.nablus-chamber.org/member.php"
    b = bloc(R, P, N + "?lang=0", r'(?i)<form class="volunteer', 2500)
    if b:
        t = b.decode("utf-8", "replace"); print("   activités", len(re.findall(r"<option", t)), re.findall(r"(?i)<(?:input|select|button)[^>]*>", t))
    bloc(R, P, N, r"(?i)<table|volunteer", 3000, urllib.parse.urlencode({"searchm": "شركة", "activ": "-1"}).encode())
    bloc(R, P, "https://www.pita.ps/ar/Company/List", r"Company/Details/", 1500); bloc(R, P, "https://www.pita.ps/ar/Company/List?page=2", r"Company/Details/", 300); bloc(R, P, "https://www.pita.ps/ar/Company/Details/15535", r"(?i)<h1|<h2", 2500)
    bloc(R, P, "https://paltrade.org/paltrade-members/en", "paltrade_members_box", 500); bloc(R, P, "https://paltrade.org/exhibitor/en", "(?i)<h1|<h2|listing_item", 1500)

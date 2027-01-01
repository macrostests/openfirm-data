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


def pdf(P, u, mode="-layout"):
    import subprocess; subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1", shell=True)
    c, e, b = P.lire(u, timeout=120); open("/tmp/x.pdf", "wb").write(b)
    t = subprocess.run(["pdftotext", mode, "/tmp/x.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); print(f"## {u} HTTP {c} {len(b)} o {b[:5]} ; {t.count(chr(12))} pages, {len(t)} caractères"); return t


def conditions(P, u):
    try:
        t = P.lire(u, timeout=60)[2].decode("utf-8", "replace")
    except Exception as x:
        print("ERREUR", u, type(x).__name__, str(x)[:90]); return
    print("   conditions de", u, ":", [(h[:120], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:60]) for h, x in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t) if re.search("(?i)terms|privacy|condition|copyright|شروط|خصوصية|حقوق|إخلاء", urllib.parse.unquote(h) + x)], "|", [net(t.encode())[m.start() - 80:m.start() + 150] for m in list(re.finditer("(?i)copyright|©|حقوق", net(t.encode())))[:2]])


def sonde(R):
    P = R.Poli()
    def post(**k):
        b = P.lire("https://www.nablus-chamber.org/member.php?lang=0", data=urllib.parse.urlencode({"searchm": "", "activ": "-1", "JOB": "-1", "c_type": "-1", "class_can": "-1", "submit": "", **k}).encode())[2].decode("utf-8", "replace"); i = b.find("الأسم التجاري")
        L = [[html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)] for r in re.split(r"(?i)<tr", b[i:])[1:]]; L = [x for x in L if len(x) == 7]; print("Naplouse", k, len(b), len(L), L[0][:3] if L else None, L[-1][:3] if L else None, "préfixe société", sum(bool(re.match("شرك|الشرك", x[1])) for x in L)); return L
    post(searchm="شركة"); post(searchm="شركه"); post(searchm="مؤسسة"); post(class_can="صناعي"); post(class_can="مقاولات")
    b = bloc(R, P, "https://www.mopwh.ps/Constructions.aspx", r"(?i)<table|<form", 5000)
    if b:
        t = b.decode("utf-8", "replace"); print("   champs", re.findall(r'(?i)<(?:select|input|option|a)[^>]*(?:name|value|doPostBack)[^>]*>', t)[:60]); print("   tr", len(re.findall("(?i)<tr", t)))
    b = bloc(R, P, "https://paltrade.org/exhibitor/en", "(?i)listing_item|class=.[a-z_]*exhib", 1500)
    b = P.lire("https://paltrade.org/paltrade-members/en")[2].decode("utf-8", "replace"); print("PalTrade", b.count('paltrade_members_box'))
    for k in range(2, 60):
        b = P.lire(f"https://www.pita.ps/ar/Company/List?page={k}")[2].decode("utf-8", "replace"); n = len(set(re.findall(r"Company/Details/(\d+)", b)))
        if n < 12:
            print("PITA dernière page", k, n); break

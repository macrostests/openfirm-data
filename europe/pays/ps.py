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
    import subprocess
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
    q = urllib.parse.quote
    for u in ("https://www.gazacham.ps/", "https://www.bethlehem-chamber.org/", "https://www.pita.ps/ar/", "https://paltrade.org/en", "https://www.nablus-chamber.org/"):
        conditions(P, u)
    for p in (1, 70, 71):
        b = P.lire(f"https://www.gazacham.ps/MembersDirectory/index?page={p}&typeCompany=" + q("شركة_مساهمة_عامة"))[2].decode("utf-8", "replace"); L = [[html.unescape(re.sub(r"<[^>]+>", "", x)).strip() for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?is)<tr>(.*?)</tr>", b)]
        print("Gaza page", p, len(L), [len(x) for x in L][:3], "numéros 56:", sum(x[0].startswith("56") for x in L if x), L[1][:7] if len(L) > 1 else None)
    bloc(R, P, "https://www.bethlehem-chamber.org/members-directory/commercial", r'(?i)الأحدث|class="[^"]*(?:item|card|member|blocks?)[^"]*"[^>]*>(?=.{0,400}members-directory/)', 2500)
    b = bloc(R, P, "https://www.bethlehem-chamber.org/members-directory/construction", r'members-directory/[^" ]*\d+\.html', 1500)
    if b:
        L = sorted(set(re.findall(r'href="([^"]*members-directory/[^"]+)"', b.decode("utf-8", "replace")))); print("   liens", L[:40])
    bloc(R, P, "https://www.nablus-chamber.org/member.php?lang=0", r"(?i)<table|نتائج|عدد", 2500, urllib.parse.urlencode({"searchm": "شركة", "activ": "-1", "JOB": "-1", "c_type": "-1", "class_can": "-1", "submit": ""}).encode())
    t = P.lire("https://www.nablus-chamber.org/member.php?lang=0")[2].decode("utf-8", "replace"); print("   options", [re.findall(r'(?is)<select name="%s".*?</select>' % n, t)[0][:500] for n in ("JOB", "c_type", "class_can")], re.findall(r"(?is)function formValidation.*?</script>", t)[:1])
    for u in ("https://infobank.bethlehem.ps/", "https://www.qalqiliachamber.org/", "https://www.salfeetchamber.org/", "https://www.jericho-chamber.org/", "https://www.jerusalemchamber.org/", "https://www.tubaschamber.org/", "https://www.rafahchamber.ps/", "https://www.khanyounis-chamber.ps/", "https://www.ngcham.ps/", "https://www.hebronsouthchamber.ps/", "https://www.pif.ps/", "https://www.moh.gov.ps/", "https://www.mot.gov.ps/", "https://www.mopwh.ps/", "https://www.palgbc.org/", "https://www.pcc.org.ps/", "https://www.pal-am.com/"):
        voir(R, P, u, 20)
    bloc(R, P, "https://www.pma.ps/", "(?i)<body", 3000)
    t = P.lire("https://www.pcma.ps/")[2].decode("utf-8", "replace"); print("PCMA", [(urllib.parse.unquote(h)[-90:], re.sub(r"<[^>]+>", "", x).strip()[:60]) for h, x in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t) if re.search("الشركات|شركات|المرخص|الوسطاء|الوكلاء", x)][:60])

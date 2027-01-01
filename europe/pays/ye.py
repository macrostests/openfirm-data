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
    for u in ("https://fycci-ye.org/", "https://cby-ye.com/"):
        conditions(P, u)
    b = P.lire("https://fycci-ye.org/?act=dalil&feaa=" + urllib.parse.quote("صناعي"))[2].decode("utf-8", "replace"); t = net(b.encode()); i = t.find("أضف"); print("LIENS", [urllib.parse.unquote(h) for h in re.findall(r"""href=["']([^"']*(?:page|dalil)[^"']*)""", b)][:40]); m = [x.start() for x in re.finditer("صناعي", t)]; print(m[:20]); print(t[-16000:-6000])
    for h in ("6ab391c11043b", "6b1e963cc6b68", "615d6aedbf960", "615d6b5e11ba1"):
        try:
            x = pdf(P, f"https://cby-ye.com/files/{h}.pdf"); print(x[:3500]); print("   ...", x[len(x) // 2:len(x) // 2 + 1200])
        except Exception as z:
            print("   ", type(z).__name__, str(z)[:100])
    for u in ("https://www.sbdma.gov.ye/", "https://sbdma-ye.com/", "https://mtit.gov.ye/", "https://moph.gov.ye/", "https://moh.gov.ye/", "https://www.mom.gov.ye/", "https://mom-ye.com/", "https://motye.com/", "https://adencham.com/", "https://www.adencci.org/", "https://tcci-ye.com/", "https://hcci-ye.com/", "https://hadramoutchamber.com/", "https://ysmo.org/", "https://www.ysmo.gov.ye/", "https://yemen-nic.info/", "https://www.yemenexport.org/", "https://yseb.gov.ye/", "https://gosi.gov.ye/", "https://customs.gov.ye/", "https://tax.gov.ye/", "https://www.moit-aden.gov.ye/", "https://moitye.com/", "https://ypa.gov.ye/", "https://sfd-yemen.org/", "https://pwpyemen.org/"):
        voir(R, P, u, 25)

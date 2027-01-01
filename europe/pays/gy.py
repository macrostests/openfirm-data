"""Guyana : listes officielles publiées de sociétés."""
import re, html, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[gy] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[gy] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[gy] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def sonde(R):
    P = R.Poli()
    for u in ("https://officialgazette.gov.gy/", "https://officialgazette.gov.gy/index.php/publications?start=360", "https://lcregister.petroleum.gov.gy/", "https://petroleum.gov.gy/", "https://nre.gov.gy/", "https://npta.gov.gy/", "https://nptab.gov.gy/", "https://www.gra.gov.gy/", "https://ggmc.gov.gy/", "https://gyeiti.org/", "https://goinvest.gov.gy/", "https://dcra.gov.gy/robots.txt", "https://gcci.gy/", "https://guyanatourism.com/", "https://deeds.gov.gy/"):
        c, b = lire(R, P, u)
        if c:
            l = list(dict.fromkeys(liens(u, b))); print("  ", len(l), [x for x in l if re.search(r"(?i)gazet|20\d\d|regist|list|suppl|compan|contract|licen|director|member|publica", x[0] + x[1])][:40])
    c, b = lire(R, P, "https://officialgazette.gov.gy/index.php/publications?start=360")
    n = 0
    for l, t in liens("https://officialgazette.gov.gy/", b):
        if re.search(r"(?i)\.pdf|download", l) and n < 4:
            n += 1; c, q = lire(R, P, l)
            if q[:4] == b"%PDF":
                d = pdf(q); x = [p.get_text() for p in d]; print("  ", t, "pages", len(x), "car.", sum(map(len, x))); k = [i for i, y in enumerate(x) if re.search(r"(?i)companies act|incorporat|struck", y)]; print("   pages", k)
                for i in k[:2]:
                    print("---\n" + x[i][:1200])

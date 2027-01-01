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
    P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    c, b = lire(R, P, "https://localcontent.gov.gy/registry"); x = b.decode("utf8", "replace"); i = x.find("Related sector"); print(txt(b)[1800:3000]); k = x.find("result", i); print(re.sub(r"\s+", " ", x[x.rfind("</form>"):])[:5000]); print(txt(b)[-900:])
    for v in ("company", ):
        print(re.findall(r'(?s)<option[^>]*value="([^"]*)"[^>]*>', x)[:60])
    c, b = lire(R, P, "https://officialgazette.gov.gy/privacy"); print(txt(b)[:3500])
    c, b = lire(R, P, "https://npta.gov.gy/terms/"); print(txt(b)[1000:5000])
    c, b = lire(R, P, "https://npta.gov.gy/"); l = list(dict.fromkeys(liens("https://npta.gov.gy/", b))); print([y for y in l if re.search(r"(?i)award|minutes|bidder", y[0] + y[1])])
    for u in [y[0] for y in l if re.search(r"(?i)award", y[1]) and "#" not in y[0]][:1]:
        c, b = lire(R, P, u); l = list(dict.fromkeys(liens(u, b))); print(len(l), l[20:60], b.count(b"<tr"))

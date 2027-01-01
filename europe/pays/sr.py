"""Suriname : listes officielles publiées de sociétés."""
import re, html, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[sr] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[sr] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[sr] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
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


def journal(R):   # cause exacte d'un robots.txt illisible : code ou erreur, sans autre demande
    import urllib.request
    o = urllib.request.urlopen

    def f(q, *a, **k):
        u = q if isinstance(q, str) else q.full_url
        try:
            r = o(q, *a, **k)
            if u.endswith("/robots.txt"):
                print("   robots", u, r.status, r.headers.get("Content-Type"))
            return r
        except Exception as e:
            if u.endswith("/robots.txt"):
                print("   robots", u, type(e).__name__, str(e)[:200])
            raise
    urllib.request.urlopen = f


def sonde(R):
    journal(R)
    P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    u = "https://register.belastingdienst.sr/REG/btw-register/btw"; c, b = lire(R, P, u); x = b.decode("utf8", "replace")
    print(txt(b)[:2500]); print(re.findall(r"(?s)<(?:form|input|select|button|script)\b[^>]*>", x)[:60]); print([l for l in liens(u, b)][:40]); print(x[:200], x.count("<tr")); print(re.sub(r"\s+", " ", x[x.find("<form"):])[:3500])
    for m in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", x)[:8]:
        print("JS", re.sub(r"\s+", " ", m)[:1800])

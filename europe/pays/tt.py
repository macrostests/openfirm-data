"""Trinité-et-Tobago : Gazette officielle, avis de la loi sur les sociétés (radiation, dissolution)."""
import re, html, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[tt] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[tt] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[tt] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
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
    P = R.Poli(); c, b = lire(R, P, "https://mtti.gov.tt/registered-dealers-tnt/"); x = b.decode("utf8", "replace"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for m in re.finditer(r"(?i)terms of use|copyright|disclaimer|reproduc", t):
        print(m.start(), t[max(0, m.start() - 100):m.start() + 900])
    for m in re.finditer(r"(?i)terms of use", x):
        print("SRC", re.sub(r"\s+", " ", x[max(0, m.start() - 400):m.start() + 100]))
    r = [[net for net in (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?s)<td[^>]*>(.*?)</td>", z))] for z in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; r = [q for q in r if len(q) == 4]; print(len(r), len({q[3] for q in r}), sum(bool(re.search(r"(?i)\b(?:ltd|limited)\b", q[0])) for q in r), sum(not q[3].isdigit() for q in r))

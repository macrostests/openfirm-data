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
    journal(R)
    import collections
    P = R.Poli(); B = "https://www.printery.gov.tt/e-gazette/"
    c, b = lire(R, P, B)
    if not c:
        return
    L = list(dict.fromkeys(liens(B, b))); print(L)
    print(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))[-1500:])
    for a in range(2026, 2004, -1):
        c, b = lire(R, P, f"{B}{a}/"); l = list(dict.fromkeys(x for x, _ in liens(f"{B}{a}/", b)))
        q = [x for x in l if re.search(r"(?i)\.pdf", x)]; d = [x for x in l if x.endswith("/") and f"/{a}/" in x and x != f"{B}{a}/"]
        for x in d[:6]:
            c, b2 = lire(R, P, x); q2 = [y for y, _ in liens(x, b2) if re.search(r"(?i)\.pdf", y)]; print("    dossier", x, len(q2)); q += q2
        q = list(dict.fromkeys(q)); g = [x for x in q if re.search(r"(?i)gazette(%20|_| )+no", x)]; print(a, "liens", len(l), "pdf", len(q), "gazettes", len(g), [x[-70:] for x in q[:2] + q[-2:]], collections.Counter(re.sub(r"^https?://[^/]+|[^/]*$", "", x) for x in q).most_common(6))
        if a % 2 == 0 or a < 2012:
            for x in g[len(g) // 2:len(g) // 2 + 2]:
                c, y = lire(R, P, x.replace(" ", "%20"))
                if y[:4] == b"%PDF":
                    t = [p.get_text() for p in pdf(y)]; z = "\n".join(t); print("    pages", len(t), "car.", len(z), "avis", len(re.findall(r"(?i)defunct\s+compan", z)), "numéros", len(re.findall(r"[–—-]\s*[A-Z]\s?\d{1,13}", z)), "autres", sorted(set(re.sub(r"\s+", " ", m) for m in re.findall(r"(?i)[^\n]*(?:dissol|winding|liquidat|restor|external compan)[^\n]*", z)))[:8])

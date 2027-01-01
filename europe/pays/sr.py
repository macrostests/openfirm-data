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


def sonde(R):
    P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    u = "https://register.belastingdienst.sr/REG/btw-register/btw"; c, b = lire(R, P, u); x = b.decode("utf8", "replace")
    print(txt(b)[:2500]); print(re.findall(r"(?s)<(?:form|input|select|button|script)\b[^>]*>", x)[:60]); print([l for l in liens(u, b)][:40]); print(x[:200], x.count("<tr")); print(re.sub(r"\s+", " ", x[x.find("<form"):])[:3500])
    for m in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", x)[:8]:
        print("JS", re.sub(r"\s+", " ", m)[:1800])
    for u in ("https://belastingdienst.sr/", "https://vsbstia.org/vsb-leden-per-sector/", "https://gov.sr/ministeries/ministerie-van-binnenlandse-zaken/staats-en-advertentiebladen/", "https://ssb.sr/nationale-iso-register/iso-geregistreerde-organisaties/"):
        c, b = lire(R, P, u); l = list(dict.fromkeys(liens(u, b))); print(len(l), [y for y in l if re.search(r"(?i)btw|voorwaard|disclaim|lijst|advert|\.pdf|leden|privacy", y[0] + y[1])][:25]); print(txt(b)[1500:3500])

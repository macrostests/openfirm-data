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


H = "register.belastingdienst.sr"; U = f"https://{H}/REG/btw-register/btw"


def chaine(R):   # le serveur n'envoie pas son certificat intermédiaire : il est pris à l'adresse écrite dans le certificat, la vérification reste entière
    import urllib.request
    ctx = R.contexte_chaine(H); o = urllib.request.urlopen

    def f(q, *a, **k):
        u = q if isinstance(q, str) else q.full_url
        if urllib.parse.urlsplit(u).netloc == H:
            k["context"] = ctx
        return o(q, *a, **k)
    urllib.request.urlopen = f


def sonde(R):
    try:
        R.r2().download_file("openfirm-site", "_state/europe/sr/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base d'avant", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as e:
        print("base d'avant :", type(e).__name__, str(e)[:120])
    chaine(R); P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    c, b = lire(R, P, U); x = b.decode("utf8", "replace")
    try:
        print("robots", R.urllib.request.urlopen(R.urllib.request.Request(f"https://{H}/robots.txt", headers=R.UA), timeout=60).read(600))
    except Exception as e:
        print("robots", str(e)[:100])
    print(txt(b)[:1100]); print("tr", x.count("<tr"), re.findall(r"(?s)<(?:form|input|select|button)\b[^>]*>", x)[:40]); print("liens", [l for l in liens(U, b)][:40]); print(re.findall(r'<script[^>]+src="([^"]+)', x))
    for k in range(0, min(len(x), 9000), 1100):
        print("SRC", re.sub(r"\s+", " ", x[-9000:])[k:k + 1100])

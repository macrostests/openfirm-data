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
    try:
        R.r2().download_file("openfirm-site", "_state/europe/gy/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base d'avant", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as e:
        print("base d'avant :", type(e).__name__, str(e)[:120])
    P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    c, b = lire(R, P, "https://localcontent.gov.gy/registry"); x = re.sub(r"\s+", " ", b.decode("utf8", "replace")); i = x.find("LCSR-")
    print("CARTE", x[i - 900:i + 200]); print("SUITE", x[i + 200:i + 1300])
    c, b = lire(R, P, "https://npta.gov.gy/terms/"); t = txt(b); i = t.find("Your terms of service"); t = t[i:i + 12000]
    for k in range(0, len(t), 1100):
        print("T", t[k:k + 1100])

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
    try:
        R.r2().download_file("openfirm-site", "_state/europe/tt/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base d'avant", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as e:
        print("base d'avant :", type(e).__name__, str(e)[:120])
    P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    for u in ("https://www.ttsec.org.tt/industry/registration/list-of-registered-and-or-authorized-companies-and-individuals/", "https://oprtt.org/procurement-depository/", "https://oprtt.org/public-notices/", "https://www.ird.gov.tt/VAT", "https://www.central-bank.org.tt/", "https://tradeind.gov.tt/", "https://www.energy.gov.tt/", "https://www.finance.gov.tt/", "https://fiu.gov.tt/", "https://www.tntairports.com/", "https://data.gov.tt/"):
        c, b = lire(R, P, u)
        if c == 200:
            l = list(dict.fromkeys(liens(u, b))); print("  ", len(l), "tr", b.count(b"<tr"), txt(b)[-300:], [y for y in l if re.search(r"(?i)award|regist|list|suppl|compan|contract|licen|\.xls|\.csv|dealer", y[0] + y[1])][:40])

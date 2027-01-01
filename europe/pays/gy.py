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
    P = R.Poli(); u = "https://localcontent.gov.gy/registry?type=company"; c, b = lire(R, P, u); x = b.decode("utf8", "replace"); print(re.findall(r"page=(\d+)", x)[-3:]); l = [a for a, _ in liens(u, b) if "/certificate/" in a]; print(len(l), len(set(l)))
    c, b = lire(R, P, l[3]); t = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))); i = t.find("<main"); print("FICHE", t[i:i + 1150]); print("FICHE", t[i + 1150:i + 2300]); print("FICHE", t[i + 2300:i + 3400])
    c, b = lire(R, P, "https://localcontent.gov.gy/registry?page=40"); x = b.decode("utf8", "replace"); print({k: x.count(k) for k in ("registry-card\"", "Current register", "Legacy", "Active", "Expired", "Landlord", "Sole Proprietor")}, sorted(set(re.findall(r'class="(?:source-pill|status-badge)[^"]*">([^<]+)', x))))

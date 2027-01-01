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
    for u in ("https://localcontent.gov.gy/registry", "https://localcontent.gov.gy/terms", "https://officialgazette.gov.gy/publications", "https://officialgazette.gov.gy/about", "https://www.npta.gov.gy/news/debarred-companies/list-of-debarred-companies/", "https://npta.gov.gy/", "https://gcci.gy/members-by-industry/", "https://eiti.gy/contracts-licenses/", "https://guyanatourism.com/licensing-regulations/"):
        c, b = lire(R, P, u); x = b.decode("utf8", "replace")
        if not c: continue
        l = list(dict.fromkeys(liens(u, b))); print("  ", len(l), "tr", x.count("<tr"), [y for y in l if re.search(r"(?i)\.pdf|\.xls|\.csv|page=|term|privacy|registry|publications/|contract|licen|industry", y[0] + y[1])][:30])
        print("  txt", txt(b)[:1800]); print("  champs", re.findall(r"(?s)<(?:form|input|select)\b[^>]*>", x)[:12])
        if "localcontent" in u:
            print("  src", re.findall(r'<script[^>]+src="([^"]+)', x)[:20], sorted(set(re.findall(r'["\'](/?api/[^"\']+|https?://[^"\']*api[^"\']*)["\']', x)))[:20])
    for u in ("https://guyanatourism.com/wp-content/uploads/2026/10/GTA_Licensed_Tourism_Service_Providers_2026-5.pdf",):
        c, q = lire(R, P, u)
        if q[:4] == b"%PDF":
            y = [p.get_text() for p in pdf(q)]; print("pages", len(y), sum(map(len, y))); print(y[1][:1500] if len(y) > 1 else y[0][:1500])

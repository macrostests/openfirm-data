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
    P = R.Poli(); u = "https://www.npta.gov.gy/tenders-awarded/"; c, b = lire(R, P, u); x = re.sub(r"[ \t\r]+", " ", b.decode("utf8", "replace"))
    print({t: x.count("<" + t) for t in ("tr", "table", "li", "article", "script", "iframe", "p")}, len(re.findall(r"(?i)\b(?:inc|ltd|limited)\b", x)))
    for m in re.finditer(r"(?i)<table[^>]*>", x):
        print("table", m.group(0)[:200], re.sub(r"\s+", " ", x[m.end():m.end() + 1000])); break
    i = len(x) // 2
    for k in range(3):
        print("MILIEU", re.sub(r"\s+", " ", x[i + k * 1500:i + k * 1500 + 1500])[:1150])
    l = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); d = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in l]; print(len(d), d[:3], d[len(d) // 2:len(d) // 2 + 3], d[-2:])
    u = "https://eiti.gy/contracts-licenses/"; c, b = lire(R, P, u); print([y for y in dict.fromkeys(liens(u, b)) if re.search(r"(?i)\.xls|\.csv|licen|permit|\.pdf", y[0] + y[1])][:25])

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
    P = R.Poli(); txt = lambda b: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))
    for u in ("https://fiu.gov.tt/about-us/publications/list-of-registrants/", "https://fiu.gov.tt/about-us/publications/list-of-de-registrants/", "https://mtti.gov.tt/registered-dealers-tnt/", "https://www.energy.gov.tt/services/license-registers/", "https://oprtt.org/contracts-awarded-4/", "https://mtti.gov.tt/terms-of-use/", "https://www.energy.gov.tt/terms-of-use/", "https://fiu.gov.tt/terms-of-use/"):
        c, b = lire(R, P, u); x = b.decode("utf8", "replace")
        if c != 200:
            continue
        l = [y for y in dict.fromkeys(liens(u, b)) if re.search(r"(?i)\.pdf|\.xls|\.csv|term|disclaim|regist|page|licen", y[0] + y[1])]; t = txt(b); print("  ", len(l), "tr", x.count("<tr"), l[-22:])
        i = max(0, len(t) // 2 - 500); print("   txt", t[i:i + 1100])
        if "terms" in u:
            i = max(0, t.lower().find("copyright")); print("   TERMES", t[i:i + 1100])
        r = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", q))).strip()[:60] for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", z)] for z in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; print("   lignes", r[:4])
        n = 0
        for y, _ in l:
            if re.search(r"(?i)\.pdf", y) and n < 2 and "terms" not in u:
                n += 1; c, q = lire(R, P, y)
                if q[:4] == b"%PDF":
                    z = [p.get_text() for p in pdf(q)]; print("   pages", len(z), "car.", sum(map(len, z)), "ltd", len(re.findall(r"(?i)\b(?:limited|ltd)\b", " ".join(z)))); print(z[0][:600])

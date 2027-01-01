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
    P = R.Poli(); D = "https://fiu.gov.tt/wp-content/uploads/2026/11/LIST-OF-"
    for u in (D + "REGISTRANTS-AS-AT-SEPTEMBER-30-2026.pdf", D + "DE-REGISTRANTS-AS-AT-SEPTEMBER-30-2026.pdf", "https://mtti.gov.tt/wp-content/uploads/2026/01/Official_List_Registered_Dealers2026.pdf", "https://oprtt.org/wp-content/uploads/2026/10/Contracts-Awarded-1.pdf", "https://oprtt.org/wp-content/uploads/2024/10/Purchase-Orders-Issued.pdf"):
        c, q = lire(R, P, u)
        if q[:4] == b"%PDF":
            d = pdf(q); z = [p.get_text() for p in d]; print("   pages", len(z), "car.", sum(map(len, z)), "ltd", len(re.findall(r"(?i)\b(?:limited|ltd)\b", " ".join(z)))); print(repr(z[0][:500])); print(repr(z[len(z) // 2][:1000]))
            for k in (0, len(z) // 2):
                t = d[k].find_tables().tables; print("   tableaux", [(len(y.extract()), y.extract()[:4]) for y in t][:2])
    for u in ("https://fiu.gov.tt/wp-content/uploads/2026/11/LIST-OF-REGISTRANTS-AS-AT-SEPTEMBER-30-2026.pdf", ):
        pass
    c, b = lire(R, P, "https://www.energy.gov.tt/terms-of-use"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf8", "replace"))); i = t.find("opyright"); print(len(t), t[i:i + 1000])
    c, b = lire(R, P, "https://mtti.gov.tt/terms-of-use/"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b.decode("utf8", "replace"))); i = t.find("opyright"); print(c, len(t), t[i:i + 1000])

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


def sonde(R):
    P = R.Poli()
    for u in ("https://printery.gov.tt/", "https://printery.gov.tt/e-gazette/", "https://www.printery.gov.tt/e-gazette/", "https://news.gov.tt/", "https://www.news.gov.tt/archive/E-Gazette/", "https://www.news.gov.tt/archive/E-Gazette/Gazette%202016/Gazette/", "https://oprtt.org/", "https://www.ttsec.org.tt/"):
        c, b = lire(R, P, u)
        if c:
            print("   robots", u, R.permis(u)); l = list(dict.fromkeys(liens(u, b))); print("  ", len(l), [x for x in l if re.search(r"(?i)gazet|20\d\d|regist|list|suppl", x[0] + x[1])][:45])
    for u in ("https://www.news.gov.tt/archive/E-Gazette/Gazette%202016/Gazette/Gazette%20No.%2043%20of%202016.pdf", "https://news.gov.tt/archive/E-Gazette/Gazette%202012/Gazette/Gazette%20No.%20116%20of%202012.pdf", "https://printery.gov.tt/e-gazette/2023/Gazettes/Gazette%20No.%2039%20of%202023.pdf", "https://printery.gov.tt/e-gazette/2025/Gazette/Gazette_No._86_of_2025.pdf", "https://www.printery.gov.tt/e-gazette/2026/Gazette/Gazette_No._75_of_2026.pdf"):
        c, b = lire(R, P, u)
        if b[:4] == b"%PDF":
            d = pdf(b); t = [p.get_text() for p in d]; print("  pages", len(t), "car.", sum(map(len, t)), "images", sum(len(p.get_images()) for p in d))
            k = [i for i, x in enumerate(t) if re.search(r"(?i)companies act", x)]; print("  pages sociétés", k)
            for i in k[:3]:
                print(f"--- p{i}\n" + t[i][:1700])

"""Andorre : Butlletí Oficial del Principat d'Andorra."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', t)[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def sonde(R):
    import subprocess
    P = R.Poli(); D = "https://documents.bopa.ad/"
    try:
        print(R.get(D + "robots.txt", 40)[:500])
    except Exception as x:
        print(repr(x)[:200])
    for u in ("https://www.bopa.ad/sitemap.xml", "https://bopaazurefunctions.azurewebsites.net/api/GetFiltersNewsletter"):
        voir(R, P, u, 1200)
    for a, n in ((38, 100), (38, 50), (37, 50), (20, 50), (5, 10)):
        for f in (f"{a:03d}{n:03d}", f"{a:03d}{n:03d}_sumari", f"sumari_{a:03d}{n:03d}"):
            try:
                c, e, b = P.lire(f"{D}bopa-documents/sumaris/{f}.pdf")
            except Exception as x:
                print(f, repr(x)[:200]); return
            print(f, c, e.get("Content-Type"), len(b), b[:200] if c != 200 else "")
            if c == 200:
                open("/tmp/s.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/s.pdf", "-"], capture_output=True, text=True).stdout if __import__("shutil").which("pdftotext") else ""
                print(len(t), t[:1500]); print([t[max(0, m.start() - 200):m.start() + 300] for m in re.finditer(r"(?i)societat", t)][:12]); print(sorted(set(re.findall(rb"/URI ?\(([^)]+)\)", b)))[:40]); break

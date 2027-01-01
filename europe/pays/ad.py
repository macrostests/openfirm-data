"""Andorre : Butlletí Oficial del Principat d'Andorra."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', t)[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def sonde(R):
    P = R.Poli()
    for u in ("https://www.bopa.ad/robots.txt", "https://bopaazurefunctions.azurewebsites.net/robots.txt", "https://dadesobertes.govern.ad/robots.txt", "https://www.ccis.ad/robots.txt"):
        try:
            print(u, R.get(u, 40)[:900])
        except Exception as x:
            print(u, repr(x)[:200])
    t = voir(R, P, "https://www.bopa.ad/", 3000)
    L = [urllib.parse.urljoin("https://www.bopa.ad/", s) for s in re.findall(r'(?:src|href)="([^"]+\.js[^"]*)"', t)]; print(L)
    for s in L[:8]:
        if "bopa.ad" in s:
            j = voir(R, P, s, 100); print(sorted(set(re.findall(r'https?://[^"\'`\\\s<>]{6,150}', j)))[:80]); print(sorted(set(re.findall(r'["\'`/]([Aa]pi/[^"\'`\\\s]{2,120}|Get[A-Z]\w+[^"\'`\s]{0,60})', j)))[:80])
    for u in ("https://www.ccis.ad/", "https://www.estadistica.ad/", "https://dadesobertes.govern.ad/"):
        t = voir(R, P, u, 200); print(sorted(set(re.findall(r'href="([^"]+)"', t)))[:150])

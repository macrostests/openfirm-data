"""Sonde : registre mondial des données de marchés publics (OCDS)."""
import re, json, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def g(u, n=None):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r: return r.status, dict(r.headers), r.read(n) if n else r.read()
B = "https://data.open-contracting.org"
for u in (B + "/robots.txt", B + "/en/search/", B + "/en/publications.json"):
    try:
        s, h, b = g(u); t = b.decode("utf-8", "replace"); print("##", u, s, len(t), re.sub(r"\s+", " ", t[:400] if "json" in u or "robots" in u else ""))
        if "json" in u:
            for x in json.loads(t): print("##", {k: (v if len(str(v)) < 90 else str(v)[:90]) for k, v in x.items()})
        elif "search" in u: 
            L = re.findall(r'href="(/en/publication/\d+)"[^>]*>\s*([^<]{3,90})', t); print("##", len(L), L[:80])
    except Exception as e: print("##", u, type(e).__name__, str(e)[:120])
try:
    s, h, b = g(B + "/en/publication/51"); t = b.decode(); print("##", re.findall(r'href="([^"]*download[^"]*)"', t)[:12], re.sub(r"<[^>]+>|\s+", " ", t)[2000:5000])
except Exception as e: print("##", type(e).__name__, str(e)[:120])

"""Sonde : Pologne, données individuelles des contribuables CIT. Liens et colonnes seulement."""
import re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def p(u, n=10**7): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40).read(n)
for u in ("https://www.gov.pl/web/finanse/2025-r7", "https://www.gov.pl/web/finanse/dane-podatnikow-cit", "https://www.gov.pl/web/finanse/indywidualne-dane-podatnikow-cit", "https://www.podatki.gov.pl/cit/dane-podatnikow-cit/", "https://www.gov.pl/web/finanse/cit", "https://www.gov.pl/web/finanse/dane-indywidualne-podatnikow-cit"):
    try:
        t = p(u).decode("utf8", "replace"); print("##", u, re.findall(r"<title>(.*?)</title>", t, re.S)[:1], [(a, re.sub(r"<[^>]+>|\s+", " ", b).strip()[:80]) for a, b in re.findall(r'<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t, re.S) if re.search(r"attachment|xlsx|csv|cit|podatnik", a + b, re.I)][:40])
    except Exception as e: print("##", u, "erreur", type(e).__name__, str(e)[:80])

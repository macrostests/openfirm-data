"""Sonde : codes de réponse et noms de jeux seulement."""
import json, re, urllib.request, concurrent.futures as cf
from urllib.parse import quote
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def o(u, n=20000):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            return r.status, r.headers.get("Content-Length"), r.read(n) if n else r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), None, b""
s, _, b = o("https://www.osha.gov/robots.txt"); print("## robots", s, [l for l in b.decode("utf-8", "replace").splitlines() if re.match("(?i)user-agent|disallow|crawl", l)][:60])
f = "https://www.osha.gov/sites/default/"
for u in ("files/ITA-data-cy2022.zip", "files/ITA_300A_Summary_Data_2023_through_12-31-2024.zip", "files/ITA_300A_Summary_Data_2024_through_12-31-2025.zip", "largefiles/ITA_300A_Summary_Data_2025_through_08-31-2026.csv"):
    print("##", u, o(f + u, 100)[:2])
for an in range(2021, 2026):
    j = json.loads(o("https://open.canada.ca/data/api/3/action/package_search?rows=5&q=" + quote(f'title:"{an} List of charities"'), None)[2] or "{}")
    for p in j.get("result", {}).get("results", [])[:2]:
        print("## ca", an, p["title"], [(r["name"] if isinstance(r["name"], str) else r["name"], r["url"]) for r in p["resources"] if re.search("(?i)ident|financ|compens|general", str(r["name"]))][:8])
s, _, b = o("https://data.sba.gov/dataset/ppp-foia", None); print("## ppp", s, sorted(set(re.findall(r'href="([^"]+)"[^>]*title="([^"]*150k[^"]*)"', b.decode("utf-8", "replace"))))[:5], sorted(set(re.findall(r'https?://[^"]+150k[^"]+csv', b.decode("utf-8", "replace"))))[:3], sorted(set(re.findall(r'href="([^"]*resource/[^"]+)"', b.decode("utf-8", "replace"))))[:16])
s, _, b = o("https://union-registry-data.ec.europa.eu/report/welcome", None); print("## ets", s, sorted(set(re.findall(r'(?:href|src|action)="([^"]+)"', b.decode("utf-8", "replace"))))[:40])
s, _, b = o("https://www.odata.charities.govt.nz/Organisations?%24top=1", None); print("## nz", s, sorted(set(re.findall(r"<d:(\w+)", b.decode("utf-8", "replace")))))

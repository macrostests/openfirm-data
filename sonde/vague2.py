"""Sonde : licences déclarées des marchés publics."""
import re, html, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
for i in (157, 162, 144, 110, 161, 117, 34, 63, 135, 142, 122, 43, 143, 136, 149, 145, 3, 80):
    try:
        t = urllib.request.urlopen(urllib.request.Request(f"https://data.open-contracting.org/en/publication/{i}", headers=UA), timeout=60).read().decode()
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t))))
        m = [x[max(0, k.start() - 60):k.end() + 200] for k in re.finditer(r"(?i)licen[cs]e", x)][:3]
        print("##", i, re.findall(r'href="(https?://[^"]*(?:creativecommons|licen)[^"]*)"', t)[:3], m)
    except Exception as e: print("##", i, e)

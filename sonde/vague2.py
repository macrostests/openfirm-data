"""Sonde : adresse de la taxonomie citée par un compte finlandais."""
import re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def o(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
            return r.status, r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), b""
import json
L = json.loads(o("https://avoindata.prh.fi/opendata-xbrl-api/v3/all_financial_statements?registeredDateStart=2026-06-01&registeredDateEnd=2026-06-30")[1])["financials"]
b = o(f"https://avoindata.prh.fi/opendata-xbrl-api/v3/financial?businessId={L[0]['businessId']}&financialDate={L[0]['financialDate']}")[1].decode()
E = re.findall(r'schemaRef[^>]*href="([^"]+)"', b); X = re.findall(r'xmlns:(\w+)="([^"]+)"', b)
print("## schéma", E, X)
for u in E + [w for _, w in X if "sbr" in w or "/fi/" in w][:8]:
    s, t = o(u); print("##", u, s, len(t), re.findall(r'schemaLocation="([^"]+)"', t.decode("utf-8", "replace"))[:12])
for u in ("http://www.sbr.fi/fi/xbrl/crr/dict/dom/MC/mem.xsd", "http://www.sbr.fi/fi/xbrl/dict/dom/MC/mem-lab-en.xml", "http://www.sbr.fi/fi/xbrl/dict/dom/MC/mem-lab-fi.xml"):
    s, t = o(u); print("##", u, s, len(t))

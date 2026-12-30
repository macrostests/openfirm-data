"""Sonde : structure d'un compte finlandais (nombre et formes des éléments, sans valeur)."""
import json, re, time, urllib.request, collections
import xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
B = "https://avoindata.prh.fi/opendata-xbrl-api/v3/"
def o(u):
    try:
        with urllib.request.urlopen(urllib.request.Request(B + u, headers=UA), timeout=60) as r:
            return r.status, dict(r.headers), r.read()
    except Exception as e:
        return getattr(e, "code", type(e).__name__), {}, b""
s, h, b = o("all_financial_statements?registeredDateStart=2026-06-01&registeredDateEnd=2026-06-30"); L = json.loads(b)["financials"]
print("## liste", s, len(L), sorted(L[0]), {k: v for k, v in h.items() if re.search("(?i)rate|limit|type", k)})
for x in L[:3]:
    s, h, b = o(f"financial?businessId={x['businessId']}&financialDate={x['financialDate']}")
    print("## compte", s, len(b), h.get("Content-Type"), b[:60])
    try:
        r = ET.fromstring(b); ctx = {}
        for e in r.iter():
            if e.tag.endswith("}context"):
                d = [(m.get("dimension"), (m.text or "").strip()) for m in e.iter() if m.tag.endswith("Member")]
                p = [(m.tag.split("}")[1], (m.text or "")[:10]) for m in e.iter() if m.tag.split("}")[1] in ("startDate", "endDate", "instant")]
                ctx[e.get("id")] = (d, [a for a, _ in p])
        print("## faits", [(e.tag.split("}")[1], ctx.get(e.get("contextRef")), e.get("unitRef")) for e in r if e.get("contextRef")][:45])
    except ET.ParseError:
        print("## pas du XML")
    time.sleep(1)

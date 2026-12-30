"""Sonde : codes d'un compte public finlandais, pour retrouver le sens de chaque code (montants d'une société, aucune personne)."""
import re, urllib.request
import xml.etree.ElementTree as ET
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
r = ET.fromstring(urllib.request.urlopen(urllib.request.Request("https://avoindata.prh.fi/opendata-xbrl-api/v3/financial?businessId=0251134-9&financialDate=2023-12-31", headers=UA), timeout=60).read())
ctx = {}
for e in r.iter("{http://www.xbrl.org/2003/instance}context"):
    ctx[e.get("id")] = " ".join((m.text or "").split(":")[-1].strip() for m in e.iter() if m.tag.endswith("}explicitMember"))
print("## faits", [(e.tag.split("}")[1], ctx.get(e.get("contextRef")), e.text) for e in r if e.get("unitRef")])

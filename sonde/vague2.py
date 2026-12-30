"""Sonde : le site des rapports ESEF compresse-t-il ses réponses ?"""
import json, time, urllib.request
S = "https://filings.xbrl.org"; UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
d = json.loads(urllib.request.urlopen(urllib.request.Request(S + "/api/filings?filter%5Bcountry%5D=SE&page%5Bsize%5D=3", headers=UA), timeout=100).read())["data"]
for f in d[:2]:
    for e in ("gzip", "identity"):
        t = time.time(); r = urllib.request.urlopen(urllib.request.Request(S + f["attributes"]["json_url"], headers={**UA, "Accept-Encoding": e}), timeout=100); b = r.read()
        print("##", e, r.headers.get("Content-Encoding"), len(b), round(time.time() - t, 1), "s", r.headers.get("Server"), flush=True)

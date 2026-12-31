"""Sonde : vitesse et limites de l'interface finlandaise."""
import json, time, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}; B = "https://avoindata.prh.fi/opendata-xbrl-api/v3/"
d = json.loads(urllib.request.urlopen(urllib.request.Request(B + "all_financial_statements?registeredDateStart=2026-12-01&registeredDateEnd=2026-12-15&page=1", headers=UA), timeout=60).read())["financials"]
for i, x in enumerate(d[:14]):
    t = time.time()
    try:
        r = urllib.request.urlopen(urllib.request.Request(B + f"financial?businessId={x['businessId']}&financialDate={x['financialDate']}", headers={**UA, "Accept-Encoding": "gzip"}), timeout=40); b = r.read(); m = (r.status, len(b), {k: v for k, v in r.headers.items() if "limit" in k.lower() or "retry" in k.lower()})
    except Exception as e: m = (type(e).__name__, getattr(e, "code", ""), {k: v for k, v in (getattr(e, "headers", None) or {}).items() if "retry" in k.lower() or "limit" in k.lower()})
    print("##", i, m, round(time.time() - t, 1), "s", flush=True)
    if time.time() - t < 1 and i > 8: time.sleep(1)
import concurrent.futures as cf, collections
def un(x):
    try: return urllib.request.urlopen(urllib.request.Request(B + f"financial?businessId={x['businessId']}&financialDate={x['financialDate']}", headers=UA), timeout=30).status
    except Exception as e: return f"{type(e).__name__} {getattr(e, 'code', '')} {str(e)[:60]} {(getattr(e, 'headers', None) or {}).get('Retry-After')}"
for w in (2, 4):
    for k in range(3):
        t = time.time()
        with cf.ThreadPoolExecutor(w) as p: print("## fils", w, collections.Counter(p.map(un, d[:40])).most_common(4), round(time.time() - t), "s", flush=True)

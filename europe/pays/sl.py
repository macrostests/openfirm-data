"""Sierra Leone : essais des listes officielles."""
import json, re, html, urllib.parse


def liens(b, u):
    x = b.decode("utf-8", "replace"); L = []
    for l, n in re.findall(r'(?s)<a\b[^>]*?href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x):
        q = (re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", n))).strip()[:60], urllib.parse.urljoin(u, html.unescape(l)))
        if q not in L:
            L.append(q)
    return x, L


def voir(R, P, u, motif=r"(?i)list|vendor|busin|compan|regist|award|contract|licen|suppl|search|director|permit|debar|blackl|[.](?:pdf|xlsx?|csv|zip)", n=45):
    try:
        c, e, b = P.lire(u, timeout=60)
    except Exception as x:
        print(f"## {u} : {type(x).__name__} {str(x)[:160]}"); return b""
    x, L = liens(b, u); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", x); K = [q for q in L if re.search(motif, q[0] + q[1])]
    print(f"## {u} : HTTP {c}, {len(b)} o, {e.get('Content-Type')} ; titre {t.group(1).strip()[:90] if t else None!r} ; {len(L)} liens, {x.count('<tr')} tr ; formulaires {re.findall(r'<form[^>]*>', x)[:4]}")
    if len(b) < 1500 or "json" in str(e.get("Content-Type")):
        print("   ", x[:900])
    for q in K[:n]:
        print("   -", q[0], "|", q[1])
    return b


def banque(R, P, pays):
    for ds, rs, f in (("DS00005", "RS00005", "supplier_country"), ("DS00028", "RS00025", "supplier_country"), ("DS00028", "RS00025", "supplier_country_name")):
        for w in (f"{f}='{pays}'",):
            u = "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?" + urllib.parse.urlencode({"datasetId": ds, "resourceId": rs, "top": 3, "skip": 0, "type": "json", "filter": w}, quote_via=urllib.parse.quote)
            voir(R, P, u)


def corps(b, n=2500):
    x = re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", " ", b.decode("utf-8", "replace")); return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x)))[:n]


def sonde(R):
    P = R.Poli(); print("ancienne", {k: v for k, v in (R.r2_json("sl/stats.json") or {}).items() if k in ("total", "source", "actives", "note", "partiel")})
    B = "https://sierraleone.revenuedev.org/"; c, e, b = P.lire(B + "main.64d526db8c246c8c.js"); x = b.decode("utf-8", "replace")
    for m in list(re.finditer(r"api/(?:owners|licenses|license-type|data-export)", x))[:12]:
        print("   ctx", x[max(0, m.start() - 500):m.start() + 700].replace("\n", " ")); print()
    for m in list(re.finditer(r"(?i)terms (?:of|and)|disclaimer|copyright|reproduc", x))[:12]:
        print("   cond", x[max(0, m.start() - 150):m.start() + 400].replace("\n", " "))
    c, e, b = P.lire("https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?datasetId=DS00005&resourceId=RS00005&top=2&skip=0&type=json&filter=supplier_country%3D%27Sierra%20Leone%27"); print("WB", list(json.loads(b)["data"][0]))
    for u in ("https://eiti.org/api/v2.0/", "https://eiti.org/api/v2.0/organisation?filter[country]=SL", "https://eiti.org/open-data"):
        b = voir(R, P, u, "(?i)api|data|compan", 15)

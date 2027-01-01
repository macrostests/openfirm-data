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
    P = R.Poli(); B = "https://sierraleone.revenuedev.org/"; c, e, b = P.lire(B + "main.64d526db8c246c8c.js"); x = b.decode("utf-8", "replace")
    for q, n in ((r"apiUrl\([A-Za-z,=!0-9 ]+\)\{", 2), (r"getCurrectWSId\(\)\{", 2), (r"https://repo-prod[.]revenuedev", 2), (r"/api/ws|api/ws", 4), (r"[?]from=|&size=", 8)):
        for m in list(re.finditer(q, x))[:n]:
            print("   ctx", q, x[max(0, m.start() - 350):m.start() + 600].replace("\n", " ")); print()
    for u in ("https://sierraleone.revenuedev.org/api/ws", "https://sierraleone.revenuedev.org/api/settingsp", "https://sierraleone.revenuedev.org/api/ws/public"):
        try:
            c, e, b = P.lire(u); print("##", u, c, e.get("Content-Type"), len(b), b[:900])
        except Exception as z:
            print("##", u, type(z).__name__, str(z)[:200]); break

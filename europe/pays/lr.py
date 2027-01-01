"""Liberia : essais des listes officielles."""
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
    P = R.Poli(); B = "https://eprocurement.ppcc.gov.lr/epps/"
    for u, d in ((B + "quickSearchAction.do?searchType=org&isQuickSearch=true&quickSearchText=*", None), (B + "quickSearchAction.do", b"isQuickSearch=true&searchType=org&quickSearchText=*")):
        try:
            c, e, b = P.lire(u, data=d)
        except Exception as x:
            print(u, type(x).__name__, str(x)[:200]); break
        x = b.decode("utf-8", "replace"); print("##", u, c, len(b), x.count("<tr")); i = x.find("<table"); print(re.sub(r"\s+", " ", x[i:i + 4500]) if i > 0 else corps(b, 1500)); print("PAGES", sorted(set(re.findall(r'href="([^"]*-p=\d+[^"]*)"', x)))[:12]); print("TOTAL", re.findall(r"(?i)[^<>]{0,60}(?:results|items|found)[^<>]{0,60}", x)[:6])
    c, e, b = P.lire(B + "viewAllAwardedContracts.do"); x = b.decode("utf-8", "replace"); print("attribués", sorted(set(re.findall(r'(?:href|action|onclick|hx-get|value)="([^"]*(?:-p=|page)[^"]*)"', x)))[:12], re.findall(r"(?i)[^<>]{0,60}(?:results|of \d+|pagin)[^<>]{0,60}", x)[:10])
    for u in ("https://eprocurement.ppcc.gov.lr/ocds/report/home.action", "https://eprocurement.ppcc.gov.lr/ocds/"):
        b = voir(R, P, u, ".", 30); print("   TEXTE", corps(b, 900)); print("   APPELS", re.findall(r'src="([^"]+)"', b.decode("utf-8", "replace"))[:20])
    voir(R, P, "https://data.open-contracting.org/en/publication/156", "(?i)licen|download|liberia", 20)

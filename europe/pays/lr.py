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
    b = voir(R, P, B + "DisplayHeaderStaticTextAction.do", "(?i)term|condition|privacy|legal", 20); print(corps(b, 3000))
    b = voir(R, P, "https://eprocurement.ppcc.gov.lr/", "(?i)term|condition|privacy"); x = b.decode("utf-8", "replace")
    for f in re.findall(r"(?s)<form.*?</form>", x):
        print("FORM", re.sub(r"\s+", " ", f)[:3500])
    print("JS", [re.sub(r"\s+", " ", q)[:900] for q in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", x) if "earch" in q][:4])
    for u in (B + "viewAllAwardedContracts.do", B + "quickSearchAction.do?searchType=suspOrg", B + "quickSearchAction.do?searchType=orgFTS", B + "viewInfo.do?section=statistics", B + "viewInfo.do?section=legal"):
        b = voir(R, P, u, ".", 200); x = b.decode("utf-8", "replace"); print("   TEXTE", corps(b, 2500)[-1500:])
        for t in re.findall(r"(?s)<table.*?</table>", x)[:2]:
            print("   TABLE", re.sub(r"\s+", " ", t)[:1800])

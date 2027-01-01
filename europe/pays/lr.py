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
    import urllib.request
    P = R.Poli()
    for h in ("lbr.gov.lr", "eliberia.gov.lr"):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=60) as r:
                print("robots", h, r.status, r.read(300))
        except Exception as x:
            print("robots", h, type(x).__name__, str(x)[:200])
    for u in ("https://ppcc.gov.lr/general/vendor-registry-division", "https://ppcc.gov.lr/publications/document-type/contract-award-info", "https://ppcc.gov.lr/document/circulars/notice-registered-bidders", "https://ppcc.gov.lr/general/e-services", "https://leiti.org.lr/publications/document-type/companies", "https://sba.moci.gov.lr", "https://portal.gstreg.lra.gov.lr/", "https://mme.gov.lr/", "https://www.egp.gov.lr/", "https://egp.gov.lr/", "https://eprocurement.gov.lr/"):
        b = voir(R, P, u, "." if "gov.lr/p" in u or "mme" in u or "leiti" in u or "egp" in u or "sba" in u else "(?i)vendor|list|regist|egp", 160); x = corps(b, 20000); print("   TEXTE", x[:300], "...", x[-900:])

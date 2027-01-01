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


def sonde(R):
    P = R.Poli()
    for u in ("https://lbr.gov.lr/", "https://lbr.gov.lr/search", "https://business.lbr.gov.lr/", "https://eliberia.gov.lr/", "https://ppcc.gov.lr/", "https://vr3.ppcc.gov.lr/", "https://www.moci.gov.lr/", "https://moci.gov.lr/", "https://revenue.lra.gov.lr/llms.txt", "https://revenue.lra.gov.lr/",
              "https://lisgis.gov.lr/national_establishment_census.php", "https://leiti.org.lr/", "https://www.leiti.org.lr/", "https://portals.landfolio.com/liberia/", "https://mme.gov.lr/", "https://www.cbl.org.lr/", "https://www.nic.gov.lr/", "https://www.ehs.gov.lr/", "https://egp.ppcc.gov.lr/",
              "https://api.github.com/search/repositories?q=liberia+business+registry", "https://api.github.com/search/repositories?q=liberia+companies"):
        voir(R, P, u)
    for s in ("?search=vendor&per_page=50&_fields=title,source_url", "?search=business&per_page=50&_fields=title,source_url", "?search=list&per_page=50&_fields=title,source_url"):
        for h in ("ppcc.gov.lr", "revenue.lra.gov.lr", "www.moci.gov.lr"):
            try:
                c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/media{s}"); print("## media", h, s[:20], c, e.get("X-WP-Total")); [print("   -", q["source_url"]) for q in json.loads(b)[:50]]
            except Exception as x:
                print("## media", h, type(x).__name__, str(x)[:120])
    banque(R, P, "Liberia")

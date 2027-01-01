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
    import io
    P = R.Poli()
    print("robots egp", R.robots("https://eprocurement.ppcc.gov.lr/").__dict__)
    b = voir(R, P, "https://eprocurement.ppcc.gov.lr/", ".", 80); print("   TEXTE", corps(b, 1500)); print("   APPELS", sorted(set(re.findall(r"[\"'](/?[\w/.-]*(?:api|vendor|supplier|award|contract)[\w/.?=&-]*)[\"']", b.decode("utf-8", "replace"))))[:60]); print(re.findall(r'<script[^>]+src="([^"]+)"', b.decode("utf-8", "replace"))[:20])
    for u in ("https://leiti.org.lr/sites/default/files/documents/updated_companies_database.xlsx", "https://ppcc.gov.lr/sites/default/files/documents/Contract%20Award%20Report%20Information%202023.xlsx"):
        try:
            c, e, b = P.lire(u); print("##", u, c, len(b), e.get("Last-Modified"))
            for n, t in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None).items():
                print("  feuille", n, t.shape); [print("    ", [str(v)[:28] for v in r if str(v) != "nan"][:16]) for r in t.head(7).values.tolist()]
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:200])
    D = {}
    for p in range(0, 39):
        try:
            c, e, b = P.lire(f"https://ppcc.gov.lr/publications/document-type/contract-award-info?page={p}")
        except Exception as x:
            print("page", p, type(x).__name__, str(x)[:100]); break
        for n, u in liens(b, "https://ppcc.gov.lr/")[1]:
            if "/documents/" in u:
                D[u] = n
    print("documents", len(D)); [print("   -", n, "|", u.split("/documents/")[1]) for u, n in D.items()]
    for p in ("circulars", "reports-and-documents", "no-objections"):
        for k in range(4):
            try:
                c, e, b = P.lire(f"https://ppcc.gov.lr/publications/document-type/{p}?page={k}")
            except Exception as x:
                break
            for n, u in liens(b, "https://ppcc.gov.lr/")[1]:
                if "/documents/" in u and re.search("(?i)vendor|debar|regist|list|award|xls|suppl|busin", n + u):
                    print("   +", p, n, "|", u.split("/documents/")[1])
    voir(R, P, "https://mme.gov.lr/", ".", 150)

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
    P = R.Poli()
    print("robots egp", getattr(R.robots("https://egp.nppa.gov.sl/"), "__dict__", {}))
    b = voir(R, P, "https://egp.nppa.gov.sl/vendors"); print(corps(b, 1800)); x = b.decode("utf-8", "replace")
    i = x.find("<table"); print("TABLE", x[i:i + 2500] if i > 0 else None); print("SCRIPTS", re.findall(r'<script[^>]+src="([^"]+)"', x)[:25]); print("API", sorted(set(re.findall(r"[\"'](/?[\w/.-]*(?:api|vendor)[\w/.?=&-]*)[\"']", x)))[:40]); print("PAGES", sorted(set(re.findall(r"[?&]page=\d+", x)))[:10])
    for u in ("https://egp.nppa.gov.sl/vendor/contracts", "https://nppa.gov.sl/contract-awards/", "https://www.statistics.sl/index.php/tenders/supplier-database.html", "https://www.statistics.sl/index.php/tenders/awarded-bids.html", "https://www.statistics.sl/index.php/open-license-agreement.html", "https://slbusinessconnect.com/", "https://slbconnect.localcontent.gov.sl", "https://search.localcontent.gov.sl/", "https://www.localcontent.gov.sl/index.php/industry-reports-research/", "https://sleiti.gov.sl/", "https://business-directory-ebon.vercel.app/about"):
        b = voir(R, P, u, ".", 60 if "sleiti" in u or "connect" in u or "awards" in u else 12); print("   TEXTE", corps(b, 900))
    b = voir(R, P, "https://sierraleone.revenuedev.org/dashboard"); print(b.decode("utf-8", "replace")[:3000])

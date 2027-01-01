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
    c, e, b = P.lire("https://nppa.gov.sl/contract-awards/"); x = b.decode("utf-8", "replace")
    for t in re.findall(r"(?s)<table.*?</table>", x):
        L = [[corps(q.encode(), 60).strip() for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", t)]; print("TABLE", len(L), L[0], [R.masque(v) for v in L[min(2, len(L) - 1)]])
    print("h", [corps(q.encode(), 80) for q in re.findall(r"(?s)<h[2-5][^>]*>(.*?)</h[2-5]>", x)][:40])
    for u in ("https://citizenportal.nppa.gov.sl/nppa-rws/frmCitizenDashBoard.php", "https://data.open-contracting.org/en/search/?countries=Sierra+Leone", "https://data.open-contracting.org/en/search/?q=sierra", "https://data.open-contracting.org/en/search/?countries=Liberia"):
        b = voir(R, P, u, ".", 80); print("   TEXTE", corps(b, 1500)); print("   APPELS", sorted(set(re.findall(r"[\"']([\w/.-]+[.](?:php|json|csv|xlsx|zip)[^\"']{0,80})[\"']", b.decode("utf-8", "replace"))))[:40])
    B = "https://sierraleone.revenuedev.org/"; print("robots rdf", R.robots(B).__dict__); c, e, b = P.lire(B + "dashboard"); x = b.decode("utf-8", "replace"); J = re.findall(r'<script[^>]+src="([^"]+[.]js)"', x); print("js", J)
    for j in J:
        if "main" in j:
            c, e, b = P.lire(urllib.parse.urljoin(B, j)); y = b.decode("utf-8", "replace"); print(j, c, len(y)); print("   api", sorted(set(re.findall(r"[\"'`](https?://[\w./:-]{5,90})[\"'`]", y)))[:60]); print("   chemins", sorted(set(re.findall(r"[\"'`](/?(?:api|public|open|dashboard|license|licence|entit|compan|customer)[\w/?=&.$\{\}-]{2,80})[\"'`]", y)))[:160])

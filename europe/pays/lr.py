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


LEITI = "https://leiti.org.lr/sites/default/files/documents/"


def sonde(R):
    import io, subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "xlrd"])
    P = R.Poli()
    for f in ("Annexes%20to%20the%2018th%20LEITI%20Report%20%E2%80%93%20Fiscal%20Year%202025.xlsx", "Annexes%20to%20the%2017th%20LEITI%20Report%20%E2%80%93%20Fiscal%20Year%202024_0.xlsx", "copy_of_leitti_2016_18_mme_revisedcoordinate.xlsx", "FY2019-2020%20Liberia%20Summary%20Data%202.0.xlsx", "LEITI%20Validation%20Transparency_template.xlsx"):
        try:
            c, e, b = P.lire(LEITI + f); print("##", f, c, len(b))
            for n, t in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None).items():
                print("  feuille", repr(n), t.shape)
                k = [i for i in range(len(t)) if t.iloc[i].astype(str).str.contains(r"(?i)company|compan|holder|entity|payer|name", regex=True).any()][:2]
                for i in sorted(set(k + [j + 1 for j in k if j + 1 < len(t)])):
                    print("    ", i, [(j, str(v)[:30]) for j, v in enumerate(t.iloc[i]) if str(v) != "nan"][:12])
        except Exception as x:
            print("##", f, type(x).__name__, str(x)[:200])

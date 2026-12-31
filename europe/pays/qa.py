"""Qatar : portail national de données ouvertes (Opendatasoft) et listes officielles."""
import json, re, urllib.parse


def essai(R, P, u, n=0, **k):
    try:
        c, e, b = P.lire(u, **k)
        print(f"[qa] {u[:150]} : {c} {e.get('Content-Type')} {len(b)} octets", flush=True)
        return c, e, b
    except Exception as x:
        print(f"[qa] {u[:150]} : {type(x).__name__} {str(x)[:160]}", flush=True)
        return 0, {}, b""


def squelette(R, x, mot, n=2, l=1800):
    for m in list(re.finditer(mot, x))[:n]:
        s = x[max(0, m.start() - 200):m.start() + l]
        s = re.sub(r">([^<]+)<", lambda q: ">" + (R.masque(q.group(1).strip()) if q.group(1).strip() else "") + "<", s)
        s = re.sub(r'((?:href|src|alt|title|value|data-[\w-]+|onclick)=")([^"]*)"', lambda q: q.group(1) + R.masque(q.group(2)) + '"', s)
        s = s[s.find("<"):s.rfind(">") + 1]
        print("   squelette", re.sub(r"\s+", " ", s)[:850], flush=True)


import html as H
txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
MOPH = "https://www.moph.gov.qa/english/OurServices/eservices/Pages/Health-Facilities.aspx"


def champs(x):   # champs cachés et listes d'un formulaire ASP.NET
    f = {}
    for t in re.findall(r"<input\b[^>]*>", x):
        n = re.search(r'name="([^"]+)"', t); ty = re.search(r'type="([^"]+)"', t); v = re.search(r'value="([^"]*)"', t)
        if n and ty and ty.group(1).lower() == "hidden":
            f[H.unescape(n.group(1))] = H.unescape(v.group(1)) if v else ""
    for n, t in re.findall(r'(?s)<select[^>]*name="([^"]+)"(.*?)</select>', x):
        o = re.findall(r'<option([^>]*)value="([^"]*)"', t); f[H.unescape(n)] = H.unescape(next((v for a, v in o if "selected" in a), o[0][1] if o else ""))
    return f


def sonde(R):
    P = R.Poli()
    c, e, b = essai(R, P, "https://www.cra.gov.qa/en/Services/ICT-Business/ICT-Business-List/ICT-Business-Directory"); x = b.decode("utf-8", "replace")
    squelette(R, x, r'class="details-part"', 1, 3200); print("   suite"); i = x.find('class="details-part"'); squelette(R, x[i + 700:], r'<', 1, 3200)
    print("   cra pages", sorted({int(n) for n in re.findall(r"[?&]page=(\d+)", x)})[-3:], [txt(t)[:60] for t in re.findall(r'(?s)<(?:strong|label|b)[^>]*>(.*?)</', x[x.find("<main"):])][:14])
    for k in ("authorised", "dnfbp"):
        c, e, b = essai(R, P, f"https://www.qfcra.com/public_registers/search-{k}-firms"); x = b.decode("utf-8", "replace")
        L = [[txt(t) for t in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)] for r in re.split(r"<tr[^>]*>", x[x.find('id="tableData"'):])]; L = [l for l in L if len(l) >= 2]
        print("  ", k, len(L), [txt(t) for t in re.findall(r"(?s)<th[^>]*>(.*?)</th>", x)][:8], "colonnes", {len(l) for l in L}, "| statut", R.pd.Series([l[2] for l in L if len(l) > 3 and len(l[2]) < 30]).value_counts().to_dict(), "| dates", {R.masque(l[3]) for l in L if len(l) > 4}, {R.masque(l[4]) for l in L if len(l) > 4})
    c, e, b = essai(R, P, "https://www.qdb.qa/en/develop-your-business/access-to-global-markets/exporters-directory"); x = b.decode("utf-8", "replace")
    m = re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', x)
    if m:
        s = [q for q in json.loads(m.group(1))["props"]["pageProps"]["layoutData"]["sitecore"]["route"]["placeholders"]["jss-main"] if "exporter-set" in (q.get("fields") or {})][0]["fields"]["exporter-set"]
        K = {}
        for q in s:
            for k, v in (q.get("fields") or {}).items():
                v = v.get("value", "objet") if isinstance(v, dict) else type(v).__name__; K.setdefault(k, []).append(v)
        print("   qdb", len(s), {k: (sum(1 for a in v if a), R.masque(next((a for a in v if a), "")) if not isinstance(v[0], dict) else "dict") for k, v in K.items()})
    c, e, b = essai(R, P, "https://www.qe.com.qa/wp/mw_app/mw.php", data=b"f=MarketWatch", entetes={"Content-Type": "application/x-www-form-urlencoded"})
    try:
        d = json.loads(b)["rows"]; print("   qe", len(d), list(d[0]), R.pd.Series([q.get("CompType") for q in d]).value_counts().to_dict())
    except Exception as z:
        print("   qe", type(z).__name__)
    c, e, b = essai(R, P, MOPH); x = b.decode("utf-8", "replace")
    print("   moph types", [txt(t) for t in re.findall(r"(?s)<option[^>]*>(.*?)</option>", x)][:23]); print("   moph liens", [H.unescape(h)[-260:] for h in re.findall(r'href="(javascript:WebForm_DoP[^"]+)"', x)][-8:])
    squelette(R, x, r'abroad-list-item', 1, 900)
    f = champs(x); print("   champs", len(f), [n[-40:] for n in f if "ddl" in n]); G = [H.unescape(h) for h in re.findall(r'href="(javascript:WebForm_DoP[^"]+)"', x)]
    g = [re.search(r'PostBackOptions\("([^"]+)", "([^"]*)"', h) for h in G]; g = [q for q in g if q]
    print("   éléments page 1", x.count("abroad-list-item"))
    if g:
        f["__EVENTTARGET"], f["__EVENTARGUMENT"] = g[min(1, len(g) - 1)].groups()
        c, e, b = essai(R, P, MOPH, data=urllib.parse.urlencode(f).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded"}); y = b.decode("utf-8", "replace")
        N = lambda z: [txt(t) for t in re.findall(r"(?s)abroad-list-item.*?<h4[^>]*>(.*?)</h4>", z)]; print("   page 2 :", len(N(y)), "communs avec la page 1 :", len(set(N(x)) & set(N(y))), "liens", len(re.findall(r'href="(javascript:WebForm_DoP[^"]+)"', y)))


def recolte(R):
    raise RuntimeError("pas encore écrit")

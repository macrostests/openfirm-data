"""Égypte : listes officielles d'entreprises."""
import re, html, json, time, urllib.parse, urllib.request, urllib.error

REFUS = set()


def page(R, u, montrer=True, mots=None):
    """Une demande, robots.txt d'abord ; arrêt sur le site au premier refus ou captcha."""
    h = urllib.parse.urlsplit(u).netloc
    if h in REFUS:
        print("  (site arrêté)", u[:120]); return None
    try:
        if not R.permis(u):
            print("  robots.txt interdit ou illisible", u[:140]); return None
        time.sleep(1.1)
        q = urllib.request.Request(u, headers=R.UA)
        with urllib.request.urlopen(q, timeout=45) as x:
            b = x.read(15_000_000); ct = x.headers.get("Content-Type"); f = x.geturl()
    except urllib.error.HTTPError as e:
        print("  HTTP", e.code, u[:140])
        if e.code in (403, 429):
            REFUS.add(h)
        return None
    except Exception as e:
        print("  échec", type(e).__name__, str(e)[:110], u[:140])
        return None
    s = b.decode("utf-8", "replace") if "html" in (ct or "") or "json" in (ct or "") or "xml" in (ct or "") else ""
    print("  200", len(b), ct, u[:140], "->", f[:120] if f != u else "=", "CAPTCHA" if re.search("captcha", s, re.I) else "")
    if s and montrer:
        t = re.search(r"<title[^>]*>(.*?)</title>", s, re.S | re.I); print("    titre", html.unescape(t.group(1)).strip()[:100] if t else None)
        L = [(html.unescape(re.sub(r"<[^>]+>|\s+", " ", b_)).strip()[:50], a) for a, b_ in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s, re.S | re.I)]
        M = mots or r"xls|pdf|csv|director|member|compan|factor|export|import|search|list|register|دليل|شركات|مصانع|قائمة|بحث|أعضاء|سجل|مصدر|استعلام"
        vus = []
        for x in L:
            if re.search(M, " ".join(x), re.I) and x[1] not in [v[1] for v in vus]:
                vus.append(x)
        print("    liens", len(L), *[f"\n      {a} | {b_[:150]}" for a, b_ in vus[:28]])
    return s or b


def forme(s):
    """Structure d'une page : formulaires, champs, tableaux, adresses d'interface. Jamais de valeur de données."""
    if not isinstance(s, str):
        return
    for f in re.findall(r"<form.*?</form>", s, re.S | re.I)[:4]:
        print("    FORM", re.sub(r"\s+", " ", re.search(r"<form[^>]*>", f, re.I | re.S).group(0))[:300])
        print("      champs", [re.sub(r"\s+", " ", x)[:130] for x in re.findall(r"<(?:input|select|button)[^>]*>", f, re.I) if "__VIEWSTATE" not in x and "__EVENTV" not in x][:18])
        print("      choix", [len(re.findall("<option", x)) for x in re.findall(r"<select.*?</select>", f, re.S | re.I)])
    for t in re.findall(r"<table.*?</table>", s, re.S | re.I)[:3]:
        print("    TABLE lignes", len(re.findall("<tr", t, re.I)), [html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()[:40] for x in re.findall(r"<th.*?</th>", t, re.S | re.I)][:15])
    print("    scripts", [x[:110] for x in re.findall(r'<script[^>]+src="([^"]+)"', s) if not re.search("jquery|bootstrap|google|fontawesome", x, re.I)][:12])
    print("    api", sorted(set(x[:150] for x in re.findall(r"""["'`]([^"'`\s<>]*(?:api|ajax|Handler|\.asmx|\.ashx|json|datatable|_layouts|GetList|admin-ajax)[^"'`\s<>]*)["'`]""", s, re.I)))[:20])
    print("    pages", sorted(set(re.findall(r"[?&](?:page|p)=(\d+)", s)), key=int)[-3:])


def liens_nfsa(R):
    """PDF des listes blanches de l'autorité de sécurité alimentaire : [(rubrique, intitulé, adresse)]."""
    s = page(R, "https://www.nfsa.gov.eg/", montrer=False); vus = {}
    P = [a for a in dict.fromkeys(re.findall(r'<a[^>]+href="([^"#]+)"', s or "")) if re.search("القائمة|القائمه|قائمة|Exports|WhiteList", urllib.parse.unquote(a))]
    for a in P:
        q = page(R, urllib.parse.urljoin("https://nfsa.gov.eg/", html.unescape(a)), montrer=False)
        for tr in re.findall(r"<tr.*?</tr>|<li.*?</li>|<p.*?</p>", q or "", re.S | re.I):
            for u in re.findall(r'href="([^"]+\.pdf)"', tr, re.I):
                u = urllib.parse.urljoin("https://nfsa.gov.eg/", html.unescape(u)).replace("http://", "https://")
                vus.setdefault(u, (urllib.parse.unquote(a).split("/")[-1], re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", tr))).strip()[:90], u))
    return list(vus.values())


def masque(s, debut, long=3500, seuil=5):
    """Squelette d'un morceau de page : seuls les textes répétés (intitulés) restent lisibles."""
    import collections
    s = re.sub(r"<script.*?</script>|<style.*?</style>|<svg.*?</svg>", "", s, flags=re.S | re.I); C = collections.Counter(x.strip() for x in re.findall(r">([^<>]+)<", s))
    k = s.find(debut); m = re.sub(r">([^<>]+)<", lambda z: ">" + (z.group(1).strip() if C[z.group(1).strip()] >= seuil else "·%d·" % len(z.group(1).strip()) if z.group(1).strip() else "") + "<", s[max(k, 0):][:60000])
    m = re.sub(r'(value|title|alt|href|data-[a-z-]+)="[^"]{25,}"', r'\1="…"', m); m = re.sub(r"\s+", " ", m)
    print("    SQUELETTE", debut[:40], k, len(s)); [print("     ", m[j:j + 700]) for j in range(0, min(long, len(m)), 700)]


def sonde(R):
    import subprocess, sys, collections
    try:
        R.r2().download_file("openfirm-site", "_state/europe/eg/entreprises.parquet", "/tmp/anc.parquet"); a = R.pd.read_parquet("/tmp/anc.parquet"); print("BASE", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["numero"].str.len().value_counts().head().to_dict())
    except Exception as e:
        print("pas de base", type(e).__name__, str(e)[:80])
    for u in ("https://www.etaa-egypt.org/SitePages/Companies.aspx", "https://www.etaa-egypt.org/SitePages/CompaniesStatistics.aspx"):
        s = page(R, u, montrer=False) or ""; forme(s); masque(s, "<table", 2500, 3); print("  captcha", re.findall(r'<div[^>]*g-recaptcha[^>]*>', s)[:2], "postback", sorted(set(re.findall(r"__doPostBack\(&#39;([^&]+)&#39;,&#39;([^&]*)", s)))[:12])
        if "Stat" in u:
            print("  textes", [html.unescape(x).strip()[:40] for x in re.findall(r">([^<>]+)<", re.sub(r"<script.*?</script>|<style.*?</style>", "", s, flags=re.S)) if x.strip()][60:150])
    for u in ("https://www.feceg.com/", "https://aecegypt.com/", "https://www.ceiegypt.org/", "https://www.tra.gov.eg/en/", "https://www.egyptera.org/"):
        page(R, u, mots="member|director|exporter|compan|licen|أعضاء|دليل|شركات|تراخيص|سجل")
    s = page(R, "https://www.gafi.gov.eg/sitemap.xml", montrer=False); s = s if isinstance(s, str) else ""; print("  GAFI", [x[19:100] for x in re.findall(r"<loc>(.*?)</loc>", s) if "/ar" not in x][:150])
    for q in ("egypt companies", "egyptian companies", "egypt business", "egypt company", "egypt factories", "شركات مصر", "wuzzuf companies"):
        for u, f in (("https://huggingface.co/api/datasets?limit=40&search=", lambda j: [(x["id"], x.get("downloads"), [t for t in x.get("tags", []) if t.startswith("license")]) for x in j]),
                     ("https://zenodo.org/api/records?size=10&type=dataset&q=", lambda j: [(x["metadata"]["title"][:80], x["id"], (x["metadata"].get("license") or {}).get("id")) for x in j["hits"]["hits"]]),
                     ("https://api.github.com/search/repositories?per_page=30&q=", lambda j: [(x["full_name"], (x["description"] or "")[:60], (x["license"] or {}).get("spdx_id")) for x in j["items"]])):
            b = page(R, u + urllib.parse.quote(q), montrer=False)
            try:
                print("   ", q, f(json.loads(b)))
            except Exception as e:
                print("   ", type(e).__name__)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber", "fonttools", "pypdf"], check=True)
    import pdfplumber, pypdf, io
    from fontTools.ttLib import TTFont
    b = page(R, "https://nfsa.gov.eg/Images/App_PP/DeskTop/App_Web/1/MyWebMedia/PDF/IMP.pdf", montrer=False); r = pypdf.PdfReader(io.BytesIO(b)); vus = set()
    for p in (r.pages[0], r.pages[60]):
        for n, o in (p["/Resources"].get("/Font") or {}).items():
            o = o.get_object()
            if o["/BaseFont"] in vus or "/DescendantFonts" not in o:
                continue
            vus.add(o["/BaseFont"]); d = o["/DescendantFonts"][0].get_object(); f = d["/FontDescriptor"].get_object().get("/FontFile2"); print("  police", o["/BaseFont"], "ToUnicode" in str(o.keys()), d.get("/CIDToGIDMap"))
            if f:
                T = TTFont(io.BytesIO(f.get_object().get_data())); print("   tables", list(T.keys()), "glyphes", T["maxp"].numGlyphs, "cmap", len(T.getBestCmap() or {}) if "cmap" in T else None, [str(x) for x in T["name"].names[:5]] if "name" in T else None)
    with pdfplumber.open(io.BytesIO(b)) as d:
        C = collections.Counter(); 
        for p in (0, 1, 60, 120, 177):
            P = d.pages[p]; C.update((c["fontname"], c["text"]) for c in P.chars); t = P.extract_tables(); print("  page", p, P.width, P.height, [(len(x), len(x[0])) for x in t], P.chars[0]["upright"])
        print("  non décodés", len([k for k in C if "cid" in k[1]]), sum(v for k, v in C.items() if "cid" in k[1]), "sur", sum(C.values())); print([(k, v) for k, v in C.most_common(400) if "cid" in k[1]][:90]); print("  décodés", sorted((k[1], v) for k, v in C.items() if "cid" not in k[1])[:140])

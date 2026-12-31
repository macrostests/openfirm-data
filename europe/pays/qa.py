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


def forme(o, p="", vu=None, prof=0):
    vu = vu if vu is not None else {}
    if isinstance(o, dict):
        for k, v in o.items():
            forme(v, p + "." + (k if len(k) < 40 and " " not in k else "?"), vu, prof + 1)
    elif isinstance(o, list):
        vu[p] = (len(o), sorted({k for q in o if isinstance(q, dict) for k in q})[:25])
        for v in o:
            forme(v, p + "[]", vu, prof + 1)
    return vu


def sonde(R):
    import collections
    P = R.Poli(); J = {"Content-Type": "application/json; charset=utf-8"}
    S = "https://www.km.qa/_layouts/15/Kahramaa.Internet.SharePoint/ScriptServices/BusinessWebService.asmx"
    c, e, b = essai(R, P, S + "/js"); print("   km méthodes", sorted(set(re.findall(r"\.(Get\w+)\s*=\s*function|(?:^|,)\s*(Get\w+):function\(([^)]*)\)", b.decode("utf-8", "replace"))))[:60])
    c, e, b = essai(R, P, S + "/GetApprovedELCompanyInfo", data=b"{}", entetes=J)
    try:
        d = json.loads(b)["d"]; print("   km élec", len(d), {k: sum(1 for q in d if q.get(k)) for k in d[0]}, "noms distincts", len({q.get("CompanyName") for q in d}))
    except Exception as z:
        print("   km", type(z).__name__, len(b))
    c, e, b = essai(R, P, "https://www.km.qa/Consultant/Pages/AuthorizedWaterContractors.aspx"); print("   km eau", sorted(set(re.findall(r"BusinessWebService\.(\w+\([^)]{0,80}\))", b.decode("utf-8", "replace")))))
    c, e, b = essai(R, P, "https://www.qdb.qa/en/develop-your-business/access-to-global-markets/exporters-directory"); x = b.decode("utf-8", "replace")
    m = re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', x)
    if m:
        v = forme(json.loads(m.group(1))); print("   qdb", [(k[-90:], n) for k, n in sorted(v.items(), key=lambda t: -t[1][0])][:10])
        def cherche(o):
            if isinstance(o, dict):
                if "exporters-directory/exporter/" in json.dumps({k: q for k, q in o.items() if isinstance(q, str)}): return [o]
                return [r for q in o.values() for r in cherche(q)]
            return [r for q in o for r in cherche(q)] if isinstance(o, list) else []
        r = cherche(json.loads(m.group(1))); print("   qdb objets", len(r), collections.Counter(k for q in r for k in q).most_common(20))
    c, e, b = essai(R, P, "https://qstp.qa/wp-json/wp/v2/directory?per_page=100")
    try: d = json.loads(b); print("   qstp", len(d), e.get("X-WP-Total"), list(d[0]), [k for k in (d[0].get("acf") or {})])
    except Exception as z: print("   qstp", type(z).__name__)
    for u in ("https://www.cra.gov.qa/en/Services/ICT-Business/ICT-Business-List/ICT-Business-Directory", "https://www.qfma.org.qa/Arabic/LicensedCompanies/FinancialServicesCompanies/Pages/default.aspx", "https://www.moph.gov.qa/english/OurServices/eservices/Pages/Health-Facilities.aspx", "https://www.qe.com.qa/en/listed-companies", "https://www.ashghal.gov.qa/robots.txt"[:0] or "https://qfz.gov.qa/sitemap_index.xml"):
        c, e, b = essai(R, P, u); x = b.decode("utf-8", "replace")
        print("   classes", [(a, n) for a, n in collections.Counter(re.findall(r'class="([^"]{3,60})"', x)).most_common(60) if "menu" not in a][:22], "| js", [s for s in re.findall(r'<script[^>]*src="([^"]+)"', x) if not re.search("google|jquery|bootstrap|_layouts", s)][:14])
        print("   urls", sorted(set(re.findall(r"""(?:url|fetch|ajax|getJSON|open)\s*[:(]\s*[^"'`]{0,20}["'`]([^"'`]{3,160})""", x)))[:12], "| postback", sorted(set(re.findall(r"__doPostBack\(&#39;([^&]+)&#39;,&#39;([^&]*)", x)))[-6:], "| sélecteurs", [(n, t.count("<option")) for n, t in re.findall(r'(?s)<select[^>]*name="([^"]+)"(.*?)</select>', x)][:8])
        print("   nombres", re.findall(r"(?i)(?:total|results?|showing|page)\D{0,20}\d+[^<]{0,30}", re.sub(r"(?s)<script.*?</script>", "", x))[:6])
        if "moph" in u:
            squelette(R, x, r"locator-info-bar", 2, 2600)
        if "ICT" in u:
            i = x.find("ICT Business Directory"); squelette(R, x[x.find("<main"):] if "<main" in x else x[x.rfind("breadcrumb"):], r"<", 1, 3500)
        if "qe.com" in u:
            for m in list(re.finditer("companiesJSON", x))[:4]: print("   qe", re.sub(r"\s+", " ", x[m.start() - 250:m.start() + 250]))
    Q = "https://www.qfma.org.qa"
    c, e, b = essai(R, P, Q + "/Arabic/LicensedCompanies/FinancialServicesCompanies/Pages/default.aspx"); x = b.decode("utf-8", "replace")
    for s in re.findall(r'<script[^>]*src="([^"]+)"', x):
        if re.search(r"(?i)custom|main|qfma|app|page|compan", s) and "google" not in s:
            c, e, b = essai(R, P, urllib.parse.urljoin(Q, s)); t = b.decode("utf-8", "replace"); print("   qfma", sorted(set(re.findall(r"""["'`]([^"'`]{0,60}_api/[^"'`]{3,200})["'`]""", t)))[:20], re.findall(r"getbytitle\([^)]{1,60}\)", t)[:30])


def recolte(R):
    raise RuntimeError("pas encore écrit")

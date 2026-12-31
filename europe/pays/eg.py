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
    import io, subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    s = page(R, "https://www.fei.org.eg/ar/law5/search", montrer=False)
    if s:
        k = s.find("</form>", s.find('name="product_name"')); masque(s[k:], "</form>", 7000)
    s = page(R, "http://eservices.edaegypt.gov.eg/EDASearch/SearchLicences.aspx", montrer=False)
    if s:
        print([[(a, html.unescape(b)) for a, b in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', x)] for x in re.findall(r"<select.*?</select>", s, re.S)])
        print(re.findall(r'<input[^>]+name="(ctl00[^"]+)"', s))
    s = page(R, "https://www.goeic.gov.eg/ar/documents/show/1941/preview", montrer=False)
    if s:
        print("  GOEIC", re.findall(r'(?:src|href|data)="([^"]*(?:upload|\.pdf|\.xls)[^"]*)"', s)[:12])
    s = page(R, "https://eta.gov.eg/ar/content/e-invoice-services", montrer=False)
    if s:
        print("  ETA", [x[-80:] for x in re.findall(r'href="([^"]*(?:files|\.pdf|\.xls)[^"]*)"', s)][:60])
    s = page(R, "https://fra.gov.eg/updates/", montrer=False)
    for u in list(dict.fromkeys(u for u in re.findall(r'href="(https?://fra\.gov\.eg/[^"]+)"', s or "") if re.search("سجل|شركات|registration", urllib.parse.unquote(u)) and "fra_news" not in u and ".pdf" not in u and "/en/" not in u))[:16]:
        q = page(R, html.unescape(u).replace("http://", "https://"), montrer=False)
        if q:
            print("  FRA", urllib.parse.unquote(u)[19:90], "| tables", [(len(re.findall("<tr", t)), [html.unescape(re.sub("<[^>]+>", "", c)).strip()[:25] for c in re.findall(r"<th.*?</th>", t, re.S)][:9]) for t in re.findall(r"<table.*?</table>", q, re.S)][:4], "fichiers", len(re.findall(r'href="[^"]+\.(?:pdf|xlsx?)"', q)), "actions", re.findall(r"action['\"]?\s*[:=]\s*['\"]([a-z_]{4,40})['\"]", q)[:6], "sélections", re.findall(r'<select[^>]+name="([^"]+)"', q)[:5])
    for rub, tit, u in liens_nfsa(R):
        b = page(R, u, montrer=False)
        if not isinstance(b, bytes) or b[:4] != b"%PDF":
            continue
        try:
            with pdfplumber.open(io.BytesIO(b)) as d:
                t = d.pages[0].extract_tables(); k = [len(x) for x in t]
                print("   >>", rub[-30:], "|", tit, "| pages", len(d.pages), "texte p1", len(d.pages[0].extract_text() or ""), "tables", k, "en-tête", [[str(c)[:30].replace("\n", " ") for c in r] for r in t[0][:1]] if t else None)
        except Exception as e:
            print("   pdf illisible", type(e).__name__)

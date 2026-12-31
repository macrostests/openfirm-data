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
    import subprocess
    for h in ("https://tfecb.eg", "https://www.tfecb.eg", "https://etenders.gov.eg", "https://www.fedcoc.org.eg", "https://fedcoc.org.eg", "https://www.cairochamber.org.eg", "https://cairochamber.org.eg", "https://www.alexcham.org", "https://www.itida.gov.eg", "https://itida.gov.eg", "https://www.msmeda.org.eg", "https://www.capmas.gov.eg", "https://www.egx.com.eg", "https://www.tpegypt.gov.eg", "https://www.mti.gov.eg", "https://www.mcsd.com.eg", "https://mcsd.com.eg", "https://etaa-egypt.org", "https://www.etaa-egypt.org", "https://www.feda.gov.eg", "https://www.eos.org.eg", "https://eservices.egx.com.eg", "https://www.eehc.gov.eg", "https://mped.gov.eg", "https://egyptindustrialmap.com", "https://www.engexport.org", "https://www.ceceg.org", "https://www.feceg.com", "https://aecegypt.com", "https://egycapmas.gov.eg", "https://www.egyptera.org", "https://www.egypthotels.org.eg", "https://www.pharmacy.gov.eg", "https://www.gafi.gov.eg/sitemap.xml", "https://cei.org.eg", "https://www.csce.org.eg", "https://www.cfi.org.eg", "https://www.ceiegypt.org"):
        time.sleep(1); u = h if h.endswith(".xml") else h + "/robots.txt"
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=25) as x:
                b = x.read(300000).decode("utf-8", "replace"); print(u, x.status, x.headers.get("Content-Type"), len(b), repr(b[:200]) if "html" not in (x.headers.get("Content-Type") or "") else "html")
        except urllib.error.HTTPError as e:
            print(u, "HTTP", e.code)
        except Exception as e:
            print(u, type(e).__name__, str(e)[:90])
    for u in ("https://www.mcsd.com.eg/en", "https://mcsd.com.eg/mcdrnew/en/mainsh.aspx?pageid=8", "https://www.etaa-egypt.org/", "https://etaa-egypt.org/"):
        s = page(R, u); forme(s)
    s = page(R, "https://www.fei.org.eg/ar/law5/search?page=178", montrer=False) or ""
    print("  FEI dernière page", s.count("اسم المنشئة:"), "première", (page(R, "https://www.fei.org.eg/ar/law5/search", montrer=False) or "").count("اسم المنشئة:"))
    b = page(R, "https://www.fei.org.eg/ar", montrer=False) or ""; print("  FEI menu", [x[:90] for x in dict.fromkeys(re.findall(r'href="(https://www\.fei\.org\.eg/[^"]+)"', b))][:60])
    s = page(R, "https://fra.gov.eg/%d8%b3%d8%ac%d9%84%d8%a7%d8%aa-%d9%84%d8%b4%d8%b1%d9%83%d8%a7%d8%aa-%d8%a7%d9%84%d8%aa%d9%85%d9%88%d9%8a%d9%84/", montrer=False) or ""
    k = s.find('name="taxonomy_filter"'); print("  FRA choix", [(a, html.unescape(b).strip()[:40]) for a, b in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', s)][:40]); print("  FRA pagination", re.findall(r'class="[^"]*page-numbers[^"]*"[^>]*', s)[:6]); masque(s[max(0, k - 900):], "<form", 1400, 3); masque(s, "<table", 2800, 4)
    lit = [x for x in liens_nfsa(R) if "الواردات" in x[0]]; print(lit)
    b = page(R, lit[0][2], montrer=False); open("/tmp/imp.pdf", "wb").write(b)
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, stdout=subprocess.DEVNULL)
    print(subprocess.run("pdffonts /tmp/imp.pdf | head -8; pdfinfo /tmp/imp.pdf | head -12", shell=True, capture_output=True, text=True).stdout)
    x = subprocess.run(["pdftotext", "-layout", "/tmp/imp.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); L = [l for l in x.splitlines() if l.strip()]
    print("  lignes", len(L), "arabe", sum(bool(re.search("[ء-ي]", l)) for l in L), "chiffres", sum(bool(re.search(r"\d{4,}", l)) for l in L), "non décodés", x.count("\ufffd")); print("  en-tête", L[:3]); print([re.sub(r"[ء-ي]", "ع", re.sub(r"\d", "9", l))[:200] for l in L[3:12]])

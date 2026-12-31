"""Ghana : bulletins et listes de l'Office of the Registrar of Companies, listes officielles de contribuables, d'entrepreneurs et de titulaires de licence."""
import json, re

MOTS = re.compile(r"(?i)list|regist|licen|bulletin|gazette|compan|strik|struck|dissol|defaul|taxpayer|withhold|vat|contractor|supplier|operator|exporter|member|approved|establishment|facilit")


def medias(R, P, h, types=("application",), pages=30):
    n = 0
    try:
        for p in range(1, pages + 1):
            c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/media?per_page=100&page={p}&media_type={types[0]}&_fields=source_url,date,mime_type")
            if c != 200 or b[:1] != b"[":
                print(f"[{h}] médias p{p} : HTTP {c}, {len(b)} o", flush=True); break
            L = json.loads(b); n += len(L)
            for x in L:
                f = x["source_url"].split("/uploads/")[-1]
                if MOTS.search(f):
                    print(f"[{h}] {f[:110]}", flush=True)
            if len(L) < 100:
                break
        print(f"[{h}] {n} documents", flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"[{h}] {type(x).__name__} {str(x)[:120]}", flush=True)


def textes(b):   # pdf -> texte
    import subprocess
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/gh.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/gh.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


ENT = re.compile(r"(?i)\b(s/?n|no|name|company|class|address|region|district|date|expiry|town|city|location|type|category|licen[cs]e|number|status|activity|facility|holder|owner|remarks|tin|office|old|new)\b")


def voir_pdf(R, P, u):
    try:
        c, e, b = P.lire(u)
        if b[:4] != b"%PDF":
            print("PDF ?", u.split("/")[-1][:70], c, len(b), flush=True); return
        t = textes(b); L = [l for l in t.splitlines() if l.strip()]
        num = sum(bool(re.match(r"\s*\d+[.)]?\s+\S", l)) for l in L)
        print(f"PDF {u.split('/')[-1][:80]} : {len(b)} o, {t.count(chr(12))} p, {len(L)} lignes, {num} numérotées ; sociétés {sum(bool(re.search(r'(?i)limited|ltd|company|enterprise|ventures', l)) for l in L)}", flush=True)
        k = 0
        for l in L[:40]:
            if len(set(x.lower() for x in ENT.findall(l))) >= 2 and k < 2:
                print("   entête", sorted(set(x.lower() for x in ENT.findall(l)))); k += 1
        for l in L[len(L) // 2:len(L) // 2 + 4]:
            print("   forme", re.sub(r"a+", "a", re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", l)))[:170])
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print("ERR", u[-60:], type(x).__name__, str(x)[:100], flush=True)


def voir_xls(R, P, u):
    import io
    try:
        c, e, b = P.lire(u)
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None).items():
            print("XLS", u.split("/")[-1][:60], "feuille", len(n), d.shape, "entêtes", [[w.lower() for w in ENT.findall(str(v))] or R.masque(v)[:14] for i in range(min(3, len(d))) for v in d.iloc[i]][:30], flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print("ERR", u[-60:], type(x).__name__, str(x)[:100], flush=True)


def page(R, P, u, liens=None, n=40):
    try:
        c, e, b = P.lire(u); t = b.decode("utf-8", "replace")
        ti = re.search(r"(?is)<title>(.*?)</title>", t)
        print(f"PAGE {u} : HTTP {c}, {len(b)} o, titre {ti.group(1).strip()[:80] if ti else None}, tr {t.count('<tr')}, formulaires {[(m[:120]) for m in re.findall(r'(?i)<form[^>]*>', t)][:4]}, champs {re.findall(r'(?i)<(?:input|select)[^>]*name=.([^ >]{1,40})', t)[:14]}", flush=True)
        print("   th", [re.sub("<[^>]+>", "", x).strip()[:30] for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", t)][:14])
        if liens:
            H = sorted(set(h for h in re.findall(r"""(?:href|src|url)\s*[=:]\s*["']([^"']+)""", t) if re.search(liens, h)))
            print("   liens", len(H), [h[:140] for h in H[:n]], flush=True)
        return t
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:100], flush=True)


def sonde(R):
    from concurrent.futures import ThreadPoolExecutor
    P = R.Poli(); F = lambda f, *a: f(R, P, *a)
    t = F(page, "https://orc.gov.gh/", "(?i)search|dissol|bulletin|publica|list|wp-json|sitemap", 60)
    for u in ("https://orc.gov.gh/wp-json/", "https://orc.gov.gh/wp-sitemap.xml", "https://orc.gov.gh/index.php/publications/companies-bulletin", "https://orc.gov.gh/dissolved-companies-search.php", "https://orc.gov.gh/intended-dissolution-search.php", "https://orc.gov.gh/search-dissolved-companies.php", "https://orc.gov.gh/publications.php"):
        F(page, u, r"(?i)bulletin|search|dissol|\.pdf|sitemap|ajax|\.js.*(?:diss|search)", 80)
    for v in (2, 3, 40, 41, 42, 43, 44, 45):
        F(voir_pdf, f"https://www.orc.gov.gh/pdf/bulletin/ORC%20BULLETIN%20VOLUME%20{v}.pdf" if v < 40 else f"https://orc.gov.gh/wp-content/uploads/2026/{'05' if v < 42 else '06'}/ORC-BULLETIN-VOLUME-{v}.pdf")
    M = "https://mrh.gov.gh/wp-content/uploads/"
    for f in ("2026/05/List-of-Contractors-in-good-standing-as-at-30th-April-2026.pdf", "2026/03/Consolidated-List.pdf", "2024/04/List-of-Contractors-in-NOT-good-standing-as-at-23rd-April-2024.pdf", "2021/12/RECLASSIFICATION-LIST-15th-December2021.pdf", "2021/08/List-of-Contractors-NOT-in-good-standing-as-of-18th-June-2021.pdf"):
        F(voir_pdf, M + f)
    D = "https://fdaghana.gov.gh/wp-content/uploads/"
    for f in ("2026/05/LIST-OF-LICENSED-IMPORTERS-1-MAY-26.pdf", "2026/05/LICENSED-LOCAL-PHARMA-1-MAY-26.pdf", "2026/05/LIST-OF-LICENSED-STORAGE-FACILITIES-1-MAY-26.pdf", "2025/08/LIST-OF-REGISTERED-IMPORTERS-WITH-VALID-REGISTRATION-AS-AT-JULY-2025.pdf"):
        F(voir_pdf, D + f)
    F(voir_xls, "https://hefra.gov.gh/wp-content/uploads/2025/10/VALID-LICENCES-OF-FACILITIES.xlsx")
    for f in ("2021/07/Small-Scale-Licence-1.xlsx", "2021/07/Small-Scale-Licence2.xlsx", "2021/07/Prospecting-Licence.xlsx", "2021/07/Reconnaissance-Licence.xlsx"):
        F(voir_xls, "https://www.mincom.gov.gh/wp-content/uploads/" + f)
    F(voir_pdf, "https://www.mincom.gov.gh/wp-content/uploads/2021/10/Companies-Fully-registered.pdf"); F(voir_pdf, "https://www.mincom.gov.gh/wp-content/uploads/2025/07/Defaulting-SSM-Licenses-Publish.pdf")
    F(voir_xls, "https://www.petrocom.gov.gh/wp-content/uploads/2026/01/UPSTREAM-OPERATORS.xlsx")
    for j in (1, 2):
        try:
            import io, zipfile
            c, e, b = P.lire(f"https://gra.gov.gh/wp-content/uploads/2024/05/DAY-{j}-List-of-VAT-registered-taxpayers-to-be-onboarded-on-the-E-VAT-system.docx"); x = zipfile.ZipFile(io.BytesIO(b)).read("word/document.xml").decode()
            print("DOCX jour", j, "lignes de tableau", x.count("<w:tr "), x.count("<w:tr>"), "paragraphes", x.count("<w:p "), flush=True)
        except Exception as x:
            print("DOCX", type(x).__name__, x, flush=True)
    for u, l in (("https://ghaneps.gov.gh/", "(?i)epps|suppl|award|contract|\\.do"), ("https://www.ghaneps.gov.gh/epps/home.do", "(?i)\\.do"), ("https://www.ghaneps.gov.gh/epps/viewCaNotices.do", "(?i)\\.do"), ("https://tenders.ppa.gov.gh/", "(?i)suppl|contract|tender|csv|download"), ("https://tenders.ppa.gov.gh/contracts", "(?i)page|csv|download"),
                 ("https://ppa.gov.gh/", "(?i)suppl|contract|list|regist|debar"), ("https://dataprotection.org.gh/", "(?i)regist|search|list|compl"), ("https://ghana.revenuedev.org/", "(?i)api|licen|compan|owner|csv|\\.js"), ("https://ghana.travel/", "(?i)licen|list|direct"), ("https://npa.gov.gh/", "(?i)licen|list|compan|regist"),
                 ("https://www.csa.gov.gh/", "(?i)licen|list|accredit"), ("https://www.energycom.gov.gh/", "(?i)licen|list|regist"), ("https://hefra.gov.gh/", "(?i)licen|list|facilit"), ("https://www.gepaghana.org/", "(?i)export|direct|list"), ("https://agighana.org/", "(?i)member|direct"), ("https://www.gipc.gov.gh/", "(?i)regist|list|direct"),
                 ("https://data.gov.gh/api/3/action/package_list", None), ("https://data.gov.gh/", "(?i)dataset|api|search"), ("https://statsghana.gov.gh/", "(?i)business|regist|ibes"), ("https://www.bog.gov.gh/", "(?i)licen|institut|list"), ("https://nca.org.gh/", None), ("https://www.gsa.gov.gh/", "(?i)certif|list|compan"), ("https://www.ghanachamber.org/", "(?i)member|direct")):
        F(page, u, l, 25)

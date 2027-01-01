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
    import io, zipfile
    P = R.Poli(); net = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    def lire(u):
        try:
            c, e, b = P.lire(u); print("==", c, len(b), u[:150], flush=True); return b if c == 200 else b""
        except Exception as x:
            print("==", type(x).__name__, str(x)[:150], u[:100], flush=True); return b""
    G = "https://www.ghaneps.gov.gh/epps/viewAllAwardedContracts.do"
    t = lire(G).decode("utf-8", "replace")
    print([x for x in re.findall(r'href="([^"]*d-\d+[^"]*)"', t)][:12]); i = t.find("Pagination"); print(net(t[i:i + 2500])[:300]); print(re.sub(r"\s+", " ", t[i:i + 1800]))
    for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)[1:3]:
        print([net(c)[:60] for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)][1:5])
    t = lire("https://orc.gov.gh/dissolved-companies-search.php").decode("utf-8", "replace"); i = t.lower().find("limited", t.lower().find("data-name")); print(re.sub(r"\s+", " ", t[i - 900:i + 900])); print("data-name", len(re.findall("data-name=", t)))
    def pdf(u, a=12, m=True):
        b = lire(u)
        if b[:4] == b"%PDF":
            L = [l for l in textes(b).splitlines() if l.strip()]; print(len(L), "lignes")
            for l in L[:a] + (L[len(L) // 2:len(L) // 2 + a] if m else []):
                print("|", l[:230])
    for v in (48, 49):
        pdf(f"https://orc.gov.gh/publications/companies-bulletin-v{v}.pdf", 14)
    M = "https://mrh.gov.gh/wp-content/uploads/"
    for f in ("2026/05/List-of-Contractors-in-good-standing-as-at-30th-April-2026.pdf", "2024/04/List-of-Contractors-in-NOT-good-standing-as-at-23rd-April-2024.pdf", "2021/08/List-of-Contractors-NOT-in-good-standing-as-of-18th-June-2021.pdf"):
        pdf(M + f, 8)
    D = "https://fdaghana.gov.gh/wp-content/uploads/"
    for f in ("2026/05/LIST-OF-LICENSED-IMPORTERS-1-MAY-26.pdf", "2026/05/LICENSED-LOCAL-PHARMA-1-MAY-26.pdf", "2026/05/LIST-OF-LICENSED-STORAGE-FACILITIES-1-MAY-26.pdf"):
        pdf(D + f, 12)
    W = "https://www.mincom.gov.gh/wp-content/uploads/"
    pdf(W + "2025/07/Defaulting-SSM-Licenses-Publish.pdf", 10); pdf(W + "2021/10/Companies-Fully-registered.pdf", 6)
    for f in ("2021/07/Small-Scale-Licence-1.xlsx", "2021/07/Prospecting-Licence.xlsx", "2021/07/Reconnaissance-Licence.xlsx"):
        b = lire(W + f)
        if b:
            d = R.pd.read_excel(io.BytesIO(b), header=None); print(d.iloc[[0, 1, 2, len(d) // 2]].astype(str).apply(lambda r: [x[:25] for x in r], axis=1).tolist())
    b = lire("https://hefra.gov.gh/wp-content/uploads/2025/10/VALID-LICENCES-OF-FACILITIES.xlsx")
    if b:
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None).items():
            print("F", n, d.shape, [str(x)[:22] for x in d.iloc[min(1, len(d) - 1)]][:12])
            if len(d) > 1000:
                print("  tête", [str(x)[:25] for x in d.iloc[0]], "types", [d[c].nunique() for c in d.columns], d[2].astype(str).str.upper().str.strip().value_counts().head(25).to_dict(), d[3].astype(str).str.upper().str.strip().value_counts().head(6).to_dict())
    for j in (1, 2):
        b = lire(f"https://gra.gov.gh/wp-content/uploads/2024/05/DAY-{j}-List-of-VAT-registered-taxpayers-to-be-onboarded-on-the-E-VAT-system.docx")
        if b:
            x = zipfile.ZipFile(io.BytesIO(b)).read("word/document.xml").decode()
            for r in re.findall(r"(?s)<w:tr[ >].*?</w:tr>", x)[:3]:
                print([net(re.sub(r"</w:p>", " ", c))[:40] for c in re.findall(r"(?s)<w:tc>.*?</w:tc>", r)])
    b = lire("https://data.gov.gh/api/3/action/package_list")
    if b:
        L = json.loads(b)["result"]; print(len(L), [x for x in L if re.search(r"(?i)compan|business|regist|licen|list|supplier|contract|hotel|accomod|facilit|farm|industr|manufact|bank|school|pharm", x)][:80])
    for u, l in (("https://agighana.org/members/", r"/member/|page"), ("https://www.bog.gov.gh/supervision-regulation/all-institutions", "institut|page|xls|pdf"), ("https://www.energycom.gov.gh/index.php/licensing/license-register", r"regist|pdf|xls|licen"), ("https://www.energycom.gov.gh/index.php/initiatives/electrical-wiring/registered-electrical-contractors", r"pdf|xls|contractor"),
                 ("https://hefra.gov.gh/licensed-facilities/", r"xls|pdf|facil"), ("https://ppa.gov.gh/suppliers/barred-suppliers", "pdf"), ("https://visitghana.com/", "direct|hotel|list"), ("https://www.csa.gov.gh/licensing_and_accreditation", "list|pdf|licen")):
        t = lire(u).decode("utf-8", "replace"); H = sorted(set(re.findall(r'href=["\']([^"\']+)', t))); H = [h for h in H if re.search(l, h, re.I)]; print("  ", len(H), H[:30], "tr", t.count("<tr"), "th", [net(x)[:25] for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", t)][:10])

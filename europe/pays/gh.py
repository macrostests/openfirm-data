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
    P = R.Poli(); F = lambda f, *a: f(R, P, *a); m2 = lambda s, n=200: re.sub(r"a+", "a", re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", s)))[:n]
    for u in ("dissolved-companies-search.php", "intended-dissolution-search.php"):
        try:
            c, e, b = P.lire("https://orc.gov.gh/" + u); t = b.decode("utf-8", "replace")
            for s in re.findall(r"(?is)<script[^>]*>(.*?)</script>", t):
                if len(s) > 1500 or "fetch(" in s:
                    print("SCRIPT", u, len(s), "fetch", re.findall(r"fetch\([^)]{0,120}", s)[:4], "const", re.findall(r"(?:const|let|var)\s+\w+\s*=\s*.{0,3}", s)[:12], "clés", sorted(set(re.findall(r"[\"']?(\w{2,20})[\"']?\s*:\s*[\"'\[{]", s)))[:14], flush=True)
            i = max(t.find("<main"), 0); print("   classes", re.findall(r'<(?:li|div|tr|td|span)[^>]*(?:class|data-\w+)="([^"]{1,40})"', t)[-60:][:25]); print("   ltd", len(re.findall(r"(?i)limited|\bltd", t)), flush=True)
        except Exception as x:
            print("ORC", type(x).__name__, x, flush=True)
    for v in ("48", "49"):
        F(voir_pdf, f"https://orc.gov.gh/publications/companies-bulletin-v{v}.pdf")
    t = F(page, "https://www.ghaneps.gov.gh/epps/viewAllAwardedContracts.do", r"(?i)award|page|d-\d+|supplier|\.do", 70)
    if t:
        s = re.sub(r"(?is)<(script|style).*?</\1>", "", t); r = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", s); print("lignes", len(r)); [print("  ", [m2(re.sub(r"<[^>]+>", " ", c).strip(), 50) for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", x)]) for x in r[1:4]]
        print("pages", re.findall(r"(?i)(\d[\d,]*)\s+(items|results|records|of|to|contracts|found)", re.sub(r"<[^>]+>", " ", s))[:8], [re.sub(r"\s+", " ", x)[:200] for x in re.findall(r'(?is)<[^>]*pag(?:ination|ebanner|elinks)[^>]*>', s)][:5])
    t = F(page, "https://www.ghaneps.gov.gh/epps/notices/viewPublishedNotices.do?formId=320", r"(?i)d-\d+|formId|page", 20)
    F(page, "https://www.ghaneps.gov.gh/epps/quickSearchAction.do?searchSelect=6", r"(?i)d-\d+|formId|page", 20)
    for u, l in (("https://suppliers.ppa.gov.gh/", "(?i)."), ("https://ppa.gov.gh/suppliers/overview", "(?i)suppl"), ("https://dataprotection.org.gh/services/due-diligence-search/", "(?i)search|regist|api"), ("https://npa.gov.gh/what-we-do/licensing", "(?i)licen|pdf|list"), ("https://www.csa.gov.gh/licence", "(?i)licen|pdf|list"),
                 ("https://www.gepaghana.org/export-directory/", "(?i)export|direct"), ("https://ghana.revenuedev.org/main.d98759ed8ad9f11d.js", None), ("https://hefra.gov.gh/facilities/", "(?i)facil|licen")):
        t = F(page, u, l, 40)
        if t and "main." in u:
            print("API", sorted(set(re.findall(r"""["'`]((?:https?://|/?api/)[^"'`\s]{3,120})""", t)))[:60], sorted(set(re.findall(r"""\.get\((?:[^()]{0,60}?)["'`]([^"'`]{3,80})""", t)))[:50])

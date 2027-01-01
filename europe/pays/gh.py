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




def tables(b):   # pdf à bordures -> lignes de cellules
    import io, subprocess, sys
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True, stdout=subprocess.DEVNULL); import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as p:
        for g in p.pages:
            for t in g.extract_tables():
                for r in t:
                    yield [re.sub(r"\s+", " ", c or "").strip() for c in r]


def sonde(R):
    import io, zipfile, collections
    P = R.Poli(); net = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    def lire(u):
        try:
            c, e, b = P.lire(u); print("==", c, len(b), u[:150], flush=True); return b if c == 200 else b""
        except Exception as x:
            print("==", type(x).__name__, str(x)[:150], u[:100], flush=True); return b""
    net2 = lambda b: net(re.sub(r"(?is)<(script|style).*?</\1>", "", b.decode("utf-8", "replace")))
    b = lire("https://hefra.gov.gh/wp-content/uploads/2025/10/VALID-LICENCES-OF-FACILITIES.xlsx")
    if b[:2] != b"PK":
        print("HEFRA", b[:60], net2(b)[:400])
    else:
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            d = d.fillna(""); print("F", n, d.shape, [[x[:22] for x in d.iloc[j]][:12] for j in range(min(2, len(d)))])
            if len(d) > 1000:
                print("  ", [(c, d[c].str.upper().str.strip().value_counts().head(25).to_dict()) for c in (2, 3)])
    for j in (1, 2):
        b = lire(f"https://gra.gov.gh/wp-content/uploads/2024/05/DAY-{j}-List-of-VAT-registered-taxpayers-to-be-onboarded-on-the-E-VAT-system.docx")
        if b:
            x = zipfile.ZipFile(io.BytesIO(b)).read("word/document.xml").decode()
            for r in re.findall(r"(?s)<w:tr[ >].*?</w:tr>", x)[:3]:
                print([net(re.sub(r"</w:p>", " ", c))[:40] for c in re.findall(r"(?s)<w:tc>.*?</w:tc>", r)])
    b = lire("https://data.gov.gh/api/3/action/package_list")
    if b:
        L = json.loads(b); L = L["result"] if isinstance(L, dict) else L; print(len(L), [x for x in L if re.search(r"(?i)compan|business|regist|licen|list|supplier|contract|hotel|accomod|facilit|farm|industr|manufact|bank|school|pharm", str(x))][:80])
    for u, l in (("https://agighana.org/members/", r"/member/|page"), ("https://www.bog.gov.gh/supervision-regulation/all-institutions", "institut|page|xls|pdf"), ("https://www.energycom.gov.gh/index.php/licensing/license-register", r"regist|pdf|xls|licen"), ("https://www.energycom.gov.gh/index.php/initiatives/electrical-wiring/registered-electrical-contractors", r"pdf|xls|contractor"),
                 ("https://www.csa.gov.gh/licensing_and_accreditation", "list|pdf|licen")):
        t = lire(u).decode("utf-8", "replace"); H = sorted(set(re.findall(r'href=["\']([^"\']+)', t))); H = [h for h in H if re.search(l, h, re.I)]; print("  ", len(H), H[:30], "tr", t.count("<tr"), "th", [net(x)[:25] for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", t)][:10])
        if "agighana" in u:
            print(re.sub(r"\s+", " ", t[t.find("/member/") - 1500:t.find("/member/") + 1500]))
        if "energycom" in u or "all-inst" in u or "csa" in u:
            i = t.find("<table"); print(re.sub(r"\s+", " ", t[i:i + 1200]) if i > 0 else net2(t.encode())[1500:2600])
    for h in ("agighana.org", "www.bog.gov.gh"):
        b = lire(f"https://{h}/wp-json/wp/v2/types")
        if b[:1] == b"{":
            print({k: v.get("rest_base") for k, v in json.loads(b).items()})

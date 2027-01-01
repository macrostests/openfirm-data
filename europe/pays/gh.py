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
    import io, zipfile
    P = R.Poli(); net = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    def lire(u, q=False):
        try:
            c, e, b = P.lire(u); q or print("==", c, len(b), (e.get("Content-Type") or "")[:30], e.get("X-WP-Total"), u[:170], flush=True); return b if c == 200 else b""
        except Exception as x:
            print("==", type(x).__name__, str(x)[:150], u[:100], flush=True); return b""
    b = lire("https://data.gov.gh/api/3/action/package_list"); L = json.loads(b); L = L["result"] if isinstance(L, dict) else L
    C = [x for x in L if re.search(r"(?i)registered-business|accommodation|hotel|list-registered-inv|tender|contract|2019-business|health-facilit|register(ed)?-|licen[sc]ed|compan|bank|estate|travel|tour|pharm|manufact", x)]; print(len(C), C)
    for x in C[:34]:
        b = lire("https://data.gov.gh/api/3/action/package_show?id=" + x, True)
        try:
            d = json.loads(b)["result"]; d = d[0] if isinstance(d, list) else d
            print(x[:60], "|", d.get("license_title"), "|", [(r.get("format"), r.get("url", "")[-90:]) for r in d.get("resources", [])][:3], d.get("metadata_modified"), flush=True)
        except Exception as q:
            print(x, type(q).__name__)
    for t in ("licensed_banks", "licensed_fx_bureaux", "rural_banks", "micro_finance_inst"):
        b = lire(f"https://www.bog.gov.gh/wp-json/wp/v2/{t}?per_page=2")
        if b[:1] == b"[":
            for r in json.loads(b)[:1]:
                print({k: (v if not isinstance(v, (dict, list)) else str(v)[:90]) for k, v in r.items() if k not in ("guid", "_links", "yoast_head", "yoast_head_json")})
    B = "https://www.bog.gov.gh/supervision-regulation/register-of-licensed-institutions/"
    for p in ("finance-and-leasing-companies/", "digital-lending-applications/", "remittance-companies/"):
        t = lire(B + p).decode("utf-8", "replace"); print(t.count("<tr"), [net(x)[:25] for x in re.findall(r"(?is)<th[^>]*>(.*?)</th>", t)][:10], sorted(set(h for h in re.findall(r'href=["\\\']([^"\\\']+)', t) if re.search("register-of-lic|pdf|xls", h)))[:40])
    for q in ("906:final-licence-register-2025-update", "907:list-of-active-bulk-customers-december-2026"):
        b = lire("https://www.energycom.gov.gh/index.php/licensing/license-register?download=" + q); print(b[:4])
        if b[:4] == b"%PDF":
            try:
                T = list(tables(b)); print(len(T)); [print("|", [c[:40] for c in r]) for r in T[:5] + T[len(T) // 2:len(T) // 2 + 4]]
            except Exception as x:
                print(x)
        elif b[:2] == b"PK":
            for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
                d = d.fillna(""); print("F", n, d.shape, [[x[:25] for x in d.iloc[j]][:12] for j in range(min(5, len(d)))])
    b = lire("https://gra.gov.gh/wp-content/uploads/2024/05/DAY-1-List-of-VAT-registered-taxpayers-to-be-onboarded-on-the-E-VAT-system.docx")
    x = zipfile.ZipFile(io.BytesIO(b)).read("word/document.xml").decode()
    for r in re.findall(r"(?s)<w:tr[ >].*?</w:tr>", x)[3:10]:
        print([net(re.sub(r"</w:p>", " ", c))[:40] for c in re.findall(r"(?s)<w:tc>.*?</w:tc>", r)])

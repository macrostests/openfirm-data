"""Sri Lanka : listes officielles d'entreprises (exportateurs, pharmacies, fournisseurs de la Road Development Authority, agences de recrutement, Gazette)."""
import re, io, json, subprocess, html as H, urllib.parse, collections

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
MAIL = re.compile(r"[\w.+-]+@[\w.-]+|(?<!\d)(?:\+?94|0)[\d -]{8,12}\d")


def liens(b, u):
    t = b.decode("utf-8", "replace"); return [urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r"""(?i)href\s*=\s*["']([^"'#]+)["']""", t)]


def sonde(R):
    P = R.Poli()
    def v(u, maxi=6000000):
        try:
            c, e, b = P.lire(u, maxi=maxi, timeout=90); print("##", c, len(b), e.get("Content-Type"), u[:170], flush=True); return b if c == 200 else b""
        except R.Refus as x:
            print("## REFUS", x, flush=True)
        except Exception as x:
            print("##", type(x).__name__, str(x)[:100], u[:120], flush=True)
        return b""
    D = "https://documents.gov.lk"
    b = v(D + "/"); t = b.decode("utf-8", "replace")
    print(re.sub(r"\s+", " ", re.sub(r"(?s)<svg.*?</svg>|class=\"[^\"]*\"", " ", t))[1500:6500])
    for j in sorted(set(re.findall(r"/_next/static/[\w./~-]+\.js", t))):
        x = v(D + j).decode("utf-8", "replace")
        for m in list(re.finditer(r"""(?:push|replace|href|fetch|get|post|assign|url)\s*[(:=]\s*[`"']/[^`"'\s]{1,120}|createServerReference\)?\([^)]{10,140}\)|.{60}file-proxy.{60}|.{60}[Gg]azette.{80}""", x))[:25]:
            print("      ", m.group(0)[:200])
    for u in (D + "/en", D + "/home", D + "/gazettes"):
        b = v(u); print("   ", txt(b.decode("utf-8", "replace"))[:400], [x for x in liens(b, u) if "_next" not in x and "file-proxy" not in x][:40])
    b = v("https://raw.githubusercontent.com/lanka-data-layer/archive-gazettes/main/metadata/documents/2026.jsonl", 400000); L = b.decode("utf-8", "replace").split("\n")
    print("   archive", L[0][:900] if L else None, collections.Counter(urllib.parse.urlsplit(x).netloc + re.sub(r"\d+", "9", urllib.parse.urlsplit(x).path)[:60] for x in re.findall(r'"(https?://[^"]+)"', b.decode("utf-8", "replace"))).most_common(8))
    u = "https://www.srilankabusiness.com/exporters-directory/"; b = v(u); C = sorted(set(x for x in liens(b, u) if re.search(r"/exporters-directory/[\w-]+/?$", x))); print("   edb rubriques", len(C), C[:60])
    for u in C[:2]:
        b = v(u); t = b.decode("utf-8", "replace"); L = [x for x in liens(b, u) if "company-profiles" in x]; print("    ", len(L), len(set(L)), [x for x in liens(b, u) if "page" in x.lower()][:8]); i = t.find("company-profiles"); print(re.sub(r"\s+", " ", t[max(0, i - 900):i + 900]))
        q = (L or [None])[0]
    if q:
        t = v(q).decode("utf-8", "replace"); i = t.find("<h1"); print("   fiche", MAIL.sub("(x)", txt(t[i:]))[:2500])
    b = v("https://cdn.prod.website-files.com/666d0695ca3ba7fa496a5068/68b7c064ac304cf140769e97_Retail%20Pharmacy%20Licences%20Valid%20from%20Sep%202025%20(1).xlsx")
    if b:
        for n, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print("   nmra", n, d.shape); print(d.head(6).to_string()[:1800])
    for u in ("https://rda.gov.lk/images/publications/registered_suppliers_2026/Goods_Services/2026_05_13_Goods_and_Services.pdf", "https://rda.gov.lk/images/publications/registered_suppliers_2025/Province_Vise/Western_Province.pdf"):
        b = v(u, 60000000)
        if b[:4] == b"%PDF":
            open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True, errors="replace").stdout; p = t.split("\f"); print("   rda", len(p), "pages", len(t)); print("\n".join(l[:260] for l in MAIL.sub("(x)", "\n".join(p[6:8])).split("\n") if l.strip())[:5000])
    for u in ("https://rda.gov.lk/", "https://rda.gov.lk/publications.html"):
        b = v(u); print("   ", [x for x in liens(b, u) if re.search(r"(?i)suppl|contract|publica", x)][:30])
    for u in ("https://www.slbfe.lk/licensed-recruitment-agencies-in-sri-lanka/", "https://www.slbfe.lk/licensed-foreign-employment-agencies-in-sri-lanka/"):
        b = v(u); t = b.decode("utf-8", "replace"); l = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t); print("   slbfe", len(l), [MAIL.sub("(x)", txt(x))[:200] for x in l[:5]], re.findall(r"(?i)<(?:iframe|form)[^>]+>", t)[:5], [x for x in liens(b, u) if "applications" in x or "pdf" in x.lower()][:8])

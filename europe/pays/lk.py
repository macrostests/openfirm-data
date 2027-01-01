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
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    u = D + "/web/gazettes"; b = v(u); t = b.decode("utf-8", "replace"); print("   texte", txt(t)[:1500]); print("   ", [x for x in liens(b, u) if "_next" not in x and "/web/" not in x][:30])
    for x in re.findall(r"(?s)<script>self\.__next_f\.push\((.*?)\)</script>", t)[-12:]:
        print("   rsc", len(x), x[:1500])
    for k in sorted(set(re.findall(r"/_next/static/[\w./~-]+\.js", t))):
        x = v(D + k).decode("utf-8", "replace")
        for m in list(re.finditer(r"""/api/[\w/${}.?=&-]{2,120}|createServerReference\)?\([^)]{10,200}\)|.{80}content-file-proxy.{120}""", x))[:25]:
            print("      ", m.group(0)[:260])
    for u in ("https://rda.gov.lk/images/publications/registered_suppliers_2026/Goods_Services/2026_05_13_Goods_and_Services.pdf", "https://rda.gov.lk/images/publications/registered_suppliers_2025/Province_Vise/Western_Province.pdf"):
        b = v(u, 60000000)
        if b[:4] == b"%PDF":
            open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True, errors="replace").stdout; p = t.split("\f"); print("   rda", len(p), "pages", len(t)); print("\n".join(l[:260] for l in MAIL.sub("(x)", "\n".join(p[6:8])).split("\n") if l.strip())[:5000])
    for u in ("https://rda.gov.lk/", "https://rda.gov.lk/publications.html"):
        b = v(u); print("   ", [x for x in liens(b, u) if re.search(r"(?i)suppl|contract|publica", x)][:30])
    for u in ("https://www.slbfe.lk/licensed-recruitment-agencies-in-sri-lanka/", "https://www.slbfe.lk/licensed-foreign-employment-agencies-in-sri-lanka/"):
        b = v(u); t = b.decode("utf-8", "replace"); l = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t); print("   slbfe", len(l), [MAIL.sub("(x)", txt(x))[:200] for x in l[:5]], re.findall(r"(?i)<(?:iframe|form)[^>]+>", t)[:5], [x for x in liens(b, u) if "applications" in x or "pdf" in x.lower()][:8])

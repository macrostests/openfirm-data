"""Koweït : essais de sources officielles."""
import html as H, io, json, re

txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", s or "")))).strip()


def sonde(R):
    P = R.Poli()
    def va(u, **k):
        try:
            c, e, b = P.lire(u, timeout=90, **k); print(f"\n### {u}\nHTTP {c} {e.get('Content-Type')} {len(b)} o", flush=True); return b.decode("utf-8", "replace") if b[:4] != b"%PDF" else b
        except Exception as z:
            print(f"\n### {u}\n{type(z).__name__} {str(z)[:200]}", flush=True); return ""
    x = va("https://pai-v2.onrender.com/"); print(txt(x)[:1500]); print(x[:200], re.findall(r'(?:src|href|action)="([^"]+)"', x)[:60])
    for s in re.findall(r'src="(/[^"]+\.js)"', x)[:4]:
        j = va("https://pai-v2.onrender.com" + s); print(sorted(set(re.findall(r'["`\'](/?(?:api|data|https?:)[^"`\']{2,120})["`\']', j)))[:60])
    x = va("https://pai.gov.kw/en/web/guest/registered-consultant-directory")
    for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)[:5]:
        print([txt(c)[:80] for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)])
    x = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", va("https://www.iru.gov.kw/CertifiedEntities")); x = re.sub(r"data:[^\"')]+", "data:", x)
    i = x.find("ترخيص المزاولة"); print("IRU", len(x), x.count("ترخيص قائم"), x.count("ترخيص منتهي"), x[max(0, i - 2500):i + 1500]); print(re.findall(r"(?s)<h[1-5][^>]*>(.*?)</h[1-5]>", x)[:30])
    x = va("https://www.cma.gov.kw/sitemap.xml")
    for u in re.findall(r"<loc>([^<]+)", x)[:6]:
        y = va(H.unescape(u)); print([l for l in re.findall(r"<loc>([^<]+)", y)][:150])
    for u in ("https://www.cma.gov.kw/ar/home", "https://www.cma.gov.kw/ar", "https://www.cma.gov.kw/ar/web/cma"):
        x = va(u); print([(txt(t)[:40], l[:120]) for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x)][:120])
    x = va("https://www.pafn.gov.kw/AR/Companies"); print(txt(x)[300:2500]); print(re.findall(r'(?i)(?:url|href|src)\s*[:=]\s*["\']([^"\']{3,150})["\']', x)[:80])
    x = va("https://www.maqasa.com/"); print([(txt(t)[:40], l[:120]) for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x)][:130])
    x = va("https://www.baladia.gov.kw/"); print([(txt(t)[:60], l[:130]) for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x)][:200])
    x = va("https://www.citra.gov.kw/sites/en/Pages/Home.aspx"); print([(txt(t)[:60], l[:130]) for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x)][:150])
    x = va("https://www.dgca.gov.kw/"); print([(txt(t)[:60], l[:130]) for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x)][:150])
    import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf", "fonttools"]); import pypdf
    for n in ("ConsultingOffices", "MonthlyListLab", "MonthlyListWaste", "MonthlyListSmoke"):
        b = va(f"https://epa.gov.kw/Portals/0/PDF/{n}.pdf")
        if b and isinstance(b, bytes):
            d = pypdf.PdfReader(io.BytesIO(b)); print(len(d.pages), (d.pages[0].extract_text() or "")[:900])

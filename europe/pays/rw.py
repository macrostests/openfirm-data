"""Rwanda : listes officielles d'entreprises (essais)."""
import re, json, html, urllib.parse


def liens(u, b):
    x = b.decode("utf-8", "replace")
    return [(urllib.parse.urljoin(u, html.unescape(h).strip()), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for h, t in re.findall(r'(?is)<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', x)]


def sonde(R):
    P = R.Poli()
    def voir(u, **k):
        try:
            c, e, b = P.lire(u, timeout=60, **k); print(f"== {c} {e.get('Content-Type')} {len(b)} {u}"); return c, b
        except Exception as x:
            print(f"== ECHEC {u} {type(x).__name__} {str(x)[:160]}"); return 0, b""
    def montre(b, n=1500):
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", x); print("   TXT", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))[:n])
    import io, subprocess, sys
    u = "https://www.umucyo.gov.rw/pt/pcm/moveMainPageDetail.do"; c, b = voir(u); x = b.decode("utf-8", "replace"); montre(b, 2500)
    print("   do", sorted(set(re.findall(r'[\w/.-]+\.do(?:\?[^"\'\s<>]*)?', x)))[:120]); print("   on", list(dict.fromkeys(re.findall(r'(?:onclick|href)\s*=\s*["\']((?:javascript:)?[^"\']{3,140})', x)))[:120])
    for u in ("https://api.data.gov.rw/api/v1/datasets/public?limit=100", "https://api.data.gov.rw/api/v1/datasets?limit=100", "https://api.data.gov.rw/api/v1/organizations/public", "https://api.data.gov.rw/api/v1/datasets/public/search?q=company"):
        c, b = voir(u); print("   ", b[:1500].decode("utf-8", "replace"))
    for u in ("https://monitoring.rwandafda.gov.rw/register/pil_premise/",):
        c, b = voir(u); x = b.decode("utf-8", "replace"); print(x[:1300])
        for j in re.findall(r'src="([^"]+\.js)', x):
            c, k = voir(urllib.parse.urljoin(u, j)); y = k.decode("utf-8", "replace"); print("   api", sorted(set(re.findall(r'https?://[\w./-]*rwandafda[\w./?=&-]*|["\'`]/?(?:api|public|register)/[\w./?=&-]*', y)))[:80])
    try:
        import pdfplumber
    except ImportError:
        print(subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], capture_output=True, text=True).stderr[-300:]); import pdfplumber
    C = "https://www.rppa.gov.rw/fileadmin/user_upload/RPPA/Publications/Companies_Categorisation/"; H = C + "Company_Categorization_History/"
    for u in (H + "17-03-2026_LIST_OF_CATEGORY_F.pdf", C + "COMPANY_CATEGORIZATION_LIST__IN_THE_FIELD_OF_BUILDING__CIVIL_ENGINEERING_WORKS_NOVEMBER_2026.pdf", H + "OCTOBER_2026_COMPANY_CATEGORISASTION_LIST_.pdf", H + "COMPANY_CATEGORISASTION_LIST__IN_WORKS_OCTOBER_2026xlsx.pdf", H + "2026-06-16th_UPDATED_LIST_OF_CATEGORISATION_IN_PROCUREMENT_OF_WORKS.pdf", H + "17-03-2026_UPDATED_LIST_OF_CATEGORISATION_IN_PROCUREMENT_OF_WORKS__6_.pdf", H + "1-04-2026_UPDATED_LIST_OF_CATEGORISATION_FOR_CONSULTING_FIRMS.pdf", "https://www.rca.gov.rw/fileadmin/user_upload/RCA/Publications/LIST_OF_REGISTERED_COOPERATIVES/ubuhinziok.pdf", "https://www.rca.gov.rw/fileadmin/user_upload/RCA/Publications/LIST_OF_REGISTERED_COOPERATIVES/ubworozi.pdf", "https://www.rca.gov.rw/fileadmin/user_upload/RCA/Publications/COOPERATIVE_STATISTICS/Statistics_of_cooperatives_in_Rwanda_as_March_2023.pdf"):
        c, b = voir(u)
        with pdfplumber.open(io.BytesIO(b)) as d:
            print("   pages", len(d.pages))
            for k in (0, min(2, len(d.pages) - 1), len(d.pages) - 1):
                p = d.pages[k]; T = p.extract_tables(); print("   page", k, "tables", [(len(t), len(t[0])) for t in T]); [print("     ", r) for t in T[:1] for r in t[:5] + t[-2:]]
                if not T:
                    print("     TXT", (p.extract_text() or "")[:400])

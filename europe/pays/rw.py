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
    import io, subprocess
    A = "https://www.rca.gov.rw/fileadmin/user_upload/RCA/Publications/LIST_OF_REGISTERED_COOPERATIVES/"; C = "https://www.rppa.gov.rw/fileadmin/user_upload/RPPA/Publications/Companies_Categorisation/"; H = C + "Company_Categorization_History/"
    def pdf(u):
        c, b = voir(u)
        if b[:4] != b"%PDF":
            print("   pas un PDF"); return
        open("/tmp/x.pdf", "wb").write(b)
        n = re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", "/tmp/x.pdf"], capture_output=True, text=True).stdout)
        t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True, text=True).stdout; L = [x for x in t.split("\n") if x.strip()]
        print("   pages", n and n.group(1), "lignes", len(L)); [print("   >", x[:230]) for x in L[:14] + L[len(L) // 2:len(L) // 2 + 5]]
    import shutil; print("outils", shutil.which("pdftotext"), shutil.which("tesseract"))
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get install -y -q poppler-utils >/dev/null 2>&1", shell=True)
    for u in [A + x for x in ("ubworozi.pdf", "saccos.pdf", "ubuhinziok.pdf", "List_of_Licensed_Microfinance_Institutions_UMURENGE_SACCOs_as_of_31_March_2017__2_-1.pdf", "unionsbon-2.pdf", "federationsok.pdf")] + [C + x for x in ("COMPANY_CATEGORIZATION_LIST__IN_THE_FIELD_OF_BUILDING__CIVIL_ENGINEERING_WORKS_NOVEMBER_2026.pdf", "COMPANY_CATEGORISASTION_LIST__IN_THE_FIELD_OF_BUILDING__CIVIL_ENGINEERING_FOR_CONSULTANCY_NOVEMBER_2026xlsx.pdf")] + [H + "17-03-2026_LIST_OF_CATEGORY_F.pdf", H + "OFFICIAL_UPDATED_LIST_OF_COMPANIES_CATEGORIZED_UNDER_CATEGORY_F.pdf", H + "New_Updated_List_of_Categorization_of_Construction_Companies_-_December_2025__1_.pdf"]:
        pdf(u)
    u = "https://rwandafda.gov.rw/registers/premises-lisences"; c, b = voir(u); sous = [(h, t) for h, t in liens(u, b) if re.search(r"(?i)licen[sc]|establish|operator|revoked", t + h)]
    for h, t in dict.fromkeys(sous):
        print("  ", t, "|", h)
    for h in list(dict.fromkeys(h.split("#")[0] for h, t in sous))[:8]:
        if h != u:
            c, b = voir(h); f = [x for x, _ in liens(h, b) if re.search(r"(?i)\.pdf|xlsx|monitoring", x)]; print("   fichiers", len(f)); [print("    ", x[-210:]) for x in f[:60]]
            x = b.decode("utf-8", "replace"); print("   iframes", re.findall(r'<iframe[^>]+src="([^"]+)', x)[:3])
    for s_ in ("transport-services", "ict-services", "electricity", "gas-petroleum", "postal-services-e-commerce", "nuclear-and-radiation-protection", "water-and-sanitation", "e-waste"):
        u = f"https://licensing.rura.rw/licenses/{s_}/license_list"; c, b = voir(u); x = b.decode("utf-8", "replace"); montre(b, 500); print("   tr", x.count("<tr"), [h for h, _ in liens(u, b) if "license" in h and h.count("/") > 4][:25], re.findall(r'url\s*:\s*["\'`]([^"\'`]+)|ajax\s*:\s*["\'`]([^"\'`]+)', x)[:6])
    for u in ("https://www.umucyo.gov.rw/", "https://www.umucyo.gov.rw/index.do", "https://www.umucyo.gov.rw/js/common/crossdomain.js"):
        c, b = voir(u); x = b.decode("utf-8", "replace"); print("   BRUT", x[:2500] if len(x) < 5000 else ""); print("   liens", list(dict.fromkeys(re.findall(r'["\'](/[\w/.-]+\.do[^"\']*)|goMenu\(([^)]*)\)', x)))[:80])
    u = "https://data.gov.rw/"; c, b = voir(u); x = b.decode("utf-8", "replace")
    for j in re.findall(r'<script[^>]+src="([^"]+)', x):
        c, k = voir(urllib.parse.urljoin(u, j)); y = k.decode("utf-8", "replace"); z = sorted(set(re.findall(r'["\'`]((?:https?://[\w./-]*gov\.rw|/api|/v1)[\w./?=&{}$-]*)', y))); z and print("   api", z[:40])

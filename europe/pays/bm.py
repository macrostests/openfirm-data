"""Bermudes et voisins : avis officiels."""
import importlib.util, os, re
_s = importlib.util.spec_from_file_location("pays_ky_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ky.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)


def sonde(R):
    P = R.Poli()
    v = lambda *a, **k: K.voir(P, *a, **k)
    def doc(u, pages=(0, 1), n=1500):
        b = v(u)
        if b[:4] == b"%PDF":
            try:
                k, t = K.pdf(b, pages); print("PAGES", k, len(t), t[:n])
            except Exception as x:
                print(type(x).__name__, x)
    v("https://www.gov.bm/", 300, r"(?i)gazette|term|notice|search|compan")
    for u in ("https://www.gov.bm/theofficialgazette/notices/gn09642019", "https://www.gov.bm/official-gazette", "https://www.gov.bm/theofficialgazette", "https://www.gov.bm/terms-use", "https://www.gov.bm/sitemap.xml", "https://www.registrarofcompanies.gov.bm/", "https://www.gov.bm/department/registrar-companies"):
        v(u, 2000, r"(?i)gazette|notice|page=|sitemap|regist")
    for n in ("Registry-Notice-2-of-2023-November-16-2023-Website-003-20240516235535", "Registry-Notice-1-of-2023-November-16-2023-20240517000519", "Registry-Notice-2-of-2022-20240517000540", "Registry-Notice-1-of-2024-20241106201808"):
        doc(f"https://www.tcifsc.tc/assets/documents/{n}.pdf")
    b = v("https://www.tcifsc.tc/", 10)
    L = sorted(set(re.findall(r'href="([^"]+)"', b.decode("utf-8", "replace"))))
    print(len(L), [x for x in L if not re.search(r"(?i)\\.css|webp|Annual-Rep", x)][:200])
    for u in ("https://busreg.gov.tc", "https://gov.tc/revenue/businesslicence", "https://gov.tc/agc/gazette"):
        v(u, 1200, r"(?i)pdf|list|regist|licen|gazette")
    for u in ("https://eservices.gov.vg/gazette/sites/eservices.gov.vg.gazette/files/governmentandstatutorynotices/%233%2012th%20January%2C%202023%20Part%201.pdf", "https://eservices.gov.vg/gazette/sites/eservices.gov.vg.gazette/files/LiquidationandOtherNotices/%2359%2014th%20May,%202020%20Part%202.pdf"):
        doc(u, range(6), 5000)
    v("https://eservices.gov.vg/gazette/content/faqs", 3000)
    v("https://eservices.gov.vg/gazette/content/privacy-policy", 1500)

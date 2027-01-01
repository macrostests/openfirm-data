"""Bermudes et voisins : avis officiels."""
import importlib.util, os, re
_s = importlib.util.spec_from_file_location("pays_ky_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ky.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)


def sonde(R):
    P = R.Poli()
    v = lambda *a, **k: K.voir(P, *a, **k)
    def doc(u, pages=(0, 1), n=1800):
        b = v(u)
        if b[:4] == b"%PDF":
            try:
                k, t = K.pdf(b, pages); print("PAGES", k, len(t), t[:n])
            except Exception as x:
                print(type(x).__name__, x)
    from collections import Counter
    U = re.findall(r"<loc>([^<]+)", v("https://www.gov.bm/sitemap.xml", 0).decode())
    print(len(U), Counter("/".join(x.split("/")[3:5]) if "gazette" in x else x.split("/")[3] for x in U).most_common(30))
    print(Counter(x[-4:] for x in U if "/notices/" in x).most_common(20))
    b = v("https://www.gov.bm/business/companies-directory", 2500, r"(?i)compan|director|page|term|js")
    v("https://www.gov.bm/privacy-notice", 1200)
    b = v("https://www.gov.bm/theofficialgazette?noticeType=Legal", 10).decode("utf-8", "replace")
    b2 = v("https://www.gov.bm/theofficialgazette", 10).decode("utf-8", "replace")
    S = sorted(set(re.findall(r'href="(/theofficialgazette[?][^"]+)"', b + b2))); print(S)
    for x in S:
        if re.search(r"(?i)stri|compan|liquid|regist", x):
            v("https://www.gov.bm" + x.replace("&amp;", "&"), 1500, r"/notices/|[?&;]page")
    for u in ("gn03962026", "gn0396/2026", "gn0397/2026", "gn0768/2025", "gn0964/2019"):
        b = v("https://www.gov.bm/theofficialgazette/notices/" + u, 3000, r"(?i)pdf")
    t = v("https://eservices.gov.vg/gazette/content/faqs", 7000)
    for n in ("Registry-Notice-2-of-2023-November-16-2023-Website-003-20240516235535", "Registry-Notice-1-of-2023-November-16-2023-20240517000519", "Registry-Notice-2-of-2022-20240517000540", "Registry-Notice-1-of-2024-20241106201808"):
        doc(f"https://www.tcifsc.tc/assets/documents/{n}.pdf")
    for u in ("https://busreg.gov.tc/SearchBusinessLicence.aspx", "https://busreg.gov.tc/busreg/SearchBusinessLicence.aspx"):
        b = v(u, 1500, r".").decode("utf-8", "replace"); print(re.findall(r"(?s)<(?:input|select)[^>]{0,160}", b)[:40])
    v("https://www.tcifsc.tc/aml-cft-regulated-entities", 1500, r"(?i)pdf|entit")
    b = v("https://www.tcifsc.tc/", 0).decode("utf-8", "replace")
    print([x for x in sorted(set(re.findall(r'href="([^"]+)"', b))) if re.search(r"(?i)notice|licen|list|regist|term|disclaim", x)])

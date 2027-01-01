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
    G = "https://www.gov.bm/theofficialgazette"
    for q in ("?noticeType=Government&subType=Striking%20Off", "?noticeType=Government&subType=Striking%20Off&page=2", "?page=2", "/notices?combine=strike%20off"):
        b = v(G + q, 0); print(sorted(set(re.findall(r'href="(/theofficialgazette/notices/[^"]+)"', b.decode("utf-8", "replace"))))); print(K.texte(b)[1200:3500])
    for u in ("gn0396/2026", "gn0397/2026", "gn0964/2019"):
        b = v(G + "/notices/" + u, 0); print(K.texte(b)[1500:3800]); print(re.findall(r'href="([^"]+)"', b.decode("utf-8", "replace"))[-60:])
    b = v("https://www.gov.bm/roc", 1500, r"/roc"); 
    U = re.findall(r"<loc>([^<]+)", v("https://www.gov.bm/sitemap.xml", 0).decode()); print([x for x in U if "/roc" in x])
    print(K.texte(v("https://eservices.gov.vg/gazette/content/faqs", 0))[1400:6000])
    for n in ("Registry-Notice-2-of-2023-November-16-2023-Website-003-20240516235535", "Registry-Notice-1-of-2023-November-16-2023-20240517000519", "Registry-Notice-2-of-2022-20240517000540", "Registry-Notice-1-of-2024-20241106201808"):
        doc(f"https://www.tcifsc.tc/assets/documents/{n}.pdf")
    for u in ("https://eservices.gov.vg/gazette/sites/eservices.gov.vg.gazette/files/governmentandstatutorynotices/%233%2012th%20January%2C%202023%20Part%201.pdf", "https://eservices.gov.vg/gazette/sites/eservices.gov.vg.gazette/files/LiquidationandOtherNotices/%2359%2014th%20May,%202020%20Part%202.pdf"):
        doc(u, range(6), 4000)

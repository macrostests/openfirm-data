"""Libye : essais."""
import json, re, io, subprocess, sys, urllib.parse


def sonde(R):
    P = R.Poli()
    def q(u): return urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=%,+")
    def t(u, motif=r"\.pdf|\.xls|page", n=500, N=40):
        try:
            c, e, b = P.lire(q(u), timeout=90); s = b.decode("utf8", "replace").replace("\0", "")
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:200]); return ""
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s))
        L = list(dict.fromkeys(h for h in re.findall(r"""href=["']([^"'#]+)""", s) if re.search(motif, h)))
        print("##", u, c, e.get("content-type"), len(b), "|", x[3500:3500+n]); print("   liens", len(L)); [print("   ", urllib.parse.unquote(h)[:200]) for h in L[:N]]
        return s
    for u in ("letters", "uses-of-foreign-exch", "engineering_offices", "accounting-legal-firms", "registering-suppliers", "representative_offices_of_foreign_banks"): t("https://cbl.gov.ly/" + u + "/")
    t("https://cbl.gov.ly/letters/page/2/"); t("https://cbl.gov.ly/en/letters/")
    for ty in ("types", "media?per_page=100&mime_type=application/pdf&_fields=id,date,title,source_url", "media?per_page=3&search=Companies&_fields=id,date,title,source_url"):
        try:
            c, e, b = P.lire("https://cbl.gov.ly/daharap/wp/v2/" + ty); print("##", ty, c, e.get("x-wp-total"), e.get("x-wp-totalpages"), len(b), urllib.parse.unquote(b[:1500].decode("utf8", "replace")))
        except Exception as x: print("##", ty, x)
    s = t("https://cca.gov.ly/ar/trademarks?page=2", "trademarks"); i = s.rfind("documentId"); print("RSC", s[max(0, i-1500):i+1500])
    s = t("https://cca.gov.ly/ar/trademarks/vci93rsobzj6fo2fr4wo6c2j", "zz", 10); i = s.find("<main"); print(re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<[^>]+>", " ", s[i:]))[:2500])
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import fitz
    for u in ("https://cbl.gov.ly/micifaf/2021/11/28Oct-3Nov2021.pdf", q("https://cbl.gov.ly/micifaf/2025/02/تفاصيل-طلبات-التغطية-المقبولة-للشركات-والمصانع-خلال-الفترة-من-1-نوفمبر-2024-إلى-20-فبراير-2025.pdf")):
        try:
            c, e, b = P.lire(u); d = fitz.open(stream=b); print(u[-40:], c, len(d))
            for p in d[:2]:
                for T in p.find_tables().tables[:2]:
                    print("table", T.row_count, T.col_count)
                    for r in T.extract()[:6]: print([x if k != len(r) - 2 else "" for k, x in enumerate(r)])
        except Exception as x: print(type(x).__name__, x)

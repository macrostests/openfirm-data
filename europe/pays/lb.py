"""Liban : annuaires officiels (chambres de commerce, ministères, autorités)."""
import html, re, urllib.parse

MOTS = re.compile(r"(?i)director|member|compan|list|factor|licen|dalil|export|excel|xls|csv|search|register|vat|tva|industr|bank|hospital|pharm|hotel|suppl|شرك|لائح|لوائح|دليل|مصانع|مؤسس|مكلف|منتسب|بحث")


def txt(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", x)))).strip()


def voir(P, R, u, n=60, t=500, data=None):
    try:
        c, e, b = P.lire(u, data=data, timeout=45)
        x = b.decode("utf-8", "replace"); print(f"\n== {u} : HTTP {c}, {len(b)} o, {e.get('Content-Type')}", flush=True)
        if "html" in (e.get("Content-Type") or ""):
            print("  texte", txt(x)[:t])
            L = {}
            for h, l in re.findall(r"(?is)<a[^>]+href=[\"']([^\"'#]+)[^>]*>(.*?)</a>", x):
                if MOTS.search(urllib.parse.unquote(h) + " " + txt(l)):
                    L.setdefault(urllib.parse.unquote(h)[:150], txt(l)[:60])
            for h, l in list(L.items())[:n]:
                print("  ", h, "|", l)
            print("  formulaires", re.findall(r"(?i)<form[^>]+>", x)[:4], [q[:130] for q in re.findall(r"(?i)<(?:input|select)[^>]+>", x) if "__" not in q][:15])
        else:
            print("  ", x[:300] if b[:1] in b"{[<" else b[:8])
        return b
    except Exception as x:
        print(f"\n== {u} : {type(x).__name__} {str(x)[:140]}", flush=True)


def sonde(R):
    P = R.Poli()
    for u in ["https://www.ccib.org.lb/en/membership-directory", "https://www.ccib.org.lb/en", "https://www.cciat.org.lb/", "https://www.ccias.org.lb/", "https://www.cciaz.org.lb/",
              "https://www.industry.gov.lb/", "http://www.industry.gov.lb/", "https://www.economy.gov.lb/en", "https://www.lebanon-industry.com/", "http://www.lebanonexportdirectory.com/en/",
              "https://investinlebanon.gov.lb/en/export/export_promotion/exporters_directories", "http://www.finance.gov.lb/", "https://www.bdl.gov.lb/", "https://www.bse.com.lb/", "https://www.cas.gov.lb/",
              "https://www.moph.gov.lb/", "https://www.mot.gov.lb/", "https://www.ppa.gov.lb/ar", "https://ali.org.lb/", "https://www.customs.gov.lb/", "https://www.cma.gov.lb/", "https://www.insurancecommission.gov.lb/", "https://5index.com/",
              "https://www.abl.org.lb/", "https://data.humdata.org/api/3/action/package_search?q=lebanon+companies&rows=20", "https://huggingface.co/api/datasets?search=lebanon&limit=100", "https://zenodo.org/api/records?q=lebanon+companies+firms&size=20"]:
        voir(P, R, u)

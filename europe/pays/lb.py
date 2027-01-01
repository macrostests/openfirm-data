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
    def page(u, motif, n=3500):
        try:
            c, e, b = P.lire(u, timeout=60); x = b.decode("utf-8", "replace"); m = re.search(motif, x); i = m.start() if m else max(0, len(x) // 3)
            print(f"\n== {u} : HTTP {c}, {len(b)} o, motif {bool(m)}"); print(re.sub(r"\s+", " ", x[i:i + n])); print("  SCRIPTS", re.findall(r"(?i)(?:url\s*:\s*|fetch\(|ajax\w*\s*[:=]\s*)[\"'][^\"']+", x)[:10], "FORM", re.findall(r"(?i)<form[^>]+>", x)[:4]); print("  PAGES", sorted(set(re.findall(r"[?&]page=\d+", x)))[-5:])
            return x
        except Exception as z:
            print(f"\n== {u} : {type(z).__name__} {str(z)[:140]}")
    page("https://www.ppa.gov.lb/ar/suppliers", "(?i)<table|supplier-|class=\"card")
    page("http://www.cciaz.org.lb/membersearch.php?menu=127-local&parent=115-local", "(?i)<form[^>]+member|<select")
    page("https://www.cciaz.org.lb/membersearch.php?menu=127-local&parent=115-local", "(?i)<form[^>]+member|<select")
    page("https://www.ccias.org.lb/directory", "(?i)<table|<form|directory-")
    for u in ["https://www.ccias.org.lb/directory", "https://www.industry.gov.lb/الدليل-الصناعي/", "https://www.industry.gov.lb/الإحصاءات-الصناعية/", "https://www.industry.gov.lb/دليل-الجمعيات-والنقابات/", "https://ali.org.lb/find-a-member/", "https://cciat.org.lb/ar/خارطة-الموقع/", "https://www.moph.gov.lb/view/1092/المصانع-الوطنيه-للادويه", "https://www.ppa.gov.lb/ar/blacklists-suppliers"]:
        voir(P, R, urllib.parse.quote(u, safe=":/?&=%"), 45, 250)
    for h in ["www.industry.gov.lb", "www.economy.gov.lb", "mot.gov.lb", "cciat.org.lb", "www.cas.gov.lb", "www.cma.gov.lb"]:
        for t in ("types", "media?per_page=100&media_type=application&_fields=source_url", "search?search=list&per_page=5&_fields=title,url"):
            try:
                c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/{t}"); x = b.decode("utf-8", "replace").replace("\\/", "/")
                print(f"\n[{h}] {t[:20]} HTTP {c} total {e.get('X-WP-Total')}", re.findall(r'"slug":"([^"]+)', x)[:30] if t == "types" else urllib.parse.unquote(" ".join(q.split("/")[-1] for q in re.findall(r'"source_url":"([^"]+)', x)))[:3500] or x[:300])
            except Exception as z:
                print(f"[{h}] {type(z).__name__} {str(z)[:120]}")

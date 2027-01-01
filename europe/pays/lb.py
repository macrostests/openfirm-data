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
    def main(x, n=6000):
        m = re.search(r"(?is)<main.*?</main>", x or ""); return re.sub(r"\s+", " ", re.sub(r"(?is)<svg.*?</svg>|<style.*?</style>", "", m.group(0) if m else x or ""))[:n]
    def l(u):
        try:
            c, e, b = P.lire(u, timeout=90); return b.decode("utf-8", "replace")
        except Exception as z:
            print(u, type(z).__name__, str(z)[:140]); return ""
    x = l("https://www.ppa.gov.lb/ar/suppliers"); q = re.findall(r"(?is)<tr>(.*?)</tr>", x); print("PPA", len(q), "lignes"); print([txt(c)[:30] for c in re.findall(r"(?is)<td>(.*?)</td>", q[len(q) // 2])][2:6] if q else ""); print(x[x.rfind("</table>"):][:1500])
    x = l("https://www.ccias.org.lb/directory"); i = x.find('id="search_form"'); print("\nCCIAS", len(x), re.sub(r"\s+", " ", x[i - 200:i + 6000])); i = x.find('id="search_result"'); print("\nRESULT", re.sub(r"\s+", " ", x[i:i + 5000])); print("FIN", re.sub(r"\s+", " ", x[-6000:-2500]))
    x = l("https://www.industry.gov.lb/en/knowledge-repository/industries-directory/"); print("\nINDUSTRIE", len(x), main(x, 9000)); print([q[:1200] for q in re.findall(r"(?is)<script[^>]*>(.*?)</script>", x) if re.search("ajax|director|industr", q)][:8]); print(re.findall(r'<script[^>]+src="([^"]+)', x)[-15:])
    x = l("https://ali.org.lb/find-a-member/"); i = x.find("<select"); print("\nALI", main(x[i:], 2500))

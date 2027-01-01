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
    def fiche(x):
        x = re.sub(r"(?is)<svg.*?</svg>", "", x); return re.sub(r"\s+", " ", x)
    for h in ("www.ccias.org.lb", "www.ppa.gov.lb", "www.industry.gov.lb", "www.moph.gov.lb"):
        print(h, re.sub(r"\s+", " ", l(f"https://{h}/robots.txt"))[:500])
    x = l("https://www.ccias.org.lb/directory"); y = fiche(x); i = y.find("Member Number"); print(len(re.findall("Member Number", y)), y[i - 100:i + 3500]); i = y.find("data-count"); print("COMPTE", txt(y[i - 1500:i + 200]))
    for q in ("company_name=a", "company_name=" + urllib.parse.quote("شركة"), "company_name=a&page=2", "page=2", "works_in=" + urllib.parse.quote("صيدا"), "member_number=100", "work_type=a"):
        y = fiche(l("https://www.ccias.org.lb/directory?" + q)); n = re.findall(r"Member Number </th> <td>\s*(\d+)", y); print(q, len(y), len(n), n[:3], n[-3:], re.findall(r'id="search_result_title"[^>]*>([^<]+)', y), re.findall(r"[?&]page=\d+", y)[-3:])
    for t in ("?per_page=3", ""):
        try:
            c, e, b = P.lire("https://www.industry.gov.lb/wp-json/wp/v2/industrial_permits" + (t or "?per_page=1&page=5000")); print("PERMIS", c, e.get("X-WP-Total"), b.decode("utf-8", "replace")[:3500])
        except Exception as z:
            print(type(z).__name__, str(z)[:150])
    for p in (2, 172):
        x = l(f"https://www.ppa.gov.lb/ar/suppliers?page={p}"); q = re.findall(r"(?is)<tr>(.*?)</tr>", x); print("PPA", p, len(q)); L = [[txt(c) for c in re.findall(r"(?is)<td>(.*?)</td>", r)] for r in q]; print([sum(bool(r[k]) for r in L if len(r) > k) for k in range(11)]); print([[c[:35] for c in r[:6]] for r in L[:60:6]])
    print(fiche(l("https://www.ppa.gov.lb/en/suppliers/details/1271"))[-6000:-3000])
    x = l("https://www.ccias.org.lb/membership/membership_guide"); print("GUIDE", txt(x)[:2500])

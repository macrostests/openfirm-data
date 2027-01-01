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
    import gzip, time
    def gz(u):
        c, e, b = P.lire(u, entetes={"Accept-Encoding": "gzip"}, timeout=300); n = len(b); b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b; return n, b.decode("utf-8", "replace")
    n, x = gz("https://www.ccias.org.lb/directory"); y = fiche(x); print("gzip", n, len(x)); Q = re.split(r'<div class="modal fade', y)[1:]
    for q in Q[:60:20]:
        print("FICHE", re.sub(r"</?(?:div|b|tbody|button|h5|span)[^>]*>", "", q)[:2600])
    print("COMPTES", re.findall(r'data-count="(\d+)"', y)); i = y.find("Last 100 Registered"); print("CARTE", txt(y[-30000:])[:500])
    vu = set()
    for m in ("\u0627", "e"):
        t = time.time()
        try:
            n, x = gz("https://www.ccias.org.lb/directory?company_name=" + urllib.parse.quote(m)); ids = set(re.findall(r'id="modalDirectory_(\d+)"', x)); vu |= ids; print(m, n, len(x), len(ids), len(vu), round(time.time() - t))
        except Exception as z:
            print(m, type(z).__name__, str(z)[:200])
    for t in ("industrial_activity", "governorate", "district", "region", "isic", "permit_category"):
        try:
            c, e, b = P.lire(f"https://www.industry.gov.lb/wp-json/wp/v2/{t}?per_page=4&_fields=id,name,parent,slug,count"); print(t, c, e.get("X-WP-Total"), b.decode()[:500])
        except Exception as z:
            print(t, type(z).__name__, str(z)[:150])
    x = l("https://www.industry.gov.lb/en/knowledge-repository/industries-directory/"); print("TETES", [txt(q) for q in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)], [q for q in re.findall(r"omsar_[a-z_]+|omsar-permits-[a-z-]+", x)][-30:])
    x = l("https://www.industry.gov.lb/industrial_permits/heybibo-s-a-l/"); print("PERMIS", txt(x)[500:2500])
    c, e, b = P.lire("https://www.cciaz.org.lb/"); x = b.decode("utf-8", "replace"); print("ZAHLE", x[:400], re.findall(r"(?i)<base[^>]+>|http-equiv=.refresh[^>]+", x), re.findall(r'[^"\s]*membersearch[^"\s]*', x))
    a = R.avec_ancienne("lb", R.pd.DataFrame({c: [] for c in R.COLS})); print("ANCIENNE", len(a), a["source"].value_counts().to_dict(), a["numero"].head(3).tolist())

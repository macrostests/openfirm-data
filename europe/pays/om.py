"""Oman : recherche d'une liste officielle ou libre d'entreprises."""
import re, json, urllib.parse


def voir(R, P, urls, motif=r"(?i)compan|establish|supplier|vendor|contract|directory|licen|factor|member|list|data|شرك|مؤسس|منشآ|مصنع|دليل|سجل|موردي|مكاتب|بيانات|قائمة", n=45):
    for u in urls:
        try:
            c, e, b = P.lire(u, timeout=45)
        except R.Refus as x:
            print("REFUS", u, x); continue
        except Exception as x:
            print("ERREUR", u, type(x).__name__, str(x)[:120]); continue
        t = b.decode("utf8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print("==", c, len(b), e.get("Content-Type"), u, "|", ti.group(1).strip()[:90] if ti else t[:150].replace("\n", " "))
        vus = set()
        for h, x in re.findall(r"""(?is)<a\b[^>]*href=["']([^"'#]+)["'][^>]*>(.*?)</a>""", t):
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()[:70]
            if h not in vus and re.search(motif, h + " " + x) and len(vus) < n:
                vus.add(h); print("   ", urllib.parse.urljoin(u, h)[:170], "|", x)
        for s in re.findall(r"""(?is)<script[^>]+src=["']([^"']+)""", t)[:6] if not vus else []:
            print("    js", s[:150])


def sonde(R):
    P = R.Poli()
    T = "https://etendering.tenderboard.gov.om"
    def dit(nom, t, k=2500):
        print("@@", nom, len(t), "tr", t.count("<tr"))
        print("  CHAMPS", [(a, b[:60]) for a, b in re.findall(r"""(?is)<input[^>]*name=["']([^"']+)["'][^>]*?(?:value=["']([^"']*)["'])?[^>]*>""", t)][:60])
        print("  SELECT", re.findall(r"""(?is)<select[^>]*name=["']([^"']+)""", t)[:20])
        x = re.sub(r"\s+", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<option.*?</option>|<[^>]+>", " ", t)); print("  TXT", x[:k])
        for m in re.finditer(r"function\s+(\w+)\s*\(", t):
            if re.search(r"(?i)page|next|search|vendor|detail", m.group(1)):
                print("  FN", re.sub(r"\s+", " ", t[m.start():m.start() + 420]))
        i = t.rfind("<tr"); print("  LIGNE", re.sub(r"\s+", " ", t[t.rfind("<tr", 0, i - 1):i + 900])[:2000])
    H = {"Content-Type": "application/x-www-form-urlencoded"}
    for nom, u, d in [("vendeurs", "/product/ReportAction", {"viewFlag": "RegVendorPublic"}), ("vendeurs-get", "/product/ReportAction?viewFlag=RegVendorPublic", None), ("finis", "/product/CompletedTendersForPublic", {"viewFlag": ""})]:
        try:
            c, e, b = P.lire(T + u, data=urllib.parse.urlencode(d).encode() if d else None, entetes=H if d else None); print(c, e.get("Set-Cookie", "")[:60]); dit(nom, b.decode("utf8", "replace"))
        except Exception as x:
            print("@@", nom, type(x).__name__, x)
    try:
        c, e, b = P.lire("https://ems.madayn.om/newDir/directory.aspx"); t = b.decode("utf8", "replace"); k = t.find("RadComboBox_Tenants"); print("MAD options", len(re.findall(r'class="rcbItem', t)), t[k:k + 1500]); z = t.find("<tr"); print("MAD", t[z:z + 3500]); print("MAD fin", re.sub(r"\s+", " ", t[-4000:]))
    except Exception as x:
        print("MAD", type(x).__name__, x)
    try:
        c, e, b = P.lire("https://opendata.gov.om/en/datasets"); print("OD", c, e.get("Location"), e.get("Server"), b[:200])
        c, e, b = P.lire("https://opendata.gov.om/sitemap.xml"); print("OD plan", re.findall(r"<loc>(.*?)</loc>", b.decode())[:60])
    except Exception as x:
        print("OD", type(x).__name__, x)
    voir(R, P, ["https://www.opendata.gov.om/ar/datasets/45d09538-eca6-4df2-a95c-467cf15e7f36", "https://www.opendata.gov.om/en/datasets"])

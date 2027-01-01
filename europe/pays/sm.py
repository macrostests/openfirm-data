"""Saint-Marin."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', re.sub(r'(?s)<(script|style).*?</\1>|<[^>]+>', ' ', t))[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def net(t):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style|nav|header|footer).*?</\1>|<[^>]+>", " | ", t)).replace("| |", "|")


def sonde(R):
    P = R.Poli(); B = "https://www.camcom.sm"
    for i in (13407, 28168, 1, 5000, 30500, 999999):
        t = voir(R, P, f"{B}/en/business-directory/card/?company={i}", 10); k = t.find("entry-content"); k = k if k > 0 else t.find("<main"); x = re.sub(r"(\| *)+", "| ", net(t[k:])); print(i, len(x), x[:1500])
        if i == 13407:
            print("BRUT", t[k:k + 6000])
    t = voir(R, P, f"{B}/annuario-imprese/", 10)
    for f in re.findall(r"(?s)<form.*?</form>", t):
        print("FORM", re.sub(r"\s+", " ", f)[:3500])
    for s in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t):
        if re.search(r"(?i)company|azienda|impres|ateco", s):
            print("SCRIPT", s[:2500])
    print([u for u in re.findall(r'src="([^"]+\.js[^"]*)"', t) if re.search(r"(?i)compan|impres|annuar|camcom|directory", u)][:40])
    print(net(t[t.find("<main"):])[:2500])
    t = voir(R, P, f"{B}/sitemap_index.xml", 1500)

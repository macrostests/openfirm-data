"""Ohio : listes publiques du fisc de l'État (vendeurs actifs, taxe d'activité CAT), prévues par la loi (R.C. 5739.18 et 5751.12)."""
import html as H, json, re


def texte(b):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace")))


def sonde(R):
    P = R.Poli()
    def voir(u, motif=None, n=500, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print("==", u[:150], c, e.get("Content-Type"), len(b), texte(b)[:n], flush=True)
            if motif:
                print("   liens", list(dict.fromkeys(re.findall(motif, t)))[:25], flush=True)
            return t
        except Exception as x:
            print("==", u[:150], type(x).__name__, str(x)[:150], flush=True)
    V = r'(?i)https?:[^"\'<> ]*(?:analytics|tableau|vendor|disclosure)[^"\'<> ]*'
    for u in ("https://tax.ohio.gov/robots.txt", "https://tax.ohio.gov/business/ohio-business-taxes/sales-and-use", "https://tax.ohio.gov/sales_and_use/active_vendors", "https://tax.ohio.gov/sitemap.xml"):
        voir(u, V, 200)
    t = voir("https://www-02.tax.ohio.gov/ETSDisclosureWeb/CATDisclosure.jsp", None, 1500)
    if t:
        print("formulaire", re.findall(r"(?is)<form[^>]*>|<input[^>]*>|<select[^>]*>|<option[^>]*>", t)[:20])
    voir("https://analytics.das.ohio.gov/robots.txt", None, 600)
    for q in ("business license", "liquor permit", "vendor", "licensee"):
        voir("https://data.ohio.gov/api/3/action/package_search?rows=30&q=" + q.replace(" ", "%20"), r'"title": ?"([^"]+)"', 100)
    for d in ("data.cincinnati-oh.gov", "data.columbus.gov", "data.ohio.gov"):
        voir(f"https://api.us.socrata.com/api/catalog/v1?domains={d}&q=business&limit=40", r'"name":"([^"]{5,90})","id"', 80)

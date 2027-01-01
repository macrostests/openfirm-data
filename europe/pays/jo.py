"""Jordanie : essais sur les données ouvertes officielles et les listes publiques."""
import io, json, re, time, urllib.parse


def sonde(R):
    P = R.Poli()
    def page(u, n=300, timeout=45, motif=None, k=25):
        t = time.time(); u = urllib.parse.quote(u, safe=":/?&=%#+,;@")
        try:
            c, e, b = P.lire(u, timeout=timeout)
            x = b.decode("utf-8", "replace"); print("==", urllib.parse.unquote(u)[:160], c, e.get("Content-Type"), len(b), re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x))[-n:] if n else "")
        except Exception as x:
            print("==", u[:160], type(x).__name__, str(x)[:200], round(time.time() - t, 1), "s"); return ""
        if motif:
            L = sorted({(urllib.parse.unquote(urllib.parse.urljoin(u, a))[:200], re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", z)).strip()[:60]) for a, z in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', x)})
            for q in [q for q in L if re.search(motif, " ".join(q))][:k]:
                print("   ", q)
            print("   scripts", sorted(set(re.findall(r'src="([^"]+\.js[^"]*)"', x)))[:6], "api", sorted(set(re.findall(r'["\'](/?(?:api|wp-json|ajax)[^"\']{2,80})["\']', x)))[:10])
        return x
    def brut(u, motif, av=200, ap=3500):
        u = urllib.parse.quote(u, safe=":/?&=%#+,;@")
        try:
            c, e, b = P.lire(u); x = b.decode("utf8", "replace"); m = re.search(motif, x); print("==", u[:120], c, len(b)); print(x[max(0, m.start() - av):m.start() + ap] if m else "motif absent"); return x
        except Exception as x:
            print("==", u, type(x).__name__, x); return ""
    x = brut("https://jci.org.jo/الدليل-الصناعي/?paged=2", r"(?i)<form(?=[^>]*>(?:(?!</form>).)*paged|)", 0, 10)
    i = x.find("paged=74"); print(x[max(0, i - 9000):i + 100])
    x = brut("https://www.zci.org.jo/ar/members/ا", r"\( 1 \)", 400, 2500); print("n", len(re.findall(r"اسم المنشأة", x)), re.findall(r'\?page=\d+', x)[-3:])
    brut("https://www.jeagate.org/scripts.js", r".", 0, 4000)
    x = brut("https://www.sdc.com.jo/ar/publicShareholdingCompanies?member_cat=900&member_sub_cat=1", r"(?i)<table|ISIN", 200, 4000); print(re.findall(r'publicShareholdingCompanies[^"\']*', x)[:20])
    brut("https://www.sdc.com.jo/ar/members-info", r"(?i)member_cat", 200, 3000)

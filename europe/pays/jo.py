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
    page("https://jci.org.jo/الدليل-الصناعي/", 1500, motif=r"(?i)page|دليل|search|pdf|sector", k=40)
    x = page("https://jci.org.jo/الهيئة-العامة/", 800, motif=r"(?i)pdf|xls|دليل", k=20)
    x = page("https://www.zci.org.jo/ar/members/أ", 1500, motif=r"(?i)members", k=60)
    page("https://www.jitoa.org/en/Members", 1000, motif=r"(?i)member", k=12)
    page("https://johotels.org/members-2/", 800, motif=r"(?i)member|hotel", k=15)
    page("https://www.jra.jo/", 0, motif=r".", k=60)
    for s, u in (("jeagate", "https://www.jeagate.org/officesinq"), ("jiec", "https://www.jiec.com/"), ("jfdz", "https://www.jfdz.jo/")):
        x = page(u, 0)
        if s == "jeagate": print(x[-5000:])
        for j in re.findall(r'src="([^"]+/(?:app|index)-[^"]+\.js)"', x)[:1]:
            try:
                b = P.lire(urllib.parse.urljoin(u, j))[2].decode("utf8", "replace"); print(s, len(b), sorted(set(re.findall(r'["\'`]((?:https?://[^"\'`]*|/)(?:api|v1|backend)[^"\'`]{0,100})["\'`]', b)))[:80]); print(sorted(set(re.findall(r'["\'`]([^"\'`\s]{0,60}(?:compan|investor|tenant|factor)[^"\'`\s]{0,60})["\'`]', b)))[:60])
            except Exception as e:
                print(s, e)

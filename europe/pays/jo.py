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
    Q = lambda u: urllib.parse.quote(u, safe=":/?&=%#+,;@")
    x = P.lire(Q("https://jci.org.jo/الدليل-الصناعي/?paged=2"))[2].decode("utf8", "replace")
    C = x.split('<div class="company-card">')[1:]; print("cartes", len(C)); print("\n".join(re.sub(r'%[0-9a-f]{2}', '%', C[0][:3000]).split(">")))
    print(re.findall(r"<select.*?</select>", x, re.S)[:3])
    l = re.search(r'href="(https://jci.org.jo/company/[^"]+)"', C[0]).group(1); y = P.lire(l)[2].decode("utf8", "replace")
    i = y.find("<h1"); print("DETAIL", i, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", y[i:i + 9000]))[:2500])
    for s in ("status=active", "status=inactive"):
        x = P.lire("https://www.sdc.com.jo/ar/isinList?cat=900&sub_cat=1&" + s)[2].decode("utf8", "replace"); L = re.findall(r"(?s)<tr.*?</tr>", x); print("ISIN", s, len(x), len(L), [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", t)) for t in L[:4]], sorted(set(re.findall(r'isinList\?[^"]*', x)))[:30], sorted(set(re.findall(r'[?&;]page=\d+', x)))[-3:])
    x = P.lire(Q("https://www.zci.org.jo/ar/members/ا?page=1"))[2].decode("utf8", "replace"); i = x.find("views-row-1 "); print("ZCI", len(re.findall("اسم المنشأة", x))); print("\n".join(re.sub(r'%[0-9A-F]{2}', '%', x[i:i + 2500]).split("</div>")))
    r = P.lire("https://jci.org.jo/wp-json/")[2]; print("wp", sorted(set(re.findall(rb'"(/wp/v2/[a-z_-]+)"', r.replace(b"\\/", b"/"))))[:60])

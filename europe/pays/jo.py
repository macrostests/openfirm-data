"""Jordanie : essais sur les données ouvertes officielles et les listes publiques."""
import json, re, time, urllib.parse


def sonde(R):
    P = R.Poli()
    def page(u, n=400, timeout=45):
        t = time.time()
        try:
            c, e, b = P.lire(u, timeout=timeout)
            x = b.decode("utf-8", "replace"); print("==", u[:140], c, e.get("Content-Type"), len(b), re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x))[:n]); return x
        except Exception as x:
            print("==", u[:140], type(x).__name__, str(x)[:200], round(time.time() - t, 1), "s"); return ""
    for h in ("https://opendata.gov.jo", "https://www.opendata.gov.jo", "https://data.gov.jo", "https://portal.jordan.gov.jo"):
        try:
            import urllib.request
            with urllib.request.urlopen(urllib.request.Request(h + "/robots.txt", headers=R.UA), timeout=40) as r:
                print("robots", h, r.status, r.read(1500).decode("utf8", "replace"))
        except Exception as x:
            print("robots", h, type(x).__name__, str(x)[:200])
    for u in ("https://www.opendata.gov.jo/api/3/action/package_search?q=134&rows=100", "https://opendata.gov.jo/api/3/action/package_search?q=companies&rows=100"):
        x = page(u, 200)
        try:
            for k in json.loads(x)["result"]["results"]:
                print(k["name"], "|", k.get("title"), "|", k.get("license_title"), "|", [(r.get("name"), r.get("format"), r.get("size"), r.get("url")) for r in k["resources"]][:6])
        except Exception as e:
            print("json", type(e).__name__)
    for u in ("https://www.ccd.gov.jo/", "https://portal.ccd.gov.jo/", "https://www.aci.org.jo/", "https://www.ammanchamber.org.jo/", "https://www.jocc.org.jo/", "https://www.jea.org.jo/", "https://www.mit.gov.jo/", "https://www.jpc.gov.jo/", "https://www.gtd.gov.jo/", "https://www.joneps.gov.jo/", "https://www.mota.gov.jo/", "https://www.jsc.gov.jo/", "https://www.ase.com.jo/en", "https://www.jfda.jo/", "https://trc.gov.jo/", "https://intaj.net/", "https://www.jcca.org.jo/", "https://www.sdc.com.jo/", "https://www.jedco.gov.jo/", "https://istd.gov.jo/", "https://www.ssc.gov.jo/", "https://www.customs.gov.jo/", "https://jic.gov.jo/", "https://moin.gov.jo/"):
        x = page(u, 200)
        L = sorted({(urllib.parse.urljoin(u, a)[:150], re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", b)).strip()[:60]) for a, b in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', x)})
        for q in [q for q in L if re.search(r"(?i)compan|director|member|شرك|دليل|أعضاء|اعضاء|مرخص|licen|classif|مصنف", " ".join(q))][:15]:
            print("   ", q)

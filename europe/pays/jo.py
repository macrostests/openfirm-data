"""Jordanie : essais sur les données ouvertes officielles et les listes publiques."""
import io, json, re, time, urllib.parse


def sonde(R):
    P = R.Poli()
    def page(u, n=300, timeout=45, motif=None, k=25):
        t = time.time()
        try:
            c, e, b = P.lire(u, timeout=timeout)
            x = b.decode("utf-8", "replace"); print("==", u[:160], c, e.get("Content-Type"), len(b), re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x))[:n])
        except Exception as x:
            print("==", u[:160], type(x).__name__, str(x)[:200], round(time.time() - t, 1), "s"); return ""
        if motif:
            L = sorted({(urllib.parse.unquote(urllib.parse.urljoin(u, a))[:200], re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", z)).strip()[:80]) for a, z in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', x)})
            for q in [q for q in L if re.search(motif, " ".join(q))][:k]:
                print("   ", q)
        return x
    F = r"(?i)\.pdf|\.xlsx?|\.csv|جداول|كشوف|غرف"
    page("https://iec.jo/ar/%D8%AC%D8%AF%D8%A7%D9%88%D9%84-%D8%A7%D9%84%D9%86%D8%A7%D8%AE%D8%A8%D9%8A%D9%86-%D8%A7%D9%84%D8%A3%D9%88%D9%84%D9%8A%D8%A9-%D9%84%D8%A7%D9%86%D8%AA%D8%AE%D8%A7%D8%A8%D8%A7%D8%AA-%D8%BA%D8%B1%D9%81-%D8%A7%D9%84%D8%B5%D9%86%D8%A7%D8%B9%D8%A9-2022", 1500, motif=F, k=60)
    page("https://iec.jo/ar", 300, motif=F, k=40)
    try:
        c, e, b = P.lire("https://www.jocc.org.jo/Docs/MDEEN.pdf"); print("MDEEN", c, e.get("Content-Type"), len(b), e.get("Last-Modified"))
    except Exception as x:
        print("MDEEN", x)
    page("https://trc.gov.jo/AR/Pages/" + urllib.parse.quote("المرخص_لهم"), 1500, motif=r"(?i)\.pdf|xls|رخص")
    page("https://intaj.net/association/intaj-members", 800, motif=r"(?i)member|page=")
    page("https://www.sdc.com.jo/ar/publicShareholdingCompanies?member_cat=900&member_sub_cat=1", 800)
    for h in ("https://aseza.jo/", "https://www.aci.org.jo/", "https://aci.org.jo/AllPublications.aspx?lang=en", "https://www.zci.org.jo/", "https://ici.org.jo/", "https://jci.org.jo/", "https://www.zcc.jo/", "https://www.irbidchamber.com/", "https://www.irbidcc.com/", "https://www.jiec.com/", "https://www.jfdz.jo/", "https://www.jea.com.jo/", "https://jba.com.jo/", "https://www.cbj.gov.jo/", "https://www.jordantrade.org/", "https://www.ammancity.gov.jo/", "https://maps.ammancity.gov.jo/", "https://www.jeagate.org/officesinq", "https://jpda.jo/", "https://www.pm.gov.jo/", "https://jordan.gov.jo/", "https://petra.gov.jo/", "https://exchange.jo/"):
        page(h, 200, motif=r"(?i)compan|directory|members|شرك|أعضاء|اعضاء|منشآت|جريدة", k=8)
    for q in ("jordan companies", "jordan company", "jordan business", "opendata.gov.jo", "amman companies"):
        for u in ("https://huggingface.co/api/datasets?limit=30&search=", "https://zenodo.org/api/records?size=15&q=", "https://api.github.com/search/repositories?per_page=30&q=", "https://www.arcgis.com/sharing/rest/search?f=json&num=30&q="):
            try:
                j = json.loads(P.lire(u + urllib.parse.quote(q))[2])
                print("##", u[8:30], q, [(d.get("id") if "huggingface" in u else d.get("full_name") or d.get("title") or (d.get("metadata") or {}).get("title")) for d in (j if isinstance(j, list) else j.get("items") or j.get("results") or j.get("hits", {}).get("hits", []))])
            except Exception as x:
                print("##", u[8:30], q, type(x).__name__, str(x)[:100])

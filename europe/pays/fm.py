# Micronésie : pages officielles à examiner


def sonde(R):
    import re
    P = R.Poli()
    def page(u, motif):
        try:
            c, e, b = P.lire(u, timeout=90)
        except Exception as x:
            print("##", u, "|", type(x).__name__, str(x)[:150]); return
        t = b.decode("utf8", "replace"); print("##", u, "|", c, e.get("Content-Type"), len(b), b[:6]); k = {(h, re.sub(r"<[^>]+>|\s+", " ", x).strip()[:70]) for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S)}
        for h, x in sorted(k)[:150]:
            if re.search(motif, h + x, re.I): print("   ", h[:170], "|", x)
    page("https://mra.fm/", r"list|regist|corpor|captive|compan|insur"); page("https://mra.fm/?p=21708", r"list|compan|corpor")
    page("https://www.pacificsbdc.com/sites/default/files/pohnpei_state_investment_guide_2026.pdf", "."); page("https://dofa.gov.fm/", "business|list|vendor|tax"); page("https://gov.fm/?p=3389", "regist|list|corpor")
    page("https://www.yapstate.gov.fm/", "business|licen|list"); page("https://tuvalu.gov.tv/", "business|compan|list|regist|tender"); page("https://www.tuvalutenders.gov.tv/", "."); page("https://finance.gov.tv/", "tender|award|business|regist|list")

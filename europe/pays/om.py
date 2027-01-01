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
    try:
        c, e, b = P.lire("https://etendering.tenderboard.gov.om/product/publicDash?viewFlag=NewTenders"); t = b.decode("utf8", "replace")
        for m in re.finditer(r"function\s+(\w+)\s*\(", t):
            s = t[m.start():m.start() + 700]
            if re.search(r"(?i)compan|vendor|supplier|regis|award|report|class", s[:400]):
                print("FN", re.sub(r"\s+", " ", s)[:600])
        for m in re.finditer(r"(?is)<a\b[^>]*>(.*?)</a>", t):
            if re.search(r"(?i)javascript|onclick", m.group(0)):
                print("LIEN", re.sub(r"\s+", " ", m.group(0))[:260])
                if m.start() > len(t): break
    except Exception as x:
        print("etendering", type(x).__name__, x)
    voir(R, P, ["https://ems.madayn.om/newDir/directory.aspx", "https://opendata.madayn.om/", "https://opendata.gov.om/en", "https://opendata.gov.om/en/datasets", "https://opendata.gov.om/sitemap.xml", "https://opendata.mol.gov.om/", "https://eservices.ea.gov.om/eservices/opendata/EIA_Consultants.aspx?lng=ar",
        "https://eservices.ea.gov.om/eservices/opendata/env_investeasy.aspx?lng=ar", "https://eservices.ea.gov.om/eservices/opendata/viewdatasets.aspx?lng=ar", "https://www.ea.gov.om/ar/open-data/open-data-sets/od-sets-landing-page/", "https://www.mtcit.gov.om/suppliers-6/procurement-14/approved-items-for-suppliers-94", "https://www.mtcit.gov.om/community-1/open-data-1",
        "https://fsa.gov.om/Home/AuthorizedAndAccredited", "https://fsa.gov.om/Home/AuthorizedAndAccredited?companyType=20", "https://fsa.gov.om/Home/OpenData", "https://fsa.gov.om/Home/OpenData/OpenDataLicense", "https://mht.gov.om/open-data/mht-open-data/open-data-index/", "https://cbo.gov.om/Pages/OpenData.aspx", "https://opaz.gov.om/open-data/البيانات-المفتوحة".replace("البيانات-المفتوحة", urllib.parse.quote("البيانات-المفتوحة")),
        "https://business.gov.om/", "https://www.business.gov.om/", "https://tejarah.gov.om/en/open-data", "https://www.data.gov.om/apps/data-catalog", "https://gov.om/en/open-data", "https://sme.gov.om/", "https://jsrs.businessgateways.com/jsrs/", "https://www.mtcit.gov.om/sitemap.xml", "https://tejarah.gov.om/sitemap.xml"], n=70)
    for u in ["https://oman-sme-intel.pages.dev/", "https://raw.githubusercontent.com/imferoz/construction-companies-oman/main/README.md", "https://api.github.com/repos/imferoz/construction-companies-oman/contents/", "https://ems.madayn.om/newDir/directory.aspx", "https://eservices.ea.gov.om/eservices/opendata/env_investeasy.aspx?lng=ar", "https://eservices.ea.gov.om/eservices/opendata/EIA_Consultants.aspx?lng=ar", "https://fsa.gov.om/Home/AuthorizedAndAccredited?companyType=20"]:
        try:
            c, e, b = P.lire(u); t = b.decode("utf8", "replace"); print("@@", u, c, len(b), "tr", t.count("<tr"), "inputs", re.findall(r"""name=["']([^"']+)""", t)[:40])
            x = re.sub(r"\s+", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t)); print("   TXT", x[:1100])
            print("   FETCH", re.findall(r"""(?i)(?:fetch|url|ajax|get|post)\s*[:(]\s*["'`]([^"'`]{4,150})""", t)[:20])
        except Exception as x:
            print("@@", u, type(x).__name__, x)

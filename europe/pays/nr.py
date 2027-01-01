"""Nauru : avis de la Gazette (licences commerciales), site du gouvernement. PacLII refuse (403) : ne pas le lire, sous aucune de ses adresses."""
import re


def voir(P, u, n=700, tous=False, m=60):
    try:
        c, e, b = P.lire(u, timeout=60); t = b.decode("utf8", "replace")
        print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            return b
        x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav).*?</\1>", " ", t))); i = max(0, x.find("Skip to"))
        print("  ", x[i:i + n]); L = list(dict.fromkeys(re.findall(r'(?i)(?:href|src)="([^"#]+)"', t)))
        print("  ", len(L), "liens", [l for l in L if tous or re.search(r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|gazet|notice|publication|accommod", l)][:m])
        return t
    except Exception as x:
        print("==", u, type(x).__name__, str(x)[:200])


def sonde(R):
    P = R.Poli()
    voir(P, "https://www.nauru.gov.nr/government-information-office/government-gazette.aspx", 2500, True, 150)
    voir(P, "https://www.nauru.gov.nr/terms-of-use.aspx", 2500); voir(P, "https://www.nauru.gov.nr/government-information-office/gio-notices.aspx", 1500)
    for u in ["https://btib.gov.ck/professional-services-directory/", "https://btib.gov.ck/foreign-investment-registration/", "https://btib.gov.ck/publications/business-gazette-subscription/", "https://btib.gov.ck/business-compliance/", "https://www.fsc.gov.ck/public/content.aspx?cn=PublicNotice", "https://www.fsc.gov.ck/public/content.aspx?cn=Registry", "https://www.fsc.gov.ck/public/content.aspx?cn=TrusteeCompanies",
              "https://registry.justice.gov.ck/public/terms.aspx", "https://mtcic.gov.ki/company-registration/", "https://mtcic.gov.ki/business-name-registration/", "https://mtcic.gov.ki/business-and-companies-regulatory-division-bcrd/", "https://mtcic.gov.ki/moneylending-registration/", "https://mfed.gov.ki/node/10",
              "https://fibpalau.github.io/index.html", "https://cookislands.travel/where-to-stay", "https://cookislands.travel/it/node/1568", "https://cookislands.travel/terms-conditions", "https://cookislands-data.sprep.org/resource/1203/download/file", "https://kiribati-data.sprep.org/search/type/dataset?query=business", "https://palau-data.sprep.org/search/type/dataset?query=business", "https://tonga-data.sprep.org/search/type/dataset?query=business", "https://nauru-data.sprep.org/search/type/dataset?query=business"]:
        voir(P, u, 1300)

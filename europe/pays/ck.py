"""Îles Cook : listes officielles d'entreprises (tourisme, place financière)."""
import re


def voir(P, u, n=700, motif="", m=60):
    try:
        c, e, b = P.lire(u, timeout=60); t = b.decode("utf8", "replace")
        print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            return b
        x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav|svg).*?</\1>", " ", t)))
        print("  ", x[:n]); L = list(dict.fromkeys(re.findall(r'(?i)(?:href)="([^"#]+)"', t)))
        print("  ", len(L), "liens", [l for l in L if re.search(motif or r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|gazet|notice|publication|accommod", l)][:m])
        return t
    except Exception as x:
        print("==", u, type(x).__name__, str(x)[:200])


def sonde(R):
    P = R.Poli(); t = voir(P, "https://cookislands.travel/where-to-stay", 200, r"supplier|page=|term|privacy|copyright|disclaimer|things|water|land|dining|service|shop", 120)
    i = t.find("/supplier/"); print(t[i - 2500:i + 1500])
    for u in ["/on-water", "/on-land", "/dining-nightlife", "/local-services", "/markets-shopping", "/things-to-do", "/where-to-stay?page=1", "/privacy-policy"]:
        t = voir(P, "https://cookislands.travel" + u, 300, r"page=") or ""; print("   suppliers", len(set(re.findall(r"/supplier/[\w-]+", t))))
    for cn in ["Banks", "Insurers", "MoneyChanging", "Money-Changing", "TrusteeCompanies"]:
        voir(P, "https://www.fsc.gov.ck/public/content.aspx?cn=" + cn, 900, r"cn=")
    for u in ["https://mfed.gov.ki/publications", "https://www.palaugov.pw/foreign-investment-board/", "https://www.palaugov.pw/executive-branch/ministries/finance/", "https://pristineparadisepalau.com/pandemic-safety-certification", "https://www.pristineparadisepalau.com/palau-visitors-authority", "https://www.ropfic.org/", "https://www.reservebank.to/", "https://www.finance.gov.to/", "https://www.tongaholiday.com/", "https://tourism.gov.to/", "https://www.mted.gov.to/", "https://mted.gov.to/", "https://www.visitkiribati.travel/", "https://www.kiribatitourism.gov.ki/", "https://www.cookislands.gov.ck/", "https://www.mfem.gov.ck/", "https://procurement.gov.ck/", "https://tonga.tradeportal.org/", "https://businessregistries.gov.to/?p=268"]:
        voir(P, u, 900, r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|gazet|notice|publication|accommod|stay|award|tender|procure|operator|contract")
    t = voir(P, "https://mfed.gov.ki/", 0, r"(?i)procure|cpu|licen|award") or ""
    t = voir(P, "https://mtcic.gov.ki/moneylending-registration/", 0) or ""; print("   lignes", t.count("<tr"))

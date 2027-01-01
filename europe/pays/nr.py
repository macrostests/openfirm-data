"""Nauru : avis de la Gazette (licences commerciales)."""
import re


def sonde(R):
    P = R.Poli(); H = ["www.paclii.org", "paclii.org", "rms.paclii.org", "pacliirms.paclii.org", "pacliirms.austlii.edu.au"]
    for h in H:
        try:
            c, e, b = P.lire(f"https://{h}/robots.txt"); print(h, c, len(b), b[:1800].decode("utf8", "replace"))
        except Exception as x:
            print(h, type(x).__name__, x)
    U = []
    for h in H:
        U += [f"https://{h}/paclii/copyright.html", f"https://{h}/nr/other/NRGovGaz/", f"https://{h}/nr/other/NRGovGaz/2024/", f"https://{h}/nr/other/NRGovGaz/2024/77.pdf"]
    U += ["https://www.revenue.gov.to/", "https://businessregistries.gov.to/?p=250", "https://registry.justice.gov.ck/corp/index.aspx", "https://www.palauregistries.pw/", "http://ronlaw.gov.nr/", "https://www.nauru.gov.nr/", "https://www.naurugov.nr/", "https://www.palaugov.pw/executive-branch/ministries/finance/brt/", "https://mfed.gov.ki/", "https://www.mtcic.gov.ki/", "https://btib.gov.ck/", "https://www.cookislandsfsc.org/", "https://www.fsc.gov.ck/", "https://www.tongachamber.org/", "https://www.palauchamber.org/", "https://www.cookislandschamber.co.ck/", "https://cookislands.travel/", "https://pacificdata.org/data/api/3/action/package_search?q=business+register&rows=30"]
    for u in U:
        try:
            c, e, b = P.lire(u, timeout=60); t = b.decode("utf8", "replace")
            print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
            if b[:4] == b"%PDF":
                continue
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", t)))
            print("  ", x[:900 if "copyright" not in u else 4000])
            L = list(dict.fromkeys(re.findall(r'(?i)href="([^"#]+)"', t))); print("  ", len(L), "liens", [l for l in L if re.search(r"(?i)pdf|xls|csv|regist|licen|list|compan|business|member|director|gazet|notice|tax|20\d\d", l)][:45])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:200])

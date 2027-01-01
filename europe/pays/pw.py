"""Palaos : listes officielles (office du tourisme, commission des institutions financières)."""
import re


def voir(P, u, n=700, motif="", m=60):
    try:
        c, e, b = P.lire(u, timeout=90); t = b.decode("utf8", "replace")
        print("==", u, c, len(b), e.get("Content-Type"), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            return b
        x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav|svg).*?</\1>", " ", t)))
        print("  ", x[-n:] if n < 0 else x[:n]); L = list(dict.fromkeys(re.findall(r'(?i)(?:href)="([^"#]+)"', t)))
        print("  ", len(L), "liens", [l for l in L if re.search(motif or r"(?i)\.pdf|xls|csv|docx|regist|licen|compan|member|director|notice|publication|term", l)][:m])
        return t
    except Exception as x:
        print("==", u, type(x).__name__, str(x)[:200])


def sonde(R):
    P = R.Poli(); B = "https://pristineparadisepalau.com"; voir(P, B + "/website-terms-use/", 9000, "zzz")
    t = P.lire(B + "/directory/")[2].decode("utf8", "replace"); i = t.find("7-Eat"); print(t[i - 1500:i + 1500])
    for u in ["https://mfed.gov.ki/node/129", "https://mfed.gov.ki/node/139"]:
        voir(P, u, -2500, r"files/.*\.(pdf|xls|doc)")

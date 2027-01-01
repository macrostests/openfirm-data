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
    import subprocess
    P = R.Poli(); t = P.lire("https://pristineparadisepalau.com/website-terms-use/")[2].decode("utf8", "replace")
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|header|nav|svg).*?</\1>", " ", t)))
    for k in range(0, min(len(x), 12000), 1000):
        print(x[k:k + 1000])
    for u in ["https://mfed.gov.ki/sites/default/files/2025-07/Annual%20procurement%20report%202024%20signed%20ver6.pdf", "https://mfed.gov.ki/sites/default/files/2025-06/2023%20Government%20procurement%20report.pdf"]:
        c, e, b = P.lire(u); open("/tmp/x.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        L = [l for l in t.split("\n") if re.search(r"(?i)\b(ltd|limited|company|supplier|contractor|awarded|bidder|enterprise|construction)\b", l)]; print(u[-40:], c, len(b), len(t), t.count("\f"), len(L)); print("\n".join(re.sub(r"\s{3,}", "   ", l)[:170] for l in L[::max(1, len(L) // 30)]))

"""Kiribati : rapports annuels des marchés publics (Ministry of Finance)."""
import re


def sonde(R):
    import subprocess
    P = R.Poli()
    for u in ["https://mfed.gov.ki/sites/default/files/2025-07/Annual%20procurement%20report%202024%20signed%20ver6.pdf", "https://mfed.gov.ki/sites/default/files/2025-06/2023%20Government%20procurement%20report.pdf"]:
        c, e, b = P.lire(u); open("/tmp/x.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        L = [l for l in t.split("\n") if re.search(r"(?i)\b(ltd|limited|supplier|contractor|awarded|bidder|enterprise)\b", l)]; print(u[-40:], c, len(b), len(t), t.count("\f"), len(L)); print("\n".join(re.sub(r"\s{3,}", "   ", l)[:150] for l in L[::max(1, len(L) // 25)]))

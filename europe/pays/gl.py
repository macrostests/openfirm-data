"""Groenland : essais de sources."""
import io, json, re


def sonde(R):
    P = R.Poli()
    U = ["https://aka.gl/en/erhverv/new-business/company-search-tool", "https://aka.gl/da/erhverv/ny-virksomhed", "https://aka.gl/da/erhverv/arbejdsgiverregistret", "https://sulisitsisut.gl/medlemskab/", "https://sulisitsisut.gl/for-medlemmer/", "https://sulisitsisut.gl/medlemmer/", "https://portal.govmin.gl/", "https://data.geus.dk/geonetwork/srv/api/records/00fcb7fa-757c-4b76-9cdd-6b42f64c1d24", "https://data.geus.dk/geonetwork/srv/api/records/f1e7c731-6f3b-4415-b2b1-b08e0e5b7876",
         "https://govmin.gl/", "https://www.businessingreenland.gl/", "https://www.visitgreenland.com/providers/", "https://traveltrade.visitgreenland.com/list-of-dmos-in-greenland/", "https://naalakkersuisut.gl/-/media/departementer/fiskeri_fangst/tac/da/fordeling-havgende-kvoter-2026-da.pdf", "https://bank.stat.gl/api/v1/da/Greenland/ES"]
    for u in U:
        try:
            k, en, b = P.lire(u, timeout=60); print("==", k, len(b), en.get("Content-Type"), u)
            if b[:4] == b"%PDF":
                open("/tmp/q.pdf", "wb").write(b); import subprocess; t = subprocess.run(["pdftotext", "-layout", "/tmp/q.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); print(t[:3500]); continue
            t = b.decode("utf-8", "replace"); print("   liens", sorted({x for x in re.findall(r'(?:href|src|action)="([^"]+)"', t) if re.search(r"(?i)cvr|search|soeg|s.g|regist|licen|list|medlem|member|provider|xls|csv|compan|map|wms|wfs|directory|virksomhed", x) and not re.search(r"\.(?:css|png|jpe?g|svg|webp)|linkedin", x)})[:30])
            print("   ", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:900 if "geus" not in u else 2500])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:120])

"""Groenland : essais de sources."""
import io, json, re


def sonde(R):
    P = R.Poli()
    import subprocess
    for u in ("https://data.geus.dk/geonetwork/srv/api/records/00fcb7fa-757c-4b76-9cdd-6b42f64c1d24/formatters/xml?approved=true", "https://traveltrade.visitgreenland.com/provider-search/", "https://sulisitsisut.gl/en/members/", "https://sulisitsisut.gl/wp-json/wp/v2/types", "https://www.businessingreenland.gl/da/turismelicens", "https://www.businessingreenland.gl/da",
              "https://aka.gl/da/erhverv/ny-virksomhed/find-virksomhed", "https://naalakkersuisut.gl/-/media/departementer/fiskeri_fangst/tac/da/fordeling-havgende-kvoter-2025_da.pdf", "https://naalakkersuisut.gl/-/media/departementer/fiskeri_fangst/tac/da/2023-oversigt-over-fordeling-af-havgende-kvoter-2023-dkdocx.pdf", "https://govmin.gl/supplier-platform/", "https://sulinal.nanoq.gl/"):
        try:
            k, en, b = P.lire(u, entetes={"Accept": "application/xml"} if "geus" in u else None, timeout=60); print("==", k, len(b), en.get("Content-Type"), u)
            if b[:4] == b"%PDF":
                open("/tmp/q.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/q.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); print(len(t), t[:2500]); continue
            t = b.decode("utf-8", "replace")
            if "json" in (en.get("Content-Type") or ""): print(list(json.loads(t))[:60]); continue
            print("   liens", sorted({x for x in re.findall(r'(?:href|src|action|data-[a-z-]+)="([^"]+)"', t) if re.search(r"(?i)cvr|licen|liste|medlem|member|provider|xls|csv|api|wfs|supplier|directory", x) and len(x) < 250 and not re.search(r"\.(?:css|png|jpe?g|svg|webp)|linkedin|gstatic", x)})[:30])
            print("   ", re.findall(r"https?://[^\s<>\"']*(?:wfs|ows|mapserver|download)[^\s<>\"']*", t)[:10], "CVR à 8 chiffres", len(set(re.findall(r"(?<!\d)\d{8}(?!\d)", t))))
            print("   ", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[600:2300])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:120])

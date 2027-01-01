"""Groenland : essais de sources."""
import io, json, re


def sonde(R):
    P = R.Poli()
    for u in ("https://www.businessingreenland.gl/da/turismelicens/turismelicens-og-dispensationer", "https://www.businessingreenland.gl/da/eksport-af-is-og-vand/tildelte-licenser", "https://traveltrade.visitgreenland.com/provider-search/", "https://sulisitsisut.gl/en/members/", "https://traveltrade.visitgreenland.com/providers/air-greenland/", "https://naalakkersuisut.gl/-/media/departementer/fiskeri_fangst/tac/da/fordeling-havgende-kvoter-2025_da.pdf"):
        try:
            k, en, b = P.lire(u, timeout=60); print("==", k, len(b), en.get("Content-Type"), u)
            if b[:4] == b"%PDF":
                try:
                    import pypdf; t = "\n".join(p.extract_text() for p in pypdf.PdfReader(io.BytesIO(b)).pages); print(len(t)); [print(t[a:a + 1000]) for a in range(0, 3000, 1000)]
                except ImportError:
                    print("pas de lecteur PDF")
                continue
            t = b.decode("utf-8", "replace"); print("tables", t.count("<table"), "lignes", t.count("<tr"), "fiches", len(set(re.findall(r"/providers/([a-z0-9-]+)/", t))), "ApS", len(re.findall(r"(?i)\b(?:aps|a/s|i/s|ivs)\b", t)), "fichiers", sorted(set(re.findall(r"https?://[^\"'\\\\ <>]+\.(?:pdf|xlsx?|csv)", t)))[:12], "dispositions", re.findall(r"(?i)(?:terms|privacy|copyright)[^<\"]{0,80}", t)[:4])
            x = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t)); j = max(x.rfind("Læs op"), 0) or (x.find("Explore All") if "provider-search" in u else x.find("Overview") if "members" in u else 0); [print("  ", x[j:j + 3300][a:a + 1100]) for a in (0, 1100, 2200)]
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:120])

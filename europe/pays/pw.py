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
    import json, sys, os, subprocess
    P = R.Poli(); B = "https://pristineparadisepalau.com"
    t = voir(P, B + "/directory/", 800, r"directory|term|privacy", 80) or ""
    for m in list(re.finditer(r"facetwp|FWP_JSON|total_rows", t))[:3]:
        print("FWP", t[max(0, m.start() - 100):m.start() + 500])
    i = t.find("fwpl-result"); print(t[i - 200:i + 2500])
    for p in ("/wp-json/", "/wp-json/wp/v2/types", "/wp-json/wp/v2/directory?per_page=5", "/wp-sitemap.xml", "/sitemap_index.xml"):
        try:
            c, e, b = P.lire(B + p); x = b.decode("utf8", "replace"); print("API", p, c, len(b), e.get("X-WP-Total"), x[:1500] if "types" in p or "xml" in p or "per_page" in p else re.findall(r'"/wp/v2/[\w-]+"', x))
        except R.Refus as x:
            print("REFUS", x); break
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def pdf(b):
        open("/tmp/x.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
    for u in ["http://ropfic.org/wp-content/uploads/2025/12/Public-Notice-Corporate-Registry-Deadline-December-2025.pdf", "https://ropfic.org/central-registry/", "https://ropfic.org/wp-json/wp/v2/media?per_page=100&_fields=source_url,title"]:
        b = voir(P, u, 1500)
        if isinstance(b, bytes):
            t = pdf(b); print(len(t), t[:2500])
    voir(P, "https://www.reservebank.to/index.php/news/updated-list-of-the-licensed-foreign-exchange-dealers", 1500); voir(P, "https://www.kiribatitourism.gov.ki/stay-with-us", 1500, r"stay")
    voir(P, "https://www.procurement.gov.ck/awarded-tenders", 2500, r"ugd|award"); voir(P, "https://mfed.gov.ki/announcements", 300, r".")
    t = P.lire("https://mfed.gov.ki/")[2].decode("utf8", "replace"); print([x for x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>([^<]+)', t) if re.search(r"(?i)procure|licen|announce|tax|publication", x[1])])

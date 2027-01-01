"""Zimbabwe : listes officielles publiées (Banque de réserve, gazette, PRAZ)."""
import re, subprocess, urllib.parse


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli(); soc = r"(?i)\b(?:limited|ltd|p/l|pvt)\b"
    def liens(u, f=r"."):
        try:
            c, e, b = P.lire(u, timeout=60); t = b.decode("utf-8", "replace")
            L = [(re.sub(r"<[^>]+>|\s+", " ", x).strip()[:90], urllib.parse.urljoin(u, h)[:170]) for h, x in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t)]
            G = [l for l in dict.fromkeys(L) if re.search(f, " ".join(l))]; print("==", u, c, len(b), len(L), len(G), flush=True); return G, t
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:150], flush=True); return [], ""
    c, e, b = P.lire("https://zimlii.org/robots.txt"); print(b.decode()[:1500])
    for u in ("https://zimlii.org/terms-of-use/", "https://zimlii.org/en/terms-of-use", "https://zimlii.org/about/"):
        g, t = liens(u); x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t))); print([x[max(0, m.start() - 150):m.end() + 250] for m in re.finditer(r"(?i)licen[cs]e|copyright|bulk|scrap", x)][:5], flush=True)
    for y in (2008, 2014, 2020, 2022, 2025, 2026):
        g, t = liens(f"https://zimlii.org/gazettes/{y}", r"/akn/"); print(len(g), g[:3], [l for l in g if re.search(r"(?i)extraord|praz|suppl", l[0])][:6], re.findall(r"\?page=\d+", t)[-2:], flush=True)
        if y in (2014, 2022) and g:
            h, t = liens(g[len(g) // 2][1], r"(?i)source|pdf|download"); print(h[:6], re.findall(r'data-pdf[^ ]*="[^"]+"', t)[:3], flush=True)
    for u, f in (("https://www.praz.org.zw/downloads/", r"(?i)list|supplier|regist"), ("https://www.praz.org.zw/debarment-list/", r"(?i)pdf|list"), ("https://tradezimbabwe.com/trade-directories/", "."), ("https://www.zera.co.zw/liquid-fuels-licensees/", r"(?i)\.pdf|xls|licen"), ("https://www.zera.co.zw/lpg-licensees/", r"(?i)\.pdf|xls|licen"), ("https://www.zera.co.zw/recommended-solar-companies/", r"(?i)\.pdf|xls"), ("https://portal.mcaz.co.zw/publications-and-circulars/", r"(?i)list|licen|premis|pdf"), ("https://zilslib.co.zw/", r"(?i)gazette|praz|list"), ("https://zilslib.co.zw/?s=approved+list", r"(?i)praz|list|suppl"), ("https://www.ipec.co.zw/", r"(?i)list|regist|licen"), ("https://seczim.co.zw/", r"(?i)list|regist|licen"), ("https://www.zse.co.zw/", r"(?i)list|issuer"), ("https://www.timb.co.zw/", r"(?i)list|licen|contractor|merchant")):
        g, t = liens(u, f); print(g[:25], len(re.findall(soc, t)), flush=True)
    for u in ("https://www.zimra.co.zw/downloads?download=4519:lcensed-agents-for-2026",):
        try:
            c, e, b = P.lire(u); t = _pdf(b); L = [l for l in t.split("\n") if l.strip()]; print("==", u, c, len(b), b[:5], len(L), len(re.findall(soc, t))); print("\n".join(l[:150] for l in L[:10]), flush=True)
        except Exception as x:
            print(u, type(x).__name__, str(x)[:100])

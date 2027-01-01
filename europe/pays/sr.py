"""Suriname : listes officielles publiées de sociétés."""
import re, html, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[sr] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[sr] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[sr] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def sonde(R):
    P = R.Poli()
    for u in ("https://eitisuriname.gov.sr/", "https://www.cbvs.sr/", "https://ssb.sr/", "https://vsbsuriname.com/", "https://www.vsbstia.org/", "https://asfasuriname.com/", "https://gmd.gov.sr/", "https://www.staatsolie.com/", "https://advertentieblad.sr/", "https://gov.sr/?s=advertentieblad", "https://mas.sr/", "https://www.sris.sr/", "https://www.surinametourism.sr/", "https://belastingdienst.sr/", "https://businessdataguide.com/robots.txt"):
        c, b = lire(R, P, u)
        if c:
            l = list(dict.fromkeys(liens(u, b))); print("  ", len(l), [x for x in l if re.search(r"(?i)advert|regist|lijst|list|bedrij|compan|vergun|licen|leden|member|aannem|contract|concess|annex|bijlag", x[0] + x[1])][:40])
    for u in ("https://eitisuriname.gov.sr/wp-content/uploads/2025/12/Annexes-Part-1.pdf", "https://eitisuriname.gov.sr/wp-content/uploads/2026/01/Vertaling-Annexen-part-2A.pdf", "https://eitisuriname.gov.sr/wp-content/uploads/2019/04/appendices_SEITI_2016.pdf", "https://mas.sr/wp-content/uploads/2024/04/SA-SB-SC-vaartuigen.pdf"):
        c, q = lire(R, P, u)
        if q[:4] == b"%PDF":
            d = pdf(q); x = [p.get_text() for p in d]; nv = [len(re.findall(r"N\.\s?V\b", y)) for y in x]; print("   pages", len(x), "car.", sum(map(len, x)), "NV", sum(nv), [(i, v) for i, v in enumerate(nv) if v > 5][:40])
            for i in sorted(range(len(x)), key=lambda i: -nv[i])[:2]:
                print(f"--- p{i}\n" + x[i][:900])

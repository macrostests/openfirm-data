"""Koweït : listes officielles réunies (guide des usines de la PAI, sociétés agréées CMA et IRU)."""
import html as H, io, json, re, subprocess, sys

sans = lambda s: re.sub(r"data:[^\"')]{50,}", "data:", re.sub(r"(?s)<!--.*?-->|<(script|style)[ >].*?</\1>", " ", s or ""))
txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", sans(s)))).strip()
PAI = ["https://pai.gov.kw/documents/d/guest/dalil2023", "https://pai.gov.kw/documents/20121/42328/Industrial_Guide_2022_Part_1.pdf/9caf8f9f-1b76-f22e-8d10-a63cfeeec28e?t=1664363561488",
       "https://pai.gov.kw/documents/20121/42328/Industrial_Guide_2022_Part_2.pdf/1cf2c1e5-bab4-eb91-19f3-1b2aedf8139f?t=1664363622721"]


def pdf(b):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return [p.get_text(sort=True) for p in pymupdf.open(stream=b, filetype="pdf")]


def sonde(R):
    P = R.Poli()
    def va(u, **k):
        try:
            c, e, b = P.lire(u, timeout=300, **k); print(f"\n### {u}\nHTTP {c} {e.get('Content-Type')} {len(b)} o", flush=True); return b
        except Exception as z:
            print(f"\n### {u}\n{type(z).__name__} {str(z)[:200]}", flush=True); return b""
    for u in PAI:
        b = va(u)
        if b[:4] == b"%PDF":
            t = pdf(b); print("pages", len(t), "License No", sum(len(re.findall(r"License No", q)) for q in t), "Labor", sum(q.count("Labor") for q in t))
            i = next((i for i, q in enumerate(t) if "License No" in q), 0)
            for k in (i, i + 7, len(t) // 2, len(t) - 30):
                print(f"--- p{k}", "\n".join(l for l in t[k].split("\n") if not re.search(r"(?i)tel|mail|fax|@", l))[:2600])
    for u in ("licensed-companies", "external-audit-offices", "withdrawn-license-entities", "securities-based-crowdfunding", "232"):
        x = va("https://www.cma.gov.kw/ar/web/cma/" + u).decode("utf-8", "replace"); print(x.count("<tr"), x.count("<table"))
        for r in [re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r) for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", sans(x))][:6]:
            print([txt(c)[:70] for c in r])
        i = x.find('id="content"'); print(txt(x[i:])[:1200]); print(re.findall(r'href="([^"]+(?:pdf|xls|documents)[^"]*)"', x)[:10])
    x = H.unescape(sans(va("https://www.iru.gov.kw/CertifiedEntities").decode("utf-8", "replace"))); i = x.find("ترخيص المزاولة"); print("IRU", x.count("ترخيص قائم"), x.count("ترخيص منتهي"), x.count("<h4"), re.sub(r"\s+", " ", x[i - 2500:i + 2500])); print([txt(h) for h in re.findall(r"(?s)<h[1-3][^>]*>(.*?)</h[1-3]>", x)][:30], [txt(h)[:60] for h in re.findall(r'(?s)<a[^>]+href="#[^"]*"[^>]*>(.*?)</a>', x)][:60])
    for u in ("https://www.unioninvest.org/ar/about-us/our-members/", "https://www.unioninvest.org/ar/resources/company/"):
        x = va(u).decode("utf-8", "replace"); i = x.find("<h1"); print(txt(x[i:])[:2500])
    try:
        import tempfile, os
        R.r2().download_file("openfirm-site", "_state/europe/kw/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base actuelle", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    except Exception as z:
        print("base", z)

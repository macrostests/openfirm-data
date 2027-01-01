"""Jamaïque : base partielle réunie à partir de listes officielles publiées (le registre de la Companies Office n'est pas lu)."""
import re, html, json, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[jm] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[jm] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[jm] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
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
    P = R.Poli(); W = "https://www.mof.gov.jm/wp-content/uploads/"
    c, b = lire(R, P, "https://data.gov.jm/data.json")
    try:
        for d in json.loads(b)["dataset"]:
            print("  jeu", d.get("title"), "|", d.get("license"), "|", d.get("modified"), "|", [(x.get("format"), x.get("downloadURL") or x.get("accessURL")) for x in d.get("distribution", [])][:3], flush=True)
    except Exception as x:
        print("  json", type(x).__name__, b[:200])
    c, b = lire(R, P, "https://data.gov.jm/dataset/quarterly-contracts-awards"); print([l for l in liens("https://data.gov.jm/", b) if re.search(r"resource|files|licen", l[0])][:60])
    for u in (W + "2012-Discretionary-Waivers-et-al-for-the-period-May.pdf", W + "2013-GOJ_Legal_Contractural_Waivers_for_the_period_June1-June30_2013.pdf", W + "taxpayers-approved-for-write-off-dec2010.pdf", "https://dobusinessjamaica.com/wp-content/uploads/2022/01/ExporterDirectory2022.pdf",
              "https://jca.gov.jm/wp-content/uploads/2025/11/approved-list-of-customs-brokers-2024-2025.x61397.pdf", "https://sma.gov.jm/wp-content/uploads/2018/06/ListLicensedSpectrumUsersMay312009.pdf", "https://moh.gov.jm/wp-content/uploads/2015/12/Ven-List-2015.pdf"):
        c, b = lire(R, P, u)
        if b[:4] == b"%PDF":
            d = pdf(b); print("  pages", len(d), "car.", sum(len(p.get_text()) for p in d)); print(d[min(2, len(d) - 1)].get_text("text", sort=True)[:900])
    for u in ("https://www.mof.gov.jm/wp-json/wp/v2/media?search=waivers&per_page=100&_fields=source_url", "https://jca.gov.jm/wp-json/wp/v2/media?search=list&per_page=100&_fields=source_url", "https://boj.org.jm/?p=30705"):
        c, b = lire(R, P, u); print(b[:6000] if "json" in u else len(re.findall(rb"<tr", b)))
    u = "https://www.gojep.gov.jm/epps/ncc/report/registration.do?T01_ps=100&d-16498-p=1"; c, b = lire(R, P, u); print(re.findall(r"[\d,]+\s+results in total", re.sub(r"<[^>]+>", " ", b.decode("utf8", "replace"))))
    c, b = lire(R, P, "https://www.gojep.gov.jm/epps/home.do"); print([l for l in liens("https://www.gojep.gov.jm/epps/", b)][:80])

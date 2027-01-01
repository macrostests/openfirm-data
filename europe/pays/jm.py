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


D = "https://data.gov.jm/sites/default/files/resources/"
G = "https://www.gojep.gov.jm/epps/"


def sonde(R):
    import io
    P = R.Poli(); texte = lambda b: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))).strip()
    c, b = lire(R, P, "https://data.gov.jm/data.json"); J = json.loads(b)["dataset"]
    for d in J:
        if re.search("Contracts|KSAC|Quarr", d["title"]):
            for x in d["distribution"]:
                u = x.get("downloadURL"); c, b = lire(R, P, u)
                if u.endswith(".csv") and c == 200:
                    try:
                        t = R.pd.read_csv(io.BytesIO(b), dtype=str, encoding="latin-1", on_bad_lines="skip"); print(len(t), {k: int(t[k].nunique()) for k in t.columns}); print(t.head(3).to_dict("records"))
                    except Exception as e:
                        print(type(e).__name__, b[:300])
                elif b[:4] == b"%PDF":
                    p = pdf(b); print(len(p), p[0].get_text("text", sort=True)[:700])
    for u in ("reports/prepareEoListingReport.do", "viewCaNotices.do", "ncc/listNccCategoryApprovedSuppliers.do?categoryType=gs", "ncc/listNccCategoryApprovedSuppliers.do?categoryType=w5", "reports/viewBiReports.do", "viewInfo.do?section=statistics"):
        c, b = lire(R, P, G + u); x = b.decode("utf8", "replace"); print(texte(b)[:1500]); print(re.findall(r"[\d,]+\s+results in total", texte(b)))
        print("  form", re.findall(r"<form[^>]+>", x)[:4], "champs", re.findall(r"<(?:input|select)[^>]+name=.([^ \"']+)", x)[:40]); print("  liens", [l for l in liens(G, b) if re.search(r"(?i)report|export|ca.?notice|supplier|d-\d+|listing|eo", l[0])][:50])
    for u in ("https://www.mof.gov.jm/wp-json/wp/v2/media?search=%s&per_page=100&page=%d&_fields=source_url" % (q, n) for q, n in (("waivers", 2), ("waivers", 3), ("contract", 1), ("list", 1))):
        c, b = lire(R, P, u); print([v["source_url"].split("/")[-1] for v in json.loads(b)] if c == 200 else b[:200])
    for u in ("https://our.org.jm/wp-content/uploads/2024/09/Telecommunications-Licensees-updated-2025-April.pdf", "https://www.miic.gov.jm/sites/default/files/List_of_Authorized_Licensees_Registrants.pdf", "https://www.mot.gov.jm/sites/default/files/2026-07/APPROVED%20TRAVEL%20AGENCY%20LIST_Updated%20July%2013%2C%202026_0.pdf",
              "https://www.mlss.gov.jm/wp-content/uploads/2026/09/EAUs-Approved-Agencies-for-Local-Job-Placement-September-2026.pdf", "https://nepa.gov.jm/sites/default/files/2026-05/Board_Decision_19_May_2026.pdf", "https://jca.gov.jm/wp-content/uploads/2026/10/Gazette-Customs-Broker-List-2026-27.pdf"):
        c, b = lire(R, P, u)
        if b[:4] == b"%PDF":
            d = pdf(b); print("  pages", len(d), "car.", sum(len(p.get_text()) for p in d)); print(re.sub(r" {3,}", "  | ", d[0].get_text("text", sort=True))[:600])
    c, b = lire(R, P, "https://nepa.gov.jm/"); print([l for l in liens("https://nepa.gov.jm/", b) if re.search("(?i)decision|permit|licen|applic", l[0] + l[1])][:25])

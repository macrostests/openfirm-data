"""Afghanistan : sources officielles (registre, licences, listes ministérielles)."""
import json, re, urllib.parse


def _txt(b):
    import html
    t = b.decode("utf-8", "replace")
    t = re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", t)
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def _voir(P, R, u, motif=None, n=400, liens=40):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=3000000)
    except R.Refus as x:
        print("REFUS", u, x); return b""
    except Exception as x:
        print("ERREUR", u, type(x).__name__, str(x)[:150]); return b""
    print("==", c, len(b), e.get("Content-Type"), u)
    if "html" in (e.get("Content-Type") or ""):
        print("   ", _txt(b)[:n])
        h = b.decode("utf-8", "replace")
        for m in re.findall(r"(?s)<form.*?</form>", h)[:4]:
            print("   FORM", re.findall(r"(?:action|method|name)=[\"']([^\"']*)", m)[:20])
        if motif:
            L = []
            for a, t in re.findall(r"(?s)<a [^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", h):
                t = re.sub(r"<[^>]+>", " ", t).strip()
                if re.search(motif, a + " " + t, re.I) and a not in [x[0] for x in L]:
                    L.append((a, t[:90]))
            for x in L[:liens]:
                print("   ", *x)
    return b


def _pdf(R, P, u):
    import subprocess
    c, e, b = P.lire(u, timeout=180); f = "/tmp/af_" + re.sub(r"\W", "", u)[-40:] + ".pdf"; open(f, "wb").write(b)
    t = subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True).stdout.decode("utf-8", "replace")
    print("PDF", c, len(b), len(t), u); return t


def sonde(R):
    import shutil
    P = R.Poli(); print("pdftotext", shutil.which("pdftotext"))
    B = "https://afghanistan.revenuedev.org/"
    try:
        t = P.lire(B + "main.df279da6851e795a.js")[2].decode("utf-8", "replace")
        for k in ('"api/owners', '"api/licenses', '"api/data-export', '"api/map/geojson', "terms", "apiUrl", "environment"):
            for m in list(re.finditer(re.escape(k), t))[:7]:
                print("JS", k, "|", t[max(0, m.start() - 130):m.end() + 170].replace("\n", " "))
    except Exception as x:
        print("JS", x)
    for u in ("https://atra.gov.af/main-SEKJKOHO.js",):
        try:
            t = P.lire(u)[2].decode("utf-8", "replace"); print("ATRA", len(t), sorted(set(re.findall(r"https?://[^\"'` )]{6,90}|[\"'`]/?(?:api|data|static|assets|license|en|ps)/[/\w.-]{2,80}", t)))[:150])
            for m in list(re.finditer(r"(?i)licen[cs]e(?:e|d|s)", t))[:25]:
                print("   ", t[max(0, m.start() - 60):m.end() + 60].replace("\n", " "))
        except Exception as x:
            print("ATRA", x)
    _voir(P, R, "https://ard.gov.af/", ".", 200, 120)
    _voir(P, R, "https://eiti.org/terms-use", None, 2500)
    _voir(P, R, "https://eiti.org/countries/afghanistan", r"pdf|xls|open|annex|append", 300, 80)
    E = "https://api.eiti.org/sites/default/files/attachments/"
    for u in (E + "appendix_final_for_addendum_2020_13.pdf", E + "2014-2015_afghanistan_eiti_report_appendices.pdf", E + "7th_aeiti_report_1397-1398.pdf", E + "aeitireport1395-1396_2015-2017.pdf", E + "6th_aeiti_addendum_report_20200515.pdf",
              E.replace("api.", "") + "5threconciliationfinalreport_1393-1394_2105201744057225553325325.pdf"):
        try:
            t = _pdf(R, P, u); print("   pages", t.count("\f"), "LTD/Company", len(re.findall(r"(?i)\b(?:ltd|limited|compan(?:y|ies)|co\.)", t)), "TIN", len(re.findall(r"\b\d{10}\b", t)))
            G = t.split("\f"); N = sorted(range(len(G)), key=lambda k: -len(re.findall(r"(?i)compan|ltd|\b\d{10}\b", G[k])))[:6]
            print("   pages riches", [(k + 1, len(re.findall(r"(?i)compan|ltd|\b\d{10}\b", G[k]))) for k in N])
            for k in N[:2]:
                print("\n".join(x[:190] for x in G[k].splitlines() if x.strip())[:1800])
        except Exception as x:
            print("PDF", u, type(x).__name__, x)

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
    import io, subprocess, sys
    c, e, b = P.lire(u, timeout=180)
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as d:
        G = [x.extract_text() or "" for x in d.pages]
    print("PDF", c, len(b), len(G), u); return G


def sonde(R):
    P = R.Poli(); B = "https://afghanistan.revenuedev.org/"
    try:
        t = P.lire(B + "main.df279da6851e795a.js")[2].decode("utf-8", "replace")
        for k in ("apihost", "getCurrectWSId()", "getCountryCode()", "current_ws", '"api/countries', "isSubdomain", '"AFG"', '"AF"'):
            for m in list(re.finditer(re.escape(k), t))[:3]:
                print("JS", k, "|", t[max(0, m.start() - 150):m.end() + 250].replace("\n", " "))
    except Exception as x:
        print("JS", x)
    for u in ("https://ngo.gov.af/en/", "https://ngo.gov.af/", "https://ngo.gov.af/publication/Home/National_ngos/2200"):
        _voir(P, R, u, ".", 800, 90)
    E = "https://api.eiti.org/sites/default/files/attachments/"
    for u in (E + "appendix_final_for_addendum_2020_13.pdf", E + "2014-2015_afghanistan_eiti_report_appendices.pdf", E + "7th_aeiti_report_1397-1398.pdf", E + "aeitireport1395-1396_2015-2017.pdf", E + "6th_aeiti_addendum_report_20200515.pdf",
              E.replace("api.", "") + "5threconciliationfinalreport_1393-1394_2105201744057225553325325.pdf"):
        try:
            G = _pdf(R, P, u); n = lambda g: len(re.findall(r"(?i)compan|ltd|\b\d{10}\b", g)); print("   TIN", len(set(re.findall(r"\b[19]\d{9}\b", " ".join(G)))))
            N = sorted(range(len(G)), key=lambda k: -n(G[k]))[:25]; print("   pages riches", [(k + 1, n(G[k])) for k in N])
            for k in N[:3]:
                print("--- page", k + 1); print(G[k][:900])
        except Exception as x:
            print("PDF", u, type(x).__name__, x)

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
    t = P.lire(B + "main.df279da6851e795a.js")[2].decode("utf-8", "replace")
    i = t.index('code:"AF",city:"Kabul"'); print("ENV", t[i - 40:i + 1500]); H = re.search(r'apihost:"([^"]*)"', t[i - 100:i + 3000]); H = H.group(1) if H else ""; print("HOTE", repr(H))
    for k in ("data.privacy", "ata privacy", "erms of", "path:\"owner", "path:\"license", "canActivate"):
        for m in list(re.finditer(re.escape(k), t))[:4]:
            print("JS", k, "|", t[max(0, m.start() - 150):m.end() + 200].replace("\n", " "))
    def forme(x, n=0):
        if isinstance(x, dict):
            return {k: forme(v, n + 1) for k, v in list(x.items())[:60]} if n < 4 else "{}"
        return [len(x)] + [forme(v, n + 1) for v in x[:1]] if isinstance(x, list) else R.masque(x)
    H = H if H.startswith("http") else B.rstrip("/") + H
    for u in ("/api/api/countries/AF", "/api/countries/AF", "/api/owners/AF/ws/-1?from=0&size=2", "/api/licenses/AF/active/ws/-1", "/api/licenses/AF/ws/-1?from=0&size=2"):
        try:
            c, e, b = P.lire(H + u, timeout=90)
            print("API", c, len(b), e.get("Content-Type"), H + u)
            try:
                print("   ", str(forme(json.loads(b)))[:2500])
            except ValueError:
                print("   ", b[:200])
        except Exception as x:
            print("API", H + u, type(x).__name__, x)
    G = _pdf(R, P, "https://api.eiti.org/sites/default/files/attachments/2014-2015_afghanistan_eiti_report_appendices.pdf")
    for k in (79, 88, 90, 94, 111, 127, 209, 213, 216):
        print("--- page", k); print(G[k - 1][:700])
    G = _pdf(R, P, "https://api.eiti.org/sites/default/files/attachments/aeitireport1395-1396_2015-2017.pdf")
    print("TIN par page", [(k + 1, len(re.findall(r"\b[1-9]\d{9}\b", g))) for k, g in enumerate(G) if re.search(r"\b[1-9]\d{9}\b", g)])
    for k in (147, 156, 184, 193, 200):
        print("--- page", k); print(G[k - 1][:900])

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


A = "https://api.eiti.org/sites/default/files/attachments/"; A2 = "https://eiti.org/sites/default/files/attachments/"
ITIE = [A + "aeitireport1395-1396_2015-2017.pdf", A + "2014-2015_afghanistan_eiti_report_appendices.pdf", A + "7th_aeiti_report_1397-1398.pdf", A + "aeiti_4threport_en_web.pdf", A2 + "2012-2013_afghanistan_eiti_report.pdf",
        A2 + "2011-2012_afghanistan_eiti_report.pdf", A + "2008-2010_afghanistan_eiti_report.pdf", A2 + "5threconciliationfinalreport_1393-1394_2105201744057225553325325.pdf"]
MARQUE = r"(?:Compan(?:y|ies)|Co\b\.?|Ltd\b\.?|Limited|Enterprise|Corporation|Consortium|Group|LLC)"
FIN = re.compile(r"(?i)\b(?:" + MARQUE + r"|Mining|Extractions?|Construction|Trading|Industrial|Industries|Process(?:ing)?)\.?$")
SANS = re.compile(r"(?i)\b(compan(?:y|ies)|co|ltd|limited|enterprise|corporation|llc|the|and|of)\b")
BRUIT = re.compile(r"(?i)\b(names?|contractors?|companies|total|taxes|revenues?|receipts|payments?|reported|reporting|extractive companies|owner|annex|appendix|report|table|son of|not mentioned|government|ministry|each|other|all|this|these|that|which|were|was|is|are|by|from|has|have|with|not|district|provinces?|pronvince|information|contracts?|licen[cs]es?)\b")


def cle(x):
    return re.sub(r"[^A-Z0-9]", "", SANS.sub(" ", x).upper())


def lignes(G):   # tableaux des rapports : (nom, numéro fiscal, page)
    for k, g in enumerate(G):
        if re.search(r"Location of Exploitation", g) and not re.search(r"APPENDIX 9\.5", g):   # le lieu y précède le nom : mêmes contrats que l'annexe 9.5
            continue
        L = []
        for l in g.splitlines():
            l = l.strip(); m = re.match(r"(?:\d{1,3}\s+)?(\D.{3,80}?)\s+([1-9]\d{9})\b", l)
            if m:
                L.append((m.group(1), m.group(2)))
                continue
            if not re.match(r"\d", l) and not re.search(r"\d$|%$|\s[-–]$", l):   # une ligne de texte courant
                continue
            x = re.sub(r"^(?:\d{1,3}(?:-\d+)?\s+)?(?:(?:\d{1,4}[/.-]\d{1,2}[/.-]\d{1,4}|\d{4})\s+)*(?:[A-Z]{2,5}\s?\d+/\d{4}\s+)?", "", l)
            m = re.match(r"(?i)([^\d%]{3,70}?\b" + MARQUE + r")(?=\s|$)", x)
            n = m.group(1) if m else re.sub(r"(?:\s+[-–(]?[\d.,]+\)?%?|\s+[-–])+$", "", x)
            L.append((n, None))
        L = [(re.sub(r"\s+", " ", n).strip(" .,;:-–*"), t) for n, t in L]
        L = [(n, t) for n, t in L if FIN.search(n) and re.match(r"[A-Za-z]", n) and len(n.split()) <= 9 and len(cle(n)) >= 4 and not re.search(r"\d|[^\x00-\x7f]", n) and not BRUIT.search(n)]
        if len(L) >= 6:
            for n, t in L:
                yield n, t, k + 1


def assembler(R, P, dire=print):
    import collections, hashlib
    N, T, V = collections.defaultdict(collections.Counter), {}, collections.defaultdict(set)
    for u in ITIE:
        try:
            G = _pdf(R, P, u)
        except R.Refus as x:
            dire("REFUS", x); continue
        Y = list(lignes(G)); dire("   lignes", len(Y), "pages", dict(collections.Counter(p for *_, p in Y)))
        for n, t, _ in Y:
            k = cle(n); N[k][n] += 1; V[k].add(u.rsplit("/", 1)[1])
            if t:
                T.setdefault(k, t)
    par = {}
    for k, t in T.items():   # un numéro fiscal, deux orthographes : une seule société
        par.setdefault(t, []).append(k)
    for t, K in par.items():
        for k in K[1:]:
            N[K[0]].update(N.pop(k)); V[K[0]] |= V.pop(k); T.pop(k)
    d = R.pd.DataFrame([dict(k=k, nom=c.most_common(1)[0][0], x_tin=T.get(k), x_rapports=" ; ".join(sorted(V[k]))) for k, c in N.items()])
    d["numero"] = [t or "AEITI-" + hashlib.sha1(k.encode()).hexdigest()[:10] for t, k in zip(d["x_tin"], d["k"])]
    d["id"] = "af:" + d["numero"]; d["pays"] = "af"; d["statut"] = "autre"; d["individuelle"] = False; d["activite_brute"] = "Secteur extractif"
    d["forme_brute"] = d["nom"].map(lambda x: "Limited" if re.search(r"(?i)\b(ltd|limited)$", x) else None)
    d["source"] = "AEITI (Afghanistan Extractive Industries Transparency Initiative), annexes des rapports"; d["licence"] = "licence non précisée"
    return d


def sonde(R):
    P = R.Poli(); d = assembler(R, P); print(len(d), "avec numéro", d["x_tin"].notna().sum())
    R.r2().download_file("openfirm-site", "_state/europe/af/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
    print("déjà connues", d["k"].isin(set(a["nom"].fillna("").map(cle))).sum()); print(" | ".join(d.sort_values("nom")["nom"]))
    for u in ("https://data.adb.org/", "https://data.adb.org/api/3/action/package_search?q=contract+awards", "https://www.adb.org/terms-use", "https://www.adb.org/projects/tenders/country/afg/status/awarded-1576"):
        _voir(P, R, u, "contract|award|procure", 500)

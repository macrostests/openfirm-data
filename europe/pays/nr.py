"""Nauru : licences commerciales publiées chaque mois dans la Gazette (site du gouvernement). PacLII refuse (403) : ne pas le lire, sous aucune de ses adresses."""
import re


def outil():
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def texte(b):
    import subprocess
    open("/tmp/nr.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/nr.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")


G = "https://www.nauru.gov.nr/government-information-office/government-gazette/gazette-%d.aspx"


def liens(P, an):
    import html, urllib.parse
    c, e, b = P.lire(G % an, timeout=90); t = b.decode("utf8", "replace")
    return c, t, list(dict.fromkeys((urllib.parse.urljoin(G % an, html.unescape(u)), re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html.unescape(x))).strip()) for u, x in re.findall(r'(?is)<a [^>]*href="([^"#]+)"[^>]*>(.*?)</a>', t) if re.search(r"(?i)\.(pdf|docx?)|/media/", u)))


net = lambda v: re.sub(r"\s+", " ", str(v or "").replace("’", "'")).strip(" -")
cle = lambda v: re.sub(r"[\W_]", "", net(v).upper())
DISTRICTS = {cle(x): x for x in "Yaren Boe Aiwo Meneng Denigomodu Nibok Uaboe Baitsi Ewa Anetan Anabar Ijuw Anibare Buada".split()}; DISTRICTS["BAITI"] = "Baitsi"
SOC = re.compile(r"(?i)\b(limited|ltd|inc|incorporated|corporation|corp|company|co|pty|trust|authority|association|cooperative|holdings?|plc|llc|church|council|committee)\b\.?")


def lignes(b):   # tableaux d'un avis : nom, titulaire, date d'expiration, district
    import io, sys, subprocess
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    S, rejets = [], 0
    with pdfplumber.open(io.BytesIO(b)) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for l in t:
                    c = [net(x) for x in l]; k = next((i for i, x in enumerate(c) if re.fullmatch(r"\d{1,2}\s*[/.-]\s*\d{1,2}\s*[/.-]\s*\d{2,4}", x)), None)
                    if k is None or k < 2:
                        rejets += bool(re.match(r"\d+\.?$", c[0] or "")); continue
                    j = 1 if re.match(r"\d+\.?$", c[0]) else 0; q = [x for x in c[j:k]]; a, m, n = re.split(r"\s*[/.-]\s*", c[k])[::-1]
                    a = a if len(a) == 4 else "20" + a; f = f"{a}-{int(m):02d}-{int(n):02d}" if int(m) < 13 and int(n) < 32 else None
                    if q and q[0]:
                        S.append((q[0], " ".join(q[1:]).strip(), f, DISTRICTS.get(cle(c[k + 1]) if len(c) > k + 1 else "")))
    return S, rejets


def lire(R, P, annees, maxi=None, choix=None):
    import urllib.parse, collections
    outil(); C = collections.Counter(); S = []
    for an in annees:
        c, t, L = liens(P, an)
        if c != 200 or len(L) < (200 if an < 2027 else 0):
            raise RuntimeError(f"page {an} : HTTP {c}, {len(L)} liens")
        for u, nom in L[:maxi]:
            if choix and not re.search(choix, nom):
                continue
            try:
                c, e, b = P.lire(urllib.parse.quote(u, safe=":/%?=&(),'"), timeout=200)
            except R.Refus:
                raise
            except Exception as x:
                C["pannes"] += 1; continue
            C["lus"] += 1; t = texte(b) if b[:4] == b"%PDF" else ""; C["sans texte"] += len(t.strip()) < 200
            if re.search(r"(?i)business licen[cs]es? act", t) and re.search(r"(?i)item(?: no\.?)?\s+business name", t):
                C["avis"] += 1; r, q = lignes(b); C["lignes"] += len(r); C["rejets"] += q; att = len(re.findall(r"(?m)^\s*\d+\s+.*\d\d/\d\d/\d{2,4}", t)); C["attendues"] += att; S += [x + (an,) for x in r]
                print("avis", an, "lignes", len(r), "sur", att, flush=True)
    print(dict(C), flush=True); return S


def table(R, S):
    import hashlib, time
    pd = R.pd; lu = time.strftime("%Y-%m-%d"); d = pd.DataFrame(S, columns=["nom", "tit", "x_licence_fin", "ville", "an"])
    d = d[d["nom"].str.len().gt(1) & ~d["nom"].str.match(r"(?i)business name")]; d["k"] = d["nom"].map(cle); d = d[d["k"].ne("")].sort_values(["x_licence_fin", "an"], na_position="first")
    n = d.groupby("k")["x_licence_fin"].nunique(); d = d.drop_duplicates("k", keep="last").copy(); d["x_avis_annees"] = d["k"].map(n).astype("Int64").astype(str)
    soc = d["nom"].str.contains(SOC) | d["tit"].str.contains(SOC); d["individuelle"] = [False if s else (True if t and not re.search(r"(?i)\band\b|&|,|/", t) else None) for s, t in zip(soc, d["tit"])]
    d["x_titulaire"] = d["tit"].where(d["tit"].str.contains(SOC) & ~d["tit"].str.contains(r"(?i)\band\b|&|,|/"))   # seulement une société, jamais une personne
    d["numero"] = ["L-" + hashlib.sha1(k.encode()).hexdigest()[:12] for k in d["k"]]; d["id"] = "nr:" + d["numero"]; d["pays"] = "nr"; d["statut"] = ["actif" if f and f >= lu else "autre" for f in d["x_licence_fin"]]
    d["source"] = "Republic of Nauru, Government Gazette, avis de licences commerciales"; d["licence"] = "licence non précisée (publication officielle)"
    print("entreprises", len(d), "; statuts", d["statut"].value_counts().to_dict(), "; individuelle", d["individuelle"].value_counts(dropna=False).to_dict(), "; sans district", int(d["ville"].isna().sum()), "; sans date", int(d["x_licence_fin"].isna().sum()), "; titulaires sociétés", int(d["x_titulaire"].notna().sum()), "; fin max", d["x_licence_fin"].max(), "; années", d["x_licence_fin"].str[:4].value_counts().to_dict(), flush=True)
    return d[[c for c in d.columns if c in R.COLS or c.startswith("x_")]], lu


def sonde(R):
    P = R.Poli(); S = lire(R, P, (2026,), choix=r"-(35|88|116|151|199|272|304|337)-26") + lire(R, P, (2024,), choix=r" (75|77)-24"); d, lu = table(R, S)
    print(d[~d["individuelle"].eq(True)][["nom", "ville", "x_licence_fin"]].head(25).to_string(), d["nom"].str.len().describe().to_dict())


def recolte(R):
    import datetime
    P = R.Poli(); S = lire(R, P, range(2024, 2027)); d, lu = table(R, S)
    if len(d) < 300:
        raise RuntimeError("trop peu d'entreprises")
    R.ecrire("nr", R.avec_ancienne("nr", d), {"source": "Republic of Nauru, Government Gazette (nauru.gov.nr)", "licence": "licence non précisée (publication officielle)", "lu_le": lu, "registre": False, "partiel": True,
                                               "note": "titulaires de licences commerciales annoncées comme arrivant à échéance (Gazettes 2024 à 2026) ; le renouvellement n'est pas publié : statut inconnu"})

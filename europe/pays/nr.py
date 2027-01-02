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


LIBRE = re.compile(r"^(\s*)([^\W\d].*?)\s{2,}(\d{1,2}\s?[/.-]\s?\d{1,2}\s?[/.-]\s?\d{2,4})\s+([A-Za-z ]+?)\s*$")   # ligne dont le rang est écrit plus haut ou plus bas
RANG = re.compile(r"^(\s*\d{1,3}\.?\s+)(\S.*?)\s+(\d{1,2}\s?[/.-]\s?\d{1,2}\s?[/.-]\s?\d{2,4})(?:\s+(.*?))?\s*$")
HORS = re.compile(r"(?i)gazette|^\s*no\.|g\.n\.|-{4}|_{4}|^\s*-\s*\d+\s*-|notice|licen[cs]e|expir|proprietor|renew|submission|department|contact|section|dated|\$")


def lignes(t):   # tableaux sans traits : colonnes lues par leur position ; les suites de case sur la ligne suivante sont rattachées
    S, rejets, suites = [], 0, 0
    for page in t.split("\f"):
        L = page.split("\n"); T = []
        for l in L:
            m = RANG.match(l)
            if m:
                c = list(re.finditer(r"\S+(?: \S+)*", m[2])); T.append((l, m, c))
        if not T:
            continue
        pos = sorted(m.start(2) + c[1].start() for l, m, c in T if len(c) > 1); col = pos[len(pos) // 2] if pos else 999; cour = None
        noms = sorted(m.start(2) for l, m, c in T); noms = noms[len(noms) // 2]
        for l in L:
            m = RANG.match(l)
            if not m:
                m = LIBRE.match(l)
                if m and (cle(m[4]) not in DISTRICTS or abs(m.start(2) - noms) > 3):
                    rejets += 1; cour = None; continue
            if m:
                c = list(re.finditer(r"\S+(?: \S+)*", m[2])); d0 = m.start(2); cour = None
                if len(c) > 1:
                    nom, tit, dt = c[0][0], " ".join(x[0] for x in c[1:]), d0 + c[1].start()
                elif d0 + c[0].end() <= col + 3:
                    nom, tit, dt = c[0][0], "", col
                else:   # nom et titulaire collés : séparés à la position de la colonne, sinon ligne écartée
                    k = [i for i in range(len(l)) if l[i] == " " and abs(i + 1 - col) <= 1 and i > d0]
                    if not k:
                        rejets += 1; continue
                    nom, tit, dt = l[d0:k[0]], l[k[0]:m.start(3)], k[0] + 1
                a, mo, j = re.split(r"\s?[/.-]\s?", m[3])[::-1]; a = a if len(a) == 4 else "20" + a; f = f"{a}-{int(mo):02d}-{int(j):02d}" if 0 < int(mo) < 13 and 0 < int(j) < 32 and a[:3] == "202" else None
                cour = [net(nom), net(tit), f, DISTRICTS.get(cle(m[4]))]; S.append(cour); ancre = (d0, dt); continue
            if cour is None or not l.strip() or HORS.search(l):
                cour = None; continue
            c = list(re.finditer(r"\S+(?: \S+)*", l)); ok = len(c) <= 2 and all(min(abs(x.start() - ancre[0]), abs(x.start() - ancre[1])) <= 3 and len(x[0]) < 45 for x in c)
            if not ok:
                cour = None; continue
            for x in c:
                i = 0 if abs(x.start() - ancre[0]) < abs(x.start() - ancre[1]) else 1; cour[i] = net(cour[i] + " " + x[0]); suites += 1
    return [tuple(x) for x in S if x[0]], rejets, suites


def lire(R, P, annees, maxi=None, choix=None):
    import urllib.parse, collections, time
    outil(); C = collections.Counter(); S = []
    for an in annees:
        c, t, L = liens(P, an)
        if c != 200 and an == max(annees) > 2026:   # page de l'année nouvelle pas encore ouverte
            continue
        if c != 200 or len(L) < (200 if an < time.gmtime().tm_year else 0):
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
                C["avis"] += 1; r, q, v = lignes(t); C["suites"] += v; C["lignes"] += len(r); C["rejets"] += q; att = len(re.findall(r"\d{1,2}\s?[/.-]\s?\d{1,2}\s?[/.-]\s?20\d\d", t)); C["attendues"] += att; S += [x + (an,) for x in r]
                print("avis", an, "lignes", len(r), "sur", att, flush=True)
    print(dict(C), flush=True); return S


def table(R, S):
    import hashlib, time
    pd = R.pd; lu = time.strftime("%Y-%m-%d"); d = pd.DataFrame(S, columns=["nom", "tit", "x_licence_fin", "ville", "an"])
    d = d[d["nom"].str.len().gt(1) & ~d["nom"].str.match(r"(?i)business name")]; d["k"] = d["nom"].map(cle); d = d[d["k"].ne("")].sort_values(["x_licence_fin", "an"], na_position="first")
    n = d.groupby("k")["x_licence_fin"].nunique(); d = d.drop_duplicates("k", keep="last").copy(); d["x_avis_annees"] = d["k"].map(n).astype("Int64").astype(str)
    soc = d["nom"].str.contains(SOC) | d["tit"].str.contains(SOC); d["individuelle"] = [False if s else (True if t and not re.search(r"(?i)\band\b|&|,|/", t) else None) for s, t in zip(soc, d["tit"])]
    d["x_titulaire"] = d["tit"].where(d["tit"].str.contains(SOC) & ~d["tit"].str.contains(r"(?i)\band\b|&|,|/", regex=True))   # seulement une société, jamais une personne
    d["numero"] = ["L-" + hashlib.sha1(k.encode()).hexdigest()[:12] for k in d["k"]]; d["id"] = "nr:" + d["numero"]; d["pays"] = "nr"; d["statut"] = ["actif" if f and f >= lu else "autre" for f in d["x_licence_fin"]]
    d["source"] = "Republic of Nauru, Government Gazette, avis de licences commerciales"; d["licence"] = "licence non précisée (publication officielle)"
    print("entreprises", len(d), "; statuts", d["statut"].value_counts().to_dict(), "; individuelle", d["individuelle"].value_counts(dropna=False).to_dict(), "; sans district", int(d["ville"].isna().sum()), "; sans date", int(d["x_licence_fin"].isna().sum()), "; titulaires sociétés", int(d["x_titulaire"].notna().sum()), "; fin max", d["x_licence_fin"].max(), "; années", d["x_licence_fin"].str[:4].value_counts().to_dict(), flush=True)
    return d[[c for c in d.columns if c in R.COLS or c.startswith("x_")]], lu


def sonde(R):
    P = R.Poli(); S = lire(R, P, (2026,), choix=r"-(35|88|116|151|199|272|304|337)-26") + lire(R, P, (2024,), choix=r" (75|77)-24"); d, lu = table(R, S)
    print(d[~d["individuelle"].eq(True)][["nom", "ville", "x_licence_fin"]].iloc[::4].head(25).to_string(), d["nom"].str.len().describe().round(1).to_dict())
    print([R.masque(x) for x in d["nom"][d["nom"].str.len() > 32].head(15)], "courts", [R.masque(x) for x in d["nom"][d["nom"].str.len() < 4].head(10)])


def recolte(R):
    import datetime
    P = R.Poli(); S = lire(R, P, range(2024, datetime.date.today().year + 1)); d, lu = table(R, S)
    if len(d) < 300:
        raise RuntimeError("trop peu d'entreprises")
    R.ecrire("nr", R.avec_ancienne("nr", d), {"source": "Republic of Nauru, Government Gazette (nauru.gov.nr)", "licence": "licence non précisée (publication officielle)", "lu_le": lu, "registre": False, "partiel": True,
                                               "note": "titulaires de licences commerciales annoncées comme arrivant à échéance (Gazettes 2024 à 2026) ; le renouvellement n'est pas publié : statut inconnu"})

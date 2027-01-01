"""Afghanistan : sociétés citées dans les annexes des rapports AEITI (secteur extractif), réunies à la base d'avant ; le registre (ACBR) n'est pas lisible."""
import re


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


METIER = re.compile(r"(?i)\b(min(?:e|es|ing|d?e|gang)|extractions?|exploitations?|constr?u?a?ction|contruction|build(?:ing)?|road|trad(?:e|ing)|treading|general|genereal|process(?:ing|or)?|production|manufacturing|materials?|industrial|industries|regretion|regration|regeration|stones?|marble|coal|services?|center|logistics?|group|business|extractive|steel|metal|housing|house|minerals?|investment|enterprise|personal|e|a)\b")
HORS = re.compile(r"(?i)^(ended|mr\b|extended|cancelled|suspended|active$)|s/o|chief|china national petroleum")


def radical(x):   # transcriptions du dari : consonnes seulement
    x = re.sub(r"[^a-z]", "", METIER.sub(" ", SANS.sub(" ", x)).lower())
    for a, b in (("sh", "1"), ("ch", "1"), ("gh", "g"), ("kh", "k"), ("ph", "f"), ("q", "k"), ("c", "k"), ("z", "s"), ("v", "w"), ("j", "1")):
        x = x.replace(a, b)
    return re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouyhw]", "", x[1:])) if not x else x[0].replace("e", "i") + re.sub(r"(.)\1+", r"\1", re.sub(r"[aeiouyhw]", "", x[1:]))


def reunir(N, T):   # {clé: noms}, {clé: numéro fiscal} -> {clé: clé gardée}
    import difflib
    K, par, vers = [], {}, {}
    for k in sorted(N, key=lambda k: (k not in T, -sum(N[k].values()), k)):
        n = max(N[k], key=lambda x: (N[k][x], x)); m = re.sub(r"[^a-z]", "", METIER.sub(" ", SANS.sub(" ", n)).lower())
        if HORS.search(n) or len(m) < 4 and k not in T:
            continue
        if m in ("afghan", "afghanistan", "kabul", "herat", "mega", "jamal", "tpafghanistan") or len(m) < 4:   # trop général sans le mot du métier
            m = k.lower()
            r = m
        else:
            r = radical(n); r = r if len(r) >= 4 else m
        g = next((q for q, mq, rq in K if (rq == r or len(m) >= 8 and difflib.SequenceMatcher(None, m, mq).ratio() >= 0.9) and not (T.get(q) and T.get(k) and T[q] != T[k])), None)
        vers[k] = g or k
        if not g:
            K.append((k, m, r))
    return vers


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
            dire("REFUS", x); raise
        Y = list(lignes(G)); dire("   lignes", len(Y), "pages", dict(collections.Counter(p for *_, p in Y)))
        for n, t, _ in Y:
            k = cle(n); N[k][n] += 1; V[k].add(u.rsplit("/", 1)[1])
            if t:
                T.setdefault(k, t)
    for k, g in reunir(N, T).items():
        if g != k:
            N[g].update(N[k]); V[g] |= V[k]
    vers = reunir(N, T); N = {k: c for k, c in N.items() if vers.get(k) == k}
    par = {}
    for k, t in {k: t for k, t in T.items() if k in N}.items():   # un numéro fiscal, deux orthographes : une seule société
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


SOURCE = "AEITI (Afghanistan Extractive Industries Transparency Initiative), annexes des rapports"


def nouvelles(R, d):   # sans les sociétés déjà connues par une autre source
    R.r2().download_file("openfirm-site", "_state/europe/af/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
    a = a[a["source"] != SOURCE]; c = set(a["nom"].fillna("").map(cle)); return d[~d["k"].isin(c)].reset_index(drop=True), len(a)


def sonde(R):
    d = assembler(R, R.Poli()); d, n = nouvelles(R, d); print(len(d), n, d["x_tin"].notna().sum(), d["id"].is_unique); print(d["nom"].sort_values().to_list())


def recolte(R):
    d = assembler(R, R.Poli()); d, n = nouvelles(R, d); print(f"[af] {len(d)} sociétés nouvelles, {d['x_tin'].notna().sum()} avec numéro fiscal ; {n} dans la base d'avant", flush=True)
    if len(d) < 300 or not d["id"].is_unique:
        raise RuntimeError("af : rapports lus en partie, rien n'est écrit")
    d = R.avec_ancienne("af", d.drop(columns="k")); print(f"[af] réunion : {len(d)}, doublons {d['id'].duplicated().sum()}", flush=True)
    R.ecrire("af", d, {"source": SOURCE + " ; Banque mondiale, titulaires de contrats ; GLEIF", "licence": "AEITI : licence non précisée ; autres sources : voir chaque ligne", "lu_le": "2027-01-01", "registre": False, "partiel": True,
                       "note": "registre ACBR illisible ; rapports AEITI 2011 à 2017, statut inconnu"})

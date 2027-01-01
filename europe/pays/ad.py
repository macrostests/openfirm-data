"""Andorre : sociétés nommées au Butlletí Oficial del Principat d'Andorra (bopa.ad), de 1989 à aujourd'hui : listes des sociétés en liquidation, réactivations,
listes d'entreprises bénéficiaires d'aides, avis et édits. Le registre des sociétés lui-même demande un compte. Seuls les fichiers publics servis sans clé
(documents.bopa.ad) sont lus ; ni liquidateur, ni administrateur, ni personne nommée n'est gardé."""
import hashlib, html, io, json, re, unicodedata

D = "https://documents.bopa.ad/bopa-documents/"
SRC = "Andorre, Butlletí Oficial del Principat d'Andorra (sociétés nommées dans les avis)"
LIC = "licence non précisée (droits du Servei del BOPA)"
FO = r"(S\.?\s?L\.?\s?U\b|S\.?\s?A\.?\s?U\b|S\.?\s?L\b|S\.?\s?A\b)"
NOM = r"([A-ZÀ-Ý0-9][^\n;:“”\"«»()]{1,70}?)"
TITRE = re.compile(r"(?i)societats que es troben|publicació de (?:les|la|unes|diverses) (?:\w+ ){0,3}societat|reactivació de|societats? (?:en|dissolt)|relació d.\s?empreses|(?:subvencions|ajuts) a (?:les )?empreses|avals|incentius andorra business")
PHRASE = re.compile(r"(?:\bla|\ba la|\bde la|\bper la) (?:societat|mercantil|empresa)(?: mercantil| andorrana| denominada)* [“\"«]?" + NOM + r"[”\"»]?\s?,? ?" + FO + r"\.?(?=[\s,.;:)”\"»]|$)(.{0,45})")
LIQ = re.compile(r"(?m)(?:^|[-–•]\s*)" + NOM + r"\s?,? ?" + FO + r"\.?\s*,?\s*[“\"«(]?\s*en liquidaci[óo]")
MAUVAIS = re.compile(r"(?i)\b(?:que|pel|amb|sr|sra|senyor|senyora|contra|representa\w*|representant|administra\w*|domicili\w*|societats?|núm|edicte|avís|article|llei|liquidador\w*|espany\w+|franc[eè]sa)\b|\bi a la\b")


def txt(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).strip()


def outils():
    import shutil, subprocess
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get update -q; sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)
    try:
        import pypdf
    except ImportError:
        subprocess.run("pip install -q pypdf", shell=True, capture_output=True)


def texte(b):
    import subprocess
    open("/tmp/s.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-raw", "/tmp/s.pdf", "-"], capture_output=True, text=True, errors="replace").stdout
    return re.sub(r"(?<=[a-zà-ÿA-ZÀ-Ý])-\n\s*", "", t)


def propre(n, f):
    n = re.sub(r"^[\s\-–•,.'’]+|[\s\-–,.]+$", "", re.sub(r"\s+", " ", n)); f = re.sub(r"[\s.]", "", f).upper()
    return (n, f) if len(re.sub(r"\W", "", n)) > 1 and len(n.split()) < 10 and not MAUVAIS.search(n) else None


def cle(n):
    return re.sub(r"[^a-z0-9]", "", unicodedata.normalize("NFKD", n).encode("ascii", "ignore").decode().lower())


def tableaux(x):   # lignes de tableau : la colonne de la société seulement, jamais celle des liquidateurs
    for T in re.findall(r"(?s)<table.*?</table>", x):
        col = None
        for r in re.findall(r"(?s)<tr.*?</tr>", T):
            c = [txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)]
            k = next((i for i, q in enumerate(c) if re.search(r"(?i)denominaci|^societat|^empres|benefici|raó social|^nom|adjudicat|sol·licitant|titular", q) and len(q) < 60), None)
            if k is not None and not re.search(r"\b" + FO, c[k]):
                col = k; continue
            i = col or 0
            if i < len(c):
                m = re.match(r"^[\s\-–•“\"«]*(.{2,90}?)[”\"»]?\s?,? ?" + FO + r"\.?(?=\W|$)", c[i])
                if m and not re.match(r"(?i)(?:sra?\.|senyor)", m.group(1)) and propre(*m.groups()):
                    nrt = next((q.group(0) for q in (re.search(r"\b[A-Z]-?\d{6}-?[A-Z]\b", v) for v in c) if q), None)
                    yield propre(*m.groups()), nrt if nrt and nrt[0] in "LAD" else None, bool(re.search(r"(?i)en liquidaci", c[i]))


def bulletin(P, a, n):
    """Rend (clé -> fiche partielle, documents lus) ou None si le numéro n'existe pas."""
    import pypdf
    i = f"{a:03d}{n:03d}"; c, e, b = P.lire(f"{D}sumaris/{a:03d}/{i}.pdf", timeout=300)
    if c == 404:
        return None
    if c != 200 or b[:4] != b"%PDF":
        raise RuntimeError(f"bulletin inattendu, HTTP {c}")
    O = {}; an = 1988 + a

    def ajoute(p, nrt=None, liq=False, rea=False, mode="p"):
        k = cle(p[0]); o = O.setdefault(k, {"n": p[0], "f": p[1], "a": an, "b": i, "m": mode})
        o["nrt"] = o.get("nrt") or nrt
        if liq:
            o["s"] = "L"
        if rea:
            o["s"] = "R"
        if mode == "t":
            o["m"] = "t"
    t = texte(b); T = re.sub(r"\s*\n\s*", " ", t)
    for m in LIQ.finditer(t):
        p = propre(m.group(1), m.group(2)); p and ajoute(p, liq=True)
    for m in PHRASE.finditer(T):
        if not re.search(r"(?i)espanyol|frances|portugues|nacionalitat|inscrita a|domiciliada a (?:Espanya|França|Barcelona|Madrid)", m.group(3)):
            p = propre(m.group(1), m.group(2)); p and ajoute(p)
    L = []
    try:
        for q in pypdf.PdfReader(io.BytesIO(b)).pages:
            for x in (q.get("/Annots") or []):
                g = re.search(r"(?:doc=|Pagines/)([\w\-]+)", str(x.get_object().get("/A", {}).get("/URI")))
                if g and g.group(1) not in L:
                    L.append(g.group(1))
    except R_ERR as x:
        L = []
    Z = [re.sub(r"\s+", " ", z) for z in re.split(r"(?m)^\s*(?:»\s*)+", t)[1:]]; lus = 0
    V = [d for d, z in zip(L, Z) if TITRE.search(z[:500])] if len(L) == len(Z) else [d for d in L if re.match(r"G[SB]_?\d", d)]
    for d in V[:25]:
        c, e, b = P.lire(f"{D}{i}/html/{d}.html")
        if c != 200:
            continue
        x = b.decode("utf-8", "replace"); y = txt(x); lus += 1; r = bool(re.search(r"(?i)reactivació de la societat", y[:600])); liq = bool(re.search(r"(?i)societats que es troben", y[:600]))
        for p, nrt, l in tableaux(x):
            ajoute(p, nrt, l or liq, r, "t")
        for q in re.findall(r"(?s)<p[^>]*>(.*?)</p>", re.sub(r"(?s)<table.*?</table>", "", x)) if liq else []:   # liste sans tableau : le début du paragraphe est la société
            m = re.match(r"^[\s\-–•“\"«]*(?:Societat:? )?" + NOM + r"[”\"»]?\s?,? ?" + FO + r"\.?(?=\W|$)", txt(q)); p = m and propre(m.group(1), m.group(2)); p and ajoute(p, liq=True, mode="t")
        for m in PHRASE.finditer(y):
            p = propre(m.group(1), m.group(2)); p and ajoute(p, rea=r)
    return O, lus, len(L) == len(Z), len(L)


R_ERR = Exception


def numeros(P):   # dernier numéro de chaque année, liste publique du site
    c, e, b = P.lire("https://bopaazurefunctions.azurewebsites.net/api/GetFiltersNewsletter"); o = {}
    for q in json.loads(b)["anys"]:
        a = int(q["anyName"][:4]) - 1988; o[a] = max(int(x) for m in q["mesos"] for x in re.findall(r"\d+", m["title"]))
    return o


def sonde(R):
    outils(); P = R.Poli(); N = numeros(P); print(N, sum(N.values()))
    for i, d in (("038145", "GS"), ("028030", "GS")):
        b = P.lire(f"{D}sumaris/{i[:3]}/{i}.pdf")[2]; import pypdf
        L = list(dict.fromkeys(g for q in pypdf.PdfReader(io.BytesIO(b)).pages for x in (q.get("/Annots") or []) for g in re.findall(r"(?:doc=|Pagines/)(G[\w\-]+)", str(x.get_object().get("/A", {}).get("/URI")))))
        for g in [g for g in L if g.startswith(d)][:30]:
            c, e, h = P.lire(f"{D}{i}/html/{g}.html"); x = h.decode("utf-8", "replace")
            if c == 200 and "es troben" in txt(x)[:400]:
                print(i, g, len(x), re.sub(r"\s+", " ", x[x.find("liquidadors"):])[:1500])
    for a, n in ((38, 145), (28, 30), (37, 100), (34, 60)):
        r = bulletin(P, a, n)
        if r is None:
            print(a, n, "absent"); continue
        O, lus, ok, nd = r; v = list(O.values()); print("==", a, n, len(v), "sociétés ; docs", nd, "alignés", ok, "lus", lus, "tableaux", sum(q["m"] == "t" for q in v), "liq", sum(q.get("s") == "L" for q in v), "nrt", sum(bool(q.get("nrt")) for q in v)); print("   ", [q["n"] + " " + q["f"] for q in v if q["m"] == "t"][:6], "|", [q["n"] + " " + q["f"] for q in v if q["m"] == "p"][:12])
    d = R.avec_ancienne("ad", R.pd.DataFrame(columns=R.COLS)); print("ancienne base", len(d), d["source"].value_counts().to_dict())

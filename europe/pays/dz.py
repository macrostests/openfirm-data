"""Algérie : le registre du commerce (Sidjilcom, CNRC) demande un compte. Recherche de listes publiques officielles."""
import collections, hashlib, html, io, json, re, sys, time, urllib.parse

MOTS = r"(?i)\bliste|annuaire|agr[eé]ment|agr[eé]{2}|r[eé]pertoire|fichier|registre|recherche|boal|exportateur|importateur|adh[eé]rent|membres|op[eé]rateur|qualifi|label|données|datasets?|sommiers|radi[eé]|fraudeur|قائمة|دليل|معتمد|سجل|بحث|شركات|مؤسسات"


def propre(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", str(s or ""))))).strip()


def voir(R, P, u, liens=True, n=30):
    try:
        c, e, b = P.lire(u, timeout=45, maxi=6_000_000)
    except R.Refus as x:
        print("REFUS", u[:130], "|", str(x)[:120], flush=True); return None
    except Exception as x:
        print("ÉCHEC", u[:130], "|", type(x).__name__, str(x)[:110], flush=True); return None
    ct = str(e.get("Content-Type") or ""); print("HTTP", c, len(b), ct[:40], u[:140], flush=True)
    if "html" not in ct:
        return b
    s = b.decode("utf-8", "replace"); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", s); print("   titre", propre(t.group(1))[:90] if t else None, "; tableaux", s.count("<table"), "lignes", s.count("<tr"))
    if liens and c == 200:
        vus = {}
        for a, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', s):
            x = propre(x)[:60]
            if re.search(r"(?i)doc_just|\d{5}", a + x):   # un nom de fichier peut porter le numéro d'une entreprise : jamais affiché
                continue
            if re.search(MOTS, x + " " + urllib.parse.unquote(a)) or re.search(r"(?i)\.(pdf|xlsx?|csv|zip)$", a):
                vus.setdefault(a, x)
        for a, x in list(vus.items())[:n]:
            print("     ", x, "|", urllib.parse.unquote(a)[:150])
    return b


def champs(b):
    s = (b or b"").decode("utf-8", "replace")
    s = re.sub(r"(?s)<style.*?</style>", "", s)
    for q in re.findall(r"(?is)<(?:form|input|select|button)\b[^>]*>", s)[:25]:
        if not re.search("(?i)token|VIEWSTATE", q):
            print("      champ", re.sub(r"\s+", " ", q)[:200])
    for t in re.findall(r"(?is)<th\b[^>]*>(.*?)</th>", s)[:20]:
        print("      colonne", propre(t)[:60])
    for a in sorted(set(re.findall(r"""["']((?:https?:)?/[^"'<> ]*(?:api|ajax|search|json|page=)[^"'<> ]*)["']""", s)))[:20]:
        print("      adresse", a[:160])
    for a in re.findall(r"""(?i)(?:url|ajax)\s*[:=]\s*["']([^"']{3,150})["']""", s)[:12]:
        print("      url", a)


FORME = r"(?i)(?<![\w.])(S\.?A\.?R\.?L|E\.?U\.?R\.?L|S\.?P\.?A|S\.?N\.?C|E\.?P\.?I\.?C|O\.?P\.?G\.?I|S\.?C\.?S|S\.?A\.?S|ETS|ETABLISSEMENTS?|E\.?P\.?E|COOPERATIVE|GROUPEMENT|AGENCE|OFFICE|ENTREPRISE PUBLIQUE)\b\.?"
SIGLES = {"SARL", "EURL", "SPA", "SNC", "EPIC", "OPGI", "SCS", "SAS", "EPE"}
SOCIETE = r"(?i)\b(promo\w*|immo\w*|batis?\w*|constru\w*|entreprise|societe|ste|groupe|holding|invest\w*|residence|habitat|agence|office|travaux|btph?|design|home|house|building|company|group)\b"


def forme(n):
    if re.search(r"(?i)\bepe\W+spa\b", n or ""):
        return "SPA"
    m = re.search(FORME, n or "")
    f = re.sub(r"\W", "", m.group(1)).upper() if m else None
    return f if f in SIGLES else None


def plat(n):
    import unicodedata
    return re.sub(r"[^A-Z0-9 ]+", " ", "".join(c for c in unicodedata.normalize("NFD", str(n or "").upper()) if not unicodedata.combining(c))).strip()


def cle(n):
    t = [x for x in plat(re.sub(FORME, " ", str(n or ""))).split()]
    return "".join(t)


def tableau(s):
    return [[propre(x) for x in re.findall(r"(?is)<t[dh]\b[^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?is)<tr\b.*?</tr>", s)]


def seul(nom, dirigeant, agr, tnpi):
    """Personne physique ? True, False, ou None si la source ne permet pas de le dire."""
    if re.search(FORME, nom):
        return bool(re.search(r"(?i)\b(ETS|ETABLISSEMENTS?)\b", nom)) and not forme(nom)
    a, b = set(plat(nom).split()), set(plat(dirigeant).split())
    if a and b and (a <= b or len(a & b) >= 2):
        return True
    if re.search(r"-P\d*$", tnpi) or re.search(r"\dPP", agr):
        return True
    if re.search(r"-M\d*$", tnpi) or re.search(r"\dPM|\dM\d", agr) or re.search(SOCIETE, nom):
        return False
    return None


def commune(siege):
    m = re.search(r"(?i)\b(?:cne|commune)\s*(?:de\s+|d['’]\s*|:\s*)?([^,;()\d]{3,40})", siege or "")
    v = re.sub(r"(?i)\s*[-–/].*$|\bwilaya\b.*$", "", m.group(1)).strip(" .,-") if m else None
    return v[:1].upper() + v[1:] if v and len(v) > 2 else None


WIL = {"O.E.BOUAGHI": "Oum El Bouaghi", "B.B.ARRERIDJ": "Bordj Bou Arreridj", "S.B.ABBES": "Sidi Bel Abbès", "A.TEMOUCHENT": "Aïn Témouchent", "M SILA": "M'Sila", "EL M GHAIR": "El M'Ghair"}


def promoteurs(R, P):
    def page(u):
        c, e, b = P.lire("https://www.fgcmpi.org.dz/" + u, timeout=600); s = b.decode("utf-8", "replace")
        if c != 200:
            raise RuntimeError(f"fgcmpi {u} : HTTP {c}")
        return s
    s = page("Liste_Affiliation"); L = [x for x in tableau(s) if len(x) == 8 and re.fullmatch(r"\d{3,6}", x[0])]
    m = re.search(r"inscrits au TNPI\s*:\s*(\d+)", propre(s)); annonce = int(m.group(1)) if m else None
    print("FGCMPI : lignes", len(L), "; total annoncé", annonce, flush=True)
    if len(L) < 9000 or annonce and abs(len(L) - annonce) > 50:
        raise RuntimeError("FGCMPI : liste incomplète")
    D = [x for x in tableau(page("Promoteur_defaillants")) if len(x) >= 7 and re.fullmatch(r"\d{3,6}", x[1])]; retires = {x[1].zfill(5) for x in D}
    connus = {x[0].zfill(5) for x in L}; print("FGCMPI : agréments retirés", len(retires), "dont hors liste", len(retires - connus), flush=True)
    L += [[x[1], x[0], x[2], x[3], x[4], "", "", x[5]] for x in D if x[1].zfill(5) not in connus]
    for aff, agr, tnpi, nom, dirigeant, siege, _, w in L:
        m = re.search(r"[A-Z](\d{2})$", tnpi); aff = aff.zfill(5); ind = seul(nom, dirigeant, agr, tnpi)
        yield {"numero": "FGCMPI-" + aff, "nom": nom, "forme_brute": forme(nom), "ville": commune(siege), "individuelle": ind, "activite_brute": "Promotion immobilière", "source": "FGCMPI, promoteurs immobiliers affiliés (fgcmpi.org.dz)",
               "x_adresse": siege or None, "x_region": WIL.get(w, w.title()) or None, "x_agrement": agr, "x_tnpi": tnpi, "x_affiliation_annee": "20" + m.group(1) if m else None, "x_agrement_etat": "retiré" if aff in retires else None}


ARPCE = {"fai": "Fournisseur d'accès Internet", "audiotex": "Audiotex", "call": "Centre d'appels", "voip": "Téléphonie sur Internet (VoIP)", "vsat": "Réseau VSAT", "cloud": "Hébergement et stockage en nuage", "gmpcs": "Réseau GMPCS", "gps": "Géolocalisation",
         "post-cai": "Courrier accéléré international", "post-sd": "Courrier express domestique"}


def telecoms(R, P):
    for p, act in ARPCE.items():
        c, e, b = P.lire("https://www.arpce.dz/fr/service/" + p); T = tableau(b.decode("utf-8", "replace")); n = 0
        k = next((i for i, x in enumerate(T) if any(re.search(r"(?i)raison sociale|d[ée]nomination", y) for y in x)), None)
        if k is None:
            print("ARPCE", p, c, "sans liste", [len(x) for x in T[:5]]); continue
        h = T[k]; j = next(i for i, y in enumerate(h) if re.search(r"(?i)raison sociale|d[ée]nomination", y)); a = next((i for i, y in enumerate(h) if re.search("(?i)adresse", y)), None)
        for x in T[k + 1:]:
            if len(x) != len(h) or len(x[j]) < 3:
                continue
            pp = bool(re.search(r"(?i)personne physique", x[j])); nom = re.sub(r"(?i)\s*[-–]?\s*\(?personne physique\)?", "", x[j]).strip(" -–"); ad = x[a] if a is not None else None; n += 1
            ad = re.sub("[\u200b-\u200f\u202a-\u202e]", "", ad or "").strip() or None; m = re.search(r"[–,-]\s*([^–\d,-]{3,30})\.?$", ad or "")
            yield {"nom": nom, "forme_brute": forme(nom), "individuelle": True if pp else False if forme(nom) else None, "activite_brute": act, "source": "ARPCE, titulaires d'autorisations (arpce.dz)", "x_adresse": ad or None, "x_region": m.group(1).strip(" .").title() if m else None}
        print("ARPCE", p, c, "colonnes", h, "lignes", n, flush=True)


def bourse(R, P):
    c, e, b = P.lire("https://cosob.dz/emetteurs/liste-des-emetteurs/"); t = propre(b.decode("utf-8", "replace")); m = re.search(r"ACTIONS COTÉES ARCHIVES ACTIONS COTÉES ARCHIVES ACTIONS COTÉES (.*?) ARCHIVES", t)
    L = re.findall(r"(\S.*?)\s+[Ss][Pp][Aa]\b", m.group(1)) if m else []; L = [x for x in L if 2 < len(x) < 50]; print("COSOB", c, "sociétés cotées", len(L), flush=True)
    for x in L:
        yield {"nom": x + " Spa", "forme_brute": "SPA", "individuelle": False, "source": "COSOB, sociétés cotées (cosob.dz)", "x_cote": "Bourse d'Alger"}


def exportateurs(R, P):
    """Répertoire des exportateurs algériens 2023/2024, édité par ALGEX (agence publique). Partie française : nom en gras, adresse, puis « Produit : »."""
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    c, e, b = P.lire("https://www.ambassade-algerie.ch/economie/algerie-exportateurs.pdf", timeout=600); out = []
    if b[:4] != b"%PDF":
        raise RuntimeError(f"répertoire ALGEX : réponse inattendue, HTTP {c}")
    with pdfplumber.open(io.BytesIO(b)) as D:
        for k in range(40, 146):
            p = D.pages[k]; M = [w for w in p.extract_words(extra_attrs=["fontname", "size"], keep_blank_chars=True, x_tolerance=2) if 48 < w["top"] < 735 and 6 < w["size"] < 9.5]
            if not any("Produit" in w["text"] for w in M):
                p.close(); continue
            G = [w for w in M if "Black" in w["fontname"]]
            bords = []
            for x, n in sorted(collections.Counter(round(w["x0"]) for w in G).items()):
                if not bords or x - bords[-1] > 100:
                    bords.append(x)
            for i, g in enumerate(bords):
                d = bords[i + 1] if i + 1 < len(bords) else 9999; col = sorted((w for w in M if g - 4 <= w["x0"] < d - 4), key=lambda w: (round(w["top"]), w["x0"])); cour = None; avant = False; bas = 0
                for w in col:
                    gras = "Black" in w["fontname"]
                    if gras and not (avant and w["top"] - bas < 13):
                        cour = {"nom": w["text"].strip(), "L": [], "page": k}; out.append(cour)
                    elif gras:
                        cour["nom"] += " " + w["text"].strip()
                    elif cour:
                        cour["L"].append(w["text"].strip())
                    avant, bas = gras, w["top"]
            p.close()
    for x in out:
        ad, pr, mode = [], [], "a"
        for l in x["L"]:
            if re.match(r"(?i)t[ée]l|fax|mob|@|https?|www|e-?mail", l):
                mode = "t"; continue
            if re.match(r"(?i)produits?\s*:", l):
                mode = "p"; l = re.sub(r"(?i)^produits?\s*:\s*", "", l)
            if mode == "a":
                ad.append(l)
            elif mode == "p":
                pr.append(l)
        nom = re.sub(r"\s+", " ", x["nom"]).strip(" ,"); ad = re.sub(r",\s*,", ",", re.sub(r"\s+", " ", " ".join(ad))).strip(" ,"); w = ad.rsplit(",", 1)[-1].strip(" .") if "," in ad else ""
        if len(cle(nom)) < 2 or not (ad or pr):
            continue
        f = forme(nom); pr = re.sub(r"\s+", " ", " ".join(pr)).strip(" .") or None
        yield {"nom": nom, "forme_brute": f, "individuelle": False if f else True if re.search(r"(?i)\bets\b", nom) else None, "activite_brute": pr[:200] if pr else None, "source": "ALGEX, répertoire des exportateurs algériens 2023/2024", "x_adresse": ad or None,
               "x_region": w if re.fullmatch(r"[^\d]{3,25}", w) else None, "x_activites": pr, "x_exportateur": "2023"}


def assembler(R):
    P = R.Poli(); A = list(promoteurs(R, P)); S = []
    for f in (telecoms, bourse, exportateurs):
        n = len(S)
        try:
            S += list(f(R, P))
        except R.Refus as x:
            print(f.__name__, "refus", str(x)[:120])
        print(f.__name__, len(S) - n, "lignes", flush=True)
    deja = ((R.r2_json("dz/stats.json") or {}).get("total") or 0) > 12000   # le répertoire ALGEX ne change pas : déjà dans la base, avec_ancienne garde ses sociétés
    if sum("ALGEX" in x["source"] for x in S) < 300 and not deja or sum("ARPCE" in x["source"] for x in S) < 50:
        raise RuntimeError("une source manque : rien n'est écrit")
    # une même société vue plusieurs fois : une seule fiche, activités réunies ; avec un promoteur, seulement si la wilaya est la même
    parc = {}; par_wilaya = {(cle(x["nom"]), plat(x["x_region"])): x for x in A if x["forme_brute"] and len(cle(x["nom"])) > 5}; F = []; fus = 0
    for x in S:
        k = cle(x["nom"]); y = parc.get(k) or (par_wilaya.get((k, plat(x["x_region"]))) if x.get("x_region") and x["forme_brute"] else None)
        if y is None:
            x["numero"] = "ENT-" + hashlib.sha1(k.encode()).hexdigest()[:12].upper(); parc[k] = x; F.append(x); continue
        fus += 1; parc[k] = y
        for c, v in x.items():
            if c == "activite_brute" and v and v not in (y.get(c) or ""):
                y["x_activites"] = "; ".join(z for z in dict.fromkeys([y.get("x_activites") or y.get(c), x.get("x_activites") or v]) if z); y[c] = y.get(c) or v
            elif c not in ("numero", "source", "nom") and v is not None and y.get(c) is None:
                y[c] = v
    print("réunies", fus, "; autres sources", len(F), flush=True)
    d = R.pd.DataFrame(A + F); d["pays"] = "dz"; d["id"] = "dz:" + d["numero"]; d["statut"] = "autre"; d["licence"] = "licence non précisée (source officielle)"
    d.loc[d["individuelle"].isna(), ["x_adresse"]] = None   # peut-être un particulier : pas d'adresse
    print("doublons", int(d["id"].duplicated().sum()), "; personnes", d["individuelle"].value_counts(dropna=False).to_dict(), "; formes", d["forme_brute"].value_counts(dropna=False).to_dict(), "; remplies", {c: int(d[c].notna().sum()) for c in d})
    return d.drop_duplicates("id")


def recolte(R):
    d = assembler(R); d = R.avec_ancienne("dz", d)
    R.ecrire("dz", d, {"source": "FGCMPI, ARPCE, COSOB et ALGEX", "licence": "licence non précisée (sources officielles)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "partiel : promoteurs immobiliers affiliés au FGCMPI, titulaires d'autorisations ARPCE, sociétés cotées (COSOB), exportateurs (ALGEX, 2023/2024) ; numéro interne ou d'affiliation, pas celui du registre du commerce ; statut au registre inconnu"})


def sonde(R):
    d = assembler(R); print(d["source"].value_counts().to_dict())
    for c in ("ALGEX", "ARPCE", "COSOB"):
        q = d[d["source"].str.contains(c)]
        for x in q.sample(min(14, len(q)), random_state=2)[["nom", "forme_brute", "individuelle", "x_adresse", "x_region", "activite_brute"]].values.tolist():
            print("  ", x)
    q = d[d["source"].str.contains("FGCMPI")]; print("villes", q["ville"].value_counts().head(25).to_dict(), q["ville"].dropna().sample(30, random_state=1).tolist()); n = q[q["individuelle"].isna()]; print("indéterminés", len(n))
    print("sociétés sans forme", q[q["individuelle"].eq(False) & q["forme_brute"].isna()]["nom"].head(20).tolist())
    q = d[d["source"].str.contains("ALGEX")]; print("noms longs", q[q["nom"].str.len() > 55]["nom"].head(10).tolist(), "sans produit", int(q["activite_brute"].isna().sum()), "régions", q["x_region"].value_counts().head(20).to_dict())

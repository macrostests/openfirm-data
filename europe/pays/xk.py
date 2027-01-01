"""Kosovo. Le registre (ARBK) est sous captcha et ne répond pas à nos serveurs. Base partielle : soumissionnaires et titulaires des marchés publics
(commission KRPP/PPRC, données OCDS) et établissements financiers de la banque centrale (BQK)."""
import collections, gzip, hashlib, json, re, urllib.parse

U = "https://data.open-contracting.org/en/publication/115/download?name=full.jsonl.gz"
# forme juridique écrite en fin ou au milieu du nom ; True : entreprise d'une personne (biznes individual), False : société ou organisme, None : ancienne mention commerciale, statut non connu
_p = lambda *l: r"(?<![^\W_])(?:" + "|".join(r"[\s./,]{0,2}".join(x) for x in l) + r")(?![^\W_])"
FORMES = [
    ("Dega (succursale d'une société étrangère)", False, r"\bdega\b|\bbranch\b|\bogranak\b|p[ëe]rfaq[ëe]si"),
    ("SH.P.K. (Shoqëri me përgjegjësi të kufizuar)", False, _p("shpk", "llc", "doo", "ltd") + r"|p[ëe]rgjegj[ëe]si t[ëe] kufizuar|\blimited\b"),
    ("SH.A. (Shoqëri aksionare)", False, _p("sha", "jsc") + r"|shoq[ëe]ri aksionare"),
    ("SH.K.M. (Shoqëri komandite)", False, _p("shkm")),
    ("O.P. (Ortakëri e përgjithshme)", False, _p("op") + r"|ortak[ëe]ri"),
    ("B.I. (Biznes individual)", True, _p("bi") + r"|biznes individual|individual business"),
    ("O.J.Q. (Organizatë joqeveritare)", False, _p("ojq", "ngo") + r"|\bshoqata\b"),
    ("Kooperativë", False, r"\bkooperativ|\bcooperativ"),
    ("N.T.P. / N.SH. / N.P.T. (mention commerciale)", None, _p("ntp", "nsh", "npt", "ntsh", "nnt", "np", "nt", "npsh", "ntsh", "dpt", "dptsh", "dpz", "nn", "npn", "nntp", "nph", "pt", "ptp", "kng", "dtp", "nti"))]
FORMES = [(a, b, re.compile("(?i)" + c)) for a, b, c in FORMES]
NTP = FORMES[-1][2]
HORS = re.compile("(?i)" + _p("gmbh", "srl", "spa", "ead", "eood", "dooel", "kft", "sro", "oyj?", "gbr") + r"|gmbh|anonim [şs]irketi|[şs]irket|\bltd\.? ?[şs]ti\b|\bsanay[iı]\b|\bticaret\b|\b(?:d\.d|a\.d|a\.ş)\b|\b(?:beograd|skopje|shkup|tuzla|sarajevo|zagreb|ljubljana|podgorica|tiran[aë])\b")
MOTS = re.compile(r"(?i)\b(?:kompani|nd[ëe]rt|nd[ëe]rmarrj|inxhin|inxhenier|projekt|sh[ëe]rbim|tregt|prodh|transport|farmac|barnator|hotel|restor|petrol|auto|elektro|termo|hidro|mobil|design|dizajn|print|graf|shtyp|media|radio|tv\b|studio|klinik|spital|poliklinik|laborator|qendra|qendër|institut|universit|kolegj|shkoll|agro|ferm|bujq|kopsht|market|center|commerc|komerc|konst|konsult|group|grup|construct|invest|tech|tek\b|teknik|tekno|net\b|soft|sistem|system|security|sigur|euro|kos\b|impex|import|eksport|export|biro|arkitekt|ark\b|ing\b|bau\b|beton|asfalt|metal|alumin|glass|wood|plast|color|ngjyr|clean|pastr|eko\b|eco|medic|medik|dental|dentist|optik|book|libr|botu|press|travel|tour|agjenci|agenc|bank|energy|energ|solar|gas\b|oil\b|water|uj[ëe]|lab\b|servis|service|shop|dyqan|salon|foto|video|event|catering|food|ushqim|furr|bar\b|pro\b|com\b|plus|world|global|inter|trade|trading|company|corpor)\w*|\d|&|[\"“”„]")


GROUPE = re.compile(r"(?i)^.{0,8}?(?:grup(?:i)? i operator[ëe]ve ekonomik[ëe]?|zajednica ponu[dđ]i(?:telja|[ćc]a)|group of (?:economic )?operators|consortium|konsorcium\w*)\s*[:,-]?\s*")


def propre(n):   # sans guillemets ni ponctuation aux bords
    n = re.sub(r"^\s*\d\.\s?(?=[^\W\d_])|\s+me emrin treg[ëe]tar.*", "", n); n = re.sub(r"[\"“”„«»]|''+|,,+|[‘’´`]{2}", " ", n); return re.sub(r"\s+([.,])", r"\1", re.sub(r"\s+", " ", n)).strip(" ,;:-'’‘")


def forme(n):
    for i, (a, b, c) in enumerate(FORMES):
        if c.search(n):
            return i, a, b
    return None, None, None


def cle(n):   # même nom et même forme = même entreprise, quelle que soit la façon d'écrire la forme
    i = forme(n)[0]; x = n
    for c in ([FORMES[i][2]] if i is not None else []) + [NTP]:
        x = c.sub(" ", x)
    x = re.sub(r"[\W_]", "", (x if re.search(r"\w", x) else n).upper().replace("Ë", "E").replace("Ç", "C")); return f"{x}|{i}"


def lire_marches(R):
    """Une ligne par numéro de soumissionnaire de la plateforme d'achats : noms vus, offres, contrats, dernière date."""
    if not R.permis(U):
        raise RuntimeError("xk : interdit par robots.txt")
    R.telecharger(U, "/tmp/xk.gz"); E = {}; n = 0
    with gzip.open("/tmp/xk.gz", "rt", encoding="utf8", errors="replace") as f:
        for l in f:
            r = json.loads(l); r = r.get("compiledRelease") or r; n += 1; j = str(r.get("date") or "")[:10]
            for p in r.get("parties") or []:
                o = set(p.get("roles") or [])
                if not o & {"supplier", "tenderer"}:
                    continue
                v = E.setdefault(str(p.get("id")), [collections.Counter(), 0, 0, ""]); nom = re.sub(r"\s+", " ", str(p.get("name") or "")).strip(" ,;-")
                if nom:
                    v[0][nom] += 1
                v[1] += 1; v[2] += "supplier" in o; v[3] = max(v[3], j)
    print(f"[xk] {n} marchés, {len(E)} numéros de soumissionnaires", flush=True)
    return E


def base(R):
    E = lire_marches(R); D = {}; C = collections.Counter()
    PRE = {k for k, v in collections.Counter(propre(x).split()[0].upper() for v in E.values() for x in v[0] if ";" not in x and FORMES[5][2].search(x) and propre(x)).items() if v > 1}   # prénoms vus en tête des noms d'entreprises d'une personne
    for noms, offres, gagnes, der in E.values():
        for brut in list(noms)[:1]:
            q = GROUPE.sub("", brut); seul = ";" not in brut and q == brut
            for m in q.split(";"):
                n = propre(m); i, f, ind = forme(n)
                if len(re.findall(r"[^\W\d_]", n)) < 2:
                    C["vides"] += 1; continue
                if HORS.search(n) and i != 0 and not re.search("(?i)" + _p("shpk", "bi"), n):
                    C["étrangères"] += 1; continue
                if i is None and not re.search(r"\d|&", n) and 1 < len(n.split()) < 4 and n.split()[0].upper() in PRE and not R.SOCIETE.search(n):
                    C["prénom connu, peut-être un particulier"] += 1; continue
                if i is None and not R.SOCIETE.search(n) and not MOTS.search(n):
                    C["sans mot d'entreprise, peut-être un particulier"] += 1; continue
                if i == len(FORMES) - 1:   # ancienne mention suivie d'un simple nom : comptée comme entreprise d'une personne, par prudence
                    r = NTP.sub(" ", n); ind = None if R.SOCIETE.search(r) or MOTS.search(r) else True
                v = D.setdefault(cle(n), [collections.Counter(), f, ind, 0, 0, ""]); v[0][n] += offres; v[3] += offres; v[4] += gagnes; v[5] = max(v[5], der); C["seul" if seul else "en groupe"] += 1
    print(f"[xk] {len(D)} entreprises ; {dict(C)}", flush=True)
    d = R.pd.DataFrame([(k, max(sorted(v[0]), key=lambda x: v[0][x]), *v[1:]) for k, v in D.items()], columns=["cle", "nom", "forme_brute", "individuelle", "x_offres", "x_marches_gagnes", "x_derniere_offre"])
    d["source"] = "Kosovo, commission des marchés publics (KRPP/PPRC), données OCDS, Open Contracting Data Registry"; d["licence"] = "publication officielle, licence non précisée"
    b = banque(R)
    if len(b):
        d = d.merge(b[["cle", "code_postal", "ville", "x_licence"]], on="cle", how="left"); n = b[~b["cle"].isin(d["cle"])]; print(f"[xk] BQK : {len(b)} établissements, dont {len(n)} nouveaux", flush=True)
        d = R.pd.concat([d, n.assign(source="Kosovo, banque centrale (BQK), établissements autorisés", licence="publication officielle, licence non précisée")], ignore_index=True)
    d["numero"] = "XK-" + d["cle"].map(lambda k: hashlib.sha1(k.encode()).hexdigest()[:12]); d["id"] = "xk:" + d["numero"]; d["pays"] = "xk"; d["statut"] = "autre"
    return d.drop(columns="cle").drop_duplicates("numero").reset_index(drop=True)


def banque(R):
    """Établissements autorisés par la banque centrale ; les courtiers individuels ne sont pas lus. Le fichier change d'adresse à chaque mise à jour : on suit la page officielle, sinon la dernière adresse connue."""
    P = R.Poli(); A = "https://bqk-kos.org/mbikeqyrja-financiare/institucionet-financiare-te-licencuara/"; u = "https://bqk-kos.org/wp-content/uploads/2026/07/Lista-e-institucioneve-financiare-09.07.2026-ALB.pdf"; o = []
    try:
        c, e, b = P.lire(A); h = [x for x in re.findall(r"href=[\"']([^\"']+\.pdf)", b.decode("utf8", "replace")) if re.search(r"(?i)lista-e-institucioneve-financiare", x)] if c == 200 else []
        u = urllib.parse.urljoin(A, h[0]) if h else u; c, e, b = P.lire(u); L = R._pdf_texte(b).split("\n") if b[:4] == b"%PDF" else []
        print(f"[xk] BQK : page {len(h)} lien(s), fichier {c}, {len(L)} lignes", flush=True)
    except Exception as x:
        print(f"[xk] BQK non lue : {type(x).__name__}", flush=True); L = []
    T = [(r"^bankat e licencuara", "Banque"), (r"^imf-t", "Institution de microfinance"), (r"^ifjb e regjistruara si zyre", "Bureau de change"), (r"^ifjb-t", "Institution financière non bancaire"), (r"^siguruesit", "Assureur"), (r"^kompanit.*nd[ëe]rmjet|^nd[ëe]rmjet.*licencuar", "Intermédiaire d'assurance"), (r"^broker[ëe]t e pavarur", None), (r"^fondet pens", "Fonds de pension")]; t = None
    for i, l in enumerate(L):
        l = l.strip(); q = next((y for x, y in T if re.search(x, l, re.I)), 0)
        if q != 0:
            t = q; continue
        m = re.match(r"\d+\.\s+(.+)", l)
        if not m or not t:
            continue
        n = propre(re.sub(r"(?i)\s*[-–(]\s*n[ëe] likuidim.*", "", m.group(1)))
        if len(n) < 3 or len(n) > 110:
            continue
        v = None
        for z in L[i + 1:i + 7]:
            if re.match(r"\s*\d+\.\s", z):
                break
            v = v or re.search(r"\b([1-7]\d{4})\b,?\s+([^\W\d_][^,\d(]{2,30})", z)
        f = forme(n); o.append((cle(n), n, f[1], False if f[0] is None or f[0] < 4 else f[2], v.group(1) if v else None, re.sub(r"\s*(?:[–-]|Republika|(?<!Fushë )Kosov[ëe]).*", "", v.group(2)).strip(" .") or None if v else None, t))
    return R.pd.DataFrame(o, columns=["cle", "nom", "forme_brute", "individuelle", "code_postal", "ville", "x_licence"]).drop_duplicates("cle")


def recolte(R):
    d = base(R)
    if len(d) < 8000:
        raise RuntimeError(f"xk : {len(d)} entreprises, lecture incomplète")
    lu = str(d["x_derniere_offre"].max()); d = R.avec_ancienne("xk", d)
    R.ecrire("xk", d, {"source": "Kosovo, marchés publics (KRPP/PPRC, OCDS) ; banque centrale (BQK)", "licence": "publications officielles, licence non précisée", "etat": lu, "lu_le": __import__("time").strftime("%Y-%m-%d"), "partiel": True,
                       "note": "entreprises vues dans un marché public ou autorisées par la banque centrale seulement ; numéro interne ; situation au registre (ARBK) non connue"})


def sonde(R):
    d = base(R); f = d["forme_brute"].isna(); print(len(d), int(f.sum()), d["ville"].value_counts().to_dict()); print(d.loc[f & d["x_licence"].isna(), "nom"].sample(200, random_state=2).tolist()); print(sorted(d.columns), R.COLS)

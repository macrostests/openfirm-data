"""Ouganda : listes officielles publiées par l'Uganda Registration Services Bureau (URSB)."""
import collections, hashlib, html, json, re, subprocess

B = "https://ursb.go.ug/wp-content/uploads/"
PDF = {"2026-08-03": B + "2026/08/FInal-Deregistered-Company-Names.pdf", "2025-02-07": B + "2025/02/Deregistered_List_For_Publishing-07_02_2025.pdf",
       "2023-08-14": B + "2025/06/companies-struck-off-the-register-by-notice-on-14th-august-2023-1691997495.pdf"}
PAGES = {"2026-06-18": "https://ursb.go.ug/companies-deregistered-from-the-register-on-18th-june-2026/", "2025-12-30": "https://ursb.go.ug/companies-deregistered-from-the-register-on-30th-december-2025/",
         "restaurees": "https://ursb.go.ug/companies-restored-to-the-registry-by-notice-on-1st-september-2025/", "avis": "https://ursb.go.ug/public-notices/"}


def texte(b):
    open("/tmp/ug.pdf", "wb").write(b)
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/ug.pdf /tmp/ug.txt", shell=True)
    return open("/tmp/ug.txt", encoding="utf8", errors="replace").read()


TITRES = {"2023-08-14": "Companies struck off the register by notice on 14 August 2023", "2025-02-07": "Companies deregistered by notice on 7 February 2025", "2025-09-01": "Companies restored to the register by notice on 1 September 2025",
          "2025-12-30": "Deregistered companies on 30 December 2025", "2026-06-18": "Companies deregistered from the register on 18 June 2026", "2026-08-03": "Companies deregistered from the register on 3 August 2026"}
NUM = re.compile(r"(?<![0-9])(8[0-9]{13})(?![0-9])")
DATE = re.compile(r"(?<![0-9])(?:([0-9]{4})-([0-9]{1,2})-([0-9]{1,2})|([0-9]{1,2})[/-]([0-9]{1,2})[/-]([0-9]{4}))(?![0-9])")
SOUS = re.compile(r"(?i)(?:^|\s)((?:private|public|unlimited|foreign|single)[a-z]*(?:-[a-z]*)+)\s*$")
net = lambda n: re.sub(r"\s+", " ", n).strip(" .,;:|")
cle = lambda n: re.sub(r"[^A-Z0-9]", "", re.sub(r"\bLIMITED\b", "LTD", n.upper()))
LETTRES = re.compile(r"[A-Za-z]{2}|[A-Za-z]\W*[A-Za-z]")
ENTETE = re.compile(r"(?i)^\s*(?:no\.?\s|s/?no|date\s+brn)|companies (?:de|struck|rest)|deregistered companies on|registra\w*ion (?:date|number)|reg\. number|company (?:sub-?type|name)\s*$")


def lit(t, d):
    """Une liste : (numéro, nom, date d'immatriculation, sous-type). Un nom trop long occupe plusieurs lignes : le sens du report se déduit de l'ordre alphabétique."""
    L = [l for l in t.replace(chr(12), chr(10)).splitlines() if l.strip()]; E = []; libres = []
    for l in L:
        m = NUM.search(l)
        if not m:
            if E or libres or not ENTETE.search(l):
                if LETTRES.search(l) and not ENTETE.search(l) and not re.search(r"[0-9]{12}", l):
                    libres.append((len(E), l))
            continue
        av, ap = l[:m.start()], l[m.end():]; dt = DATE.search(av[-14:]) or DATE.search(ap[:14]); st = ""
        if ap.strip() and not DATE.fullmatch(ap.strip()):
            nom = ap
        else:
            nom = re.sub(r"^\s*[0-9]{1,6}(?=\s)", "", av); nom = nom[:nom.rfind(dt.group(0))] if dt and dt.group(0) in nom else nom
        s = SOUS.search(nom)
        if s and d == "2025-09-01":
            st, nom = s.group(1).lower(), nom[:s.start()]
        s = re.search(r"(?i)\s(?:private|public|unlimited|foreign|single)-[a-z]+-\S*.*$", nom) if d == "2025-09-01" and not st else None
        if s:
            st, nom = re.sub(r"\s", "", s.group(0)).lower(), nom[:s.start()]
        iso = ""
        if dt:
            a, b, c = (dt.group(1), dt.group(2), dt.group(3)) if dt.group(1) else (dt.group(6), dt.group(5), dt.group(4)); b, c = int(b), int(c)
            iso = f"{a}-{b:02d}-{c:02d}" if 1 <= b <= 12 and 1 <= c <= 31 and "1890" < a <= d[:4] else ""
        E.append([m.group(1), net(nom), iso, st])
    avant = apres = 0; mot = lambda x: x.strip()[:4].upper()
    for k, l in libres:
        if 1 < k < len(E) - 1:
            avant += mot(l) == mot(E[k + 1][1]) or mot(l) == mot(E[k - 1][1]); apres += mot(E[k][1]) == mot(E[k - 1][1]) or mot(E[k][1]) == mot(E[k + 1][1])
    haut = avant > apres; ajout = collections.defaultdict(lambda: ["", ""])
    for k, l in libres:
        s = SOUS.search(l)
        if s and d == "2025-09-01":
            l = l[:s.start()]; i = k if k < len(E) and not E[k][3] else k - 1
            if 0 <= i < len(E) and not E[i][3]:
                E[i][3] = s.group(1).lower()
        if not l.strip():
            continue
        i = k if haut else k - 1
        if 0 <= i < len(E):
            ajout[i][0 if haut else 1] += " " + net(l)
    for i, (a, b) in ajout.items():
        E[i][1] = net(f"{a} {E[i][1]} {b}")
    for e in E if d == "2025-09-01" else []:   # sous-type collé au nom
        m = re.search(r"(?i)\s*((?:private|public|unlimited|foreign|single)-(?:member-)?company\b.*|(?:company-)?limited-by-.*|(?:by-)?guarantee-with.*)$", e[1])
        if m:
            e[3], e[1] = e[3] or re.sub(r"\s", "", m.group(1)).lower(), net(e[1][:m.start()])
    print(f"[ug] {d} : {len(E)} lignes, {len(set(e[0] for e in E))} numéros, {len(set((e[0], cle(e[1])) for e in E))} couples numéro et nom ; {len(libres)} lignes de suite (début au-dessus {avant}, suite au-dessous {apres}) ; noms vides {sum(not e[1] for e in E)}, courts {sum(0 < len(e[1]) < 4 for e in E)}, très longs {sum(len(e[1]) > 150 for e in E)} ; dates {sum(bool(e[2]) for e in E)} ; traits d'union répétés {sum(len(re.findall(r'[a-z]-[a-z]', e[1], re.I)) > 2 for e in E)} ; sous-types {collections.Counter(e[3] for e in E).most_common(6)} ; finissent par limited ou ltd {sum(bool(re.search(r'(?i)(limited|ltd)[ .)]*$', e[1])) for e in E)}", flush=True)
    return E


def listes(R, P):
    Z = {"2026-08-03": PDF["2026-08-03"], "2025-02-07": PDF["2025-02-07"], "2023-08-14": PDF["2023-08-14"]}
    for d, k in (("2026-06-18", "2026-06-18"), ("2025-12-30", "2025-12-30"), ("2025-09-01", "restaurees")):
        h = P.lire(PAGES[k])[2].decode("utf8", "replace"); Z[d] = re.search(r"https://ursb[.]go[.]ug/wp-content/uploads/[^\"&<> ]+[.]pdf", h.replace("viewer.php?file=", " ")).group(0)
    x = json.loads(P.lire("https://ursb.go.ug/wp-json/wp/v2/media?per_page=100&search=regist")[2]); neuf = [v["source_url"].split("/")[-1] for v in x if re.search(r"(?i)(?:de-?regist|struck|restored).*[.]pdf$", v["source_url"]) and v["source_url"] not in Z.values()]
    print(f"[ug] autres listes parues, à ajouter au programme : {neuf}", flush=True); S = {}
    for d in sorted(Z):
        c, e, b = P.lire(Z[d], timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            raise RuntimeError(f"ug : liste du {d} illisible (HTTP {c})")
        S[d] = lit(texte(b), d)
    return S


SOCIETE = re.compile(r"(?i)\b(?:ltd|limited|company|co|tours?|travels?|safaris?|adventures?|expeditions?|holidays?|agency|agencies|smc|enterprises?|group|africa|uganda|international|services|trails?|treks?|tourism|ventures?|destinations?|explorers?|journeys|trips?|vacations?|camps?|consult\w*|car|rentals?|logistics)\b")


def voyagistes(R, P):
    """Uganda Tourism Board : voyagistes licenciés (nom seulement ; les adresses électroniques ne sont pas gardées)."""
    U = "https://qasystem.utb.go.ug/display-licenced/tour-operators?page_num="; N = {}; ec = 0; n = 0; k = 1; fin = 1
    try:
        while k <= fin and ec < 5:
            try:
                c, e, b = P.lire(U + str(k), timeout=60)
            except R.Refus:
                raise
            except Exception:
                ec += 1; continue
            h = b.decode("utf8", "replace"); fin = max([fin] + [int(x) for x in re.findall(r"tour-operators[?]page_num=([0-9]+)", h)]) if k == 1 else fin
            for l in re.findall(r"(?s)<tr.*?</tr>", h):
                t = [net(html.unescape(re.sub(r"<[^>]+>", " ", x))) for x in re.findall(r"(?s)<td.*?</td>", l)]
                if len(t) >= 3 and t[0] and "@" not in t[0]:
                    n += 1; N[cle(t[0])] = t[0]
            k += 1
    except R.Refus as r:
        print("[ug] voyagistes :", r, flush=True)
    G = {q: v for q, v in N.items() if SOCIETE.search(v)}
    print(f"[ug] voyagistes : {k - 1} pages sur {fin}, {n} lignes, {len(N)} noms, {len(G)} entreprises gardées", flush=True)
    return [{"id": "ug:UTB-" + hashlib.sha1(q.encode()).hexdigest()[:12], "pays": "ug", "numero": "UTB-" + hashlib.sha1(q.encode()).hexdigest()[:12], "nom": v, "forme_brute": "Limited company" if re.search(r"(?i)\b(?:ltd|limited)\b", v) else "(entreprise, forme non précisée)", "statut": "autre", "individuelle": False,
             "activite_brute": "Tour operator", "source": "Uganda Tourism Board, licensed tour operators", "licence": "publication officielle, licence non précisée"} for q, v in G.items()]


def recolte(R):
    P = R.Poli(); S = listes(R, P); T = {}
    attendu = {"2023-08-14": 180000, "2025-02-07": 950, "2025-09-01": 20000, "2025-12-30": 35000, "2026-06-18": 37000, "2026-08-03": 88000}
    for d, n in attendu.items():
        if len(set(e[0] for e in S[d])) < n:
            raise RuntimeError(f"ug : liste du {d} incomplète")
    ref = {e[0]: e[2] for e in S["2023-08-14"] if e[2]}
    for d in ("2025-02-07", "2026-06-18", "2026-08-03"):
        c = [(ref[e[0]], e[2]) for e in S[d] if e[2] and e[0] in ref]; print(f"[ug] dates {d} et 2023 : {len(c)} comparées, {sum(a == b for a, b in c)} égales, {sum(a != b and a[:4] == b[:4] and a[5:7] == b[8:] and a[8:] == b[5:7] for a, b in c)} jour et mois inversés", flush=True)
    for d in sorted(S):
        vu = set()
        for n, nom, dt, st in S[d]:
            t = T.setdefault(n, {"noms": collections.Counter(), "ecrit": {}, "date": "", "st": "", "avis": []}); k = cle(nom)
            if k:
                t["noms"][k] += 1; t["ecrit"][k] = max(t["ecrit"].get(k, ""), nom, key=len)
            t["date"] = t["date"] or dt; t["st"] = st or t["st"]
            if n not in vu:
                vu.add(n); t["avis"].append(d)
    lig = []; div = 0; nature = collections.Counter()
    for n, t in T.items():
        if not t["noms"]:
            continue
        k = t["noms"].most_common(1)[0][0]; plus = [q for q in t["noms"] if q != k and q.startswith(k[:-3] if k.endswith("LTD") else k) and len(q) > len(k)]
        k = max(plus, key=len) if plus and not k.endswith("LTD") else k; nature["nom complété" if len(plus) else "un seul nom" if len(t["noms"]) == 1 else "débuts identiques" if len(set(q[:8] for q in t["noms"])) == 1 else "noms différents"] += 1; nom = t["ecrit"][k]; a = t["avis"]; der = a[-1]; rad = der != "2025-09-01"; autres = [v for q, v in t["ecrit"].items() if q != k]; div += bool(autres)
        f = {"g": "Company limited by guarantee", "p": "Public limited company", "u": "Unlimited company", "s": "Private company limited by shares"}
        st = t["st"]; forme = f["g"] if "guarantee" in st or re.search(r"(?i)limited by guarantee", nom) else f["p"] if st.startswith("public") or re.search(r"(?i)\bplc\b", nom) else f["u"] if st.startswith("unlim") else "Foreign company" if st.startswith("foreign") else "Single member company (SMC)" if re.search(r"(?i)\bsmc\b", nom) else f["s"] if st.startswith("private") else "Limited company"
        lig.append({"id": "ug:" + n, "pays": "ug", "numero": n, "nom": nom, "forme_brute": forme, "statut": "radie" if rad else "actif", "date_debut": t["date"] or None, "date_fin": der if rad else None, "individuelle": False,
                    "source": "Uganda Registration Services Bureau (URSB), " + TITRES[der], "licence": "publication officielle, licence non précisée", "x_avis": " ; ".join(a), "x_date_premier_avis": a[0], "x_autres_noms": " ; ".join(autres[:5]) or None})
    d = R.pd.DataFrame(lig).reindex(columns=list(dict.fromkeys(R.COLS + ["x_avis", "x_date_premier_avis", "x_autres_noms"])))
    print(f"[ug] {len(d)} sociétés ; statuts {d['statut'].value_counts().to_dict()} ; avec date {int(d['date_debut'].notna().sum())} ; plusieurs noms pour un numéro {div}, {dict(nature)} ; années {d['date_debut'].str[:3].value_counts().sort_index().to_dict()} ; formes {d['forme_brute'].value_counts().to_dict()}", flush=True)
    neuves = set(d["id"]); cn = set(d["nom"].map(cle)); d = R.avec_ancienne("ug", d)
    dbl = ~d["id"].isin(neuves) & d["nom"].fillna("").map(cle).isin(cn); print(f"[ug] {int(dbl.sum())} sociétés d'avant retrouvées dans les listes de l'URSB (Ltd ou Limited) : une seule ligne ; total {len(d) - int(dbl.sum())}", flush=True)
    d = d[~dbl]; V = R.pd.DataFrame(voyagistes(R, P), columns=R.COLS); connus = set(d["nom"].fillna("").map(cle)); V = V[~V["id"].isin(set(d["id"])) & ~V["nom"].map(cle).isin(connus)]; d = R.pd.concat([d, V], ignore_index=True)
    print(f"[ug] {len(V)} voyagistes ajoutés ; total {len(d)} ; doublons de numéro {int(d['id'].duplicated().sum())} ; par source {d['source'].value_counts().to_dict()} ; statuts {d['statut'].value_counts().to_dict()}", flush=True)
    R.ecrire("ug", d, {"source": "Uganda Registration Services Bureau (URSB), listes de radiation et de rétablissement ; marchés publics et autres listes", "licence": "publication officielle, licence non précisée", "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True,
             "note": "sociétés radiées ou rétablies par avis de l'URSB (2023 à 2026) ; les sociétés en activité ne sont connues que par les marchés publics, les voyagistes licenciés, l'avis de rétablissement de 2025 et le LEI"})


def sonde(R):
    P = R.Poli(); f = lambda l: R.masque(re.sub(r" {2,}", " ~ ", l.strip()))
    try:
        x = json.loads(P.lire("https://umra.go.ug/wp-json/wp/v2/media?per_page=100&mime_type=application/pdf")[2]); print("[ug] umra", [v["source_url"].split("/")[-1][:60] for v in x], flush=True)
    except Exception as r:
        print("[ug] umra", type(r).__name__, str(r)[:100], flush=True)
    for u in ("https://ngobureau.go.ug/ngos-search.php", "https://ngobureau.go.ug/en/ngos-search.php", "https://qasystem.utb.go.ug/display-licenced/tour-operators?page_num=2", "https://eemis.mglsd.go.ug/companies", "https://eemis.mglsd.go.ug/companies?page=2", "https://ira.go.ug/"):
        try:
            c, e, b = P.lire(u, timeout=90); h = b.decode("utf8", "replace"); print(f"[ug] {u} : {c} {len(b)} o ; tr {h.count('<tr')} ; champs {re.findall(r'<(?:input|select|form)[^>]*>', h)[:8]}", flush=True)
            for l in re.findall(r"(?s)<tr.*?</tr>", h)[:4]:
                print("    ligne", [R.masque(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()) if i else "" for i, x in enumerate(re.findall(r"(?s)<t[dh].*?</t[dh]>", l))] if "<td" in l else re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", l))[:200], flush=True)
            for v in [v for v in sorted(set(re.findall(r"https?:[^\" <>]+?[.]pdf", h))) if re.search("(?i)LIST-OF|licensed-", v)][:6]:
                t = texte(P.lire(v)[2]); L = [l for l in t.splitlines() if l.strip()]; print("   ", v.split("/")[-1], len(L), "lignes,", len(re.findall(r"(?i)\b(?:ltd|limited)\b", t)), "ltd ;", [f(l) for l in L[8:14]], flush=True)
        except Exception as r:
            print(f"[ug] {u} : {type(r).__name__} {str(r)[:100]}", flush=True)

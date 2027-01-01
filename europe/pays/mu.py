"""Maurice : listes de sociétés publiées par le registre (Corporate and Business Registration Department : droits annuels par société, avis de radiation),
réunies par numéro de dossier, et liste des assujettis à la TVA (MRA). La recherche en ligne du registre (captcha) n'est pas utilisée."""
import json, re, subprocess, html as H, urllib.parse

MOTS = re.compile(r"(?i)list|regist|licen[cs]|gazette|compan|strik|struck|remov|defunct|contractor|consultant|supplier|operator|export|member|director|xls|csv|award|dataset|download")


def textes(b, n="/tmp/mu_s.pdf"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(n, "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", n, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def page(P, R, u, maxi=40, mots=MOTS):
    try:
        c, e, b = P.lire(u, timeout=60)
        t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print(f"== {u} : HTTP {c}, {len(b)} o, {e.get('Content-Type')} ; {ti.group(1).strip()[:80] if ti else ''}", flush=True)
        L = {}
        for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", t):
            x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(x))).strip()
            if mots.search(h + " " + x):
                L[urllib.parse.urljoin(u, h)] = x
        for h, x in list(L.items())[:maxi]:
            print(f"   {h[:170]} | {x[:80]}", flush=True)
        return t
    except R.Refus as x:
        print("REFUS", u[:80], x, flush=True)
    except Exception as x:
        print("ERR", u[:100], type(x).__name__, str(x)[:120], flush=True)


def voir(P, R, u, n=6, cle=None):
    try:
        c, e, b = P.lire(u, timeout=200)
        if b[:4] != b"%PDF":
            print("PDF ?", u[-80:], c, len(b), b[:60], flush=True); return ""
        t = textes(b); L = [l for l in t.splitlines() if l.strip()]
        print(f"PDF {u[-80:]} : {len(b)} o, {t.count(chr(12))} p, {len(L)} lignes ; numéros C {len(set(re.findall(r'C ?[0-9]{4,9}', t)))} ; sociétés {len(re.findall(r'(?i)ltd|limited|ltee|ltée', t))}", flush=True)
        for l in L[:3] + L[len(L) // 2:len(L) // 2 + n]:
            print("   ", l[:190], flush=True)
        return t
    except R.Refus as x:
        print("REFUS", u[:80], x, flush=True)
    except Exception as x:
        print("ERR", u[:100], type(x).__name__, str(x)[:120], flush=True)
    return ""


def medias(P, R, b, pages=40, mots=None):
    n = 0
    try:
        for p in range(1, pages + 1):
            c, e, o = P.lire(f"{b}/wp-json/wp/v2/media?per_page=100&page={p}&media_type=application&_fields=source_url,date")
            if c != 200 or o[:1] != b"[":
                print(f"[{b}] médias p{p} : HTTP {c}, {len(o)} o", flush=True); break
            L = json.loads(o); n += len(L)
            for x in L:
                if not mots or mots.search(x["source_url"]):
                    print("   ", x["source_url"][:190], flush=True)
            if len(L) < 100:
                break
        print(f"[{b}] {n} documents", flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print("ERR", b, type(x).__name__, str(x)[:120], flush=True)


def regle(R, h, u="/"):   # pourquoi un site est écarté : règle écrite ou fichier illisible (aucune demande en plus)
    ok = R.permis(f"https://{h}{u}"); r = R.permis.__defaults__[0].get(f"https://{h}")
    print(f"ROBOTS {h} : permis {ok} ; illisible {getattr(r, 'disallow_all', None)} ; règles {str(r)[:500]!r}", flush=True)


B = "https://companies.govmu.org/cbrd/wp-content/uploads/"
# listes du registre, de la plus récente à la plus ancienne : (date de la liste, fichier)
LISTES = (("2026-12", "2026/12/Reg_Fees_2027_DOM.pdf"), ("2026-12", "2026/12/Reg_Fees_2027_GBC_GBCF.pdf"), ("2026-12", "2026/12/Reg_Fees_2027_GLB_GLBF.pdf"), ("2026-12", "2026/12/Reg_Fees_2027_AUTH.pdf"),
          ("2025-12", "2025/12/List-of-Companies-with-Registration-Fees-Due-2026-as-at-16-December-2025.pdf"), ("2024-12", "2025/08/List-of-Companies-with-respective-registration-fee-for-year-2025.pdf"),
          ("2024-12n", "2025/08/List-of-companies-with-NO-yearly-registration-fees-2025.pdf"))
COMP = "2025/12/List-of-Compounding-fees-due-as-at-15.12.2025-website.pdf"
TAXES = ("2025/09/Trade-Fees-Payable-for-Installment-July-2023-to-Dec-2023-Due-By-20.01.2024.pdf", "2025/09/Trade-Fees-Payable-for-Installment-July-2023-to-Dec-2023-Due-By-20.01.2024-part-2.pdf", "2025/09/Trade-Fees-Payable-for-Installment-January-2023-to-June-2023-Due-By-30.06.2023.pdf")
AVIS = (("2020-10-20", "2025/09/NOTICE-UNDER-SECTION-311.-G-GAZ-20-oct.pdf"), ("2020-10-05", "2025/09/NOTICE-UNDER-SECTION-311.-G-GAZ-05-oct.pdf"), ("2020-03-02", "2025/09/NOTICE-UNDER-SECTION-311-dated-02-03-2020.pdf"), ("2020-09-02", "2025/09/NOTICE-UNDER-SECTION-311-1-CA.pdf"),
        ("2021-03", "2025/09/NOTICE-march-21.pdf"), ("2021-01", "2025/09/notice-jan-2021.pdf"))
CODES = "2025/09/Trade_code_NSIC_Active_Full-List-28-MAY-2024-12.09.24-updated.pdf"
TVA = "https://www.mra.mu/download/ListofVATRegPersons.pdf"
MOTIF = re.compile(r"^\s*([A-Z]{1,3}) ?(\d{1,7})\s+(\S.*)$")


def norme(l, n):   # numéro de dossier du registre, sans zéros de tête
    return f"{l}{int(n)}"


def brn(x):   # numéro BRN (lettre, année sur 2 chiffres, dossier sur 6 chiffres) -> numéro de dossier
    return norme(x[0], x[3:]) if re.fullmatch(r"[A-Z]\d{8}", x) else None


def lit(P, u, cache={}):
    if u not in cache:
        c, e, b = P.lire(u if u[:4] == "http" else B + u, timeout=600)
        if c != 200 or b[:4] != b"%PDF":
            raise RuntimeError(f"mu : {u[-60:]} : HTTP {c}, {len(b)} o")
        cache[u] = textes(b)
    return cache[u]


def simple(t):   # numéro, nom, catégorie, nature
    D, rate = {}, 0
    for l in t.replace(chr(12), "\n").split("\n"):
        m = MOTIF.match(l)
        if not m:
            rate += bool(re.match(r"^\s*[A-Z]{1,3}\d{2,}", l)); continue
        r = re.sub(r"\s+[\d,]+(?:\.\d\d)?(?:\s+20\d\d)?\s*$", "", m[3]).rstrip()
        k = re.search(r"\s+(DOMF?|GBCF?|GLBF?|AUTHF?|GBC ?[12])(?:\s+([A-Z]{3}))?$", r)
        nom = re.sub(r"\s+", " ", r[:k.start()] if k else r).strip()
        D.setdefault(norme(m[1], m[2]), (nom, k[1] if k else "", (k[2] or "") if k else ""))
    return D, rate


def tva(t):
    L = {}
    for l in t.replace(chr(12), "\n").split("\n"):
        m = re.match(r"^\s*(?:VAT)?(\d{7,8})\s+([A-Z]\d{6,9}[A-Z]?)\s+(\S.*)$", l)
        if m and m[2][0] != "I":
            p = re.split(r"\s{2,}", m[3].strip()); L[m[2]] = (p[0], p[1] if len(p) > 1 else "")
    return L


def taxes(t):   # BRN, nom (s'il tient sur la ligne), code d'activité ; jamais les particuliers
    L = {}
    for l in t.replace(chr(12), "\n").split("\n"):
        m = re.match(r"^\s*([A-HJ-Z]\d{8})\s+(.*?)\s*\b(\d{5})\b", l)
        if m:
            n = L.setdefault(m[1], ["", []]); n[0] = n[0] or re.sub(r"\s+", " ", m[2]).strip(); m[3] in n[1] or n[1].append(m[3])
    return L


def comp(t):
    return {norme(m[1], m[2]): (m[4], m[5], re.sub(r"\s+", " ", m[3]).strip()) for m in re.finditer(r"(?m)^\s*([A-Z]{1,3})(\d{1,7})\b(.*?)\b([A-Z]{2,5})\s+((?:19|20|18)\d\d-\d\d-\d\d)", t)}


CAT = {"DOM": "Domestic company", "GBC": "Global business company", "AUTH": "Authorised company", "GLB": "Global business licence"}
NAT = {"PRV": "Private company", "PUB": "Public company", "COM": "Commercial partnership"}
LET = {"C": "Company", "P": "Partnership", "L": "Limited partnership", "FD": "Foundation"}
VIDE = re.compile(r"(?i)^[\W]*(?:(?:co|company|compagnie|cie|pty|pte|and|et|ltd|ltee|ltée|limited|limitee|inc|llc|\(?mauritius\)?)[\W]*)*$")
LIC = "publication officielle, licence non précisée"


def documents(P):   # listes du registre en ligne aujourd'hui, de la plus récente à la plus ancienne
    U = []
    for p in range(1, 31):
        c, e, o = P.lire(f"https://companies.govmu.org/cbrd/wp-json/wp/v2/media?per_page=100&page={p}&media_type=application&_fields=source_url")
        if c != 200:
            break
        L = json.loads(o); U += [x["source_url"] for x in L]
        if len(L) < 100:
            break
    f = lambda m: sorted({u for u in U if re.search(m, u, re.I)}, key=lambda u: re.search(r"/(20\d\d/\d\d)/", u)[1], reverse=True)
    return f(r"/Reg_Fees_20\d\d_|Companies-with-Registration-Fees-Due|respective-registration-fee"), f(r"NO-yearly-registration-fee"), f(r"Compounding-fees-due"), f(r"Trade-Fees-Payable-for-Inst"), f(r"NOTICE-UNDER-SECTION-311|/NOTICE-march-21|/notice-jan-2021"), f(r"Trade_code_NSIC_Active")


def date_liste(u):   # mois de la liste d'après son nom ou son dossier
    a = re.search(r"/(20\d\d)/(\d\d)/[^/]*$", u); n = u.split("/")[-1]
    return "2024-12" if "year-2025" in n or "fees-2025" in n else f"{a[1]}-{a[2]}"


def libelles(t):   # code d'activité sur 5 chiffres -> libellé
    D, k, col = {}, None, 0
    for l in t.replace(chr(12), "\n").split("\n"):
        m = re.match(r"^(\s{0,8}(\d{5})\s+)(\S.*)$", l)
        if m:
            k = m[2] if m[2] not in D else None; col = len(m[1])
            if k:
                D[k] = re.split(r"\s{3,}", m[3])[0].strip()
        elif k and l.strip() and abs(len(l) - len(l.lstrip()) - col) <= 1:
            D[k] += " " + re.split(r"\s{3,}", l.strip())[0]
        elif l.strip() and len(l) - len(l.lstrip()) < col:
            k = None
    return {a: re.sub(r"\s+", " ", b) for a, b in D.items()}


def construire(R, P):
    pd = R.pd; cle = lambda x: re.sub(r"\W", "", x.upper()); F, N, K, T, A, Z = documents(P)
    print(f"[mu] listes du registre en ligne : droits {len(F)}, sans droits {len(N)}, pénalités {len(K)}, activités {len(T)}, avis {len(A)}, codes {len(Z)}", flush=True)
    if len(F) < 2 or not K:
        raise RuntimeError("mu : listes du registre introuvables, à revoir")
    E = {}; dernier = max(date_liste(u) for u in F + K); an = f"{int(dernier[:4]) - 1}-{dernier[5:]}"   # une société est active si elle figure sur une liste de moins d'un an environ
    def mettre(k, nom, **v):
        x = E.setdefault(k, {"noms": []}); nom and x["noms"].append(nom)
        for a, b in v.items():
            if b and not x.get(a):
                x[a] = b
        return x
    for u in sorted(F + N, key=date_liste, reverse=True):
        D, rate = simple(lit(P, u)); d = date_liste(u); D = {k: v for k, v in D.items() if re.match(r"(C|P|L|FD)\d", k)}
        print(f"[mu] liste {d} {u.split('/')[-1][:60]} : {len(D)} dossiers, {rate} lignes non lues", flush=True)
        for k, (nom, c, n) in D.items():
            x = mettre(k, nom, liste=d, cat=c, nature=n, source=f"Corporate and Business Registration Department, {u.split('/')[-1]}"); x["sans"] = x.get("sans") or u in N
    for u in K:
        D = comp(lit(P, u)); d = date_liste(u); print(f"[mu] pénalités {d} : {len(D)} dossiers", flush=True)
        for k, (st, deb, nom) in D.items():
            x = mettre(k, "" if VIDE.match(nom) else nom, debut=deb, liste=d, source=f"Corporate and Business Registration Department, {u.split('/')[-1]}")
            x["liste"] = max(x["liste"], d) if st == "LIV" else x["liste"]
    t = lit(P, TVA); etat = re.search(r"as at\s+(\d{2})\.(\d{2})\.(\d{4})", t); V = tva(t)
    if not etat or len(V) < 25000:
        raise RuntimeError("mu : liste TVA jugée incomplète")
    st = f"Mauritius Revenue Authority, List of VAT Registered Persons au {etat[1]}.{etat[2]}.{etat[3]}"
    for b, (nom, ens) in V.items():
        k = brn(b) if b[0] in "CPL" else None
        x = mettre(k or b, nom, source=st); x["tva"] = True; x["brn"] = b; x["enseigne"] = "" if VIDE.match(ens) else ens
    X = {}
    for u in T:
        for b, (nom, codes) in taxes(lit(P, u)).items():
            a = X.setdefault(b, ["", []]); a[0] = a[0] or ("" if VIDE.match(nom) else nom); a[1] += [c for c in codes if c not in a[1]]
    lib = libelles(lit(P, Z[0])) if Z else {}; seuls = 0
    for b, (nom, codes) in X.items():
        k = brn(b) if b[0] in "CPL" else None
        if (k or b) not in E:
            if not nom:
                continue
            seuls += 1
        x = mettre(k or b, nom, source="Corporate and Business Registration Department, listes des trade fees 2023"); x["brn"] = x.get("brn") or b; x["act"] = [f"{lib[c]} ({c})" if lib.get(c) else c for c in codes]
    print(f"[mu] TVA {len(V)} ; activités {len(X)} BRN, {len(lib)} libellés, codes sans libellé {len({c for v in X.values() for c in v[1]} - set(lib))}, {seuls} vus seulement là", flush=True)
    av = 0
    for u in A:
        for k, (nom, c, n) in simple(lit(P, u))[0].items():
            r = re.search(r"(?m)^\s*" + k[0] + r"?0*" + k[1:] + r"\s+(.+)$", lit(P, u)); nom = re.split(r"\s{2,}", r[1].strip())[0] if r else nom
            if k not in E and re.match(r"C\d", k):
                mettre(k, nom, source=f"Corporate and Business Registration Department, {u.split('/')[-1]}")["radie"] = True; av += 1
    print(f"[mu] avis de radiation : {av} sociétés absentes des listes", flush=True)
    L = []
    for k, x in E.items():
        bons = [n for n in x["noms"] if not VIDE.match(n)]
        if not bons:
            continue
        nom = bons[0]
        for n in bons[1:]:
            if len(n) > len(nom) and n.upper().startswith(nom.upper()):
                nom = n
        let = re.match(r"[A-Z]+", k)[0]; c = x.get("cat", ""); g = x.get("source", "")
        actif = x.get("tva") or x.get("liste", "") >= an or x.get("sans")
        L.append({"numero": k, "nom": nom, "forme_brute": NAT.get(x.get("nature")) or LET.get(let) or {"F": "Foundation / Association"}.get(let, "(société, forme non précisée)"), "statut": "radie" if x.get("radie") else "actif" if actif else "autre",
                  "date_debut": x.get("debut"), "activite_brute": (x.get("act") or [None])[0], "source": g, "licence": LIC, "individuelle": False, "pays": "mu", "numero_registre": k,
                  "x_brn": x.get("brn"), "x_enseigne": x.get("enseigne") or None, "x_categorie": (CAT.get(c.rstrip("F").replace("GBC 1", "GBC"), c) + (" (foreign)" if c.endswith("F") else "")) if c else None,
                  "x_activites": " ; ".join(x["act"]) if len(x.get("act") or []) > 1 else None, "x_tva": "oui" if x.get("tva") else None, "x_derniere_liste": x.get("liste")})
    o = pd.DataFrame(L); print(f"[mu] {len(o)} dossiers, {len(E) - len(o)} sans nom écartés ; statuts {o['statut'].value_counts().to_dict()} ; formes {o['forme_brute'].value_counts().to_dict()}", flush=True)
    return o


def avec_lei(R, o):   # LEI par numéro de dossier puis par nom ; entités absentes ajoutées
    pd = R.pd; R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet")
    g = g[g["Entity.LegalAddress.Country"].fillna("").str.lower().eq("mu")].copy(); cle = lambda s: s.fillna("").astype(str).str.upper().str.replace(r"[^\w]", "", regex=True)
    g["cle"] = cle(g["Entity.LegalName"]); g["reg"] = g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].fillna("").astype(str).str.upper().str.strip()
    def dossier(r):
        m = re.fullmatch(r"(C|P|L|FD)?\s*0*(\d{2,6})(?:\s*\(?C\d.*)?", r)
        return norme(m[1] or "C", m[2]) if m else brn(r) if re.fullmatch(r"[CPL]\d{8}", r) else None
    g["num"] = g["reg"].map(dossier); o = o.copy(); o["lei"] = None; k = cle(o["nom"]); noms = dict(zip(o["numero"], k))
    pareil = [bool(n in noms and c and noms[n][:6] == c[:6]) for n, c in zip(g["num"], g["cle"])]
    par_num = g[pareil].drop_duplicates("num").set_index("num")["LEI"]; o["lei"] = o["numero"].map(par_num)
    r = g[~g["LEI"].isin(set(par_num)) & g["cle"].ne("")].drop_duplicates("cle").set_index("cle")["LEI"]; u = ~k.duplicated(keep=False) & o["lei"].isna(); o.loc[u, "lei"] = k[u].map(r)
    g = g[~g["LEI"].isin(set(o["lei"].dropna()))]; n = g[~g["cle"].isin(set(k))]; libre = n["num"].notna() & ~n["num"].isin(set(o["numero"])) & ~n["num"].duplicated(keep=False)
    a = pd.DataFrame({"numero": n["num"].where(libre, n["LEI"]), "nom": n["Entity.LegalName"], "lei": n["LEI"], "numero_registre": n["reg"], "code_postal": n["Entity.LegalAddress.PostalCode"], "ville": n["Entity.LegalAddress.City"], "pays": "mu", "individuelle": False,
                      "statut": n["Entity.EntityStatus"].map({"INACTIVE": "radie"}).fillna("autre"), "source": "GLEIF, Golden Copy (identifiants LEI)", "licence": "CC0 1.0", "forme_brute": n["Entity.LegalForm.EntityLegalFormCode"].where(~n["Entity.LegalForm.EntityLegalFormCode"].isin(["8888", "9999"]))})
    print(f"[mu] GLEIF : {len(n) + int(o['lei'].notna().sum())} entités, {len(par_num)} reliées par le numéro, {int(o['lei'].notna().sum()) - len(par_num)} par le nom, {len(a)} ajoutées (dont {int(libre.sum())} avec leur numéro de dossier)", flush=True)
    return pd.concat([o, a], ignore_index=True)


def recolte(R):
    P = R.Poli(); o = avec_lei(R, construire(R, P)); o["id"] = "mu:" + o["numero"]; o = o.drop_duplicates("id")
    if (o["source"].str.startswith("Corporate")).sum() < 80000:
        raise RuntimeError("mu : listes du registre jugées incomplètes")
    nb, ids = len(o), set(o["numero"]); d = R.avec_ancienne("mu", o.reset_index(drop=True))
    d = d.reset_index(drop=True); vieux = d.index >= nb; d = d[~(vieux & d["numero"].fillna("").astype(str).map(lambda x: brn(x) in ids if brn(x) else False))]
    print(f"[mu] base d'avant : {len(d) - nb} gardées après rapprochement des numéros BRN ; noms vides {int(d['nom'].fillna('').eq('').sum())} ; numéros en double {int(d['numero'].duplicated().sum())} ; date_debut {int(d['date_debut'].notna().sum())}, activité {int(d['activite_brute'].notna().sum())}, LEI {int(d['lei'].notna().sum())}", flush=True)
    R.ecrire("mu", d.reset_index(drop=True), {"source": "Corporate and Business Registration Department (listes officielles de sociétés) et Mauritius Revenue Authority (TVA)", "licence": LIC, "lu_le": R.time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
             "note": "sociétés en vie d'après les listes annuelles du registre (droits dus, sans droits, pénalités) et la liste TVA ; « autre » = plus sur les listes récentes ; sociétés civiles, commerçants individuels et la plupart des radiées absents"})


def sonde(R):
    P = R.Poli()
    o = construire(R, P); print(o.notna().sum().to_dict())
    for c in ("nom", "activite_brute", "x_categorie", "x_enseigne"):
        print(c, o[c].dropna().sample(12, random_state=3).tolist())
    print("noms courts", o[o["nom"].str.len() < 6]["nom"].head(20).tolist(), "sans suffixe", int((~o["nom"].str.contains(r"(?i)l[i.]?t|inc|llc|fund|cie|pcc")).sum()))
    l = avec_lei(R, o); print(l.tail(5).to_dict("records")[:3])
    for u in ("https://mauritiuslii.org/robots.txt", "https://mauritiuslii.org/terms-of-use/", "https://mauritiuslii.org/terms/", "https://mauritiuslii.org/about/", "https://mauritiuslii.org/gazettes/", "https://mauritiuslii.org/gazettes/2020"):
        t = page(P, R, u, 12, re.compile("(?i)/gazettes/20[0-9]+$|officialgazette|licen|terms|copyright|creativecommons"))
        if t:
            x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t))
            print("   années", sorted(set(re.findall(r"/gazettes/(\d{4})", t))), "avis", len(set(re.findall(r'href="(/akn[^"]+|/en/akn[^"]+)"', t))), list(dict.fromkeys(re.findall(r'href="([^"]*akn[^"]+)"', t)))[:3]); print("   ", [x[max(0, m.start() - 120):m.start() + 200] for m in re.finditer(r"(?i)creative commons|non-commercial|copyright|crawl-delay|licen[cs]ed under", x)][:5])

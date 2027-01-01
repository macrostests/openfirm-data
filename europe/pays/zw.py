"""Zimbabwe : listes officielles publiées (Banque de réserve, gazette, PRAZ)."""
import hashlib, html as H, re, subprocess, time, urllib.parse


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


GAZETTE = "https://zilslib.co.zw/wp-content/uploads/2026/09/Government-Gazette-Vol.-66-Extraordinary-PRAZ-Approved-List-4.9.26.pdf"


def _gazette(b):
    """Une ligne par inscription : nom, ville, catégorie. Ni adresse électronique ni téléphone ne sont gardés."""
    L = _pdf(b).split("\n"); S = []; cat = ""; lib = ""; r = None; col = 0; tab = False; tampon = ""
    for l in L:
        s = l.strip()
        if not s or "Government Gazette Extraordinary" in s:
            continue
        if re.match(r"(?i)NOTICE is hereby", s) or re.match(r"General Notice", s):
            tab = False; tampon = ""; r = None
        if re.match(r"(?i)no\.?\s+organi[sz]ation", s):
            tab = True; m = re.search(r"(?i)categor(?:y|ies)\s*:?\s*([A-Z]{1,2}\s*/\s*[A-Z]{1,3}\s*/\s*\d+)", tampon)
            if tampon:
                cat = re.sub(r"\s", "", m.group(1)) if m else ""; k = re.search(r"(?i)registered\s+suppliers?\s+of\s+(.{3,160}?)\s*[—–-]*\s*\(", tampon); lib = k.group(1).strip(" —–-") if k else ""
            tampon = ""; r = None; continue
        if not tab:
            tampon += " " + s; continue
        n = re.match(r"\s*(\d{1,4})\s*\.?(?=\s|$)", l); x = l[n.end():] if n else l; dec = len(l) - len(x)
        m = re.search(r"\S*@\S*", x)
        if m:
            r = {"no": n.group(1) if n else "", "nom": x[:m.start()].strip(), "cat": cat, "lib": lib, "ville": ""}; S.append(r); col = dec + m.start()
            v = re.search(r"\d\s{2,}([A-Za-z][A-Za-z .'-]{2,30})$", x[m.end():].rstrip()); r["ville"] = v.group(1) if v else ""
        else:
            y = re.split(r"\s{3,}|(?<!\S)\+?\d{9,}", l[dec if n else 0:max(col - 1, 30)].strip())[0].strip() if r else ""
            if n and r and not r["no"]:
                r["no"] = n.group(1); r["nom"] += " " + y
            elif n and y:
                r = {"no": n.group(1), "nom": y, "cat": cat, "lib": lib, "ville": ""}; S.append(r)
            elif r and y and re.search(r"[A-Za-z]{2}", y) and len(l) - len(l.lstrip()) < 30:
                r["nom"] += " " + y
    return S


def _table(R, h):
    import html as H
    f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()
    return [[f(k) for k in re.findall(r"(?s)<t[dh].*?</t[dh]>", y)] for x in re.findall(r"(?s)<table.*?</table>", h) for y in re.findall(r"(?s)<tr.*?</tr>", x)]


RE = "https://www.zera.co.zw/recommended-solar-companies/"
ETRANGER = re.compile(r"(?i)\b(?:south africa|zambia|botswana|mozambique|malawi|kenya|china|india|dubai|gmbh|s\.?r\.?l|pty|fze|fzco|uab|b\.v|a/s|s\.p\.a|inc)\b(?!.*zimbabwe)")
SANS_NOM = re.compile(r"(?i)^(?:(?:the|new|dental|medical|private|general|eye|family|health|optical|physiotherapy|maternity|practice|surgery|clinic|pharmacy|laboratory|rooms?|consulting|practitioner|centre|hospital|nursing|home|and|&|n/?a|nil|none|test)\W*)+$")


def _nom(s):
    """Nom légal et nom commercial."""
    s = re.sub(r"\s+", " ", re.sub(r"\(\s*\(", "(", H.unescape(str(s)))).strip(" ,;.-•\xa0")
    p = re.split(r"(?i),?\s*(?:\btrading\s+as\b|(?<![A-Za-z])t\s?/\s?a(?![A-Za-z]))\s*:?\s*", s, maxsplit=1)
    return (p[0].strip(" ,;.-") or p[-1].strip(" ,;.-"), p[1].strip(" ,;.-") if len(p) > 1 and p[0].strip() else None)


def _cle(s):
    s = re.sub(r"(?i)\(?\b(?:private|pvt|pbc|limited|ltd|p\s?/\s?l)\b\.?\)?", "", s.upper().replace("&", "AND"))
    return re.sub(r"[^\w]", "", s)


def _ville(s):
    s = re.sub(r"\s+", " ", re.sub(r"(?i)\b(city|zimbabwe)\b|\d+", "", s or "")).strip(" ,.-'").title()
    return s if 2 < len(s) < 31 else None


def _solaire(t):
    """Colonnes de la liste de la ZERA : numéro, nom (replié sur plusieurs lignes), services... Seul le nom est gardé."""
    S = []; fin = 0
    for l in t.split("\n"):
        m = re.match(r"\s*No\.?\s+Company Name\s+(?=Services)", l)
        if m:
            fin = m.end(); continue
        n = re.match(r"\s{0,4}(\d{1,3})\.\s+(?=\S)", l)
        if not fin or not l.strip() or re.match(r"\s*Page \d+", l):
            continue
        if n:
            S.append([re.split(r"\s{2,}|•", l[n.end():])[0].strip()])
        elif S and len(l) - len(l.lstrip()) < 12 and not l.lstrip().startswith("•"):
            S[-1].append(re.split(r"\s{2,}|•", l.strip())[0].strip())
    return [" ".join(x) for x in S]


def lire_listes(R, villes):
    P = R.Poli(); O = []; manque = []
    def une(nom, src, lic="licence non précisée", **k):
        n, c = _nom(nom)
        if "@" in n or re.search(r"\d{6,}", n) or re.fullmatch(r"(?i)(forwarding|complete|logistics|services|n/?a)", n):
            return
        if len(n) > 2 and re.search(r"[A-Za-z]{2}", n) and len(n) < 160:
            O.append({"nom": n, "x_nom_commercial": c, "source": src, "licence": lic, **k})
    def bloc(f):
        a = len(O)
        try:
            f()
        except Exception as x:
            del O[a:]; manque.append(f.__name__); print(f"[zw] {f.__name__} : {type(x).__name__} {str(x)[:120]}", flush=True)
        print(f"[zw] {f.__name__} : {len(O) - a} lignes", flush=True)
    def texte(u):
        c, e, b = P.lire(u)
        if c != 200:
            raise RuntimeError(f"HTTP {c}")
        return b
    def gazette():
        b = texte(GAZETTE); G = _gazette(b) if b[:4] == b"%PDF" else []
        if len(G) < 20000:
            raise RuntimeError(f"réponse inattendue : {len(b)} octets, début {R.masque(b[:30])}, {len(G)} lignes")
        for r in G:
            if ETRANGER.search(r["nom"]) or (_ville(r["ville"]) and _ville(r["ville"]) not in villes):   # fournisseurs établis hors du Zimbabwe
                continue
            une(r["nom"], "Zimbabwe, Government Gazette no 66 du 04.09.2026, fournisseurs agréés par la PRAZ", ville=_ville(r["ville"]), activite_brute=r["lib"] or None, x_categories_praz=r["cat"] or None, societe=bool(R.SOCIETE.search(r["nom"])), perso=not R.SOCIETE.search(r["nom"]))
    def carburants():
        for u in ("https://www.zera.co.zw/liquid-fuels-licensees/", "https://www.zera.co.zw/lpg-licensees/"):
            T = [t for t in _table(R, texte(u).decode("utf-8", "replace")) if len(t) > 5 and t[0] and t[0].lower() != "registered name"]
            if len(T) < 300:
                raise RuntimeError(f"{len(T)} lignes")
            for t in T:
                une(t[0], "Zimbabwe, ZERA, titulaires de licences de carburants", activite_brute="licence " + t[2].lower(), x_licence=t[3] or None, societe=True)
    def solaire():
        h = texte(RE).decode("utf-8", "replace"); u = re.findall(r'href="([^"]+REGISTERED-RE-SERVICE-PROVIDERS[^"]+\.pdf)"', h)
        for n in _solaire(_pdf(texte(u[0]), "re")):
          for n in re.split(r"\s*\b\d{2,3}\.\s?(?=[A-Za-z])", n):
            une(n, "Zimbabwe, ZERA, entreprises d'énergie renouvelable inscrites", activite_brute="renewable energy services", societe=True)
    def douane():
        h = texte("https://www.zimra.co.zw/").decode("utf-8", "replace"); u = H.unescape(re.findall(r'href="([^"]+)"[^>]*>\s*(?:<[^>]+>\s*)*List of Registered Clearing Agents', h)[0])
        for l in _pdf(texte(urllib.parse.urljoin("https://www.zimra.co.zw/", u)), "ag").split("\n"):
            m = re.match(r"\s*20\d\d\s+(\d{8,10})?\s*(\S.*?)\s+R\s?\d{1,3}\b", l)
            if m:
                une(m.group(2), "Zimbabwe, ZIMRA, déclarants en douane agréés", activite_brute="customs clearing agent", societe=True)
    def tva():
        for t in _table(R, texte("https://www.zimra.co.zw/domestic-taxes/vat/consolidated-list-of-value-added-withholding-tax-agents").decode("utf-8", "replace")):
            if len(t) == 3 and t[0].isdigit():
                une(t[1], "Zimbabwe, ZIMRA, agents de retenue de la TVA", societe=True)
    def assurances():
        for t in _table(R, texte("https://ipec.co.zw/regulated-entities/").decode("utf-8", "replace")):
            if len(t) > 2 and not re.search(r"(?i)^name|address|reassurers$|insurers$|assurers$|brokers$|agents?$", t[0]) and "address" not in t[1].lower():
                une(t[0], "Zimbabwe, IPEC, entités d'assurance agréées", activite_brute="insurance", societe=True)
    def sante():
        T = [t for t in _table(R, texte("https://hpa.co.zw/registered-facilities/").decode("utf-8", "replace")) if len(t) == 5 and t[0] != "Facility Name"]
        if len(T) < 2000:
            raise RuntimeError(f"{len(T)} lignes")
        for t in T:   # le nom du praticien ne sert qu'à reconnaître un cabinet personnel ; il n'est pas gardé
            if SANS_NOM.match(t[0]) or len(t[0]) < 4:
                continue
            t[0] = re.sub(r"(?i)\s*[-–,(]\s*dr[_.\s].*$", "", t[0]).strip()
            p = [w for w in re.split(r"[\s-]+", t[3] + " " + t[4]) if len(w) > 2]; perso = bool(re.search(r"(?i)^dr\b|\b(?:dr|mr|mrs|ms|sr)\.?\s", t[0])) or any(re.search(r"(?i)\b" + re.escape(w) + r"\b", t[0]) for w in p)
            perso = perso or (bool(re.search(r"(?i)surgery|practice|rooms?\b|physio|practitioner|counsel", t[0])) and not R.SOCIETE.search(t[0]))
            une(t[0], "Zimbabwe, Health Professions Authority, établissements de santé inscrits", ville=_ville(t[2]), activite_brute="health facility", perso=perso)
    for f in (gazette, carburants, solaire, douane, tva, assurances, sante):
        bloc(f)
    if {"gazette", "sante"} & set(manque):   # une grande source absente : rien n'est réécrit
        raise RuntimeError(f"zw : sources non lues {manque}")
    return R.pd.DataFrame(O).reindex(columns=["nom", "x_nom_commercial", "ville", "activite_brute", "x_categories_praz", "x_licence", "source", "licence", "societe", "perso"])


def construire(R):
    pd = R.pd; R.r2().download_file("openfirm-site", "_state/europe/zw/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet").reset_index(drop=True)
    st = R.r2_json("zw/stats.json") or {}; st["praz_lu_le"] = st.get("praz_lu_le") or st.get("lu_le") or ""
    if (pd.Timestamp.now() - pd.Timestamp(st["praz_lu_le"] or "2020-01-01")).days > 25:   # registre en ligne de la PRAZ : relu une fois par mois
        pris = []; garde = R.ecrire; R.ecrire = lambda cc, df, extra=None: pris.append(df)
        try:
            R.zimbabwe(); p = pris[0].reset_index(drop=True); a = pd.concat([p, a[~a["id"].isin(set(p["id"]))]], ignore_index=True); st["praz_lu_le"] = time.strftime("%Y-%m-%d")
        except Exception as x:
            print(f"[zw] PRAZ non relue : {type(x).__name__} {str(x)[:120]}", flush=True)
        finally:
            R.ecrire = garde
    d = lire_listes(R, set(a["ville"].dropna())); d["k"] = d["nom"].map(_cle); d = d[d["k"].str.len().gt(2)]; n0 = len(d)
    uni = lambda s: " ; ".join(dict.fromkeys(v for v in s if isinstance(v, str) and v)) or None
    prem = lambda s: next((v for v in s if isinstance(v, str) and v), None)
    g = d.groupby("k", sort=False).agg({"nom": "first", "x_nom_commercial": uni, "ville": prem, "activite_brute": uni, "x_categories_praz": uni, "x_licence": uni, "source": "first", "licence": "first", "societe": lambda s: s.eq(True).any(), "perso": lambda s: s.eq(True).any()})
    print(f"[zw] {n0} lignes, {len(g)} noms distincts", flush=True)
    a["_k"] = a["nom"].fillna("").map(lambda s: _cle(_nom(s)[0])); K = set(a["_k"]) | set(a["nom"].fillna("").map(_cle))
    for c in ("x_nom_commercial", "x_categories_praz", "x_licence", "activite_brute", "ville"):   # une société déjà connue garde sa ligne et son numéro, et reçoit ce qui lui manque
        v = a["_k"].map(g[c]); a[c] = a[c].where(a[c].notna() & a[c].ne(""), v) if c in a.columns else v
    sur = a["_k"].isin(set(g.index[g["societe"]])) & a["nom"].fillna("").str.contains(R.SOCIETE); a.loc[sur, "individuelle"] = False
    o = g[~g.index.isin(K)].reset_index(); o["numero"] = "L-" + o["k"].map(lambda k: hashlib.sha1(k.encode()).hexdigest()[:12]); o["id"] = "zw:" + o["numero"]; o["pays"] = "zw"; o["statut"] = "autre"
    f = o["nom"]; ste = f.str.contains(R.SOCIETE); o["individuelle"] = [True if p and not s else False if s or q else None for s, q, p in zip(ste, o["societe"], o["perso"])]
    o["forme_brute"] = "(entreprise, forme non précisée)"; o.loc[f.str.contains(r"(?i)\b(?:pvt|private|p/l|limited|ltd)\b"), "forme_brute"] = "Private limited company (Pvt Ltd)"; o.loc[f.str.contains(r"(?i)\bpbc\b|private\)? business corp"), "forme_brute"] = "Private business corporation (PBC)"
    d = pd.concat([a.drop(columns="_k"), o.drop(columns=["k", "societe", "perso"])], ignore_index=True).drop_duplicates("id")
    print(f"[zw] base d'avant {len(a)}, ajoutés {len(o)} ; ajoutés par source {o['source'].value_counts().to_dict()} ; individuelle {o['individuelle'].map(str).value_counts().to_dict()} ; remplis " + ", ".join(f"{c} {int(d[c].notna().sum())}" for c in d.columns), flush=True)
    return d, o, st["praz_lu_le"]


def sonde(R):
    import urllib.request, urllib.error
    for h in ("www.rbz.co.zw", "www.dcip.gov.zw", "www.cipz.gov.zw", "www.zida.co.zw", "www.cifoz.co.zw", "www.timb.co.zw", "data.gov.zw", "archive.gazettes.africa", "www.minesandminerals.gov.zw"):   # une seule vérification : réponse exacte de robots.txt
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=60) as r:
                b = r.read(20000); print(h, r.status, r.headers.get("Content-Type"), len(b), b[:400], flush=True)
        except urllib.error.HTTPError as x:
            b = x.read(3000); print(h, "HTTP", x.code, x.headers.get("Server"), re.sub(rb"<[^>]+>|\s+", b" ", b)[:200], flush=True)
        except Exception as x:
            print(h, type(x).__name__, str(x)[:200], flush=True)


def recolte(R):
    d, o, praz = construire(R); listes = " ; ".join(sorted(d["source"].dropna().unique()))
    R.ecrire("zw", d, {"source": listes, "licence": "publications officielles, licence non précisée ; GLEIF : CC0", "lu_le": time.strftime("%Y-%m-%d"), "praz_lu_le": praz, "registre": False, "partiel": True,
                       "note": "réunion de listes officielles : fournisseurs de l'État (PRAZ), gazette du 04.09.2026, licences de carburants, établissements de santé, déclarants en douane, assurances ; pas le registre des sociétés, numéros internes, situation au registre non connue"})

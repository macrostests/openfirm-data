"""Eswatini : registre des sociétés (recherche publique de noms, online.gov.sz) et listes de licences (FSRA, ESCCOM)."""
import collections, hashlib, html as H, re, subprocess, time, urllib.parse

U = "https://online.gov.sz/e-companysearch.aspx"
S_REG = "Eswatini, registre des sociétés (Registrar of Companies, recherche publique online.gov.sz)"
S_FSRA = "Eswatini, FSRA, établissements financiers agréés"
S_ESC = "Eswatini, ESCCOM, titulaires de licences"
LIC = "licence non précisée"
MOTS = ["investments", "trading", "enterprise", "holding", "construct", "transport", "services", "associat", "church", "farm", "logistic", "consult", "propert", "pty"]
COMMUNS = "INVESTMENTS (PROPRIETARY) LIMITED PTY LTD"
LOT = 1200   # sociétés au plus attendues par recherche : les réponses restent petites


def _net(k):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()


def _champs(h):
    return {n: H.unescape(v) for n, v in re.findall(r'(?is)<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', h)}


def _cherche(P, q, h):
    d = _champs(h); d.update({"ctl00$MainContent$txtreserve": q, "ctl00$MainContent$Button1": re.search(r'(?is)name="ctl00\$MainContent\$Button1"[^>]*value="([^"]*)', h).group(1)})
    c, e, b = P.lire(U, data=urllib.parse.urlencode(d).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}, timeout=900)
    if c != 200:
        raise RuntimeError(f"HTTP {c}")
    x = b.decode("utf-8", "replace")
    if "txtreserve" not in x:
        raise RuntimeError("page inattendue")
    S = set()
    for t in re.findall(r"(?is)<tr(?:(?!<tr).)*?</tr>", x):
        l = [_net(k) for k in re.findall(r"(?is)<t[dh].*?</t[dh]>", t)]
        if len(l) == 3 and l[1] and l[0] and l[1] != "Company Status" and re.fullmatch(r"(?:\d+/\d+/\d{4})?", l[2]):
            S.add(tuple(l))
    return S


def _grammes(noms):
    """Nombre de noms qui contiennent chaque suite de deux ou trois lettres."""
    C = collections.Counter()
    for n in noms:
        C.update({n[i:i + k] for k in (2, 3) for i in range(len(n) - k + 1) if re.fullmatch(r"[A-Z0-9]+", n[i:i + k])})
    return C


def _suite(noms, faits):
    """Choix des recherches suivantes : couvrir, au moindre volume, les noms connus qu'aucune recherche générale n'aurait donnés."""
    C = _grammes(noms); J = [f.upper() for f in faits if len(f) <= 3]; reste = [n for n in noms if not any(j in n for j in J)]; F = []
    print(f"[sz] {len(noms)} noms connus, {len(reste)} pas encore recoupés par une recherche courte", flush=True)
    G = collections.defaultdict(set); D = {}
    for i, n in enumerate(reste):
        D[i] = {n[a:a + k] for k in (2, 3) for a in range(len(n) - k + 1)}
        D[i] = {g for g in D[i] if g in C and C[g] <= LOT and g.lower() not in faits}
        for g in D[i]:
            G[g].add(i)
    while G and len(F) < 150:
        g = max(G, key=lambda k: len(G[k]) / (C[k] + 60)); v = G.pop(g)
        if not v:
            break
        F.append(g.lower())
        for i in v:
            for o in D[i]:
                o in G and G[o].discard(i)
    return F, len(reste)


def _registre(R):
    P = R.Poli(); L = R.Lente("sz", MOTS + ["@paires", "@suite"], 1.2); e = L.e; e.setdefault("faits", []); e.setdefault("trop", []); e.setdefault("tours", 0); h = ""; rates = 0
    def page():
        c, x, b = P.lire(U); t = b.decode("utf-8", "replace")
        if c != 200 or "txtreserve" not in t:
            raise RuntimeError(f"page de recherche : HTTP {c}")
        return t
    while L.tour():
        q = e["file"][0]
        if q[0] == "@":
            N = {k.split("|")[0].upper() for k in e["vus"]}
            if q == "@paires":   # toutes les suites de deux signes rares, présentes ou non dans les noms déjà connus
                C = _grammes(N); A = "ABCDEFGHIJKLMNOPQRSTUVWXYZ"; B = [a + b for a in A for b in A if a + b not in COMMUNS and C[a + b] <= 400]
                B.sort(key=lambda g: C[g]); F = [b.lower() for b in B] + list("0123456789&")
                print(f"[sz] {len(N)} noms connus ; {len(F)} suites de deux signes à chercher", flush=True)
            else:
                F, r = _suite(N, set(e["faits"]) | set(e["trop"])); e["tours"] += 1
                print(f"[sz] tour {e['tours']} : {len(F)} recherches choisies", flush=True)
                F = F + ["@suite"] if F and e["tours"] < 12 else []
            e["file"] = F + e["file"][1:]; continue
        L.attendre(); t = time.time()
        try:
            h = h or page(); S = _cherche(P, q, h); rates = 0
        except R.Refus as x:
            L.stop(f"arrêt, le site refuse : {x}")
        except Exception as x:
            rates += 1; h = ""; print(f"[sz] recherche sautée : {type(x).__name__} {str(x)[:80]}", flush=True); e["trop"].append(q); e["file"].pop(0)
            if rates > 4:
                L.stop("cinq échecs de suite")
            time.sleep(60); continue
        a = len(e["vus"])
        for l in S:
            e["vus"]["|".join(l)] = 1
        e["faits"].append(q); e["file"].pop(0); e.setdefault("gain", []).append([len(S), len(e["vus"]) - a])
        time.sleep(min(60, time.time() - t))   # autant de repos que de travail pour le serveur
    g = e.get("gain", []); print(f"[sz] {len(g)} recherches ; nouveautés sur les 100 dernières : {sum(x[1] for x in g[-100:])} pour {sum(x[0] for x in g[-100:])} lignes lues ; sautées {len(e['trop'])}", flush=True)
    return L, [k.rsplit("|", 2) for k in e["vus"]]


def _cle(s):
    s = re.sub(r"(?i)\(?\b(?:proprietary|pty|limited|ltd)\b\.?\)?", "", str(s).upper().replace("&", "AND")); return re.sub(r"[^\w]", "", s)


def _licences(R):
    """Établissements agréés : noms de sociétés seulement, les particuliers sont écartés."""
    P = R.Poli(); O = []; B = "https://www.fsra.co.sz/"
    try:
        for s in ("credit-savings-institutions", "insurance", "retirement-funds", "capital-markets"):
            c, e, b = P.lire(f"{B}{s}-licensed/")
            for a in sorted(set(re.findall(r"list\.php\?ldsbhgy=[^\"'#]+", b.decode("utf-8", "replace")))):
                c, e, x = P.lire(f"{B}{s}-licensed/{H.unescape(a)}"); t = urllib.parse.unquote_plus(a.split("=")[1])
                O += [(_net(n), S_FSRA, t) for n in re.findall(r'(?is)class="col-md-6 fspList">(.*?)</div>', x.decode("utf-8", "replace"))]
    except Exception as x:
        print(f"[sz] FSRA : {type(x).__name__} {str(x)[:100]}", flush=True)
    n = len(O)
    try:
        c, e, b = P.lire("https://esccom.org.sz/esccom-licensees/")
        for t in re.findall(r"(?is)<tr.*?</tr>", b.decode("utf-8", "replace")):
            l = [_net(k) for k in re.findall(r"(?is)<t[dh].*?</t[dh]>", t)]
            if len(l) == 2 and l[0] and "List of" not in l[0]:
                O.append((l[0], S_ESC, l[1]))
    except Exception as x:
        print(f"[sz] ESCCOM : {type(x).__name__} {str(x)[:100]}", flush=True)
    M = re.compile(r"(?i)\b(?:fund|scheme|society|bank|insurance|brokers?|mtn|mobile|eswatini|swazi\w*|investments?|corporation|radio|trust|co-?operative|provident)\b")
    G = [(a, s, t) for a, s, t in O if R.SOCIETE.search(a) or M.search(a)]; print(f"[sz] licences : FSRA {n}, ESCCOM {len(O) - n} ; {len(O) - len(G)} noms sans mot de société écartés", flush=True)
    return G


def sonde(R):
    for cc in ("sz", "bw"):
        e = R.r2_json(f"{cc}-avance/etat.json"); s = R.r2_json(f"{cc}/stats.json"); print(cc, s and {k: s.get(k) for k in ("total", "actives", "radiees", "lu_le", "partiel")})
        if e:
            g = e.get("gain", []); print(len(e["vus"]), "lignes", len({k.split("|")[0] for k in e["vus"]}), "noms ; requêtes", e["req"], "restent", len(e["file"]), e["file"][:5], "tours", e.get("tours"), "sautées", len(e.get("trop", [])), e.get("trop", [])[:20]); print([(sum(x[0] for x in g[i:i + 25]), sum(x[1] for x in g[i:i + 25])) for i in range(0, len(g), 25)])


def recolte(R):
    pd = R.pd; L, V = _registre(R); d = pd.DataFrame(V, columns=["nom", "s", "j"])
    d["date_debut"] = pd.to_datetime(d["j"], format="%m/%d/%Y", errors="coerce").dt.strftime("%Y-%m-%d"); print("[sz] états", d["s"].value_counts().to_dict(), "; sans date", int(d["date_debut"].isna().sum()), "; dernière date", d["date_debut"].max(), flush=True)
    res = d["s"].str.upper().eq("RESERVED"); derniere = d.loc[~res, "date_debut"].max(); d = d[~res].copy()   # un nom réservé n'est pas une société inscrite
    d["nom"] = d["nom"].str.upper(); d = d[d["nom"].str.contains(r"[A-Z0-9]{2}")].sort_values(["nom", "date_debut"]).drop_duplicates("nom")
    d["numero"] = d["nom"].map(lambda n: hashlib.sha1(n.encode()).hexdigest()[:12]); d["x_statut_registre"] = d.pop("s"); d["source"] = S_REG; d["statut"] = "autre"; d["individuelle"] = False
    d["forme_brute"] = d["nom"].map(lambda n: "Proprietary Limited" if re.search(r"\((?:PROPRIETARY|PTY)\b|\bPTY\b", n) else "Limited" if re.search(r"\b(?:LIMITED|LTD)\b", n) else "Association" if "ASSOCIATION" in n else None)
    d["activite_brute"] = None; d["x_licences"] = None; d = d.drop(columns="j").reset_index(drop=True); reg = len(d)
    K = {k: i for i, k in d["nom"].map(_cle).items() if k}; A = {}; m = 0
    for n, s, t in _licences(R):
        n = re.split(r"(?i)\s+t\s?/\s?a\b", n)[0].strip(); i = K.get(_cle(n))
        if i is not None:
            m += 1; d.at[i, "statut"] = "actif"; v = d.at[i, "x_licences"]; d.at[i, "x_licences"] = t if not v else v if t in v else f"{v} ; {t}"
        elif _cle(n):
            r = A.setdefault(_cle(n), {"nom": n, "source": s, "statut": "actif", "individuelle": False, "x_licences": t, "activite_brute": t, "numero": hashlib.sha1(n.upper().encode()).hexdigest()[:12]}); t in r["x_licences"] or r.update(x_licences=r["x_licences"] + " ; " + t)
    print(f"[sz] registre {reg} sociétés ; licences rapprochées {m}, ajoutées {len(A)}", flush=True)
    d = pd.concat([d, pd.DataFrame(list(A.values()))], ignore_index=True); d["id"] = "sz:" + d["numero"]; d["pays"] = "sz"; d["licence"] = LIC; d = d.drop_duplicates("id").reset_index(drop=True)
    try:   # ce que la base d'avant savait déjà (LEI, ville) passe sur la société de même nom
        R.r2().download_file("openfirm-site", "_state/europe/sz/entreprises.parquet", "/tmp/sz_a.parquet"); a = pd.read_parquet("/tmp/sz_a.parquet"); vieux = a["source"].isin({S_REG, S_FSRA, S_ESC}); Z = {k: i for i, k in d["nom"].map(_cle).items()}; n = 0
        for r in a.to_dict("records"):
            i = Z.get(_cle(r["nom"]))
            if i is not None:
                n += 1
                for c in ("lei", "ville", "code_postal", "activite_brute"):
                    if c in r and isinstance(r[c], str) and r[c]:
                        if c not in d:
                            d[c] = None
                        if not isinstance(d.at[i, c], str):
                            d.at[i, c] = r[c]
                if r["statut"] == "actif" and r["source"] not in (S_REG, S_FSRA, S_ESC):   # une licence se relit à chaque passage
                    d.at[i, "statut"] = "actif"
        b = a[~a["nom"].map(_cle).isin(Z) & ~vieux]; print(f"[sz] base d'avant : {n} rapprochées, {len(b)} gardées", flush=True); d = pd.concat([d, b], ignore_index=True)
    except Exception as x:
        if "404" not in str(x) and "NoSuchKey" not in str(x):
            raise
    R.ecrire("sz", d, {"source": S_REG + " ; FSRA ; ESCCOM", "licence": LIC, "lu_le": time.strftime("%Y-%m-%d"), "registre": True, "partiel": False,
                       "note": f"noms, états et dates du registre tels que publiés ; la dernière inscription publiée est du {derniere} : rien de plus récent. Le registre en ligne ne donne ni numéro ni radiation : état « autre » sauf licence en cours ; numéro tiré du nom ; les noms seulement réservés sont écartés"})
    L.fini()

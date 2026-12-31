"""Italie : grandes listes officielles ouvertes (marchés publics, aides, fonds européens, albi). Une société = un codice fiscale de 11 chiffres."""
import json, re, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

REFUS = {}


def ouvrir(R, u, t=60, h=None):
    return urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(h or {})}), timeout=t)


def voir(R, u, mot=None):
    """Une demande : robots.txt, code, type, taille ; liens d'une page, jeux d'un portail, colonnes d'un CSV. Jamais une ligne de données."""
    b = urllib.parse.urlsplit(u).netloc
    if b in REFUS:
        return f"{u[:150]} : site écarté ({REFUS[b]})"
    if not R.permis(u):
        return f"{u[:150]} : robots.txt interdit ou illisible"
    time.sleep(1.1)
    try:
        with ouvrir(R, u) as r:
            x = r.read(6000000 if "json" in (r.headers.get("Content-Type") or "") or "html" in (r.headers.get("Content-Type") or "") else 65536); ct = r.headers.get("Content-Type") or ""; cl = r.headers.get("Content-Length"); lm = r.headers.get("Last-Modified"); fin = r.geturl()
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            REFUS[b] = f"HTTP {e.code}"
        return f"{u[:150]} : HTTP {e.code}"
    except Exception as e:
        if "timed out" in str(e) or "imeout" in type(e).__name__:
            REFUS[b] = "délai dépassé"
        return f"{u[:150]} : {type(e).__name__} {str(e)[:120]}"
    t = f"{u[:150]} : 200 {ct} {cl} {lm}"
    if x[:1] in b"{[" and x[:1]:
        try:
            j = json.loads(x)
        except Exception as e:
            return t + " json coupé"
        q = j.get("result") if isinstance(j, dict) else j
        if isinstance(q, dict) and "results" in q:
            return t + f" {q['count']} jeux : " + " || ".join(f"{p.get('title')} [{p.get('license_title')}] " + " ".join(f"{z.get('format')} {z.get('url')}" for z in p.get("resources", [])[:4]) for p in q["results"][:25])
        if isinstance(q, list) and q and isinstance(q[0], str):
            return t + f" {len(q)} : " + " ".join(q[:300])
        return t + " " + str([(k, len(v) if hasattr(v, "__len__") else v if isinstance(v, (int, bool)) else "") for k, v in j.items()] if isinstance(j, dict) else len(j))[:600]
    if "html" in ct:
        s = x.decode("utf-8", "replace"); m = "captcha" in s.lower(); txt = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>|<[^>]+>", " ", s))
        L = list(dict.fromkeys(urllib.parse.urljoin(fin, l) for l in re.findall(r'(?:href|src|action|data-url)=["\']([^"\']+)', s)))
        f = [l for l in L if re.search(mot or r"(?i)[.](csv|zip|xlsx?|xml|json|parquet|7z)\b|download|open-?data|dataset|banca-dati|export", l)]
        return t + f" ; {fin[:100]} ; captcha={m} ; {len(s)} o ; liens {[l[:170] for l in f[:60]]} ; texte {txt[:350]!r}"
    if x[:2] == b"PK":
        return t + " zip " + repr(x[30:90])
    l = x.split(b"\n")[0].decode("utf-8", "replace")
    return t + f" ; 1re ligne : {l[:700]!r}" if re.search(r"[;,|\t]", l) and not re.search(r"\d{5}", l) else t + f" ; {len(l)} signes en 1re ligne"


def tout(R, S):
    P = {}
    for u in S:
        P.setdefault(urllib.parse.urlsplit(u).netloc, []).append(u)
    with ThreadPoolExecutor(24) as ex:
        for o in ex.map(lambda us: [voir(R, u) for u in us], P.values()):
            for l in o:
                print("[it] " + l[:5000], flush=True)


ck = lambda b, q, n=25: f"{b}/api/3/action/package_search?rows={n}&q={urllib.parse.quote(q)}"


# ---------------------------------------------------------------- lecture
ZEN = "https://zenodo.org/records/11452793/files/{}?download=1"
OCP = "https://data.open-contracting.org/en/publication/117/download?name=full.jsonl.gz"
RNA = "https://raw.githubusercontent.com/ondata/registro_nazionale_aiuti_stato/HEAD/data/aiuti/parquet/OpenData_Aiuti_2025_{:02d}_aiuti.parquet"
IPA = "https://indicepa.gov.it/ipa-dati/api/3/action/package_show?id=enti"
CINQ = "https://www.agenziaentrate.gov.it/portale/web/guest/elenco-complessivo-dei-beneficiari"
ANAC = "Italie, ANAC (autorité anticorruption), attributaires de marchés publics"
SOA = "Italie, ANAC, attestations SOA (entreprises de travaux publics)"
AIDES = "Italie, Registro nazionale aiuti (MIMIT), bénéficiaires d'aides, janvier et février 2025"
CPM = "Italie, Agenzia delle Entrate, bénéficiaires du 5 pour mille"
LIC = {ANAC: "CC BY-SA 4.0 (ANAC), copies publiées en CC BY 4.0 (Zenodo 11452793, Open Contracting Data Registry 117)", SOA: "CC BY-SA 4.0 (ANAC), copie publiée en CC BY 4.0 (Zenodo 11452793)", AIDES: "CC BY 4.0 (MIMIT), copie onData sans licence propre",
       CPM: "licence non précisée (publication officielle)", "Italie, IndicePA (AgID), organismes publics": "CC BY 4.0"}
# codice fiscale d'une personne : 16 signes, chiffres parfois remplacés par des lettres
PERSO = r"(?i)[A-Z]{6}[0-9LMNPQRSTUV]{2}[A-EHLMPRST][0-9LMNPQRSTUV]{2}[A-Z][0-9LMNPQRSTUV]{3}[A-Z]"
SOC = re.compile(r"(?i)\b(?:s\.? ?r\.? ?l\.?s?|s\.? ?p\.? ?a|s\.? ?n\.? ?c|s\.? ?a\.? ?s|s\.? ?a\.? ?p\.? ?a|s\.? ?s|s\.? ?t\.? ?p|soc\w*|coop\w*|consorzi\w*|associa\w*|asd|a\.s\.d|ssd|onlus|odv|aps|fondazione|comune|provincia|regione|comunit\w+|istitut\w+|ente|azienda|universit\w+|scuola|parrocchia|unione|camera|agenzia|federazione|circolo|comitato|ordine|collegio|condominio|gmbh|ltd|group|gruppo|studio associato|associati|e figli|f\.?lli|fratelli|eredi|banca|cassa|ospedale|rti|ati|impresa sociale|centro|club|pro loco|polisportiva|gruppi|istituzione|monastero|convento|diocesi|confraternita|croce|lega|sindacato|teatro|museo)(?=\W|$)")
VOY = set("AEIOU")


def valable(c):
    """Numéro fiscal de 11 chiffres : clé de contrôle et code du bureau (chiffres 8 à 10)."""
    if len(c) != 11 or not c.isdigit() or c[:7] == "0000000":
        return False
    b = int(c[7:10])
    if not (1 <= b <= 100 or b in (120, 121, 888, 999)):
        return False
    t = 0
    for i, x in enumerate(c):
        v = int(x)
        if i % 2:
            v *= 2; v -= 9 * (v > 9)
        t += v
    return t % 10 == 0


def code_prenom(m):
    k = [x for x in m if x not in VOY]
    k = [k[0], k[2], k[3]] if len(k) > 3 else k + [x for x in m if x in VOY]
    return "".join((k + ["X"] * 3)[:3])


def lire(R):
    """Toutes les listes, une ligne par (numéro fiscal, nom, source). Les numéros de personnes ne servent qu'à reconnaître les prénoms, puis sont jetés."""
    import collections, duckdb, gzip, os
    pd = R.pd; N = {}; X = {}; PR = collections.Counter(); net = lambda n: re.sub(r"\s+", " ", str(n or "")).strip(" .,;-\"'")
    def ajoute(c, n, s, k=1):
        c = str(c or "").strip().upper(); n = net(n)
        if not re.search(r"[^\W\d_]{2}", n) or re.search(PERSO, n):
            return
        if len(c) == 16:
            for m in re.findall(r"[A-Z]{3,}", n.upper()):
                if code_prenom(m) == c[3:6]:
                    PR[m] += 1
            return
        if valable(c):
            d = N.setdefault(c, {}); v = d.setdefault(n[:200], [0, s]); v[0] += k
    def compte(q):
        print(f"[it] {q} : {len(N)} entreprises en tout", flush=True)
    def charge(u, ch):
        if not R.permis(u):
            raise RuntimeError("robots.txt : " + u[:90])
        time.sleep(2); return R.telecharger(u, ch)
    con = duckdb.connect(); con.execute("SET memory_limit='8GB'")
    lx = "all_varchar=true, delim=';', header=true, quote='\"', ignore_errors=true, null_padding=true, parallel=false"
    def sans(f):   # des guillemets jamais refermés avalent des lignes entières : retirés avant la lecture
        with open(f, "rb") as g, open(f + "2", "wb") as h:
            for b in iter(lambda: g.read(1 << 24), b""):
                h.write(b.replace(b'"', b""))
        os.replace(f + "2", f)
    os.makedirs("/tmp/it", exist_ok=True); f = "/tmp/it/a.csv"
    charge(ZEN.format("aggiudicatari_csv.csv"), f)
    print(f"[it] attributaires, lecture avec guillemets : {con.execute(f'SELECT count(*), count(DISTINCT codice_fiscale) FROM read_csv(?, {lx})', [f]).fetchone()}", flush=True)
    sans(f); print(f"[it] attributaires, sans guillemets : {con.execute(f'SELECT count(*), count(DISTINCT codice_fiscale) FROM read_csv(?, {lx})', [f]).fetchone()}", flush=True)
    for c, n, k in con.execute(f"SELECT replace(codice_fiscale, '\"', ''), denominazione, count(*) FROM read_csv('{f}', {lx}) WHERE codice_fiscale IS NOT NULL AND length(trim(replace(codice_fiscale, '\"', ''))) IN (11, 16) GROUP BY 1, 2").fetchall():
        ajoute(c, n, ANAC, k)
    os.remove(f); compte("ANAC 2007-2023")
    charge(ZEN.format("attestazioni-soa_csv.csv"), f); sans(f)
    for c, n, k, a, b in con.execute(f"SELECT replace(cf_impresa, '\"', ''), denom_impresa, count(*), min(data_rilascio_originaria), max(substr(replace(data_scadenza_finale, '\"', ''), 1, 10)) FROM read_csv('{f}', {lx}) WHERE length(trim(replace(cf_impresa, '\"', ''))) IN (11, 16) GROUP BY 1, 2").fetchall():
        ajoute(c, n, SOA, k); c = str(c).strip()
        if c in N and re.fullmatch(r"(19|20)\d\d-\d\d-\d\d", str(b)):
            x = X.setdefault(c, {}); x["x_soa_jusqu_au"] = max(x.get("x_soa_jusqu_au", ""), b)
    os.remove(f); compte("attestations SOA")
    f = "/tmp/it/o.gz"; charge(OCP, f); der = ""; L = 0
    with gzip.open(f, "rt", encoding="utf-8", errors="replace") as g:
        for l in g:
            try:
                r = json.loads(l)
            except Exception:
                continue
            r = r.get("compiledRelease") or r; L += 1; d = str(r.get("date") or "")[:10]; der = max(der, d if d[:4] <= time.strftime("%Y") else "")
            for p in r.get("parties") or []:
                if set(p.get("roles") or []) & {"supplier", "tenderer", "payee"}:
                    c = str((p.get("identifier") or {}).get("id") or "").strip(); ajoute(c, p.get("name"), ANAC)
                    if c in N:
                        x = X.setdefault(c, {}); x["x_dernier_marche"] = max(x.get("x_dernier_marche", ""), d[:7])
    os.remove(f); compte(f"ANAC par Open Contracting ({L} procédures, dernière {der})")
    for m in (1, 2):
        try:
            f = "/tmp/it/r.parquet"; charge(RNA.format(m), f)
            for c, n, g, t, k in con.execute(f"SELECT CODICE_FISCALE_BENEFICIARIO, DENOMINAZIONE_BENEFICIARIO, max(REGIONE_BENEFICIARIO), max(DES_TIPO_BENEFICIARIO), count(*) FROM '{f}' GROUP BY 1, 2").fetchall():
                ajoute(c, n, AIDES, k); c = str(c).strip()
                if c in N:
                    x = X.setdefault(c, {}); x["x_region"] = x.get("x_region") or (g if g and len(g) < 60 else None); x["x_taille"] = x.get("x_taille") or (t if t in ("PMI", "Grande impresa") else None)
            compte(f"aides 2025-{m:02d}")
        except Exception as e:
            print(f"[it] aides {m} : {type(e).__name__} {str(e)[:150]}", flush=True)
    try:
        if not R.permis(IPA):
            raise RuntimeError("robots.txt")
        u = [x["url"] for x in json.loads(ouvrir(R, IPA).read())["result"]["resources"] if x["format"] == "XLSX"][0]; f = "/tmp/it/e.xlsx"; charge(u, f); d = pd.read_excel(f, dtype=str); print(f"[it] IndicePA {len(d)} ; {list(d.columns)}", flush=True)
        q = {re.sub(r"\W", "_", c.lower()): c for c in d.columns}; g = lambda *m: next((d[q[k]] for k in m if k in q), pd.Series(None, index=d.index, dtype=object))
        for c, n, t, a, z, w in zip(g("codice_fiscale_ente", "codice_fiscale"), g("denominazione_ente", "denominazione"), g("tipologia", "tipologia_istat"), g("indirizzo"), g("cap"), g("sito_istituzionale")):
            ajoute(c, n, "Italie, IndicePA (AgID), organismes publics", 1000); c = str(c).strip()
            if c in N:
                X.setdefault(c, {}).update({k: v for k, v in (("forme_brute", t), ("x_adresse", a), ("code_postal", z), ("x_site", w)) if isinstance(v, str) and v.strip()})
        compte("IndicePA")
    except Exception as e:
        print(f"[it] IndicePA : {type(e).__name__} {str(e)[:150]}", flush=True)
    try:
        if not R.permis(CINQ):
            raise RuntimeError("robots.txt")
        x = ouvrir(R, CINQ).read().decode("utf-8", "replace"); U = list(dict.fromkeys(re.findall(r'href="([^"]+5x1000[^"]+elenco-destinatari[^"]+)"', x))); print(f"[it] 5x1000 : {len(U)} fichiers", flush=True)
        for u in U:
            f = "/tmp/it/c.bin"; charge(urllib.parse.urljoin(CINQ, u), f); b = open(f, "rb").read(5)
            if b[:4] == b"%PDF":
                print(f"[it] {u[-40:]} : PDF {os.path.getsize(f)} o, laissé", flush=True); continue
            if b[:2] == b"PK" or b[:4] == b"\xd0\xcf\x11\xe0":
                d = pd.read_excel(f, dtype=str, header=None)
            else:
                t = open(f, "rb").read(); t = t.decode("utf-8") if b"\xc3" in t else t.decode("latin-1"); l = t.split("\n"); d = pd.DataFrame([y.strip().split(max(";|\t,", key=l[min(3, len(l) - 1)].count)) for y in l])
            i = next((j for j in range(min(15, len(d))) if any(re.search(r"(?i)fiscale", str(v)) for v in d.iloc[j])), None)
            if i is None:
                print(f"[it] {u[-40:]} : en-tête introuvable, {d.shape}, début {b!r}", flush=True); continue
            T = [re.sub(r"\s+", " ", str(v)).strip().lower() for v in d.iloc[i]]; print(f"[it] {u[-40:]} : {len(d)} lignes, colonnes {T}"[:600], flush=True); j = lambda m: next((k for k, v in enumerate(T) if re.search(m, v)), None)
            ci, ni, vi, ri = j("fiscale"), j("denominazione|ragione"), j("comune|citt"), j("regione")
            print(f"[it]    formes {collections.Counter(re.sub('[A-Za-z]', 'a', re.sub('[0-9]', '9', str(v)))[:30] for v in d.iloc[i + 1:, ci]).most_common(4)}", flush=True)
            for r in d.iloc[i + 1:].itertuples(index=False):
                c = re.sub(r"\W|\.0$", "", str(r[ci] or "")); c = c.zfill(11) if c.isdigit() else c; ajoute(c, r[ni], CPM)
                if c in N:
                    y = X.setdefault(c, {}); y["ville"] = y.get("ville") or (str(r[vi]).strip(' "').title() if vi is not None and r[vi] else None); y["x_region"] = y.get("x_region") or (str(r[ri]).strip(' "').title() if ri is not None and r[ri] else None)
        compte("5 pour mille")
    except Exception as e:
        print(f"[it] 5x1000 : {type(e).__name__} {str(e)[:150]}", flush=True)
    F = {m for m, k in PR.items() if k >= 5}; print(f"[it] {len(F)} prénoms appris", flush=True)
    def seul(n):   # commerçant ou professionnel : un nom de personne, ou « enseigne DI NOM PRÉNOM », sans mot de société
        if SOC.search(n):
            return False
        t = re.findall(r"[^\W\d_]+", re.split(r"(?i)\bdi\b", n)[-1].upper())
        return 2 <= len(t) <= 4 and any(m in F for m in t)
    V = []
    for c, d in N.items():
        n, (k, s) = max(d.items(), key=lambda q: (q[1][0], len(q[0]))); e = seul(n); x = X.get(c, {}); V.append({"numero": c, "nom": n, "source": s, "individuelle": e, **({} if e else x)})
    d = pd.DataFrame(V); d["id"] = "it:" + d["numero"]; d["numero_registre"] = d["numero"]; d["pays"] = "it"; d["statut"] = "autre"; d["licence"] = d["source"].map(LIC)
    print(f"[it] {len(d)} entreprises lues ; individuelles {int(d['individuelle'].sum())} ; sources {d['source'].value_counts().to_dict()}", flush=True)
    return d, der


def reunir(R, d):
    """La base d'avant reste ; ses lignes prennent le numéro fiscal quand il est connu, les variantes de nom d'un même numéro sont réunies, aucun numéro de personne n'est gardé."""
    pd = R.pd; R.r2().download_file("openfirm-site", "_state/europe/it/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet").reindex(columns=R.COLS); t = len(a)
    try:
        R.r2().download_file("openfirm-site", "_state/europe/it/details.parquet", "/tmp/anc-d.parquet"); z = pd.read_parquet("/tmp/anc-d.parquet").drop_duplicates("id"); z = z.rename(columns=lambda c: c if c == "id" else "x_" + c); print(f"[it] détails d'avant : {len(z)} {list(z.columns)}", flush=True); a = a.merge(z, on="id", how="left")
    except Exception as e:
        print(f"[it] pas de détails d'avant ({type(e).__name__} {str(e)[:60]})", flush=True)
    a = a[~a["source"].fillna("").str.startswith("Annuaire Peppol") | a["numero"].fillna("").map(valable)].copy()
    reg = a["numero_registre"].fillna("").astype(str).str.upper(); p = reg.str.contains(PERSO, regex=True) | a["numero"].fillna("").astype(str).str.fullmatch(PERSO)
    print(f"[it] base d'avant : {t} lignes, {int(p.sum())} numéros de personne effacés", flush=True); a.loc[p, "numero_registre"] = None
    cf = reg.str.extract(r"(?<![0-9])([0-9]{11})$")[0].fillna(""); cf = cf.where(cf.map(valable), ""); g = a["numero"].fillna("").astype(str); cf = cf.where(cf.ne(""), g.where(g.map(valable), ""))
    cle = lambda s: s.fillna("").astype(str).str.upper().str.replace(r"[^\w]", "", regex=True); n = cle(d["nom"]); u = ~n.duplicated(keep=False); par = dict(zip(n[u], d["numero"][u])); tous = set(n); m = cle(a["nom"])
    seul = cf.eq("") & ~m.duplicated(keep=False); nom = m.where(seul).map(par).fillna(""); print(f"[it] numéro fiscal connu {int(cf.ne('').sum())}, trouvé par le nom {int(nom.ne('').sum())}", flush=True); cf = cf.where(cf.ne(""), nom)
    vide = cf.eq("") & m.isin(tous) & a["lei"].isna(); a["_cf"] = cf; a = a[~vide]; a["_o"] = a["lei"].isna().astype(int) * 2 + a["statut"].ne("actif").astype(int); a = a.sort_values("_o", kind="stable")
    dbl = a["_cf"].ne("") & a.duplicated("_cf"); perdu = dbl & a["lei"].isna(); print(f"[it] variantes de nom réunies {int(perdu.sum())}, même nom sans numéro {int(vide.sum())}, autres LEI du même numéro gardés {int((dbl & ~perdu).sum())}", flush=True)
    ok = a["_cf"].ne("") & ~dbl; a.loc[ok, "numero"] = a.loc[ok, "_cf"]; a.loc[ok, "numero_registre"] = a.loc[ok, "_cf"]; a.loc[ok, "id"] = "it:" + a.loc[ok, "_cf"]; a = a[~perdu].drop(columns=["_o", "_cf"])
    s = d.set_index("numero"); k = a["numero"].where(a["numero"].isin(s.index))
    for c in [c for c in d.columns if c.startswith("x_")] + ["ville", "code_postal", "forme_brute"]:
        v = k.map(s[c]) if c in s else None
        if v is not None:
            o = a[c].astype(object) if c in a else pd.Series(None, index=a.index, dtype=object); o = o.where(o.notna() & ~o.astype(str).str.contains("non précisée"), None); a[c] = o.where(o.notna(), v)
    v = k.map(s["individuelle"]); a["individuelle"] = a["individuelle"].astype(object).where(a["individuelle"].notna(), v).fillna(False).astype(bool) | (a["lei"].isna() & v.fillna(False).astype(bool)) | (p.reindex(a.index) & a["lei"].isna())
    r = d[~d["numero"].isin(set(a["numero"]))]; print(f"[it] {len(a)} lignes d'avant gardées, {int(k.notna().sum())} complétées, {len(r)} nouvelles", flush=True)
    o = pd.concat([a, r], ignore_index=True); o["individuelle"] = o["individuelle"].fillna(False).astype(bool)
    if o["id"].duplicated().any() or o["numero_registre"].fillna("").astype(str).str.contains(PERSO, regex=True).any():
        raise RuntimeError("it : numéro répété ou numéro de personne")
    x = [c for c in o.columns if c.startswith("x_")]; o.loc[o["individuelle"], x] = None
    print(f"[it] total {len(o)} ; remplis {({c: int(o[c].notna().sum()) for c in o.columns})}", flush=True)
    return o


def sonde(R):
    d, der = lire(R); reunir(R, d)


def recolte(R):
    d, der = lire(R)
    if len(d) < 300000:
        raise RuntimeError(f"it : {len(d)} entreprises lues, trop peu")
    R.ecrire("it", reunir(R, d), {"source": "ANAC (attributaires, SOA), registre des aides (extrait), IndicePA, 5 pour mille, TED, GLEIF, Peppol", "licence": "CC BY-SA 4.0 et CC BY 4.0 selon la source, voir chaque ligne", "etat": der, "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                                  "note": "PARTIEL : entreprises connues par leur numéro fiscal (marchés publics depuis 2007, aides publiques, identifiants LEI, Peppol) ; pas le registre complet (payant) ; situation au registre connue seulement avec un LEI"})

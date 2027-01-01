"""Jamaïque : base partielle réunie à partir de listes officielles publiées (le registre de la Companies Office n'est pas lu)."""
import re, html, json, time, hashlib, collections, difflib, io, unicodedata, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[jm] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[jm] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[jm] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


G = "https://www.gojep.gov.jm/epps/"
S_QCA, S_NCC = "Jamaïque, marchés publics attribués 2006-2015 (Office of the Contractor General, data.gov.jm)", "Jamaïque, marchés approuvés par la National Contracts Commission (data.gov.jm)"
S_PPC, S_AVIS = "Jamaïque, Public Procurement Commission, fournisseurs inscrits (GOJEP)", "Jamaïque, avis d'attribution de marchés publics (GOJEP)"
OFF = "publication officielle, aucune licence écrite"
LTD = re.compile(r"(?i)\b(?:limited|ltd|limted|limtied|limitd)\b\.?")
ETRANGER = re.compile(r"(?i)\b(?:U\.?K|U\.?S\.?A|USA|canada|trinidad|barbados|china|india|london|england|guyana|bahamas|hong kong|ireland|cayman|europe|t&t|tobago|antigua|belize|lucia|bermuda|nigeria|kenya|ghana|israel|pvt|pte|pty|pty\.)\b")
VILLES = ["Kingston", "Montego Bay", "Spanish Town", "Portmore", "Mandeville", "May Pen", "Ocho Rios", "Savanna-la-Mar", "Port Antonio", "Linstead", "Negril", "Falmouth", "Old Harbour", "St. Ann's Bay", "Brown's Town", "Morant Bay", "Santa Cruz", "Black River", "Lucea", "Port Maria", "Runaway Bay", "Christiana", "Junction", "Bog Walk", "Ewarton"]


def net(v):
    return re.sub(r"\s+", " ", unicodedata.normalize("NFC", html.unescape(re.sub(r"<[^>]+>", " ", str(v or ""))))).strip(" -–.,;:*\"'")


def nom_societe(v):
    """Raison sociale qui finit par « Limited » ou « Ltd » ; None pour un particulier, un groupement, une société étrangère évidente."""
    v = re.sub(r"^\d{1,3}\s*[.)]\s*", "", net(v)); m = LTD.search(v)
    if not m:
        return None
    a = v[:m.end()].strip(" -–,;:*\"'"); suite = v[m.end():]
    if "/" in a or "�" in a or a.count(",") > 1 or re.search(r"(?i)\bt\s?[/.-]?\s?a\b|trading as|\bvia\b|\bthrough\b|\bc/o\b|\bJV\b|joint venture|\bon behalf\b|^(?:re|for|to|mr|mrs|ms|dr|attn)\b|[$@=?]", a) or ETRANGER.search(v[:m.end() + 25]):
        return None
    a = re.sub(r"^[A-Z][a-z]+ [A-Z][a-z]+, (?=\w+ )", "", a)   # un particulier cité devant sa société
    if re.match(r"[&a-z(]", a):
        return None
    if re.match(r"(?i)\s*\(\s*(?:jamaica|ja\.?)\s*\)", suite):
        a += " (Jamaica)"
    return a if 8 <= len(a) <= 110 and len(cle(a)) >= 3 and not re.fullmatch(GENERIQUE, cle(a)) else None


GENERIQUE = r"(?:CONSTRUCTION|ENGINEERING|SERVICES?|SECURITY|TRADING|ENTERPRISES?|JAMAICA|SUPPL(?:Y|IES)|GENERAL|CONSULTANTS?|GROUP|INTERNATIONAL|AND|ASSOCIATES)*"


def cle(v):
    v = unicodedata.normalize("NFD", str(v or "").upper().replace("&", " AND ").replace("INT'L", "INTERNATIONAL")); v = "".join(c for c in v if not unicodedata.combining(c)); v = re.sub(r"\bJA\b", "JAMAICA", re.sub(r"['’]", "", v).replace(".", " "))
    return "".join(m for m in re.split(r"[^A-Z0-9]+", v) if m not in ("LIMITED", "LTD", "LIMTED", "LIMTIED", "LIMITD", "COMPANY", "CO", "THE"))


def morceaux(b):
    """Cases d'un PDF : chaque bout de ligne séparé par au moins deux blancs."""
    return [x.strip() for p in pdf(b) for l in p.get_text("text", sort=True).split("\n") for x in re.split(r"\s{2,}", l) if x.strip()]


def derogations(R, P):
    """Ministère des Finances : publications mensuelles des dérogations fiscales. Seul le nom de la société demandeuse est lu, jamais les montants."""
    U, n = [], []
    for p in (1, 2):
        c, b = lire(R, P, f"https://www.mof.gov.jm/wp-json/wp/v2/media?search=waivers&per_page=100&page={p}&_fields=source_url")
        U += [v["source_url"] for v in json.loads(b)] if c == 200 else []
    for u in [u for u in dict.fromkeys(U) if u.lower().endswith(".pdf")]:
        try:
            c, _, b = P.lire(urllib.parse.quote(u, safe=":/%"))
        except R.Refus as x:
            print(f"[jm] REFUS {x}"); break
        except Exception as x:
            print("[jm]", type(x).__name__, str(x)[:60]); continue
        if b[:4] != b"%PDF":
            continue
        try:
            k = None
            for p in pdf(b):
                for t in p.find_tables().tables:
                    for r in t.extract():
                        r = [net(x) for x in r]; h = next((j for j, x in enumerate(r) if re.fullmatch(r"(?i)(?:name of )?(?:applicant|beneficiary|company|entity)s?(?: name)?", x)), None); k = h if h is not None else k
                        if k is not None and k < len(r) and h is None:
                            n.append(r[k])
        except Exception as x:
            print("[jm]", type(x).__name__, str(x)[:80])
    print(f"[jm] dérogations : {len(U)} fichiers, {len(n)} cases", flush=True); return n


def statiques(R, P):
    """(nom, source, licence) des listes ; inscrits PPC ; adresses et villes des fournisseurs inscrits."""
    L = []; PPC = {}; ADR = {}
    def ajoute(noms, src, lic=OFF):
        x = [y for y in map(nom_societe, noms) if y]; L.extend((y, src, lic) for y in x); print(f"[jm] {src} : {len(x)} noms de société, {len(set(map(cle, x)))} différents", flush=True)
    c, b = lire(R, P, "https://data.gov.jm/data.json")
    for d in json.loads(b)["dataset"] if c == 200 else []:
        src = {"National Contracts": (S_NCC, "Open Data Commons Attribution License (ODC-BY 1.0)"), "Quarterly Contracts Awards": (S_QCA, "Open Database License (ODbL 1.0)")}.get(d["title"].strip())
        for x in d.get("distribution", []) if src else []:
            c, b = lire(R, P, x["downloadURL"]); t = R.pd.read_csv(io.BytesIO(b), dtype=str, encoding="utf8", encoding_errors="replace", on_bad_lines="skip"); ajoute(t["Contractor"].dropna(), *src)
        if d["title"].startswith("Licensed Quarries"):
            for x in d["distribution"]:
                c, b = lire(R, P, x["downloadURL"]); ajoute(morceaux(b), "Jamaïque, carrières et concessions minières (data.gov.jm)", "Open Database License (ODbL 1.0)")
    ajoute(derogations(R, P), "Jamaïque, publications du ministère des Finances")
    for u, src in (("https://our.org.jm/wp-content/uploads/2024/09/Telecommunications-Licensees-updated-2025-April.pdf", "Jamaïque, Office of Utilities Regulation, licences de télécommunications"), ("https://www.mot.gov.jm/sites/default/files/2026-07/APPROVED%20TRAVEL%20AGENCY%20LIST_Updated%20July%2013%2C%202026_0.pdf", "Jamaïque, ministère du Tourisme, agences de voyages inscrites"),
                   ("https://www.fscjamaica.org/wp-content/uploads/2026/07/Insurance-Intermediaries-3.pdf", "Jamaïque, Financial Services Commission, inscrits"), ("https://www.fscjamaica.org/wp-content/uploads/2026/01/Licensed-Pension-Administrators.pdf", "Jamaïque, Financial Services Commission, inscrits")):
        c, b = lire(R, P, u)
        if b[:4] == b"%PDF":
            ajoute(morceaux(b), src)
    c, b = lire(R, P, "https://boj.org.jm/?p=30705"); ajoute(re.split(r"<[^>]+>", b.decode("utf8", "replace")), "Jamaïque, Bank of Jamaica, institutions de microcrédit")
    def pages(u, t):
        out, tot, i = [], None, 0
        while tot is None or i * 100 < tot:
            i += 1; c, _, b = P.lire(G + u + f"&T01_ps=100&{t}-p={i}"); x = b.decode("utf8", "replace"); m = re.search(r"([\d,]+)\s+results in total", re.sub(r"<[^>]+>", " ", x)); tot = int(m[1].replace(",", "")) if m else (tot or 0)
            out += [l for l in R._lignes_html(x) if l and l[0].isdigit()]
        print(f"[jm] {u[:60]} : {len(out)} lignes sur {tot}", flush=True); return out
    try:
        for l in pages("ncc/report/registration.do?a=1", "d-16498"):
            if len(l) >= 5 and l[2].startswith("PPCREG") and l[3] == "Jamaica" and (LTD.search(l[1]) or (R.SOCIETE.search(l[1]) and not re.search(r"(?i)\bt[/-]?\s?as?\b", l[1]))):
                PPC.setdefault(cle(l[1]), (l[2], net(l[1])))
        for q in ("gs", "w14", "w5"):
            for l in pages(f"ncc/listNccCategoryApprovedSuppliers.do?categoryType={q}", "d-16564"):
                if len(l) >= 5 and l[4] == "Jamaica" and LTD.search(l[1]):   # adresse d'une société seulement ; téléphone et interlocuteur jamais gardés
                    ADR.setdefault(cle(l[1]), net(l[2])[:150])
    except R.Refus as x:
        print(f"[jm] REFUS {x}", flush=True)
    return L, PPC, ADR


def assemble(R, L, PPC, ADR, ACT):
    """Une ligne par société : base connue d'abord, puis inscrits PPC, puis les autres listes, orthographes proches réunies."""
    try:
        R.r2().download_file("openfirm-site", "_state/europe/jm/entreprises.parquet", "/tmp/jm_anc.parquet"); a = R.pd.read_parquet("/tmp/jm_anc.parquet")
    except Exception as x:
        if "404" not in str(x) and "NoSuchKey" not in str(x):
            raise
        a = R.pd.DataFrame(columns=R.COLS)
    a["k"] = a["nom"].map(cle); print(f"[jm] base d'avant : {len(a)} lignes, sources {a['source'].value_counts().to_dict()}", flush=True)
    connus = set(a["k"]) | set(PPC); N, src = collections.defaultdict(collections.Counter), {}
    for n, s, l in L:
        k = cle(n); N[k][n] += 1; src.setdefault(k, (s, l))
    blocs = collections.defaultdict(list)
    for k in connus:
        blocs[k[:4]].append(k)
    garde, reunis = [], 0
    for k in sorted(N, key=lambda k: (-sum(N[k].values()), k)):
        if k in connus:
            continue
        ch = re.sub(r"\D", "", k); pareil = next((x for x in blocs[k[:4]] if len(k) > 7 and abs(len(x) - len(k)) < 4 and re.sub(r"\D", "", x) == ch and difflib.SequenceMatcher(None, x, k, autojunk=False).ratio() >= 0.93), None)
        if pareil:
            reunis += 1; continue
        blocs[k[:4]].append(k); garde.append(k)
    X = [dict(numero=PPC[k][0], nom=PPC[k][1], k=k, source=S_PPC, licence=OFF) for k in PPC if k not in set(a["k"]) and PPC[k][0] not in set(a["numero"])]
    X += [dict(numero="n-" + hashlib.sha1(k.encode()).hexdigest()[:12], nom=max(N[k], key=lambda n: (N[k][n], not n.isupper(), n)), k=k, source=src[k][0], licence=src[k][1]) for k in garde]
    d = R.pd.DataFrame(X); d["id"] = "jm:" + d["numero"]; d["pays"] = "jm"; d["statut"] = "autre"; d["individuelle"] = False
    d["forme_brute"] = d["nom"].map(lambda n: "Limited company" if LTD.search(n) else "(entreprise, forme non précisée)")
    d = d[~d["id"].isin(set(a["id"]))].drop_duplicates("id"); t = R.pd.concat([a, d], ignore_index=True)
    t["x_adresse"] = t["k"].map(ADR); t["ville"] = t["ville"].where(t["ville"].notna(), t["x_adresse"].map(lambda x: next((v for v in VILLES if isinstance(x, str) and re.search(r"(?i)\b" + re.escape(v).replace("\\-", "[- ]"), x)), None)))
    t["activite_brute"] = t["activite_brute"].where(t["activite_brute"].notna(), t["k"].map(ACT))
    print(f"[jm] total {len(t)}, nouvelles {len(d)}, orthographes réunies {reunis}, villes {int(t['ville'].notna().sum())}, adresses {int(t['x_adresse'].notna().sum())}, activités {int(t['activite_brute'].notna().sum())} ; sources {d['source'].value_counts().to_dict()}", flush=True)
    return t.drop(columns="k")


def avis(R, P, budget):
    """Avis d'attribution, du plus récent au plus ancien : l'état (_state/europe/jm-avance) garde les avis lus ; chaque passage ne lit que les nouveaux."""
    L = R.Lente("jm", [], 1.1); E = L.e; E.setdefault("complet", False); E.setdefault("echecs", []); t0 = time.time()
    try:
        connus = set(E["vus"]) | set(E["file"]); neuf, tot, i = [], None, 0
        while (tot is None or i * 100 < tot) and i < 400:
            i += 1; c, _, b = P.lire(G + f"viewCaNotices.do?T01_ps=100&d-16531-p={i}"); x = b.decode("utf8", "replace"); m = re.search(r"([\d,]+)\s+results in total", re.sub(r"<[^>]+>", " ", x)); tot = int(m[1].replace(",", "")) if m else tot
            if not m:
                raise RuntimeError("liste des avis illisible")
            ids = [f"{r}|{t}" for r, t in re.findall(r"downloadNoticeForES\.do\?resourceId=(\d+)&(?:amp;)?noticeType=([\w.]+)", x)]; n = [q for q in dict.fromkeys(ids) if q not in connus]; neuf += n; connus.update(n)
            if E["complet"] and not n:
                break
        E["complet"] = E["complet"] or i * 100 >= tot; E["file"] = neuf + E["file"]; L.garder(); print(f"[jm] avis : {tot} annoncés, {len(neuf)} nouveaux, {len(E['file'])} à lire", flush=True)
        faux = 0
        while E["file"] and time.time() - t0 < budget:
            q = E["file"][0]; r, t = q.split("|")
            try:
                c, _, b = P.lire(G + f"notices/downloadNoticeForES.do?resourceId={r}&noticeType={t}&lang=EN", timeout=60); ok = c == 200 and b[:4] == b"%PDF"
            except R.Refus:
                raise
            except Exception:
                ok = False
            E["file"].pop(0); E["req"] += 1
            if not ok:
                faux += 1; E["echecs"].append(q); time.sleep(5)
                if faux >= 15:
                    print("[jm] quinze avis de suite illisibles, arrêt", flush=True); break
                continue
            faux = 0; x = "\n".join(p.get_text("text") for p in pdf(b)); S = []
            for m in re.finditer(r"(?s)Name of contractor \(\d+\)\s*\n(.{3,200}?)\n\s*(?:PPC Category Code and Titles \(\d+\)\s*\n(.*?)\n\s*)?(?:CPV|Contract price)", x):
                n = nom_societe(m[1])   # un particulier n'est jamais gardé
                if n:
                    S.append([n, [re.sub(r"^[A-Z]*\d+\s*-\s*", "", v.strip()) for v in (m[2] or "").split("\n") if re.match(r"[A-Z]*\d+\s*-", v.strip())][:3]])
            E["vus"][q] = S
            if time.time() - L.sauve > 600:
                L.garder(); print(f"[jm] {len(E['vus'])} avis lus, {sum(bool(v) for v in E['vus'].values())} avec une société, reste {len(E['file'])}", flush=True)
    except R.Refus as x:
        print(f"[jm] REFUS {x}", flush=True)
    L.garder(); print(f"[jm] avis : {len(E['vus'])} lus, {sum(bool(v) for v in E['vus'].values())} avec une société, {len(E['echecs'])} illisibles, reste {len(E['file'])}", flush=True); return E


def ensemble(R, budget):
    P = R.Poli(); L, PPC, ADR = statiques(R, P); E = avis(R, P, budget) if budget else {"vus": {}, "file": []}; ACT = collections.defaultdict(collections.Counter)
    for S in E["vus"].values():
        for n, c in S:
            L.append((n, S_AVIS, OFF)); ACT[cle(n)].update(c)
    return assemble(R, L, PPC, ADR, {k: " ; ".join(x for x, _ in c.most_common(3)) for k, c in ACT.items() if c}), E


def sonde(R):
    t, _ = ensemble(R, 0); n = t[t["id"].str.startswith("jm:n-")]
    for s, g in n.groupby("source"):
        print(s, len(g), g["nom"].sample(min(len(g), 70), random_state=3).tolist(), flush=True)
    c, b = lire(R, R.Poli(), G + "notices/downloadNoticeForES.do?resourceId=11331568&noticeType=prompt.f306.contract&lang=EN"); x = pdf(b)[0].get_text("text"); print(x[x.find("Name of"):][:400])


def recolte(R):
    premier = not R.r2_json("jm-avance/etat.json")
    t, E = ensemble(R, 120 if premier else 4.2 * 3600)   # premier passage court : la base s'écrit d'abord avec les listes
    if len(t) < 4000:
        raise RuntimeError("jm : trop peu de lignes, rien n'est écrit")
    R.ecrire("jm", t, {"source": "listes officielles jamaïcaines : marchés publics attribués (data.gov.jm, GOJEP), fournisseurs inscrits (PPC), licences, publications du ministère des Finances", "licence": "ODbL 1.0 et ODC-BY 1.0 (data.gov.jm) ; ailleurs licence non précisée (publications officielles)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
              "note": f"le registre de la Companies Office n'est pas lu ; situation inconnue ; numéro PPC, sinon empreinte du nom ; avis d'attribution restant à lire : {len(E['file'])}"})

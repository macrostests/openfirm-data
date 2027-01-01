# Kazakhstan : recherche d'une liste officielle plus large que le centre financier d'Astana.
# BIN = numéro d'une société ; IIN = numéro d'une personne : un IIN n'est jamais gardé.
import html, io, json, re, time, urllib.error, urllib.parse


GZ = "https://old.goszakup.gov.kz/ru/registry/supplierreg"   # robots.txt : permis, 5 secondes entre deux demandes


def _liste(P, taille=2000, page=1, **f):
    """Une page de la liste des participants : (annoncé, lignes [numéro, nom, BIN], lignes écartées car numéro de personne)."""
    q = [(f"filter[{k}][]" if k in ("type", "year", "country") else f"filter[{k}]", v) for k, v in f.items()] + [("count_record", taille), ("page", page)]
    for k in range(4):   # connexion expirée : reprise après 1, 3 puis 6 minutes ; un refus (403, 429, captcha) n'est jamais repris
        try:
            c, e, b = P.lire(GZ + "?" + urllib.parse.urlencode(q), timeout=300); break
        except (urllib.error.URLError, TimeoutError, ConnectionError) as x:
            print(f"[gz] coupure : {type(x).__name__} {str(x)[:80]}", flush=True)
            if k == 3:
                raise
            time.sleep((60, 180, 360)[k])
    x = b.decode("utf-8", "replace")
    if c != 200 or "№ Участника" not in x:
        raise RuntimeError(f"page inattendue : HTTP {c}, {len(b)} o")
    t = x[x.index("№ Участника"):]; t = t[:t.find("</table>")]; L = []; pers = 0
    for l in re.findall(r"(?s)<tr.*?</tr>", t):
        v = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]
        if len(v) >= 4:
            if v[3] or not v[0].isdigit():
                pers += 1
            else:
                L.append(v[:3])
    m = re.search(r"Показано c\s*(\d+)\s*по\s*(\d+)\s*из\s*(\d+)\s*записей", x)
    return (tuple(map(int, m.groups())) if m else None), L, pers


def _regles(R, url=GZ, essais=4):
    """Lit robots.txt par la voie commune et dit pourquoi il est illisible, le cas échéant (même demande, aucune en plus)."""
    o = R.urllib.request.urlopen; coupe = []
    def f(*a, **k):
        try:
            r = o(*a, **k); print("[règles] robots.txt : HTTP", r.status, r.headers.get("Content-Type"), flush=True); return r
        except Exception as x:
            coupe.append(not isinstance(x, urllib.error.HTTPError)); print("[règles] robots.txt :", type(x).__name__, str(x)[:150], flush=True); raise
    R.urllib.request.urlopen = f
    try:
        for k in range(essais):   # robots.txt non lu à cause d'une coupure : on le redemande plus tard ; sans lui, rien n'est lu
            if R.permis(url):
                return True
            if k == essais - 1 or not coupe[-1:] or not coupe[-1]:
                return False
            time.sleep((120, 300, 600)[min(k, 2)]); R.permis.__defaults__[0].pop("https://" + urllib.parse.urlsplit(url).netloc, None)
    finally:
        R.urllib.request.urlopen = o


def sonde(R):
    if not _regles(R):
        return
    P = R.Poli(pause=20); v = {}; rate = [0]
    def voir(nom, **k):
        if rate[0] > 2:
            return set()
        try:
            a, L, p = _liste(P, **{"taille": 50, **k})
        except (urllib.error.URLError, TimeoutError, ConnectionError, RuntimeError) as x:
            rate[0] += 1; print(f"[gz] {nom} : non lu, {type(x).__name__} {str(x)[:90]}", flush=True); return set()
        b = R.pd.Series([l[2] for l in L], dtype=str); i = [int(l[0]) for l in L]
        print(f"[gz] {nom} : annoncé {a}, {len(L)} lignes sans IIN, {p} avec ; BIN de 12 chiffres {int(b.str.fullmatch(r'[0-9]{12}').sum())}, 5e signe {b[b.str.len() == 12].str[4].value_counts().to_dict()} ; numéros croissants {i == sorted(i)}, décroissants {i == sorted(i, reverse=True)}", flush=True)
        return {l[0] for l in L}
    for p in (200, 201, 400):
        v[p] = voir(f"type 3 page {p}", type=3, page=p)
    print("[gz] communs 200-201", len(v[200] & v[201]), "200-400", len(v[200] & v[400]), "201-400", len(v[201] & v[400]))
    for y in (2016, 2020, 2025):
        voir(f"type 3, année {y}", type=3, year=y)
    for k in ("750000000", "751110000", "75"):
        voir("type 3, région " + k[:2] + " longueur " + str(len(k)), type=3, kato=k)
    voir("type 3, nom", type=3, name="ТОО А")
    for t in (1, 5, 7, 10):
        voir(f"type {t}", type=t)


SBR = "https://stat.gov.kz/api/sbr/download?bucket=SBR&guid="
FICHIERS = (("5f8cb2fd57ae1300014cfea9", "2020-10-19"), ("603bdf1325b24400010a4223", "2021-03-01"), ("60451b9460048e000137742f", "2021-03-08"))
SRC_SBR = "Bureau national des statistiques du Kazakhstan, registre statistique des entreprises (stat.gov.kz)"
FORMES = (("ТОО", r"товарищество с ограниченной ответственностью|тоо"), ("ТДО", r"товарищество с дополнительной ответственностью"), ("АО", r"акционерное общество|ао"), ("Филиал", r"филиал"), ("Представительство", r"представительство"),
          ("Производственный кооператив", r"(?:сельскохозяйственный |сельский )?(?:производственный|потребительский)[ а-я]{0,30}кооператив|пк|спк"), ("КГП", r"(?:коммунальное )?государственное (?:коммунальное |казенное )*(?:казенное )?предприятие|кгп|гкп|гккп|ргп"),
          ("ГУ", r"(?:коммунальное |республиканское )?государственное учреждение|гу|кгу|рггу|ргу"), ("Общественное объединение", r"общественное объединение|оо"), ("Общественный фонд", r"общественный фонд|оф"), ("Фонд", r"(?:частный |корпоративный )?(?:благотворительный )?фонд"), ("Учреждение", r"(?:частное )?учреждение|чу"), ("ОИПиЮЛ", r"объединение (?:индивидуальных|юридических)"), ("Крестьянское хозяйство", r"крестьянское|фермерское|кх|к/х"), ("ИП", r"индивидуальный предприниматель|ип"), ("КСК", r"кооператив собственников|кск|пкск|оси|объединение собственников"), ("Религиозное объединение", r"(?:местное |республиканское )?религиозное объединение"))


def _forme_nom(n):
    t = re.sub(r"^[^\w]+", "", n.lower())
    for f, m in FORMES:
        if re.match(rf"(?:{m})\b", t):
            return f
    return "(société, forme non précisée)"


def _stat(R):   # trois fichiers publiés par le bureau des statistiques (deux régions, état 2020-2021) ; la dernière colonne (dirigeant) n'est jamais lue
    import openpyxl, warnings; warnings.simplefilter("ignore")
    if not _regles(R, SBR):
        raise RuntimeError("stat.gov.kz : robots.txt non lu, rien n'est demandé")
    P = R.Poli(pause=5); D = []
    for g, jour in FICHIERS:
        for k in range(4):
            try:
                c, e, b = P.lire(SBR + g, timeout=300); break
            except (urllib.error.URLError, TimeoutError, ConnectionError) as x:
                print(f"[stat] coupure : {type(x).__name__} {str(x)[:80]}", flush=True)
                if k == 3:
                    raise
                time.sleep((60, 180, 360)[k])
        if c != 200 or b[:2] != b"PK":
            print(f"[stat] {jour} : HTTP {c}, {len(b)} o, pas un classeur"); continue
        f = openpyxl.load_workbook(io.BytesIO(b), read_only=True).worksheets[0]; f.reset_dimensions(); n = 0
        for l in f.iter_rows(max_col=15, values_only=True):
            l = [re.sub(r"\s+", " ", str(v)).strip() if v is not None else None for v in l] + [None] * 15
            if not re.fullmatch(r"\d{4}[456]\d{7}", l[0] or ""):
                continue
            m = re.match(r"(\d\d)\.(\d\d)\.(\d{4})", l[3] or "") or None
            D.append({"numero": l[0], "nom": l[2] or l[1], "x_nom_kazakh": l[1], "date_debut": f"{m[3]}-{m[2]}-{m[1]}" if m else ((l[3] or "")[:10] if re.match(r"\d{4}-\d\d-\d\d", l[3] or "") else None),
                      "activite_brute": " ".join(v for v in (l[4], l[6]) if v), "x_activites_secondaires": l[7], "x_effectif": l[10], "x_code_kato": l[11], "ville": l[13], "x_adresse": l[14], "x_etat_au": jour}); n += 1
        print(f"[stat] {jour} : {n} sociétés")
    d = R.pd.DataFrame(D).drop_duplicates("numero", keep="last"); d["source"] = SRC_SBR
    print(f"[stat] {len(d)} sociétés distinctes, noms vides {d['nom'].isna().mean():.3f}, dates {d['date_debut'].notna().mean():.3f}, adresses {d['x_adresse'].notna().mean():.3f}, 5e signe {d['numero'].str[4].value_counts().to_dict()}")
    return d


SRC_GZ = "Ministère des Finances du Kazakhstan, registre des participants aux marchés publics (goszakup.gov.kz)"
TYPES = {3: "fournisseur", 1: "acheteur public", 2: "organisateur d'achats", 6: "société nationale", 7: "organisation d'une association de personnes handicapées", 8: "organisateur inactif", 9: "acheteur inactif", 10: "fournisseur inactif"}   # 4 (personnes physiques) et 5 (étrangers, sans BIN) ne sont jamais demandés
PAR_PAGE = 2000   # taille proposée par le site ; une taille inconnue retombe à 30 lignes


def _participants(R, budget):
    """Liste des participants, page par page ; l'avancement est gardé et chaque passage reprend où l'autre s'est arrêté. Le site annonce 10 000 au plus, mais les pages continuent."""
    file = [[t, 1] for t in TYPES][::-1]; L = R.Lente("kz", file, 10.0, budget); e = L.e
    if not e["file"]:   # cycle terminé : on relit tout, sans oublier ce qui est connu
        e["file"] = file; e["debut"] = time.strftime("%Y-%m-%d"); e["lus"] = {}
    e.setdefault("lus", {}); motif = "liste lue en entier"
    if not _regles(R, essais=18):   # site joignable par moments : une demande toutes les 10 minutes, 3 heures au plus
        return e, "robots.txt non lu : rien n'a été demandé"
    P = R.Poli(pause=10); suite = 0
    try:
        while L.tour():
            t, p = e["file"].pop(); e["req"] += 1
            try:
                a, l, pers = _liste(P, taille=PAR_PAGE, page=p, type=t)
            except (urllib.error.URLError, TimeoutError, ConnectionError):
                e["file"].append([t, p]); suite += 1
                if suite > 6:   # plus d'une heure sans réponse
                    raise
                L.garder(); time.sleep(600); continue
            except BaseException:
                e["file"].append([t, p]); raise
            suite = 0
            if a is None or (len(l) + pers < PAR_PAGE and a[2] >= 10000 and p <= 5) or (a[2] < 10000 and p == 1 and len(l) + pers < min(a[2], PAR_PAGE)):
                e["file"].append([t, p]); raise RuntimeError(f"type {t}, page {p} : {len(l) + pers} lignes pour {a} annoncées, forme inattendue")
            n = 0; bons = 0
            for num, nom, bin_ in l:
                if re.fullmatch(r"\d{4}[456]\d{7}", bin_):
                    bons += 1; n += bin_ not in e["vus"]; v = e["vus"].setdefault(bin_, [nom, []]); v[0] = nom or v[0]
                    if t not in v[1]:
                        v[1].append(t)
            x = e["lus"].setdefault(str(t), [0, 0, 0]); x[0] += len(l) + pers; x[1] += pers; x[2] += n
            if p % 10 == 1 or len(l) + pers < PAR_PAGE:
                print(f"[gz] type {t}, page {p} : {len(l) + pers} lignes, {pers} avec un IIN (écartées), {bons} BIN, {n} nouvelles ; {len(e['vus'])} en tout", flush=True)
            if len(l) + pers == PAR_PAGE:   # une page pleine : il y a une suite
                e["file"].append([t, p + 1])
            if p > 700:
                raise RuntimeError(f"type {t} : trop de pages, la fin n'est pas reconnue")
    except Exception as x:
        motif = f"{type(x).__name__} {str(x)[:160]}"
    L.garder(); print(f"[gz] fin du passage : {motif} ; {e['req']} pages, {len(e['vus'])} sociétés, restent {e['file']}, par type (lignes, avec IIN, nouvelles) {e['lus']}", flush=True)
    return e, motif


def recolte(R):
    d = _stat(R); e, motif = _participants(R, 4 * 3600); fini = not e["file"]; pd = R.pd
    g = pd.DataFrame([{"numero": k, "nom": v[0], "x_marches_publics": ", ".join(TYPES[t] for t in v[1])} for k, v in e["vus"].items()], columns=["numero", "nom", "x_marches_publics"]); g["source"] = SRC_GZ
    d["x_marches_publics"] = d["numero"].map(dict(zip(g["numero"], g["x_marches_publics"]))); print("[kz] communes aux deux sources", int(d["x_marches_publics"].notna().sum()), "; seulement marchés publics", int((~g["numero"].isin(set(d["numero"]))).sum()))
    neuf = dict(zip(g["numero"], g["nom"])); d["nom"] = d["numero"].map(neuf).fillna(d["nom"])   # le nom des marchés publics est plus récent
    d = pd.concat([d, g[~g["numero"].isin(set(d["numero"]))]], ignore_index=True)
    d["forme_brute"] = d["nom"].fillna("").map(_forme_nom); d["statut"] = "autre"; d["pays"] = "kz"; d["id"] = "kz:" + d["numero"]; d["numero_registre"] = d["numero"]; d["licence"] = "licence non précisée"; d["lei"] = None
    d["individuelle"] = d["forme_brute"].isin(["ИП", "Крестьянское хозяйство"]) | d["numero"].str[4].eq("6")
    d["nom"] = d["nom"].str.replace(r"\b\d{12}\b", "", regex=True).str.strip()
    print("[kz] formes", d["forme_brute"].value_counts().to_dict(), "; individuelles", int(d["individuelle"].sum()), "; noms vides", int(d["nom"].fillna("").eq("").sum()))
    R.r2().download_file("openfirm-site", "_state/europe/kz/entreprises.parquet", "/tmp/kz0.parquet"); a = pd.read_parquet("/tmp/kz0.parquet"); print("[kz] base d'avant", len(a), "actives", int((a["statut"] == "actif").sum()))
    a = a[~a["source"].isin([SRC_SBR, SRC_GZ])]   # centre financier d'Astana et LEI : gardés ; à numéro égal, leur ligne (statut connu) prime
    R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet"); g = g[g["Entity.LegalAddress.Country"].fillna("").str.upper().eq("KZ")]   # LEI et statut relus à la source à chaque passage
    g = g.assign(bin=g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].fillna("").astype(str).str.replace(r"\D", "", regex=True)); g = g[g["bin"].isin(set(d["numero"]))].drop_duplicates("bin").set_index("bin")
    d["lei"] = d["numero"].map(g["LEI"]); d["statut"] = d["numero"].map(g["Entity.EntityStatus"].map({"ACTIVE": "actif", "INACTIVE": "radie"})).fillna("autre"); par_num = a[a["source"].fillna("").str.startswith("GLEIF") & a["lei"].isin(set(g["LEI"]))]
    print(f"[kz] reliées à un LEI par le numéro {len(g)}, statuts {d['statut'].value_counts().to_dict()}")
    a = a[~a["id"].isin(set(par_num["id"]))]; x = d.set_index("id"); m = a["id"].isin(set(d["id"])); a = a.copy()
    for c in [c for c in d.columns if c.startswith("x_")]:
        a[c] = a["id"].map(x[c])
    print(f"[kz] LEI reportés {len(par_num)} ; lignes d'avant gardées {len(a)}, dont {int(m.sum())} aussi dans les nouvelles sources")
    t = pd.concat([a, d[~d["id"].isin(set(a["id"]))]], ignore_index=True).drop_duplicates("id"); print("[kz] sources", t["source"].value_counts().to_dict())
    R.ecrire("kz", t, {"source": "goszakup.gov.kz (participants aux marchés publics), stat.gov.kz (registre statistique, deux régions), centre financier d'Astana (AIFC), GLEIF", "licence": "licence non précisée (goszakup.gov.kz et stat.gov.kz)", "lu_le": "2026-12-31", "partiel": True,
        "note": ("" if fini else "lecture en cours ; ") + "partiel : sociétés inscrites aux marchés publics, deux régions à l'état de 2020-2021, centre financier d'Astana et LEI ; statut inconnu hors AIFC et LEI"})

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


def _regles(R, url=GZ):
    """Lit robots.txt par la voie commune et dit pourquoi il est illisible, le cas échéant (même demande, aucune en plus)."""
    o = R.urllib.request.urlopen; coupe = []
    def f(*a, **k):
        try:
            r = o(*a, **k); print("[règles] robots.txt : HTTP", r.status, r.headers.get("Content-Type"), flush=True); return r
        except Exception as x:
            coupe.append(not isinstance(x, urllib.error.HTTPError)); print("[règles] robots.txt :", type(x).__name__, str(x)[:150], flush=True); raise
    R.urllib.request.urlopen = f
    try:
        for k in range(4):   # robots.txt non lu à cause d'une coupure : on le redemande plus tard ; sans lui, rien n'est lu
            if R.permis(url):
                return True
            if k == 3 or not coupe[-1:] or not coupe[-1]:
                return False
            time.sleep((120, 300, 600)[k]); R.permis.__defaults__[0].pop("https://" + urllib.parse.urlsplit(url).netloc, None)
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


def recolte(R):
    d = _stat(R)
    d["forme_brute"] = d["nom"].fillna("").map(_forme_nom); d["statut"] = "autre"; d["pays"] = "kz"; d["id"] = "kz:" + d["numero"]; d["numero_registre"] = d["numero"]; d["licence"] = "licence non précisée"; d["lei"] = None
    d["individuelle"] = d["forme_brute"].isin(["ИП", "Крестьянское хозяйство"]) | d["numero"].str[4].eq("6")
    d["nom"] = d["nom"].str.replace(r"\b\d{12}\b", "", regex=True).str.strip()
    print("[kz] formes", d["forme_brute"].value_counts().to_dict(), "; individuelles", int(d["individuelle"].sum()))
    R.r2().download_file("openfirm-site", "_state/europe/kz/entreprises.parquet", "/tmp/kz0.parquet"); a = R.pd.read_parquet("/tmp/kz0.parquet"); print("[kz] base d'avant", len(a), "actives", int((a["statut"] == "actif").sum()), "sources", a["source"].value_counts().to_dict())
    t = R.avec_ancienne("kz", d)
    lei = a[a["lei"].notna()]; perdus = lei[~lei["id"].isin(set(t["id"]))]; par_num = dict(zip(perdus["numero_registre"].astype(str), perdus["lei"])); m = t["lei"].isna() & t["numero"].isin(par_num); t.loc[m, "lei"] = t.loc[m, "numero"].map(par_num)
    print("[kz] absentes de la réunion :", int((~a["id"].isin(set(t["id"]))).sum()), "; LEI reportés", int(m.sum()), "; numéros en double", int(t["id"].duplicated().sum()))
    R.ecrire("kz", t.drop_duplicates("id"), {"source": "stat.gov.kz (registre statistique, deux régions), centre financier d'Astana (AIFC), GLEIF", "licence": "licence non précisée (stat.gov.kz)", "lu_le": "2026-12-31", "partiel": True, "note": "partiel : deux régions à l'état de 2020-2021, centre financier d'Astana et LEI ; statut inconnu pour les sociétés de stat.gov.kz"})

import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 30), **k)
    except R.Refus as x:
        print("[kg] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[kg] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[kg]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif="."):
    L = sorted(set(re.findall(r'(?i)(?:href|src)="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:60], flush=True); return L


SPD, COL = "https://tech.eaeunion.org/spd2", "kbdallread.service-prop-35_1-conformityDocDetailsType"


def _dem(R, P, ch, q, t=170):
    import time
    d = time.time()
    try:
        c, e, b = P.lire(SPD + ch, data=json.dumps(q).encode(), entetes={"Content-Type": "text/plain", "Accept": "application/json"}, timeout=t)
    except Exception as x:
        print("[kg] EAEU", type(x).__name__, str(x)[:120], f"{time.time() - d:.0f} s", flush=True); return None
    print("[kg] EAEU", c, len(b), f"{time.time() - d:.1f} s", b.decode("utf-8", "replace")[:200] if c != 200 else "", flush=True)
    return json.loads(b).get("result") if c == 200 else None


Z = "https://zakupki.gov.kg/popp/view/services/registry/"


class Registre:
    """Registre des fournisseurs (ou des acheteurs) du portail des marchés publics : tableau PrimeFaces, lu page après page dans une même session."""
    def __init__(self, P, page):
        self.P, self.u = P, Z + page; c, e, b = P.lire(self.u, timeout=90); self.x = b.decode("utf-8", "replace")
        self.ck = "; ".join(v.split(";")[0] for v in (e.get_all("Set-Cookie") or [])); self.vs = re.search(r'name="javax\.faces\.ViewState"[^>]*value="([^"]+)"', self.x).group(1)
        self.n = int(re.search(r"rowCount:(\d+)", self.x).group(1)); self.champs = re.findall(r'<input type="text" name="([^"]+)"', self.x)

    def envoyer(self, q, ajax=True):
        h = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", **({"Cookie": self.ck} if self.ck else {}), **({"Faces-Request": "partial/ajax", "X-Requested-With": "XMLHttpRequest"} if ajax else {})}
        c, e, b = self.P.lire(self.u, data=urllib.parse.urlencode({"form": "form", **{k: "" for k in self.champs}, "ownershipType_input": "", "status_input": "", "table_selection": "", **q, "javax.faces.ViewState": self.vs}).encode(), entetes=h, timeout=170)
        x = b.decode("utf-8", "replace"); m = re.search(r'ViewState[^>]*>\s*<!\[CDATA\[(.*?)\]\]>', x); self.vs = m.group(1) if m else self.vs
        return c, x

    def lot(self, debut, n):
        return self.envoyer({"javax.faces.partial.ajax": "true", "javax.faces.source": "table", "javax.faces.partial.execute": "table", "javax.faces.partial.render": "table", "javax.faces.behavior.event": "page", "javax.faces.partial.event": "page", "table": "table",
                             "table_pagination": "true", "table_first": debut, "table_rows": n, "table_skipChildren": "true", "table_encodeFeature": "true", "table_rppDD": n})


def rangs(x):
    import html
    L = []
    for k, t in re.findall(r'(?is)<tr data-ri="\d+" data-rk="(\d+)"(.*?)</tr>', x):
        L.append([k] + [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", t)])
    return L


F = "technicalRegulationObjectDetails.manufacturerDetails"
AD = ("cityName", "settlementName", "postCode", "regionName", "districtName", "streetName", "buildingNumberId")



FORMES = [(r"ОБЩЕСТВ\w* С ОГРАНИЧЕНН?ОЙ ОТВЕТСТВЕННОСТЬЮ|ЖООПКЕРЧИЛИГИ ЧЕКТЕЛГЕН КООМУ?|LIMITED LIABILITY COMPANY", "ОсОО"), (r"ОБЩЕСТВ\w* С ДОПОЛНИТЕЛЬНОЙ ОТВЕТСТВЕННОСТЬЮ", "ОсДО"), (r"ЗАКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО", "ЗАО"), (r"ОТКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО", "ОАО"), (r"АКЦИОНЕРНОЕ ОБЩЕСТВО", "АО"),
          (r"ИНДИВИДУАЛЬНЫЙ ПРЕДПРИНИМАТЕЛЬ|ЖЕКЕ ИШКЕР", "ИП"), (r"ГОСУДАРСТВЕННОЕ ПРЕДПРИЯТИЕ", "ГП"), (r"МУНИЦИПАЛЬНОЕ ПРЕДПРИЯТИЕ", "МП"), (r"(?:КРЕСТЬЯНСКОЕ|ФЕРМЕРСКОЕ)(?: ?\(?(?:ФЕРМЕРСКОЕ|КРЕСТЬЯНСКОЕ)\)?)? ХОЗЯЙСТВО", "КХ"), (r"ОБЩЕСТВЕННЫЙ ФОНД", "ОФ"), (r"ОБЩЕСТВЕННОЕ ОБЪЕДИНЕНИЕ", "ОО"),
          (r"СЕЛЬСКОХОЗЯЙСТВЕННЫЙ КООПЕРАТИВ", "СК"), (r"ТОВАРИЩЕСТВО СОБСТВЕННИКОВ ЖИЛЬЯ", "ТСЖ")]
ABR = {"ОСОО": "ОсОО", "OCOO": "ОсОО", "ООО": "ОсОО", "ЖЧК": "ОсОО", "OSOO": "ОсОО", "LLC": "ОсОО", "ОСДО": "ОсДО", "ЗАО": "ЗАО", "ЖАК": "ЗАО", "ОАО": "ОАО", "ААК": "ОАО", "АО": "АО", "ИП": "ИП", "И.П.": "ИП", "ЧП": "ИП", "ЖИ": "ИП", "ГП": "ГП", "МП": "МП", "КХ": "КХ", "КФХ": "КХ", "ОФ": "ОФ", "ОО": "ОО", "СК": "СК", "СПК": "СК", "СХПК": "СК", "ТСЖ": "ТСЖ"}
PATR = r"(?:ВИЧ|ВНА|ЧНА|ШНА|ОГЛЫ|УУЛУ|КЫЗЫ)(?:\s*\(?ИП\)?)?\s*$"
ORG = r"(?<!\w)(?:УЧРЕЖД\S*|ПРЕДПРИЯТИ\S*|ОБЩЕСТВ\S*|КОМПАНИ\S*|ФИЛИАЛ\S*|ЗАВОД|ФАБРИКА|LTD|LLC|КООПЕРАТИВ|ХОЗЯЙСТВО|ТОВАРИЩЕСТВО|УНИВЕРСИТЕТ|ШКОЛА|БОЛЬНИЦА|ЦЕНТР|ФОНД|АССОЦИАЦИЯ|АГЕНТСТВО|УПРАВЛЕНИЕ|ОТДЕЛ)(?!\w)"
S_MP, S_EA = "Portail officiel des marchés publics du Kirghizistan (zakupki.gov.kg), registres des fournisseurs et des acheteurs", "Commission économique eurasiatique, registre unique des certificats et déclarations de conformité (demandeurs et fabricants kirghizes)"
S_SO = "Ministère des Ressources naturelles du Kirghizistan, registre des licences du sous-sol"
LIC = "licence non précisée (registre public officiel)"


def _nom(v):
    return re.sub(r"\s+", " ", str(v or "").replace("\u00a0", " ")).strip(" ,;")


def _un(v):
    while isinstance(v, list):
        v = v[0] if v else None
    return None if isinstance(v, dict) else v


def _forme(n):
    """Rend (forme, nom sans la forme)."""
    x = re.sub(r"\s+", " ", n.upper().replace("Ё", "Е"))
    for a, b in FORMES:
        if re.search(a, x):
            return b, re.sub(a, " ", x, count=1)
    for m in re.finditer(r"(?<![\w.])(?:И\.\s?П\.|[A-ZА-ЯӨҮҢ]{2,4})(?!\w)", x):
        k = m.group(0).replace(" ", "")
        if k in ABR:
            return ABR[k], x[:m.start()] + " " + x[m.end():]
    return None, x


def _cle(n):
    f, x = _forme(n); return (f or "") + "|" + re.sub(r"[^\w]", "", x)


def _inn(v):
    """Numéro fiscal : (numéro, genre). Genre : S société (0 puis date d'enregistrement), P personne (1 ou 2 puis naissance, jamais gardé), A autre organisme, E étranger ou illisible."""
    import datetime
    x = re.sub(r"\D", "", str(v or ""))

    def jour(y):
        try:
            d = datetime.date(int(y[5:9]), int(y[3:5]), int(y[1:3])); return d.isoformat() if 1900 <= d.year <= 2027 else None
        except ValueError:
            return None
    if len(x) == 13 and jour("0" + x):
        x = "0" + x
    if len(x) != 14:
        return None, "E" if x else ""
    return (x, "S") if x[0] == "0" and jour(x) else (None, "P") if x[0] in "12" else (x, "A")


def _personne(n):
    f, x = _forme(n); u = n.upper()
    return f == "ИП" or (f is None and bool(re.search(PATR, u)) and not re.search(ORG, u) and len(u.split()) <= 5)


def marches(P):
    """Fournisseurs et acheteurs inscrits au portail des marchés publics. Le numéro fiscal d'une personne n'est pas gardé : on prend le numéro de sa ligne."""
    L = []; E = {}
    for page, role in (("suppliers.xhtml", "fournisseur"), ("procurementEntities.xhtml", "acheteur")):
        z = Registre(P, page); vu = set()
        for d in range(0, z.n + 2000, 2000):   # un lot demandé trop près de la fin est vide : on demande au plus ce qui reste
            n = min(2000, z.n - d)
            if n <= 0:
                break
            c, x = z.lot(d, n); T = rangs(x)
            if c != 200 or len(T) < n * 0.9:   # dernier recours : par pages de 10
                print(f"[kg] {role} : lot {d} incomplet, HTTP {c}, {len(T)} lignes sur {n}", flush=True)
                for k in range(d, d + n, 100):
                    T += rangs(z.lot(k, 100)[1])
            for t in T:
                if len(t) != 6 or t[0] in vu:
                    E["forme"] = E.get("forme", 0) + (len(t) != 6); continue
                vu.add(t[0]); num, g = _inn(t[1]); nom = _nom(re.sub(r"\d{13,14}", " ", t[2])); E[g] = E.get(g, 0) + 1
                if g == "E" or len(nom) < 3 or (g == "P" and t[3] == "Физическое лицо" and _forme(nom)[0] != "ИП"):   # étrangers et particuliers : écartés
                    continue
                L.append({"inn": num, "genre": g, "nom": nom, "type": t[3], "etat": t[4], "jour": t[5], "role": role, "rang": t[0]})
        print(f"[kg] {role}s : {len(vu)} lus sur {z.n}", flush=True)
        if len(vu) < 0.97 * z.n:
            raise RuntimeError("kg : registre des marchés publics lu en partie seulement, rien n'est écrit")
    print("[kg] marchés :", len(L), "gardés, genres de numéros", E, flush=True); return L


def _adresse(v):
    """Adresse de la société seule : coupée avant le téléphone ou le nom d'un responsable."""
    a = _nom(v); a = re.split(r"(?i:\b(?:тел|факс|моб|сот|рук\w*|ген\w*|дир\w*|гр|e-?mail|инн|паспорт|учред\w*|нач\w*|пред\w*|през\w*|зам|конт\w*|исп\w*|отв\w*|фио|г-н|г-жа|упр\w*|гл)\b)|[А-ЯЁ][а-яё]+\s+[А-ЯЁ]\.\s?[А-ЯЁ]|[А-ЯЁ]\.\s?[А-ЯЁ]\.|\S*@|\+?\d[\d\s()-]{7,}|(?<!\d)\d{3}-\d|(?<=\d)[.,;]?\s+(?=[А-ЯЁ][а-яё]{2})", a)[0].strip(" ,;.:-(")
    return a if 8 <= len(a) <= 160 and len(re.findall(r"[^\W\d_]", a)) > 5 and not re.search(r"(?i)(?:вич|вна|уулу|кызы|оглы)\b", a) else None


def sous_sol(R, P):
    """Registre des licences du sous-sol (ministère des Ressources naturelles) : licences en cours et annulées. Ni fondateurs, ni dirigeants, ni téléphones."""
    import io
    pd = R.pd; L = []; U = "https://mnr.gov.kg"
    try:
        b = P.lire(U + "/ru/page/edinyi-reestr-licenzii")[2].decode("utf-8", "replace"); X = list(dict.fromkeys(urllib.parse.unquote(x) for x in re.findall(r'href="([^"]+\.xlsx)"', b)))
        an = lambda x: max([(int(c), int(m), int(j)) for j, m, c in re.findall(r"(\d{1,2})\.(\d{1,2})\.(20\d\d)", x)] or [(0, 0, 0)])
        for debut, annule in (("Аннулированные", True), ("Общий-реестр", False)):
            F_ = sorted((x for x in X if debut in x), key=an)
            if not F_:
                print("[kg] sous-sol : fichier introuvable", "annulées" if annule else "en cours", flush=True); continue
            c, e, f = P.lire(U + urllib.parse.quote(F_[-1])); d = pd.read_excel(io.BytesIO(f), header=0, dtype=str); d.columns = [_nom(c) for c in d.columns]; k = lambda m: next(c for c in d.columns if re.search(m, c))
            n0 = len(L)
            for nom, inn, ad, mi, pa in zip(d["Недропользователь"], d["ИНН"], d[k("^Адрес")], d[k("полезного ископаемого")], d["Страны"]):
                nom = _nom(nom) if isinstance(nom, str) else ""; num, g = _inn(re.sub(r"(?<=\d)\s+(?=\d)", "", str(inn)) if isinstance(inn, str) else ""); f_ = _forme(nom)[0]
                if len(nom) < 4 or len(nom) > 200 or g == "P" or f_ == "ИП" or re.search(r"(?i)^(?:гр\.|ч/п|физ)", nom) or not (num or f_):
                    continue
                a = _adresse(ad) if isinstance(ad, str) else None; v = re.search(r"\bг\.\s?([А-ЯӨҮҢ][а-яёөүң]+(?:[- ][А-Я][а-яё]+)?)", a or "")
                L.append({"inn": num, "nom": nom, "adresse": a, "ville": v.group(1) if v else None, "mineral": _nom(mi).lower() if isinstance(mi, str) and len(mi) < 60 else None, "annule": annule})
            print("[kg] sous-sol :", "annulées" if annule else "en cours", "HTTP", c, len(d), "lignes,", len(L) - n0, "gardées", flush=True)
    except Exception as x:   # source d'appoint : la base s'écrit sans elle
        print("[kg] sous-sol : raté", type(x).__name__, str(x)[:120], flush=True)
    return L


def _garder(R, e):
    R.r2().put_object(Bucket="openfirm-site", Key="_state/europe/kg-ueea/etat.json", Body=json.dumps(e, ensure_ascii=False).encode())


def conformite(R, P, budget):
    """Demandeurs et fabricants kirghizes des documents de conformité de l'UEEA, dans l'ordre des identifiants. L'avancement est gardé : chaque passage reprend où le précédent s'est arrêté, donc seuls les documents nouveaux sont lus une fois le tour fini."""
    import time
    t0 = time.time(); e = R.r2_json("kg-ueea/etat.json") or {"der": None, "n": 0, "fini": False, "der2": None, "n2": 0, "fini2": False, "G": {}}; G = e["G"]; taille = 1000   # leur serveur est lent : petits lots, et une pause aussi longue que la réponse
    code = lambda o: _un((o.get("unifiedCountryCode") or {}).get("value")) if isinstance(o.get("unifiedCountryCode"), dict) else None
    proj = {"docStartDate": 1, **{f"{b}.{c}": 1 for b in ("applicantDetails", F) for c in ("businessEntityName", "businessEntityId", "unifiedCountryCode")}, **{f"applicantDetails.subjectAddressDetails.{c}": 1 for c in AD}, **{f"{F}.addressV4Details.{c}": 1 for c in (*AD, "unifiedCountryCode")}}
    print("[kg] UEEA, reprise :", e["n"], "documents kirghizes,", e["n2"], "lots d'autres pays,", len(G), "groupes", flush=True)

    def noter(o, ad, role, jour):
        a = o.get(ad) or {}; a = (a[0] if a else {}) if isinstance(a, list) else a; i = o.get("businessEntityId"); i = (i[0] if i else None) if isinstance(i, list) else i
        num, g = _inn(_un(i.get("value")) if isinstance(i, dict) else _un(i)); nom = _nom(re.sub(r"\d{13,14}", " ", str(_un(o.get("businessEntityName")) or "")))
        if (code(o) or code(a)) != "KG" or len(nom) < 3:
            return
        ind = g == "P" or (not num and _personne(nom)); k = num or ("P|" if ind else "N|") + _cle(nom); v = G.setdefault(k, {"docs": 0, "jour": "", "role": []}); v["docs"] += 1
        v["role"] = sorted({*v["role"], role})
        if jour >= v["jour"]:
            lu = {"nom": nom, "ville": _un(a.get("cityName")) or _un(a.get("settlementName")), "cp": _un(a.get("postCode")), "region": _un(a.get("regionName")), "district": _un(a.get("districtName")), **({} if ind else {"rue": _un(a.get("streetName")), "no": _un(a.get("buildingNumberId"))})}
            v.update({**{c: x for c, x in lu.items() if x}, "jour": jour})

    def ranger(r):
        for x in r:
            d = x.get("docStartDate"); jour = str((d.get("$date") if isinstance(d, dict) else d) or "")[:10]
            for o in x.get("applicantDetails") if isinstance(x.get("applicantDetails"), list) else [x.get("applicantDetails")]:
                if isinstance(o, dict):
                    noter(o, "subjectAddressDetails", "demandeur", jour)
            T = x.get("technicalRegulationObjectDetails")
            for t in T if isinstance(T, list) else [T]:
                m = t.get("manufacturerDetails") if isinstance(t, dict) else None
                for o in m if isinstance(m, list) else [m]:
                    if isinstance(o, dict):
                        noter(o, "addressV4Details", "fabricant", jour)
    echecs, sauve, lance = 0, time.time(), time.time()

    def suite(r):
        nonlocal echecs, taille, lance
        d = time.time() - lance; time.sleep(min(90, d)); lance = time.time()
        if r is None:
            echecs += 1; taille = max(250, taille // 2); time.sleep(60); lance = time.time(); return False
        echecs = 0; taille = min(5000, taille * 2) if d < 30 else max(500, taille // 2) if d > 120 else taille; lance = time.time(); return True
    C = f"/aggregate?collection={COL}"
    while time.time() - t0 < budget and echecs < 5:   # 1. documents délivrés au Kirghizistan
        r = _dem(R, P, C, [{"$match": {"unifiedCountryCode.value": "KG", **({"_id": {"$gt": e["der"]}} if e["der"] else {})}}, {"$sort": {"_id": 1}}, {"$limit": taille}, {"$project": proj}], t=240)
        if not suite(r):
            continue
        if not r:
            e["fini"] = True; break
        ranger(r); e["n"] += len(r); e["der"] = r[-1]["_id"]
        if time.time() - sauve > 600:
            _garder(R, e); sauve = time.time(); print(f"[kg] UEEA : {e['n']} documents kirghizes, {len(G)} groupes", flush=True)
    while e["fini"] and time.time() - t0 < budget and echecs < 5:   # 2. documents des autres pays pour un demandeur ou un fabricant kirghize
        b = {"_id": {"$gt": e["der2"]}} if e["der2"] else {}
        f = _dem(R, P, C, [{"$match": b}, {"$sort": {"_id": 1}}, {"$skip": 39999}, {"$limit": 1}, {"$project": {"_id": 1}}], t=240)
        if not suite(f):
            continue
        if not f:
            e["fini2"] = True; break
        r = _dem(R, P, C, [{"$match": {"_id": {**({"$gt": e["der2"]} if e["der2"] else {}), "$lte": f[0]["_id"]}}}, {"$match": {"unifiedCountryCode.value": {"$ne": "KG"}, "$or": [{"applicantDetails.unifiedCountryCode.value": "KG"}, {F + ".unifiedCountryCode.value": "KG"}]}}, {"$project": proj}], t=240)
        if not suite(r):
            continue
        ranger(r); e["n2"] += 1; e["der2"] = f[0]["_id"]
        if time.time() - sauve > 600:
            _garder(R, e); sauve = time.time(); print(f"[kg] UEEA : {e['n2'] * 40000} documents d'autres pays parcourus, {len(G)} groupes", flush=True)
    _garder(R, e); print("[kg] UEEA :", e["n"], "documents kirghizes, fini", e["fini"], "|", e["n2"], "lots d'autres pays, fini", e["fini2"], "|", len(G), "groupes, échecs de suite", echecs, flush=True)
    return e


def _ville(v):
    v = _nom(v); v = re.sub(r"(?i)^(?:г\.|гор\.|город|с\.|село|пгт\.?|ш\.)\s*", "", v); v = re.sub(r"(?i)\s+(?:шаары|city|айылы)$", "", v).strip(" .,")
    return None if not v or re.search(r"\d", v) or len(v) > 40 else v.title() if v.isupper() or v.islower() else v


def base(R, M, G, N=()):
    import hashlib
    pd = R.pd; O = {}; noms = {}
    jour = lambda s: pd.to_datetime(s, format="%d %B %Y %H:%M", errors="coerce")
    for m in sorted(M, key=lambda m: (jour(m["jour"]) if pd.notna(jour(m["jour"])) else pd.Timestamp(1900, 1, 1))):   # la ligne la plus récente l'emporte
        ind = m["genre"] == "P" or (not m["inn"] and _personne(m["nom"])); k = m["inn"] or "Z" + m["rang"]; v = O.setdefault(k, {"roles": set()}); j = jour(m["jour"])
        v["roles"].add(m["role"] + " des marchés publics"); v.update(nom=m["nom"], ind=ind, source=S_MP, portail=None if pd.isna(j) else j.strftime("%Y-%m-%d"), etat={"Active": "actif", "locked": "bloqué", "Waiting for confirmation": "en attente"}.get(m["etat"]))
        if m["role"] == "acheteur":
            v["type"] = m["type"]
        noms.setdefault(_cle(m["nom"]), k)
    for k, g in G.items():
        if not k[0].isalpha() and g.get("nom"):
            noms.setdefault(_cle(g["nom"]), k)
    lies = 0
    for m in N:   # licences du sous-sol, les annulées d'abord
        c = _cle(m["nom"]); k = m["inn"] or noms.get(c) or "N" + hashlib.sha1(c.encode()).hexdigest()[:12].upper(); noms.setdefault(c, k); v = O.setdefault(k, {"roles": set(), "nom": m["nom"], "ind": False, "source": S_SO})
        v["roles"].add("titulaire d'une licence du sous-sol" + (" annulée" if m["annule"] else "")); v["adresse"] = m["adresse"] or v.get("adresse"); v["ville"] = m["ville"] or v.get("ville")
        if m["mineral"]:
            v.setdefault("minerais", {})[m["mineral"]] = 1
    for k, g in sorted(G.items()):
        if not g.get("nom"):
            continue
        ind = k.startswith("P|")
        if k[0] in "PN":
            a = noms.get(k[2:]); lies += bool(a); k = a or "N" + hashlib.sha1(k[2:].encode()).hexdigest()[:12].upper()
        v = O.setdefault(k, {"roles": set(), "nom": g["nom"], "ind": ind, "source": S_EA}); v["roles"] |= {r + " de documents de conformité" for r in g["role"]}
        v["docs"] = v.get("docs", 0) + g["docs"]; v["dernier"] = max(v.get("dernier", ""), g["jour"])
        for c in ("ville", "cp", "region", "district", "rue", "no"):
            v[c] = v.get(c) or g.get(c)
    L = []
    for k, v in O.items():
        ind = bool(v["ind"]); cp = re.sub(r"\D", "", str(v.get("cp") or "")); S = len(k) == 14 and k[0] == "0"
        L.append({"id": "kg:" + k, "pays": "kg", "numero": k, "nom": v["nom"], "forme_brute": _forme(v["nom"])[0] or ("ИП" if ind else v.get("type")), "statut": "autre", "date_debut": f"{k[5:9]}-{k[3:5]}-{k[1:3]}" if S else None, "date_fin": None,
                  "code_postal": cp if re.fullmatch(r"72\d{4}", cp) else None, "ville": _ville(v.get("ville")), "activite_brute": None, "source": v["source"], "licence": LIC, "individuelle": ind,
                  "x_licences_sous_sol": ", ".join(list(v.get("minerais") or {})[:12]) or None, "x_adresse": None if ind else v.get("adresse") or _nom(" ".join(str(x) for x in (v.get("rue"), v.get("no")) if x)) or None, "x_region": None if ind else _nom(v.get("region")) or None, "x_district": None if ind else _nom(v.get("district")) or None,
                  "x_role": ", ".join(sorted(v["roles"])), "x_inscription_marches": v.get("portail"), "x_etat_marches": v.get("etat"), "x_documents_conformite": str(v["docs"]) if v.get("docs") else None, "x_dernier_document": v.get("dernier") or None})
    o = pd.DataFrame(L).sort_values("id").reset_index(drop=True); i = o["individuelle"]
    print("[kg] base", len(o), "| numéros fiscaux de sociétés", int(o["numero"].str.fullmatch(r"0\d{13}").sum()), "| individuelles", int(i.sum()), "| fabricants reliés par le nom", lies, "| formes (sociétés)", o.loc[~i, "forme_brute"].where(o["forme_brute"].isin(list(ABR.values()))).fillna("autre ou aucune").value_counts().to_dict(),
          "| villes", int(o["ville"].notna().sum()), "| adresses", int(o["x_adresse"].notna().sum()), "| codes postaux", int(o["code_postal"].notna().sum()), "| sources", [int(x) for x in (o["source"].eq(S_MP).sum(), o["source"].eq(S_EA).sum(), o["source"].eq(S_SO).sum())], "| uniques", o["id"].is_unique,
          "| numéros personnels restants", int((i & o["numero"].str.fullmatch(r"\d{14}")).sum()), flush=True)
    return o


def recolte(R):
    # Registre des sociétés (register. et record.minjust.gov.kg) : 451 ; sti.gov.kg : 403 ; data.gov.kg : robots.txt illisible ; trade.kg : recherche par champ, annoncée contre la copie en masse : ne plus les interroger.
    import time
    P = R.Poli(); M = marches(P); court = R.r2_json("kg-ueea/etat.json") is None   # premier passage court, pour écrire la base tout de suite
    N = sous_sol(R, P); e = R.r2_json("kg-ueea/etat.json") or {"G": {}, "fini": False};   # UEEA : muette cinq fois le 1.01.2027, conformite() n'est plus appelée
    o = base(R, M, e["G"], N); neuf = len(o); o = R.avec_ancienne("kg", o); print("[kg] lues", neuf, "| avec la base d'avant", len(o), flush=True)
    R.ecrire("kg", o, {"source": " ; ".join((S_MP, S_SO, *([S_EA] if e["G"] else []))), "licence": LIC, "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "sociétés et commerçants inscrits aux marchés publics, titulaires de licences du sous-sol, demandeurs ou fabricants de documents de conformité ; statut inconnu ; ce n'est pas le registre des sociétés ; date de début tirée du numéro fiscal ; sans numéro fiscal de société, le numéro est celui de la ligne (Z) ou une empreinte du nom (N)" + ("" if e["fini"] and e["fini2"] else " ; lecture des documents de conformité en cours")})


def sonde(R):
    """Essai court : sous-sol, puis petite demande à l'UEEA. Déjà vus le 01.01, à ne pas refaire : register. et record.minjust.gov.kg : 451 ; sti.gov.kg : 403 ; data.gov.kg, tunduk, minstroy, elicense, goszakupki.okmot.kg, salyk : robots.txt illisible ;
    trade.kg : recherche annoncée contre la copie en masse ; budget.okmot.kg : paiements par numéro fiscal, sans nom ; fiches zakupki (adresse) : trois demandes par société ; UEEA : les regroupements dépassent quatre minutes."""
    import time
    P = R.Poli(); L = sous_sol(R, P); print("    exemples :", [(x["nom"][:30], x["adresse"], x["ville"]) for x in L if x["adresse"]][::400], flush=True)
    t = time.time(); x = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "KG"}}, {"$sort": {"_id": 1}}, {"$limit": 500}, {"$project": {"docStartDate": 1, "applicantDetails.businessEntityName": 1}}], t=120); print("    UEEA 500 :", None if x is None else len(x), f"{time.time() - t:.0f} s", flush=True)

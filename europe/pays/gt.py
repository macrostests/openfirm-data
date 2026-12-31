"""Guatemala : bulletin électronique du Registro Mercantil (edictos, recherche publique sans compte ni captcha, depuis 2021), agents de rétention de la TVA et auxiliaires des
douanes (SAT), pharmacies (MSPAS), marchés publics (OCDS). Du bulletin, seuls la société ou l'entreprise, ses numéros, son adresse, son objet et son capital sont gardés : aucune personne."""
import collections, datetime, hashlib, html as H, io, json, os, re, subprocess, sys, time, unicodedata, urllib.parse

E = "https://edictos.registromercantil.gob.gt/"
SAT = "https://portal.sat.gob.gt/portal/"
FARM = "https://medicamentos.mspas.gob.gt/phocadownload/210313%20LISTADO%20DE%20FARMACIAS.xlsx"
S_RM = "Guatemala, Registro Mercantil General de la República, boletín electrónico (edictos)"
S_SAT = "Guatemala, SAT, agentes de retención del IVA"
S_ADU = "Guatemala, SAT, auxiliares de la función pública aduanera"
S_MSP = "Guatemala, MSPAS, listado de farmacias (2021)"
LIC = "publication officielle, licence non précisée"
MOIS = {m: i + 1 for i, m in enumerate("ENERO FEBRERO MARZO ABRIL MAYO JUNIO JULIO AGOSTO SEPTIEMBRE OCTUBRE NOVIEMBRE DICIEMBRE".split())}; MOIS["SETIEMBRE"] = 9
DEP = "GUATEMALA|EL PROGRESO|SACATEPEQUEZ|CHIMALTENANGO|ESCUINTLA|SANTA ROSA|SOLOLA|TOTONICAPAN|QUETZALTENANGO|SUCHITEPEQUEZ|RETALHULEU|SAN MARCOS|HUEHUETENANGO|QUICHE|EL QUICHE|BAJA VERAPAZ|ALTA VERAPAZ|PETEN|EL PETEN|IZABAL|ZACAPA|CHIQUIMULA|JALAPA|JUTIAPA"
SOC = re.compile(r"(?i)\bSOCIEDAD\b|\bS\. ?A\b|\bLIMITADA\b|\bLTDA\b|REPRESENTANTE|MANDATARIO|ADMINISTRADOR|GERENTE|\bENTIDAD\b|COMPA[NÑ][IÍ]A|COOPERATIVA|ASOCIACI[OÓ]N|FUNDACI[OÓ]N|CORPORACI[OÓ]N")
PUBLIC = re.compile(r"(?i)^\W*(?:MUNICIPALIDAD|MINISTERIO|CONGRESO|ORGANISMO|TESORER|CONTRALOR|TRIBUNAL|EJ[EÉ]RCITO|SECRETAR[IÍ]A|DIRECCI[OÓ]N|REGISTRO|SUPERINTEND|PROCURADUR|HOSPITAL (?:NACIONAL|GENERAL|REGIONAL)|GOBERNACI|EMBAJADA|CONSEJO|FONDO)")
FORMES = [(r"SOCIEDAD AN[OÓ]NIMA|\bS ?\. ?A\b|\bSA$", "Sociedad Anónima"), (r"RESPONSABILIDAD LIMITADA|LIMITADA|\bLTDA\b", "Sociedad de Responsabilidad Limitada"), (r"EMPRENDIMIENTO|\bS\. ?E\b", "Sociedad de Emprendimiento"),
          (r"COMANDITA POR ACCIONES", "Sociedad en Comandita por Acciones"), (r"COMANDITA|\bS\. ?EN ?C\b", "Sociedad en Comandita Simple"), (r"COLECTIV", "Sociedad Colectiva"), (r"COOPERATIVA", "Cooperativa"), (r"ASOCIACI[OÓ]N", "Asociación"), (r"FUNDACI[OÓ]N", "Fundación")]
sans = lambda t: "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn")
propre = lambda t: re.sub(r"\s+", " ", str(t or "")).strip(" ,.;:-_\"'¨´`“”")
forme = lambda n: next((f for r, f in FORMES if re.search(r, n, re.I)), None)
som = lambda t: hashlib.sha1(t.encode()).hexdigest()[:12]


def cle(n):
    n = re.sub(r"[^A-Z0-9& ]", " ", sans(n).upper().replace(".", "")); n = re.sub(r"\bSOCIEDAD ANONIMA\b|\bS A$", "SA", n)
    return re.sub(r"\W", "", re.sub(r"\bSOCIEDAD DE RESPONSABILIDAD LIMITADA\b|\bCOMPANIA LIMITADA\b|\bLIMITADA\b", "LTDA", n))


def jour(t):   # « 5 DE MAYO DE 2024 »
    m = re.search(r"(\d{1,2}) DE ([A-Z]+) DE(?:L)? (\d{4})", sans(t).upper())
    try:
        return datetime.date(int(m.group(3)), MOIS[m.group(2)], int(m.group(1))).isoformat()
    except Exception:
        return None


def lieu(a):   # municipio et departamento quand l'adresse finit par « , MIXCO, GUATEMALA »
    p = [propre(x) for x in str(a or "").split(",") if propre(x)]
    if p and re.fullmatch(DEP, sans(p[-1]).upper()):
        v = p[-2] if len(p) > 1 and re.fullmatch(r"[^\W\d_]+(?: [^\W\d_]+){0,4}", p[-2]) and not re.search(r"(?i)\b(zona|colonia|aldea|edificio|nivel|avenida|calle|local|oficina|residencial\w*|lote|cant[oó]n|barrio|torre|finca|condominio|kil[oó]metro)\b", p[-2]) else None
        return (v.title() if v else None), p[-1].title()
    return None, None


NUM = r"(?:REGISTRO|N[UÚ]MERO|NO\.?)\s*(?:NO\.?|N[UÚ]MERO|ELECTR[OÓ]NICO)?\s*:?\s*(\d{1,7} ?[A-Z]?),?\s*(?:DEL? )?FOLIO\s*(?:ELECTR[OÓ]NICO)?\s*:?\s*(\d{1,4}),?\s*(?:Y |DEL? )?LIBRO\s*(?:ELECTR[OÓ]NICO)?\s*:?\s*(\d{1,5})"
A_CONST = re.compile(r"INSCRIBE BAJO(?: EL)? " + NUM + r".{0,120}?DENOMINADA\s*:?\s*(.+?),?\s*(?:DE NOMBRE COMERCIAL\s*:?\s*(.*?),?\s*)?DOMICILIO\s*:?\s*(.+?),?\s*SEDE\s*:?\s*(.+?)\s*OBJETO\s*:?\s*(.+?)\s*PLAZO\s*:(.*)", re.I)
A_SOC = re.compile(r"(?:LA (?:ENTIDAD|SOCIEDAD|EMPRESA|ENTIDAD MERCANTIL|SOCIEDAD MERCANTIL)(?: DENOMINADA)?|DENOMINADA)\s*:?\s*((?:(?!SOLICITANDO|DENOMINADA |QUE LA ENTIDAD|NOTARI|PRESENT[OÓ]|REPRESENTANTE).){2,220}?),?\s*(?:LA CUAL |QUE )?(?:SE ENCUENTRA |EST[AÁ] )?(?:INSCRITA|REGISTRADA)\s*(?:EN ESTE REGISTRO )?(?:BAJO|AL|CON|EN)?(?: EL| LOS)?\s*" + NUM + r"[^.]{0,60}?SOCIEDADES", re.I)
NOM = r"((?:(?!NOTARI|LICENCIAD|SOLICITANDO|PRESENT[OÓ]|ESCRITURA|REPRESENTANTE|REGISTRO|CAPITAL SOCIAL|DENOMINADA|\bENTIDAD\b).){2,200}?(?:SOCIEDAD AN[OÓ]NIMA|S\. ?A\.?|LIMITADA|SOCIEDAD DE EMPRENDIMIENTO|COMANDITA POR ACCIONES|SOCIEDAD COLECTIVA))"
# INACOP (coopératives) : page « One moment, please » en alternance avec le fichier : contrôle anti-robot, non lu
A_SOC2 = re.compile(r"(?:ENTIDAD|\bLA SOCIEDAD|DENOMINADA|DISOLUCI[OÓ]N(?: TOTAL| ANTICIPADA| VOLUNTARIA)* DE)\s*:?\s*" + NOM + r"(?:(?!SOCIEDAD |ENTIDAD).){0,70}?" + NUM.replace(r"FOLIO\s*", r"FOLIO\s*(?:NO\.)?\s*").replace(r"LIBRO\s*", r"LIBRO\s*(?:NO\.)?\s*").replace(r"(?:NO\.?|N[UÚ]MERO|ELECTR[OÓ]NICO)?", r"(?:NO\.?|N[UÚ]MERO|ELECTR[OÓ]NICO|DE REGISTRO)?", 1) + r".{0,40}?SOCIEDADES", re.I)
A_EMP = re.compile(r"EMPRESAS? MERCANTIL(?:ES)?(?: DENOMINADA)?\s*:?\s*((?:(?!EMPRESA MERCANTIL|PRESENT[OÓ]|SOLICITANDO).){1,220}?),?\s*(?:LA CUAL |QUE )?(?:SE ENCUENTRA |EST[AÁ] )?(?:INSCRITA|REGISTRADA)\s*(?:BAJO|AL|CON)?(?: EL)?\s*" + NUM + r"[^.]{0,30}?EMPRESAS", re.I)
FIN = r"\s*[.,]*\s*(?:Y PARA LOS|PARA LOS EFECTOS|EXP\.|EXPEDIENTE|GUATEMALA,? \d{1,2} (?:DE )?[A-Z]+ (?:DE )?\d{4}|[UÚ]LTIMA L)"


def avis(x):
    """Un avis du bulletin : rend un dictionnaire de la société (S) ou de l'entreprise (E), ou None."""
    t = re.sub(r"\s+", " ", H.unescape(str(x.get("edicto") or ""))).strip(); ti = sans(re.sub(r"\s+", " ", str(x.get("titulo_edicto") or ""))).upper().strip()
    try:
        p = datetime.datetime.strptime(str(x.get("fecha_publicacion"))[:10], "%d/%m/%Y").date().isoformat()
    except ValueError:
        return None
    m = A_CONST.search(t)
    if m:
        r, f, l, n, com, dom, sede, obj, reste = m.groups(); c = re.search(r"AUTORIZADO\s*:?\s*(Q|US\$|\$)?\.?\s*([\d,.]+)", reste, re.I); av = t[:m.start()]; d = jour(" ".join(re.findall(r"\d{1,2} DE [A-ZÁÉÍÓÚ]+ DEL? \d{4}", av, re.I)[-1:])); v, dep = lieu(sede); dep = dep or propre(re.sub(r"(?i)^DEPARTAMENTO DE(?:L)? ", "", dom)).title()[:40]
        return {"g": "S", "no": (r, f, l), "nom": propre(n), "pub": p, "acte": "constitution", "debut": d or p, "com": propre(com)[:200] or None, "adr": propre(sede)[:250], "ville": v, "dep": dep, "objet": propre(obj)[:600], "cap": (c.group(1) or "Q") + " " + c.group(2).strip(".,") if c else None}
    s = A_SOC.search(t); e = None if s else A_EMP.search(t); s = s or (None if e else A_SOC2.search(t)); m = s or e
    if not m:
        return None
    n, r, f, l = m.groups(); suite = t[m.end():]; T = sans(ti + " " + t[max(0, m.start() - 120):m.start()] + " " + suite[:250]).upper(); o = {"g": "S" if s else "E", "no": (r, f, l), "nom": propre(re.sub(r"(?i)^(?:DENOMINADA|ENTIDAD|SOCIEDAD MERCANTIL)\s*:?\s*", "", n)), "pub": p, "acte": "autre"}
    if e:
        q = re.search(r"SE PRESENT[OÓ] (.+?) SOLICITANDO", t[:m.start()], re.I); o["ind"] = None if not q else not SOC.search(q.group(1))
    a = re.search(r"(?:\bA ?:|\bA) (.+?)" + FIN, suite, re.I)
    if "CLAUSURA" in T or re.search(r"CANCELACION DE (?:LA )?(?:EMPRESA|INSCRIPCION|SOCIEDAD)", T):
        o["acte"] = "clausura"
    elif re.search(r"DISOLUCION|LIQUIDA", T):
        o["acte"] = "disolucion"
    elif re.search(r"DIREC+ION|\bCOMERCIAL$", ti) and "NOMBRE" not in ti and a:
        o["acte"] = "direccion"; z = propre(re.sub(r"(?i)^.*?\bDIRECCI[OÓ]N (?:COMERCIAL|FISCAL)?\s*(?:A ?:?)? ", "", a.group(1)))[:250]
        if len(z) > 8:
            o["adr"] = z; o["ville"], o["dep"] = lieu(z)
    elif re.search(r"NOMBRE|DENOMINACION|RAZON SOCIAL", ti) and a and 1 < len(propre(a.group(1))) < 200:
        o["acte"] = "nombre"; o["avant"] = o["nom"]; o["nom"] = propre(a.group(1))
    return o


PERDUS = []   # jours que le serveur ne sait pas rendre d'un bloc
MOTS = ("INSCRIBE BAJO REGISTRO", "CLAUSURA", "DIRECCION COMERCIAL", "DIRECCIÓN COMERCIAL", "DIRECCION FISCAL", "DIRECCIÓN FISCAL", "NOMBRE COMERCIAL DE LA EMPRESA", "CAPITAL DE LA ENTIDAD", "DISOLUCI", "LIQUIDA")


def demande(P, a, b, mot=None):
    c, e, o = P.lire(E + "api/v1/busca_edictos", data=json.dumps({"cod_edicto": None, "status": None, "fecha_inicio": a.strftime("%d/%m/%Y"), "fecha_fin": b.strftime("%d/%m/%Y"), "texto_busqueda": mot}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=300)
    if c != 200:
        return None
    L = json.loads(o).get("edictos_diarios")
    if not isinstance(L, list):
        raise RuntimeError("gt : réponse du bulletin inattendue")
    return L


def semaine(P, a, b):
    """Une période ; quand le serveur répond en erreur (toujours les mêmes jours), jour par jour, puis par mots pour ces jours-là."""
    L = demande(P, a, b)
    if L is not None:
        return L
    time.sleep(10)
    if a < b:
        return [x for i in range((b - a).days + 1) for x in semaine(P, a + datetime.timedelta(i), a + datetime.timedelta(i))]
    D, ko = {}, 0
    for m in MOTS:
        time.sleep(3); L = demande(P, a, b, m); ko += L is None; D.update({x["id_edicto_firma"]: x for x in L or []})
    PERDUS.append((str(a), len(D), ko)); print(f"[gt] bulletin du {a} : erreur du serveur, {len(D)} avis lus par mots, {ko} mots sur {len(MOTS)} en erreur", flush=True)
    if len(PERDUS) > 90 or [x[2] for x in PERDUS[-6:]] == [len(MOTS)] * 6:
        raise RuntimeError("gt : trop d'erreurs du bulletin")
    return list(D.values())


def masquer(T, ref):   # texte type : mots fréquents seulement, jamais ceux qui suivent notaire, registraire, licencié
    C = collections.Counter(w for t in ref for w in set(re.findall(r"[^\W\d_]+", t)))
    for t in T:
        t = re.sub(r"(?i)((?:registrador|licenciad|notari|present[oó])\w*)((?:\W+[^\W\d_]+){1,12})", r"\1 #", t)
        print("     ", re.sub(r"(?:~ ?)+", "~ ", re.sub(r"[^\W\d_]+", lambda m: m.group(0) if C[m.group(0)] >= 0.08 * len(ref) else "~", re.sub(r"\d", "9", t)))[:420], flush=True)


def bilan(A, D):
    Z = lambda x: sans(re.sub(r"\s+", " ", str(x.get("titulo_edicto") or ""))).upper().strip()
    F = [x for x, o in zip(A, D) if not o]; print(f"[gt] {len(A)} avis, {len(A) - len(F)} compris ; genres {collections.Counter((o['g'], o['acte']) for o in D if o).most_common()}", flush=True)
    print("   non compris, titres :", [(k[:45], v) for k, v in collections.Counter(map(Z, F)).most_common(40) if v > 2], flush=True); return F


def sonde(R):
    P = R.Poli(); A = []
    for y, m, d in ((2021, 6, 7), (2021, 10, 4), (2022, 3, 7), (2023, 5, 8), (2024, 8, 5), (2025, 9, 1), (2026, 10, 5)):
        a = datetime.date(y, m, d); L = semaine(P, a, a + datetime.timedelta(6)); A += L; print("   semaine", a, len(L), flush=True)
    D = [avis(x) for x in A]; F = bilan(A, D); ref = [re.sub(r"\s+", " ", str(x["edicto"])) for x in A]; G = collections.defaultdict(list)
    for x in F:
        G[sans(re.sub(r"\s+", " ", str(x["titulo_edicto"]))).upper().strip()].append(re.sub(r"\s+", " ", str(x["edicto"])))
    for k, v in sorted(G.items(), key=lambda q: -len(q[1]))[:14]:
        print("  ##", k[:60], len(v), flush=True); masquer(v[:2], ref)
    O = [o for o in D if o]
    for g in "SE":
        K = collections.defaultdict(set); K2 = collections.defaultdict(set)
        for o in O:
            if o["g"] == g:
                K[o["no"][0]].add(o["no"]); K2[o["no"]].add(cle(o.get("avant") or o["nom"]))
        print("  ", g, "registres", len(K), "avec plusieurs folios/livres", sum(len(v) > 1 for v in K.values()), "clés", len(K2), "avec plusieurs noms", sum(len(v) > 1 for v in K2.values()), "longueur des noms", sorted(len(o["nom"]) for o in O if o["g"] == g)[::max(1, len(O) // 12)], flush=True)
    print("   remplis", {c: sum(1 for o in O if o.get(c) not in (None, "")) for c in ("adr", "ville", "dep", "objet", "cap", "com", "debut", "ind")}, "individuelles", sum(o.get("ind") is True for o in O), "formes", collections.Counter(forme(o["nom"]) for o in O if o["g"] == "S").most_common(), "villes", len({o.get("ville") for o in O}), flush=True)
    print("   débuts mal rangés", sum(1 for o in O if o.get("debut") and o["debut"] > o["pub"]), flush=True)
    print("   montants vides", sum(1 for o in O if o["acte"] == "constitution" and not re.search(r"\d", o.get("cap") or "")), "noms avec mot de notaire", sum(bool(re.search(r"(?i)notari|escritura|present[oó] ", o["nom"])) for o in O), "noms de plus de 120", sum(len(o["nom"]) > 120 for o in O), "un seul caractère", sum(len(o["nom"]) < 2 for o in O), flush=True)


def texte(b):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open("/tmp/gt.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/gt.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def agents(b):   # liste des agents de rétention : (NIT, nom, personne physique ?)
    if b[:4] != b"%PDF":
        raise RuntimeError("gt : la liste SAT n'est pas un PDF")
    O = []
    for l in texte(b).splitlines():
        m = re.match(r"\s*\d{1,5}\s+(\d{3,13}[\dKk])\s+(.+?)\s+\d{1,2}/\d{1,2}/\d{4}\s*$", l)
        if m:
            n = re.sub(r"\s+", " ", m.group(2)); p = n.count(",") >= 3 and not SOC.search(n)   # personnes : « NOM,NOM,,PRÉNOM,PRÉNOM »
            if p:
                q = [x.strip() for x in n.split(",")]; n = " ".join(x for x in q[3:] + q[:3] if x)
            O.append((m.group(1).upper(), propre(n), p))
    return O


def auxiliaires(P):
    c, e, b = P.lire(SAT + "auxiliares-de-la-funcion-publica/"); S = []
    for u in sorted(set(re.findall(r'href="([^"]*/auxiliares-de-la-funcion-publica/\d+/[^"]*)"', b.decode("utf-8", "replace")))):
        if re.search(r"agentes-aduaneros|apoderado", u):   # personnes physiques
            continue
        c, e, x = P.lire(u); L = []
        if x[:4] == b"%PDF":
            for l in texte(x).splitlines():
                m = re.match(r"\s*(?:\d{1,5}\s+)?(\d{5,9}[\dKk])\s+(\S.*?)(?:\s{3,}|\s+[A-Z]{2,4}\d)", l)
                if m and forme(m.group(2)):
                    L.append((m.group(1).upper(), propre(m.group(2)), False))
        S.append((re.sub(r"-activos?.*", "", u.rsplit("/", 1)[-1])[:60], L))
    return S


NUL = dict.fromkeys(["statut", "date_debut", "date_fin", "ville", "activite_brute", "lei", "code_postal", "x_adresse", "x_region", "x_objet", "x_capital", "x_nom_commercial", "x_ancien_nom", "x_nit", "x_situation", "x_dernier_avis"])


def bulletin(R, P):
    """Lecture par semaine, reprise là où elle s'est arrêtée (avancement dans R2, sans aucun nom de personne) ; les trois dernières semaines sont relues à chaque passage."""
    e = R.r2_json("gt-avance/bulletin.json") or {}; V = e.get("vus", {}); T = collections.Counter({tuple(k.split("|")): v for k, v in e.get("genres", {}).items()}); lus, vides, premier = e.get("lus", 0), e.get("vides", []), e.get("premier"); PERDUS.extend(map(tuple, e.get("jours", [])))
    a = datetime.date.fromisoformat(e["au"]) - datetime.timedelta(21) if e.get("au") else datetime.date(2021, 11, 1); a -= datetime.timedelta(a.weekday()); fin = datetime.date.today(); n = 0; print(f"[gt] bulletin : reprise au {a}, {len(V)} déjà lues", flush=True)
    def garder(au):
        R.r2().put_object(Bucket="openfirm-site", Key="_state/europe/gt-avance/bulletin.json", Body=json.dumps({"au": str(au), "vus": V, "genres": {"|".join(k): v for k, v in T.items()}, "lus": lus, "vides": vides, "premier": premier, "jours": PERDUS}, ensure_ascii=False).encode())
    while a <= fin:
        b = min(a + datetime.timedelta(6), fin); L = semaine(P, a, b); n += 1; lus += len(L); D = [avis(x) for x in L]
        if L:
            premier = premier or str(a)
        elif premier:
            vides.append(str(a))
        for o in sorted((o for o in D if o and 1 < len(o["nom"]) < 180 and not re.search(r"(?i)\bnotari[oa]\b|\bescritura\b|present[oó] ", o["nom"])), key=lambda o: o["pub"]):
            T[o["g"], o["acte"]] += 1; k = o["g"] + "-" + "-".join(x.replace(" ", "").lstrip("0") for x in o["no"]); e = V.setdefault(k, {"g": o["g"]})
            e.update({c: v for c, v in o.items() if v not in (None, "") and c not in ("acte", "pub", "g")})
            if o.get("adr") and not o.get("ville"):   # la nouvelle adresse ne dit pas la commune : l'ancienne ne vaut plus
                e.pop("ville", None)
            e["pub"] = o["pub"]; e.setdefault("no", o["no"])
            if o["acte"] == "clausura":
                e["fin"] = o["pub"]
            elif o["acte"] == "disolucion":
                e["dis"] = o["pub"]
        if n % 40 == 0:
            print(f"[gt] {b} : {lus} avis, {len(V)} sociétés et entreprises", flush=True); garder(b)
        a = b + datetime.timedelta(1)
    print(f"[gt] bulletin : {n} semaines depuis {premier}, {lus} avis, {sum(T.values())} compris, {len(V)} sociétés et entreprises ; semaines vides {vides} ; jours lus par mots {len(PERDUS)}, sans rien {sum(x[1] == 0 for x in PERDUS)} ; {T.most_common()}", flush=True)
    if lus < 100000 or sum(T.values()) < 0.8 * lus or len(vides) > 8:
        raise RuntimeError("gt : lecture du bulletin incomplète")
    garder(fin); return V


def recolte(R):
    P = R.Poli(); pd = R.pd; J = []
    for k, e in bulletin(R, P).items():
        s = e["g"] == "S"; r, f, l = e["no"]
        J.append({**NUL, "numero": k, "nom": e["nom"], "forme_brute": (forme(e["nom"]) or "Sociedad mercantil") if s else "Empresa mercantil", "statut": "radie" if e.get("fin") else "autre" if e.get("dis") else "actif", "date_debut": e.get("debut"), "date_fin": e.get("fin"), "ville": e.get("ville"), "individuelle": bool(e.get("ind")) if not s else False,
                  "numero_registre": f"{'Sociedades' if s else 'Empresas'}, registro {r}, folio {f}, libro {l}", "x_adresse": e.get("adr"), "x_region": e.get("dep"), "x_objet": e.get("objet"), "x_capital": e.get("cap"), "x_nom_commercial": e.get("com"), "x_ancien_nom": e.get("avant"),
                  "x_situation": f"disolución publicada el {e['dis']}" if e.get("dis") else None, "x_dernier_avis": e["pub"], "source": S_RM, "licence": LIC})
    N = {}   # nom -> ligne, sociétés seulement (la dénomination sociale est unique au registre ; un nom commercial ne l'est pas)
    for j in J:
        if j["numero"][0] == "S":
            N.setdefault(cle(j["nom"]), j)
    I = {}; c, e, b = P.lire(SAT + "project/agentes-de-retencion-iva-2/"); A = agents(b); stat = collections.Counter()
    if len(A) < 5000:
        raise RuntimeError(f"gt : {len(A)} agents de rétention, liste incomplète")
    for src, liste in [(S_SAT, A)] + [(S_ADU + ", " + u.replace("-", " "), L) for u, L in auxiliaires(P)]:
        for nit, nom, pers in liste:
            if len(nom) < 3 or PUBLIC.search(nom):
                stat["organismes publics"] += 1; continue
            k = cle(nom); j = I.get(nit) or (None if pers else N.get(k))
            if j:
                stat["reliés"] += 1
                if not pers:
                    j["x_nit"] = j["x_nit"] or nit; I[nit] = j
                continue
            stat["nouveaux"] += 1; j = {**NUL, "numero": "SAT-" + som(nom + "|" + nit) if pers else "NIT-" + nit, "nom": nom, "forme_brute": "Comerciante individual" if pers else forme(nom) or "(entidad, forma no precisada)", "statut": "actif", "individuelle": pers, "numero_registre": None if pers else "NIT " + nit, "x_nit": None if pers else nit, "source": src, "licence": LIC}
            J.append(j); I[nit] = j
            if not pers:
                N.setdefault(k, j)
    print("[gt] listes SAT :", dict(stat), flush=True)
    pris = []; vrai = R.ecrire
    try:   # marchés publics : même lecture que les autres pays, la base est gardée ici au lieu d'être écrite
        R.ecrire = lambda cc, d, extra=None: pris.append(d); R.fournisseurs("gt", (142,), ("guatemala",))
    except Exception as x:
        print("[gt] marchés publics non relus :", type(x).__name__, str(x)[:160], flush=True)
    finally:
        R.ecrire = vrai
    R.r2().download_file("openfirm-site", "_state/europe/gt/entreprises.parquet", "/tmp/anc.parquet"); anc = pd.read_parquet("/tmp/anc.parquet"); stat = collections.Counter()
    def joindre(d, quoi):
        for v in d.astype(object).where(d.notna(), None).to_dict("records"):
            m = re.fullmatch(r"(?:GT-NIT|NIT)[ -]*(\d{3,12}[\dK])", str(v.get("numero_registre") or "").upper()); nit = m.group(1) if m else None; k = cle(v["nom"]); j = I.get(nit) if nit else None; j = j or N.get(k)
            if v["id"] in ids or (j is None and v.get("numero_registre") and v["numero_registre"] in regs):
                continue
            if j is not None:
                stat[quoi + " reliés"] += 1; j["lei"] = j["lei"] or v.get("lei"); j["x_nit"] = j["x_nit"] or nit; j["ville"] = j["ville"] or v.get("ville"); continue
            stat[quoi + " ajoutés"] += 1; j = {**NUL, **{c: v.get(c) for c in R.COLS if c not in ("id", "pays")}, "x_nit": nit}; J.append(j); N.setdefault(k, j)
            if nit:
                I[nit] = j
    ids = {"gt:" + j["numero"] for j in J}; regs = {j["numero_registre"] for j in J if j["numero_registre"]}
    for d in pris:
        joindre(d, "marchés")
    ids = {"gt:" + j["numero"] for j in J}; regs = {j["numero_registre"] for j in J if j["numero_registre"]}
    joindre(anc[~anc["source"].eq(S_MSP)], "ancienne base")
    c, e, b = P.lire(FARM); subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl"], check=False)
    if b[:2] == b"PK":
        f = pd.read_excel(io.BytesIO(b), header=None, dtype=str); i = next(i for i in range(15) if f.iloc[i].astype(str).str.contains("NOMBRE COMERCIAL").any()); q = next(c for c in f.columns if "NOMBRE COMERCIAL" in str(f.at[i, c])); f = f.iloc[i + 1:]; deja = {cle(j["nom"]) for j in J}; nb = f[q].map(lambda x: cle(x) if isinstance(x, str) else "").value_counts()
        for nom, adr in zip(f[q], f[q + 1]):
            k = cle(nom) if isinstance(nom, str) else ""
            if len(k) < 3 or k in deja:
                continue
            deja.add(k); seul = nb[k] == 1; stat["pharmacies"] += 1; adr = propre(adr) if seul and isinstance(adr, str) else None; v, dep = lieu(adr)
            J.append({**NUL, "numero": "FARM-" + som(k), "nom": propre(nom), "forme_brute": "Empresa mercantil", "statut": "autre", "ville": v, "activite_brute": "Farmacia", "individuelle": None, "numero_registre": None, "x_adresse": adr, "x_region": dep, "source": S_MSP, "licence": LIC})
    print("[gt] réunion :", dict(stat), flush=True)
    d = pd.DataFrame(J); d["pays"] = "gt"; d["individuelle"] = d["individuelle"].map(lambda v: bool(v) if v is not None and v == v else False)
    # un numéro déjà donné ne change pas : par le numéro du registre, puis par la dénomination
    parnum = {r: n for r, n in zip(anc["numero_registre"], anc["numero"]) if r}; parnom = {cle(n): x for n, x, f in zip(anc["nom"], anc["numero"], anc["forme_brute"].fillna("")) if f != "Empresa mercantil"}; connus = set(anc["numero"]); utilise = set(d["numero"])
    def garde(n, r, nom, f):
        if n in connus:
            return n
        o = parnum.get(r) if r else None; o = o or (parnom.get(cle(nom)) if f != "Empresa mercantil" and not n.startswith("SAT-") else None)
        if o and o not in utilise:
            utilise.add(o); return o
        return n
    d["numero"] = [garde(*x) for x in zip(d["numero"], d["numero_registre"], d["nom"], d["forme_brute"])]
    d = d.drop_duplicates("numero").reset_index(drop=True); d["id"] = "gt:" + d["numero"]
    perdus = ~anc["id"].isin(set(d["id"])) & ~anc["nom"].map(cle).isin(set(d["nom"].map(cle))); print(f"[gt] total {len(d)} ; statuts {d['statut'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(9).to_dict()} ; individuelles {int(d['individuelle'].sum())} ; sources {d['source'].value_counts().head(12).to_dict()} ; ancienne base : {len(anc)}, absentes {int(perdus.sum())} ; remplis {d.notna().sum().to_dict()}", flush=True)
    R.ecrire("gt", d, {"source": "Guatemala, Registro Mercantil (bulletin électronique), SAT, marchés publics (OCDS), MSPAS, GLEIF", "licence": LIC + " ; OCDS et GLEIF : licences par ligne", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "sociétés et entreprises ayant eu un avis au bulletin du Registro Mercantil depuis fin 2021 (constitution, adresse, nom, dissolution, fermeture), agents de rétention de la TVA et fournisseurs de l'État ; statut d'après le dernier avis"})

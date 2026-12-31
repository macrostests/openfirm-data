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
A_SOC = re.compile(r"(?:LA (?:ENTIDAD|SOCIEDAD|EMPRESA|ENTIDAD MERCANTIL|SOCIEDAD MERCANTIL)(?: DENOMINADA)?|DENOMINADA)\s*:?\s*((?:(?!SOLICITANDO|DENOMINADA |QUE LA ENTIDAD).){2,220}?),?\s*(?:LA CUAL |QUE )?(?:SE ENCUENTRA |EST[AÁ] )?(?:INSCRITA|REGISTRADA)\s*(?:EN ESTE REGISTRO )?(?:BAJO|AL|CON|EN)?(?: EL| LOS)?\s*" + NUM + r"[^.]{0,60}?SOCIEDADES", re.I)
A_EMP = re.compile(r"EMPRESAS? MERCANTIL(?:ES)?(?: DENOMINADA)?\s*:?\s*((?:(?!EMPRESA MERCANTIL).){1,220}?),?\s*(?:LA CUAL |QUE )?(?:SE ENCUENTRA |EST[AÁ] )?(?:INSCRITA|REGISTRADA)\s*(?:BAJO|AL|CON)?(?: EL)?\s*" + NUM + r"[^.]{0,30}?EMPRESAS", re.I)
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
    s = A_SOC.search(t); e = None if s else A_EMP.search(t); m = s or e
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


def semaine(P, a, b):
    c, e, o = P.lire(E + "api/v1/busca_edictos", data=json.dumps({"cod_edicto": None, "status": None, "fecha_inicio": a.strftime("%d/%m/%Y"), "fecha_fin": b.strftime("%d/%m/%Y"), "texto_busqueda": None}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=300)
    if c != 200:
        raise RuntimeError(f"gt : bulletin HTTP {c}")
    L = json.loads(o).get("edictos_diarios")
    if not isinstance(L, list):
        raise RuntimeError("gt : réponse du bulletin inattendue")
    return L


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
    c, e, b = P.lire(SAT + "project/agentes-de-retencion-iva-2/"); A = agents(b); print("   agents", len(A), "personnes", sum(a[2] for a in A), "NIT distincts", len({a[0] for a in A}), "longueurs NIT", collections.Counter(len(a[0]) for a in A), "sans forme", sum(1 for a in A if not forme(a[1]) and not a[2]), flush=True)
    for u, L in auxiliaires(P):
        print("   auxiliaires", u, len(L), "avec mot de société", sum(1 for a in L if forme(a[1])), flush=True)
    c, e, b = P.lire("https://www.inacop.gob.gt/wp-content/uploads/2024/08/LISTADO-DE-COOP.-DE-PRIMER-GRADO.pdf"); print("   inacop", c, b[:4], len(b), [] if b[:4] == b"%PDF" else re.findall(rb"(?is)<title>(.*?)</title>|<h1[^>]*>(.*?)</h1>", b)[:4], flush=True)
    if b[:4] == b"%PDF":
        t = texte(b); L = [l for l in t.splitlines() if l.strip()]; print("   lignes", len(L), flush=True)
        for l in L[:3] + L[40:46]:
            print("     ", re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", l))[:190], flush=True)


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


def recolte(R):
    raise RuntimeError("gt : lecture à écrire")

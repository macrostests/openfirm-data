"""Salvador : listes officielles publiées au Portal de Transparencia en réponse aux demandes d'accès à l'information. Contribuables et leurs activités (Dirección General de Impuestos Internos,
2019 à 2021), répertoire annuel des entreprises (statistique : MINEC/DIGESTYC puis Banco Central de Reserva, 2017 à 2025), importateurs et exportateurs (BCR, 2020 à 2024), associations et fondations
(Ministerio de Gobernación, 2024), petites entreprises (CONAMYPE, 2024). Aucune ne porte de numéro : le numéro est une empreinte stable du nom normalisé. Ni téléphone, ni courriel, ni représentant gardés."""
import collections, hashlib, html as H, io, json, re, subprocess, time, unicodedata, urllib.parse, zipfile


T = "https://transparencia.gob.sv/"
AJ = {"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest"}
txt = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", b, flags=re.S))).strip()


def chercher(P, m):
    c, e, b = P.lire(T + "institucionesBuscar.php", data=urllib.parse.urlencode({"dataBusqueda": m, "tipoBusqueda": "2"}).encode(), entetes=AJ, timeout=180); o = []
    for x in re.findall(r"<tr id=\"fila-(\d+)\"[^>]*>(.*?)</tr>", b.decode("utf8", "replace"), re.S):
        td = [txt(y) for y in re.findall(r"<td[^>]*>(.*?)</td>", x[1], re.S)]
        o.append((x[0], td[1], td[3], td[4], td[6], re.findall(r'href="(https://transparencia\.gob\.sv/descarga_archivo[^"]*)"', x[1])))
    return o


def tableaux(R, b, nom=""):
    """Feuilles d'un fichier : (nom, lignes)."""
    if b[:4] == b"PK\x03\x04":
        z = zipfile.ZipFile(io.BytesIO(b)); n = z.namelist()
        if "[Content_Types].xml" not in n:
            for f in n:
                if not f.endswith("/"):
                    yield from tableaux(R, z.read(f), nom + "/" + f)
            return
        if not any(f.startswith("xl/") for f in n):
            yield nom + ":doc", []; return
    if b[:4] in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0"):
        try:
            for k, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
                yield nom + ":" + str(k), d.fillna("").values.tolist()
        except Exception as x:
            yield nom + ":illisible " + type(x).__name__, []
    elif b[:4] == b"%PDF":
        open("/tmp/a.pdf", "wb").write(b); s = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        yield nom + ":pdf%d" % s.count("\f"), [re.split(r" {2,}", l.strip()) for l in s.split("\n") if l.strip()]
    else:
        yield nom + ":" + repr(b[:8]), [l.split(",") for l in b.decode("latin1").split("\n")[:200000]] if b.count(b"\n") > 300 and b[:1] != b"<" else []


def dl(i, anexo=False):
    import base64
    return f"{T}descarga_archivo{'_anexo' if anexo else ''}.php?id={urllib.parse.quote(base64.b64encode(str(i).encode()).decode())}&inst={i}"


SOC = re.compile(r"(?i)\bS\.? ?A\.?\b.{0,8}C\.? ?V|SOCIEDAD|LTDA|\bS\.? ?A\.? ?S\b")


def sonde(R):
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    for i in (670410, 664084, 662454, 662441, 662393, 642375, 634501, 624630, 535770):
        try:
            b = P.lire(dl(i, i != 535770), timeout=300)[2]
            for k, li in tableaux(R, b):
                print("*", i, k[:60], len(li)); s = [x for x in li if SOC.search(" ".join(map(str, x)))]
                for x in li[:9] + s[300:303]: print("    ", [str(y)[:70] for y in x][:18])
                if len(li) > 30000: print("     uniques", [len({x[c] for x in li if c < len(x)}) for c in range(min(14, len(li[5])))])
        except R.Refus as x:
            print("REFUS", x); return
        except Exception as x:
            print("ERR", i, type(x).__name__, x)
    for k, li in tableaux(R, P.lire(dl(388670), timeout=300)[2]):
        v = [str(x[0]).strip() for x in li]; m = [j for j, x in enumerate(v) if x in ("GRANDES", "MEDIANOS", "OTROS")]
        print("*DGII", k, len(v), "marques", len(m), "écarts", collections.Counter(b - a for a, b in zip(m, m[1:])).most_common(8), v[:2])
        for j in m[1000:1400]:
            if SOC.search(v[j - 1]): print("    ", [y[:45] for y in v[j - 1:j + 7]])
            if j > m[1060]: break
    for u in ("https://www.srs.gob.sv/wp-content/uploads/2026/08/LISTADO-DE-ESTABLECIMIENTOS-AUTORIZADOS-2025-SRS.pdf", "https://www.srs.gob.sv/wp-content/uploads/2025/10/LISTADO-DE-ESTABLECIMIENTOS-INSCRITOS-2024.pdf"):
        for k, li in tableaux(R, P.lire(u)[2]):
            print("* srs", k, len(li)); [print("    ", [str(y)[:50] for y in x][:10]) for x in li[:14]]


S_DGII = "Salvador, Ministerio de Hacienda (DGII), listados de contribuyentes con sus actividades económicas (2020)"
S_DIR = "Salvador, ONEC (Banco Central de Reserva, ex DIGESTYC), directorio de empresas con solvencia estadística"
S_COM = "Salvador, Banco Central de Reserva, empresas importadoras y exportadoras 2020-2024"
S_ONG = "Salvador, Ministerio de Gobernación, entidades (asociaciones y fundaciones) inscritas al 15 de febrero de 2024"
S_MYPE = "Salvador, CONAMYPE, registro MYPE (2024)"
LIC = "publication officielle (Ley de Acceso a la Información Pública), licence non précisée"
# (document, pièce jointe ?, année) : répertoires du plus récent au plus ancien
DIRS = [(662454, 1, 2025), (670410, 1, 2024), (664084, 1, 2024), (662441, 1, 2024), (662393, 1, 2024), (634501, 1, 2024), (642375, 1, 2023), (600436, 0, 2022), (535770, 0, 2022), (543814, 0, 2021), (434915, 0, 2020), (393517, 0, 2019), (325797, 0, 2018), (296689, 0, 2017), (249410, 0, 2016)]
sans = lambda t: "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn")
propre = lambda t: re.sub(r"\s+", " ", str(t or "")).strip(" ,;:-_'¨´`“”\"")
FORMES = [(r"SOCIEDAD(?:ES)? POR ACCIONES SIMPLIFICADAS?|S ?A ?S(?: ?DE ?C ?V)?$", "SAS", "Sociedad por Acciones Simplificada"), (r"SOCIEDAD COOPERATIVA|S ?C ?DE ?R ?L", "COOP", "Sociedad Cooperativa"),
          (r"SOCIEDAD DE RESPONSABILIDAD LIMITADA(?: DE CAPITAL VARIABLE)?|S ?DE ?R ?L(?: ?DE ?C ?V)?|LIMITADA(?: DE CAPITAL VARIABLE| ?DE ?C ?V)?|LTDA(?: ?DE ?C ?V)?", "LTDA", "Sociedad de Responsabilidad Limitada"),
          (r"SOCIEDAD ANONIMA(?: ?DE CAPITAL(?: VARIABLE)?| ?DE ?C ?V)?|S ?A ?DE ?C ?V?|S ?A ?DE CAPITAL VARIABLE|S ?A ?C ?V|S ?A", "SA", "Sociedad Anónima")]
ORG = [(r"COOPERATIVA|\bCOOP\b", "Asociación Cooperativa"), (r"FUNDACION\b", "Fundación"), (r"\bASOCIACION|\bASOC\b", "Asociación"), (r"\bUDP\b|UNION DE PERSONAS", "Unión de Personas")]
AUTRES = re.compile(r"\bSOCIEDAD\b|\bCOMPANIA\b|\bCIA\b|\bINC\b|\bLLC\b|\bCORP\b|SUCURSAL|CAJA DE CREDITO|\bBANCO\b|SINDICATO|\bIGLESIA\b|\bMINISTERIO\b|ALCALDIA|MUNICIPAL|MUNICIPIO|INSTITUTO|UNIVERSIDAD|CONDOMINIO|EMBAJADA|ESCUELA|COLEGIO|COMITE\b|CONSEJO|DIRECCION GENERAL|SUPERINTEND|HOSPITAL|FEDERACION|PARROQUIA|FIDEICOMISO|CONSORCIO|ASOCIO|CENTRO ESCOLAR|COMPLEJO EDUCATIVO|\bFONDO\b|\bPARTIDO\b|CORPORACION|CONGREGACION|\bMISION\b|CLUB\b|CAMARA\b|GREMIAL|\bLIMITED\b|\bLTD\b|S EN C\b")
mots = lambda n: re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9&Ñ ]", " ", re.sub(r"[.'´`]", "", sans(str(n).replace("ñ", "Ñ").replace("Ñ", "\1")).replace("\1", "Ñ").upper()))).strip()


def identite(n):
    """(clé, forme, société ou organisme ?) d'un nom."""
    m = mots(n)
    for r, c, f in FORMES:
        x = re.search(r"^(.{2,}?) (?:" + r + r")(?= |$)", m)
        if x and (c != "SA" or len(x.group(0)) >= len(m) - 1 or "ANONIMA" in x.group(0) or "DE C" in x.group(0) or "DE CAPITAL" in x.group(0)):
            return re.sub(r"\W", "", x.group(1)) + "#" + c, f, True
    for r, f in ORG:
        if re.search(r, m):
            return re.sub(r"\W", "", m), f, True
    return re.sub(r"\W", "", m), None, bool(AUTRES.search(m))


def personne(n):
    return "P:" + " ".join(sorted(mots(n).split()))


def directorio(li):
    """Lignes d'un répertoire, colonnes reconnues d'après l'en-tête."""
    t = next((j for j, x in enumerate(li[:20]) if any(re.sub(r"\W", "", sans(y).upper()) == "NOMBRECOMERCIAL" for y in x)), None)
    if t is None:
        return
    K = {}
    for c, y in enumerate(li[t]):
        y = re.sub(r"\W", "", sans(y).upper())
        k = "nom" if y == "NOMBRECOMERCIAL" else "dep" if y == "DEPARTAMENTO" else "dis" if y == "DISTRITO" else "mun" if y == "MUNICIPIO" else "taille" if "TAMA" in y else "ciiu" if re.match("CIIU|CLAEES", y) else "act" if re.match("ACTIVIDAD|DETALLEDEACT|DESCRIPCION", y) else "sec" if y in ("SECTOR", "MACROSECTOR", "FORMULARIO") or "PORSECTOR" in y else "org" if y == "TIPOORGANIZACION" else "eff" if y == "POTOTAL" else "an" if y.startswith("ANO") or y == "YEAR" else None
        if k and k not in K:
            K[k] = c
    for x in li[t + 1:]:
        o = {k: propre(x[c]) for k, c in K.items() if c < len(x)}
        if len(re.sub(r"\W", "", o.get("nom") or "")) > 1 and re.search(r"[^\W\d_]", o["nom"]):
            yield o


def recolte(R):
    pd = R.pd; subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli(pause=1.5); B = {}; cpt = collections.Counter()

    def doc(i, anexo=0):
        c, e, b = P.lire(dl(i, anexo), timeout=300)
        if c != 200 or b[:2] != b"PK" and b[:4] != b"\xd0\xcf\x11\xe0":
            raise RuntimeError(f"document {i} : HTTP {c}, {len(b)} octets, format inattendu")
        r = list(tableaux(R, b)); print(f"[sv] document {i} : {len(b)} octets, feuilles {[len(l) for _, l in r]}", flush=True); return r

    def met(cle, nom, src, **k):
        if re.fullmatch(r"SOCIEDADANONIMA(?:DECAPITALVARIABLE|DECV)?|SADECV|SOCIEDAD|(?:ASOCIACION|COOPERATIVA|FUNDACION)+", cle.split("|")[0]):
            return {}   # une forme sans nom
        o = B.get(cle)
        if o is None:
            o = B[cle] = {"nom": nom, "source": src}; cpt[src[:40]] += 1
        for a, v in k.items():
            if v not in (None, "") and o.get(a) in (None, ""):
                o[a] = v
        return o

    # 1. répertoires de la statistique ; les personnes sont reconnues plus bas grâce à la liste du fisc
    rep = []
    for i, ax, an in DIRS:
        n0 = len(rep)
        for f, li in doc(i, ax):
            for o in directorio(li):
                o["f"] = f; y = re.search(r"20\d\d", o.get("an") or ""); o["y"] = int(y.group(0)) if y else an; o["actives"] = i == 664084; rep.append(o)
        print(f"[sv] répertoire {i} ({an}) : {len(rep) - n0} lignes", flush=True)
        if len(rep) == n0:
            raise RuntimeError(f"répertoire {i} : aucune ligne reconnue")
    # 2. contribuables : blocs « nom / catégorie / activité, rang, activité, rang… »
    dg = []; RANG = {"PRIMARIA", "SECUNDARIA", "TERCIARIA", "CUATERNARIA"}
    for f, li in doc(388670):
        cat = f.strip(": ").upper(); v = [str(x[0]).strip() if x else "" for x in li]; m = [j for j, x in enumerate(v) if x == cat and j > 1]
        for a, b in zip(m, m[1:] + [len(v) + 1]):
            q = v[a + 1:b - 1]; ac = {}
            for j in range(1, len(q)):
                if q[j].upper() in RANG:
                    ac.setdefault(q[j].upper(), q[j - 1])
            dg.append((propre(v[a - 1]), cat, [ac[r] for r in ("PRIMARIA", "SECUNDARIA", "TERCIARIA", "CUATERNARIA") if r in ac]))
    print(f"[sv] contribuables avec activité : {len(dg)}", flush=True)
    vus = {n for n, _, _ in dg}
    for i in (343021, 333729):
        for f, li in doc(i):
            for x in li[1:]:
                n = propre(x[-1]) if x else ""
                if n and n not in vus and not re.match(r"(?i)nombre|listado|raz[oó]n|total", n):
                    vus.add(n); dg.append((n, None, []))
    gens = {personne(n) for n, _, _ in dg if not identite(n)[2] and len(mots(n).split()) >= 3}; print(f"[sv] contribuables : {len(dg)}, dont personnes {len(gens)}", flush=True)
    NOUV = re.compile(r" (?:CENTRO|NORTE|SUR|ESTE|OESTE|COSTA)$")   # communes regroupées en 2024 : l'ancienne commune est le « distrito »
    for o in rep:
        n = o["nom"]; k, fo, so = identite(n); pers = not so and personne(n) in gens; dep = o.get("dep") or ""; dep = dep.title() if not re.search("(?i)defin|^0$", dep) else None; mu = mots(o.get("mun"))
        if k.startswith("#") or not k.split("#")[0]:
            continue
        uni = re.search("(?i)unipersonal|natural", o.get("org") or "")
        if pers:
            k = personne(n)
        elif not so:
            if not dep:
                cpt["nom commercial sans département, non gardé"] += 1; continue
            k = k + "|" + mots(dep)
        v = o.get("dis") or (None if NOUV.search(" " + mu) else o.get("mun")); v = None if not v or re.search("(?i)defin|^0$", v) else v.title()
        act = o.get("act"); act = None if not act or len(act) < 4 else act
        ina = "INACTIV" in mots(o.get("sec")) or "INACTIV" in mots(act); ta = o.get("taille") or next((t for t in ("Micro", "Pequeña", "Mediana", "Grande") if t.lower()[:4] in o["f"].lower()), None); ta = None if not ta or not re.search("(?i)micro|peque|median|grand", ta) else re.search("(?i)micro|peque|median|grand", ta).group(0).lower()
        r = met(k, n, S_DIR, forme_brute=fo, ville=v, activite_brute=act, x_region=dep, x_ciiu=o.get("ciiu"), x_secteur=(o.get("sec") or "").capitalize() or None, x_taille={"micro": "microempresa", "peque": "pequeña empresa", "median": "mediana empresa", "grand": "gran empresa"}.get(ta), x_municipio_2024=o["mun"].title() if NOUV.search(" " + mu) else None, x_derniere_annee=str(o["y"]))
        if o.get("eff") and re.fullmatch(r"\d+", o["eff"]) and "x_effectif" not in r:
            r["x_effectif"] = o["eff"]; r["x_effectif_annee"] = str(o["y"])
        if so:
            r["individuelle"] = False
        elif pers or uni:
            r.setdefault("individuelle", True)
        if (o["actives"] or o["y"] >= 2024) and not ina:
            r["statut"] = "actif"
    print(f"[sv] après les répertoires : {len(B)}", flush=True)
    NON = re.compile(r"(?i)emplead|jubilad|pensionad|estudiante|ama de casa|dependiente|sin actividad")
    for n, cat, ac in dg:
        k, fo, so = identite(n); ac = [propre(a) for a in ac]
        if len(k.split("#")[0]) < 2:
            continue
        if re.match(r"SUCESION|SUC ", mots(n)) or (not so and ac and NON.search(ac[0])):
            cpt["contribuable écarté (succession ou sans activité)"] += 1; continue
        if not so:
            if len(mots(n).split()) < 2:
                continue
            k = personne(n)
        r = met(k, n, S_DGII, forme_brute=fo, activite_brute=ac[0] if ac else None, x_activites_fiscales=" ; ".join(ac) or None, x_categorie_fiscale_2020={"GRANDES": "grande contribuyente", "MEDIANOS": "mediano contribuyente", "OTROS": "otro contribuyente"}.get(cat))
        r["individuelle"] = not so
    print(f"[sv] après le fisc : {len(B)}", flush=True)
    ie = collections.defaultdict(set)
    for f, li in doc(624630, 1):
        if f.endswith("EMPRESAS_2020_2024") and "BLOQUES" not in f:
            for x in li[1:]:
                ie[propre(x[1])].add((str(x[2])[:4], str(x[3]).strip().lower()))
    for n, s in ie.items():   # le nom étranger possible : seules les formes salvadoriennes ouvrent une fiche
        k, fo, so = identite(n); pk = personne(n)
        if fo in [x[2] for x in FORMES] and len(k.split("#")[0]) > 1:
            r = met(k, n, S_COM, forme_brute=fo, individuelle=False)
        elif pk in B:
            r = B[pk]
        else:
            continue
        r["x_commerce_exterieur"] = ", ".join(sorted({b for _, b in s})); r["x_commerce_exterieur_annee"] = max(a for a, _ in s)
    for f, li in doc(576085):
        t = next((j for j, x in enumerate(li[:15]) if "EXPEDIENTE" in x), None)
        if t is None:
            continue
        c = {str(y).strip(): j for j, y in enumerate(li[t])}
        for x in li[t + 1:]:
            g = lambda a: propre(x[c[a]]) or None
            n = g("NOMBRE")
            if not n or len(mots(n)) < 3:
                continue
            d = re.match(r"(1[89]|20)\d\d-\d\d-\d\d", g("FECHA ACUERDO") or ""); dep = g("DEPTO"); pa = g("PAIS")
            k, fo, so = identite(n); tp = (g("TIPO") or "").strip()
            met(k, n, S_ONG, forme_brute=fo if fo and "ooperat" in fo else tp or fo, ville=(g("MUNICIPIO") or "").title() or None, date_debut=d.group(0) if d and d.group(0) <= "2024-02-15" else None, activite_brute=(g("ACTIVIDAD") or "").capitalize() or None, x_region=dep.title() if dep else None, x_adresse=g("DIRECCION"), x_expediente=g("EXPEDIENTE"), x_pays_origine=pa if pa and "SALVADOR" not in pa.upper() else None)["individuelle"] = False
    for i in (616180, 616106, 616217):
        for f, li in doc(i):
            c = {re.sub(r"\W", "", sans(y).upper())[:9]: j for j, y in reversed(list(enumerate(li[0])))} if li else {}; cn = c.get("NOMBREORA", c.get("RAZONSOCI")); cc = c.get("CONSTITUC")
            if cn is None or cc is None:
                continue
            for x in li[1:]:
                n = propre(x[cn]); k, fo, so = identite(n); ju = "jur" in str(x[cc]).lower()
                dep = propre(x[c["DEPARTAME"]]).title() if "DEPARTAME" in c else None
                if not ju or len(k.split("#")[0]) < 3 or (not so and not dep):
                    continue
                ac = propre(x[c["ACTIVIDAD"]]) if "ACTIVIDAD" in c else None; mc = next((c[a] for a in ("MUNICIPIO", "MUNICIPIOS"[:9]) if a in c), None)
                met(k if so else k + "|" + mots(dep), n, S_MYPE, forme_brute=fo, ville=propre(x[mc]).title() if mc is not None else None, activite_brute=re.sub(r"^\d+\. *", "", ac).strip() if ac else None, x_region=dep, x_registre_mype="sí")["individuelle"] = False
    L = []
    for k, o in B.items():
        h = hashlib.sha1(k.encode()).hexdigest()[:12]; L.append({"id": "sv:" + h, "pays": "sv", "numero": h, "statut": "autre", "licence": LIC, **o, "k": k})
    d = pd.DataFrame(L); print(f"[sv] lu : {len(d)} ; apports {dict(cpt)}", flush=True)
    # 3. base d'avant : mêmes sociétés réunies (l'ancien numéro et le LEI restent), les autres gardées
    R.r2().download_file("openfirm-site", "_state/europe/sv/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet"); a = a[~a["id"].isin(set(d["id"]))].reset_index(drop=True); pos = dict(zip(d["k"], d.index)); joints = 0; garde = []; d = d.astype(object).where(d.notna(), None)
    for r in a.to_dict("records"):
        k, fo, so = identite(r["nom"] or ""); j = pos.get(k) if so else None
        if j is None:
            r["forme_brute"] = r.get("forme_brute") or fo
            if so and r.get("individuelle") is None:
                r["individuelle"] = False
            garde.append(r); continue
        joints += 1; pos.pop(k)
        for c in R.COLS:
            if c in r and not pd.isna(r[c]) and (c in ("id", "numero", "lei", "numero_registre", "date_debut", "date_fin", "code_postal") or (c == "statut" and r[c] != "autre") or c not in d.columns or d.at[j, c] is None):
                if c not in d.columns:
                    d[c] = None
                d.at[j, c] = r[c]
    print(f"[sv] base d'avant : {len(a)} lignes hors de la lecture, {joints} réunies, {len(garde)} gardées", flush=True)
    d = pd.concat([d.drop(columns="k"), pd.DataFrame(garde)], ignore_index=True).drop_duplicates("id"); d = d.astype(object).where(d.notna(), None)
    print(f"[sv] total {len(d)} ; statuts {d['statut'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(9).to_dict()} ; individuelles {d['individuelle'].value_counts(dropna=False).to_dict()} ; sources {d['source'].value_counts().head(8).to_dict()} ; longueur médiane du nom {int(d['nom'].str.len().median())} ; villes {d['ville'].nunique()} ; remplis {d.notna().sum().to_dict()}", flush=True)
    R.ecrire("sv", d, {"source": "listes officielles salvadoriennes du Portal de Transparencia : contribuables (DGII, 2019-2020), répertoire des entreprises (ONEC/BCR, 2016-2025), commerce extérieur (BCR, 2020-2024), associations (Gobernación, 2024), CONAMYPE (2024)", "licence": LIC, "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
        "note": "pas le registre du commerce (CNR, recherche sans liste publique) ; sources sans numéro : numéro calculé d'après le nom ; « actif » = solvabilité statistique demandée en 2024 ou après, sinon statut inconnu"})

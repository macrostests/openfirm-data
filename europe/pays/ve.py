"""Venezuela : le registre du commerce (SAREN) n'a pas de consultation ouverte et le fisc (SENIAT) refuse la lecture automatique.
Base PARTIELLE tirée de listes officielles publiées :
 - SAPI, Boletín de la Propiedad Industrial : sociétés du Venezuela qui ont demandé ou obtenu une marque (nom, adresse, date de la demande) ;
 - CONATEL : entreprises habilitées en télécommunications (nom, RIF) ;
 - SUDEASEG : personnes morales de l'activité d'assurance ; SUDEBAN : établissements et prestataires du secteur bancaire.
Ni particulier, ni dirigeant, ni mandataire, ni téléphone."""
import hashlib, io, json, re, subprocess, unicodedata, urllib.parse

LIC = "licence non précisée (publication officielle)"
S_SAPI = "SAPI, Boletín de la Propiedad Industrial (Venezuela)"
S_CON = "CONATEL, empresas habilitadas (Venezuela)"
S_SEG = "SUDEASEG, sujetos regulados (Venezuela)"
S_BAN = "SUDEBAN, instituciones del sector bancario (Venezuela)"
MOIS = {m: i + 1 for i, m in enumerate("enero febrero marzo abril mayo junio julio agosto septiembre octubre noviembre diciembre".split())}
RIF = re.compile(r"\b([JG])\s?[-–.]?\s?(\d{8})\s?[-–.]?\s?(\d)\b")
FORMES = [(r"C\.? ?A\.?|COMPA[NÑ][IÍ]A AN[OÓ]NIMA", "C.A."), (r"S\.? ?R\.? ?L\.?|SOCIEDAD DE RESPONSABILIDAD LIMITADA", "S.R.L."), (r"R\.? ?L\.?|R\.? ?S\.?", "Cooperativa"), (r"S\.? ?A\.? ?C\.? ?A\.?", "S.A.C.A."),
          (r"S\.? ?A\.?|SOCIEDAD AN[OÓ]NIMA", "S.A."), (r"A\.? ?C\.?", "Asociación civil"), (r"S\.? ?C\.?", "Sociedad civil"), (r"F\.? ?P\.?", "Firma personal")]
FIN = re.compile(r"(?i)(?:^|[\s,.(])(?:C\.? ?A|S\.? ?A|S\.? ?R\.? ?L|S\.? ?A\.? ?C\.? ?A|R\.? ?L|R\.? ?S|A\.? ?C|S\.? ?C|S\.? ?A\.? ?S|C\.? ?POR ?A|COMPA[NÑ][IÍ]A AN[OÓ]NIMA|SOCIEDAD AN[OÓ]NIMA|C\.? ?R\.? ?L)\.?\)?\s*$")
MOT = re.compile(r"(?i)\b(?:C\. ?A\.|S\. ?A\.|S\. ?R\. ?L\.|COMPA[NÑ][IÍ]A|INVERSIONES|CORPORACI[OÓ]N|INDUSTRIAS?|DISTRIBUIDORA|LABORATORIOS?|GRUPO|COMERCIALIZADORA|COMERCIAL|CONSTRUCTORA|IMPORTADORA|REPRESENTACIONES|FUNDACI[OÓ]N|ASOCIACI[OÓ]N|COOPERATIVA|UNIVERSIDAD|INSTITUTO|SERVICIOS|EMPRESAS?|BANCO|CLUB|C[AÁ]MARA|FEDERACI[OÓ]N|SOCIEDAD|ALIMENTOS|PRODUCTOS|AGROPECUARIA|INMOBILIARIA|CENTRO|CL[IÍ]NICA|HOTEL|RESTAURANTE?|PANADER[IÍ]A|FARMACIA|TIENDAS?|ESCUELA|COLEGIO|CONSORCIO|MINISTERIO|GOBERNACI[OÓ]N|ALCALD[IÍ]A|SEGUROS|MULTISERVICIOS|SUMINISTROS|SOLUCIONES|TECNOLOG[IÍ]AS?|COMUNICACIONES|TRANSPORTE|PRODUCCIONES|F[AÁ]BRICA|MANUFACTURAS|CONFECCIONES|EDITORIAL|TEXTILES?|HOLDING|GROUP|LTD|INC|LLC|CORP)\b")
VILLES = ["Caracas", "Maracaibo", "Valencia", "Barquisimeto", "Maracay", "Ciudad Guayana", "Puerto Ordaz", "San Félix", "Barcelona", "Maturín", "Puerto La Cruz", "Petare", "Turmero", "Ciudad Bolívar", "Mérida", "San Cristóbal", "Cumaná", "Baruta", "Cabimas", "Coro", "Los Teques", "Guatire", "Guarenas", "Punto Fijo", "Porlamar",
          "Acarigua", "Araure", "Guanare", "Barinas", "San Fernando de Apure", "Valera", "Trujillo", "San Felipe", "Yaritagua", "Cagua", "La Victoria", "Villa de Cura", "Charallave", "Cúa", "Ocumare del Tuy", "Santa Teresa del Tuy", "Guacara", "San Joaquín", "San Diego", "Naguanagua", "Puerto Cabello", "Morón", "Tinaquillo", "San Carlos",
          "San Juan de los Morros", "Calabozo", "Valle de la Pascua", "Zaraza", "El Tigre", "Anaco", "Lechería", "Cantaura", "Carúpano", "Ciudad Ojeda", "Machiques", "Santa Bárbara del Zulia", "El Vigía", "Ejido", "Tovar", "San Antonio del Táchira", "Ureña", "Rubio", "Táriba", "La Grita", "La Guaira", "Maiquetía", "Catia La Mar", "Carrizal",
          "San Antonio de los Altos", "Carora", "Quíbor", "El Tocuyo", "Cabudare", "Pampatar", "La Asunción", "Juan Griego", "Upata", "Tucupita", "Puerto Ayacucho", "Higuerote", "Caucagua", "Palo Negro", "Mariara", "Los Guayos", "Boconó", "Socopó", "Nirgua", "Chivacoa", "Altagracia de Orituco"]
ETATS = ["Amazonas", "Anzoátegui", "Apure", "Aragua", "Barinas", "Bolívar", "Carabobo", "Cojedes", "Delta Amacuro", "Falcón", "Guárico", "Lara", "Mérida", "Miranda", "Monagas", "Nueva Esparta", "Portuguesa", "Sucre", "Táchira", "Trujillo", "Vargas", "La Guaira", "Yaracuy", "Zulia"]
nu = lambda s: unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper()
propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" ,;:-_*\"'“”")


def cle(n):
    n = re.sub(r"\bCOMPANIA ANONIMA\b", "CA", nu(n)); n = re.sub(r"\bSOCIEDAD ANONIMA\b", "SA", n)
    n = re.sub(r"\([^)]*\)", " ", n); return re.sub(r"[^A-Z0-9]", "", n)


def forme(n):
    for r, f in FORMES:
        if re.search(r"(?i)(?:^|[\s,.])(?:%s)\s*$" % r, n):
            return f


def lieu(a):
    x = " " + re.sub(r"[^A-Z0-9]+", " ", nu(a)) + " "; e = v = None; i = -1
    for q in ETATS:
        m = re.search(r" (?:ESTADO|EDO|ESTADO DE) " + nu(q) + " ", x); e = q if m else e
    y = re.sub(r" (?:ESTADO|EDO|MUNICIPIO|AVENIDA|AV|CALLE|URB|URBANIZACION|SECTOR|EDIFICIO|EDIF|CARRETERA|AUTOPISTA|PARROQUIA|ESQUINA|QUINTA|QTA|TORRE)(?: DE)? \w+(?= )", " ", x)
    for q in VILLES:
        k = y.rfind(" " + nu(q) + " "); i, v = (k, q) if k > i else (i, v)
    if v is None and " DISTRITO CAPITAL " in x:
        v = "Caracas"
    return v, "Distrito Capital" if " DISTRITO CAPITAL " in x or (v == "Caracas" and not e) else e


def texte(b):
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt", shell=True)
    return open("/tmp/g.txt", encoding="utf8", errors="replace").read()


def lit_bulletin(t):
    """Deux présentations : avis détaillés (« SOLICITADA POR … Domicilio … País ») et tableaux (numéro, classe, marque, titulaire, mandataire)."""
    A, B = [], []; n = nv = 0
    for bloc in re.split(r"_{20,}", t.replace("\f", "\n")):
        x = re.sub(r"\s+", " ", bloc)
        for m in re.finditer(r"SOLICITAD[AO] POR: ?(.{2,220}?) ?Domicilio: ?(.{0,400}?) ?Pa[ií]s: ?([A-ZÁÉÍÓÚÑa-záéíóúñ]+)", x):
            n += 1; nom, ad, pays = m.groups()
            if not re.match(r"(?i)venezuela", pays):
                continue
            nv += 1; av = x[:m.start()]; d = None
            i = list(re.finditer(r"(?i)Insc\. ?([\d-]{5,14}) del (\d{1,2}) de (\w+) de (\d{4})", av))
            if i and i[-1].group(3).lower() in MOIS:
                d = f"{i[-1].group(4)}-{MOIS[i[-1].group(3).lower()]:02d}-{int(i[-1].group(2)):02d}"
            A.append((propre(nom), propre(ad), d, i[-1].group(1) if i else None))
    L = [l for l in t.replace("\f", "\n").splitlines() if l.strip()]
    num = re.compile(r"^\s*(?:19|20)?\d{2}-?\d{4,6}\s")
    for k, l in enumerate(L):
        if not num.match(l):
            continue
        S = [(q.start(), q.group(0)) for q in re.finditer(r"\S+(?: \S+)*", l)]
        if len(S) < 4:
            continue
        for p, s in S[3:4]:   # titulaire : quatrième colonne, nom entier sur la ligne, rien au-dessus ni au-dessous dans la colonne
            vide = lambda j: not (0 <= j < len(L)) or num.match(L[j]) or not L[j][max(0, p - 1):p + len(s)].strip()
            if re.search(r"(?:^|[\s,.])C\.? ?A\.?$", s) and len(s) > 7 and vide(k - 1) and vide(k + 1):
                B.append(propre(s))
    return A, B, n, nv


def flux(t):   # données de la page (Next.js) remises bout à bout
    return "".join(json.loads('"' + q + '"') for q in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))


def listes(s, c):
    d = json.JSONDecoder()
    for m in re.finditer(r'"%s":(?=\[)' % c, s):
        try:
            yield d.raw_decode(s, m.end())[0]
        except ValueError:
            pass


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k)
        return b if c == 200 else b""
    except R.Refus as x:
        print(f"[ve] refus : {x}", flush=True)
    except Exception as x:
        print(f"[ve] {u[-70:]} : {type(x).__name__} {str(x)[:100]}", flush=True)
    return b""


def assurances(R, P):
    L = []; s = flux(lire(R, P, "https://www.sudeaseg.gob.ve/sujetos-regulados").decode("utf-8", "replace")); cat = {}
    for k in ("juridicas", "especiales"):
        for l in listes(s, k):
            cat.update({c["id"]: c["titulo"] for c in l})
    J = [x for l in listes(s, "registros") for x in l if x.get("categoriaId") in cat]
    print("[ve] SUDEASEG", len(J), R.pd.Series([R.masque(x.get("identificacion")) for x in J]).value_counts().head(6).to_dict(), R.pd.Series([str(x.get("estado")) for x in J]).value_counts().to_dict(), flush=True)
    for x in J:
        m = re.fullmatch(r"([JG])\D{0,3}(\d{7,8})\D?(\d)", str(x.get("identificacion") or "").strip()); nom = propre(x.get("nombre"))
        rif = m.group(1) + m.group(2).zfill(8) + m.group(3) if m else None
        L.append({"nom": nom, "rif": rif, "statut": "actif" if re.match("(?i)activ", str(x.get("estado"))) else "autre", "act": "Seguros: " + cat[x["categoriaId"]], "source": S_SEG})
    s = flux(lire(R, P, "https://www.sudeaseg.gob.ve/otros-registros").decode("utf-8", "replace"))
    J = [x for l in listes(s, "registros") for x in l]
    print("[ve] SUDEASEG autres", len(J), {c: R.pd.Series(["RIF société" if re.match("[JG]", str(x.get("rif"))) else R.masque(x.get("rif"))[:12] for x in J if x.get("categoriaId") == c]).value_counts().head(4).to_dict() for c in {x.get("categoriaId") for x in J}},
          sorted({k for x in J for k in x}), "constitution", R.pd.Series([R.masque(x.get("fechaConstitucion")) for x in J if x.get("fechaConstitucion")]).value_counts().head(3).to_dict(), flush=True)
    for x in J:
        m = re.fullmatch(r"([JG])\D{0,3}(\d{7,8})\D?(\d)", str(x.get("rif") or "").strip()); nom = propre(x.get("nombre") or x.get("compania"))
        if m and nom and "xtranjer" not in str(x.get("categoriaId")) and not x.get("apellido", "").strip("$undefined "):
            L.append({"nom": nom, "rif": m.group(1) + m.group(2).zfill(8) + m.group(3), "statut": "actif", "act": "Seguros: " + str(x.get("categoriaId")).replace("-", " "), "source": S_SEG})
    return L


def banques(R, P):
    L = []
    for sl, a in (("casas-de-cambio", "Casas de cambio"), ("sociedades-de-garantia", "Sociedades de garantía"), ("sociedades-de-capitalizacion", "Sociedades de capitalización"), ("instituciones-de-tecnologia-financiera-del-sector-bamcario", "Tecnología financiera"),
                  ("registro-proveedores-puntos-de-venta", "Proveedores de puntos de venta"), ("entidad-en-proceso-de-liquidacion", "Entidades en liquidación"), ("bancario", "Bancos"), ("operadores-cambiarios-fronterizos", "Operadores cambiarios fronterizos")):
        t = lire(R, P, f"https://sudeban.gob.ve/index.php/{sl}/").decode("utf-8", "replace"); n = 0
        import html as H
        for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", t):
            c = [propre(H.unescape(re.sub(r"<[^>]+>", " ", q))) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)]
            for q in c:
                if 5 < len(q) < 120 and (FIN.search(q) or re.match(r"(?i)(?:banco|sociedad|sogar\w*|bancamiga|fondo) ", q)) and not re.search(r"(?i)direcci|avenida|\bav\b|tel[eé]f", q):
                    m = RIF.search(" ".join(c)); L.append({"nom": q, "rif": "".join(m.groups()) if m else None, "statut": "autre" if "liquid" in sl else "actif", "act": "Sector bancario: " + a, "source": S_BAN}); n += 1
                    break
        print("[ve] SUDEBAN", sl, n, flush=True)
    return L


def telecoms(R, P):
    subprocess.run(["python3", "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    U = []; L = []
    for q in ("PARA-LA-WEB", "Operadores-EERT"):
        b = lire(R, P, f"https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search={q}&_fields=source_url")
        U += [x["source_url"] for x in json.loads(b or b"[]") if x["source_url"].endswith(".pdf")]
    U = sorted(dict.fromkeys(U), reverse=True); rec = {"2026"}; vus = set()
    for u in U:
        b = lire(R, P, u)
        if b[:4] != b"%PDF":
            continue
        s = re.sub(r"[\d-]{4,}|PARA-LA-WEB|CONATEL|Operadores|\.pdf", "-", u.rsplit("/", 1)[1]); s = re.sub(r"[-_]+", " ", s).strip().capitalize(); an = re.search(r"/uploads/(\d{4})/", u).group(1); n = 0; k0 = len(vus)
        s = {"Eert": "Establecimiento y explotacion de red de telecomunicaciones"}.get(s, s)
        with pdfplumber.open(io.BytesIO(b)) as p:
            for g in p.pages:
                for t in g.extract_tables():
                    for r in t:
                        r = [propre(c) for c in r]; j = next((i for i, c in enumerate(r) if RIF.fullmatch(re.sub(r"\s", "", c))), None)
                        if j:
                            nom = next((c for c in r[:j][::-1] if len(c) > 3 and re.search("[A-Za-z]{3}", c)), "")
                            if nom:
                                m = RIF.fullmatch(re.sub(r"\s", "", r[j])); vus.add(m.group(0)); L.append({"nom": nom, "rif": "".join(m.groups()), "statut": "actif" if an in rec else "autre", "act": "Telecomunicaciones: " + s, "source": S_CON}); n += 1
                g.close()
        print("[ve] CONATEL", an, s, "lignes", n, "sociétés nouvelles", len(vus) - k0, flush=True)
    return L


def marques(R, P, pas=1):
    U = []
    for p in ("historico-boletines-sapi", "concedidas"):
        t = lire(R, P, f"https://sapi.gob.ve/{p}/").decode("utf-8", "replace")
        U += [urllib.parse.urljoin("https://sapi.gob.ve/", q) for q in re.findall(r'''["'(=]((?:https?:)?[^"'()\s<>]{4,300}\.pdf)\b''', t) if "sapi.gob.ve" in q or q.startswith("/")]
    U = [u for u in dict.fromkeys(U) if not re.search(r"(?i)aviso|guia|portada", u)]; print("[ve] SAPI bulletins", len(U), flush=True); A, B = [], []; manq = 0
    for i, u in enumerate(U[::pas]):
        b = lire(R, P, urllib.parse.quote(u, safe=":/%?=&").replace("http://", "https://"), timeout=600)
        if b[:4] != b"%PDF":
            manq += 1; print("[ve] SAPI illisible", u.rsplit("/", 1)[1][:60], len(b), flush=True)
            if "sapi.gob.ve" in P.morts:
                break
            continue
        t = texte(b); a, c, n, nv = lit_bulletin(t); A += a; B += c
        print("[ve] SAPI", u.rsplit("/", 1)[1][:60], "pages", t.count("\f"), "car.", len(t), "avis", n, "du Venezuela", nv, "en tableau", len(c), flush=True)
    print("[ve] SAPI manquants", manq, "sur", len(U[::pas]), flush=True)
    return A, B


def assemble(R, pas=1):
    pd = R.pd; P = R.Poli(); T = telecoms(R, P) + assurances(R, P) + banques(R, P); A, B = marques(R, P, pas); G = {}; ecart = 0
    for x in T:   # les listes avec RIF d'abord
        if len(cle(x["nom"])) < 4:
            continue
        k = x["rif"] or cle(x["nom"]); g = G.setdefault(k, {**x, "acts": []}); x["act"] in g["acts"] or g["acts"].append(x["act"])
        g["statut"] = "actif" if "actif" in (x["statut"], g["statut"]) else "autre"
    noms = {cle(g["nom"]): k for k, g in G.items()}
    for k in [k for k, g in G.items() if not g["rif"] and noms.get(cle(g["nom"])) not in (None, k)]:
        g = G.pop(k); G[noms[cle(g["nom"])]]["acts"] += g["acts"]
    for nom, ad, d, ins in A + [(n, "", None, None) for n in B]:
        if len(cle(nom)) < 5 or len(nom) > 160 or not (FIN.search(nom) or MOT.search(nom)) or re.search(r"(?i)\bF\.? ?P\.?$|firma personal|c[eé]dula|\bdomicilio\b|solicitada|tramitante|:|\d{5}", nom):
            ecart += 1; continue
        c = cle(nom); k = noms.get(c, c); g = G.setdefault(k, {"nom": nom, "rif": None, "statut": "autre", "source": S_SAPI, "acts": []}); noms.setdefault(c, k)
        if ad and len(ad) > len(g.get("ad", "")):
            g["ad"] = ad
        if d and d < g.get("d", "9"):
            g["d"] = d
        if ins:
            g.setdefault("ins", set()).add(ins)
    L = []
    for g in G.values():
        n = g["rif"] or "NOM-" + hashlib.sha1(cle(g["nom"]).encode()).hexdigest()[:14]; v, e = lieu(g.get("ad", ""))
        L.append({"id": "ve:" + n, "pays": "ve", "numero": n, "nom": g["nom"], "forme_brute": forme(g["nom"]), "statut": g["statut"], "date_debut": None, "date_fin": None, "code_postal": None, "ville": v, "activite_brute": g["acts"][0] if g["acts"] else None, "source": g["source"], "licence": LIC, "individuelle": False,
                  "x_adresse": g.get("ad") or None, "x_region": e, "x_activites": " ; ".join(g["acts"]) or None, "x_premiere_marque": g.get("d"), "x_marques": str(len(g["ins"])) if g.get("ins") else None})
    df = pd.DataFrame(L).drop_duplicates("numero")
    print("[ve] écartés (particuliers ou nom douteux)", ecart, "; sociétés", len(df), df["source"].value_counts().to_dict(), "RIF", int(df["numero"].str.match(r"[JG]\d{9}$").sum()), "; remplis", df.notna().mean().round(2).to_dict(), flush=True)
    print("[ve] formes", df["forme_brute"].value_counts(dropna=False).to_dict(), "villes", df["ville"].value_counts().head(8).to_dict(), "longueur du nom", df["nom"].str.len().describe().round(0).to_dict(), "sans forme finale", int((~df["nom"].str.contains(FIN)).sum()), flush=True)
    x = df["nom"].map(lambda n: re.sub(r"[^A-Z]", "", nu(n))[:18]); print("[ve] débuts de nom partagés", int(x.duplicated().sum()), "; nom avec deux-points", int(df["nom"].str.contains(":").sum()), "; avec chiffres longs", int(df["nom"].str.contains(r"\d{5}").sum()), flush=True)
    return df


def sonde(R):
    P = R.Poli()
    for n in ("Boletin_536", "Boletin_527", "Boletin_518-1"):
        t = lire(R, P, "https://sapi.gob.ve/historico-boletines-sapi/").decode("utf-8", "replace") if n == "Boletin_536" else t
        u = next(q for q in re.findall(r'https?:[^"\s<>]+\.pdf', t) if n in q).replace("http://", "https://")
        c, e, b = P.lire(u, timeout=600); print("[ve]", n, c, len(b), e.get("Content-Type"), flush=True)
        if b[:4] != b"%PDF":
            continue
        x = texte(b); l = [re.sub(r"\s{2,}", " | ", q.strip()) for q in x.splitlines() if q.strip()]
        print("   ", {k: len(re.findall(k, x)) for k in (r"C\. ?A\.", "(?i)venezuela", "(?i)domicilio", "(?i)solicitad[ao] por", "(?i)titular", r"\(73\)", "(?i)pa[ií]s:")}, "étiquettes", {k: int(v) for k, v in R.pd.Series(re.findall(r"([A-ZÁÉÍÓÚÑa-záéíóúñ]{3,14}(?: [A-Za-zéóí]{2,12}){0,2}) ?:", x)).value_counts().head(25).items() if v > 60}, flush=True)
        for q in (0.15, 0.3, 0.5, 0.7, 0.85):
            k = int(len(l) * q); print("    ", q, [R.masque(y) for y in l[k:k + 14]], flush=True)


def recolte(R):
    df = assemble(R)
    if len(df) < 5000:
        raise RuntimeError(f"ve : {len(df)} sociétés seulement, lecture jugée incomplète")
    R.ecrire("ve", R.avec_ancienne("ve", df), {"source": "SAPI, CONATEL, SUDEASEG, SUDEBAN (Venezuela)", "licence": LIC, "lu_le": __import__("time").strftime("%Y-%m-%d"), "partiel": True,
             "note": "listes officielles : titulaires et demandeurs de marques, télécommunications, assurances, banques ; le registre du commerce n'est pas ouvert ; statut inconnu pour les sociétés connues par leurs seules marques"})

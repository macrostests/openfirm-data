"""Bolivie : le registre (SEPREC) refuse l'accès automatique. Base partielle réunie à partir de listes officielles publiées : fournisseurs de l'État,
opérateurs du commerce extérieur, licences financières et de télécommunications, annexes nominatives du fisc. Les annexes par numéro fiscal du fisc n'ont pas de noms."""
import re, html, json, hashlib, collections, unicodedata, urllib.parse, urllib.request


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[bo] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[bo] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[bo] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    """Texte d'un PDF, page par page (mise en page gardée ligne à ligne)."""
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return [p.get_text("text", sort=True) for p in pymupdf.open(stream=b, filetype="pdf")]


def motif_robots(R, urls):
    """Pourquoi robots.txt bloque : code ou erreur de la demande faite par R.permis (aucune demande en plus)."""
    vrai = urllib.request.urlopen
    def note(q, *a, **k):
        u = q.full_url if hasattr(q, "full_url") else q
        try:
            r = vrai(q, *a, **k); print("   robots", r.status, u, flush=True); return r
        except Exception as x:
            print("   robots", type(x).__name__, str(x)[:120], u, flush=True); raise
    urllib.request.urlopen = note
    try:
        for u in urls:
            print("  ", R.permis(u), u[:110], flush=True)
    finally:
        urllib.request.urlopen = vrai


U_SIN, U_ATT, U_ASFI, U_ADU = "https://www.impuestos.gob.bo/wp-content/uploads/", "https://www.att.gob.bo/", "https://www.asfi.gob.bo/", "https://www.aduana.gob.bo/"
PAGES = [("Autoridad de Regulación y Fiscalización de Telecomunicaciones y Transportes (ATT)", U_ATT + "index.php/es/node/989"), ("Autoridad de Supervisión del Sistema Financiero (ASFI)", U_ASFI + "la/empresas-supervisadas"),
         ("Autoridad de Supervisión del Sistema Financiero (ASFI)", U_ASFI + "la/entidades-intermediacion-financiera-licencia-funcionamiento"), ("Autoridad de Supervisión del Sistema Financiero (ASFI)", U_ASFI + "pb/registro-firmas-auditoria-externa-autorizadas"),
         ("Autoridad de Supervisión del Sistema Financiero (ASFI)", U_ASFI + "proveedores"), ("Servicio de Impuestos Nacionales (SIN)", "https://www.impuestos.gob.bo/index.php/proveedores/"), ("Depósitos Aduaneros Bolivianos (DAB)", "https://www.dab.gob.bo/index.php/n-mina-de-proveedores"),
         ("Aduana Nacional de Bolivia", U_ADU + "OPE_listaprios"), ("Ministerio de Obras Públicas", "https://www.oopp.gob.bo/contrataciones-consultores-proveedores-y-pac/")]
DOCS = [("Banco Central de Bolivia (BCB)", f"https://www.bcb.gob.bo/webdocs/contrataciones/rptProveedoresBCB_{n}.pdf") for n in (32, 30, 29)] + [
    ("Defensoría del Pueblo", "http://web.defensoria.gob.bo/uploads/files/lista-de-proveedores-2024.pdf"), ("Instituto Nacional de Estadística (INE)", "https://www.ine.gob.bo/index.php/descarga/214/informacion-administrativa/61877/nomina-de-proveedores.pdf"),
    ("Ministerio de Relaciones Exteriores", "https://cancilleria.gob.bo/mre/wp-content/uploads/2026/08/LISTA-DE-PROVEEDORES-2026.pdf"), ("Aduana Nacional de Bolivia", U_ADU + "sites/default/files/oea/pdfOEA/EMPRESAS%20CERTIFICADAS%20OEA%20AL%2028-04-2026.pdf"),
    ("Autoridad de Regulación y Fiscalización de Telecomunicaciones y Transportes (ATT)", U_ATT + "sites/default/files/archivos_listados_pdf/2021-07-26/OPERADORES%20DE%20SERVICIOS%20PUBLICOS%20DE%20TELECOMUNICACIONES.pdf"),
    ("Servicio de Impuestos Nacionales (SIN)", U_SIN + "2025/11/ANEXO.pdf"), ("Servicio de Impuestos Nacionales (SIN)", U_SIN + "2025/10/RND10-0009-06.pdf")]
NOM = r"(?i)raz[oó]n social|^nombre(?!s y ap|.*(represent|apod|legal))|prove+dor|^empresas?\b|nombre de la empresa|entidad|denominaci|^operador|^firma|instituci"
TITRES = r"(?i)^(n[°ºo]?\.?|nro\.?|#|nit\b.*|tel[eé].*|direc.*|ciudad|departamento|rubro.*|objeto.*|tipo.*|modalidad.*|representante.*|categor.*|unidad administrativa|celular|correo.*|email|fax|sigla.*|estado.*|descripci.*|nombres y apellidos.*|raz[oó]n social|sigla)$"
SOC = re.compile(r"(?i)\bS\.? ?A\.?(?: ?M\.?)?(?: |$|\W)|\bS\.? ?R\.? ?L\b|\bLTDA\b|LIMITADA|\bS\.? ?C\.? ?S\b|SOCIEDAD|COOPERATIVA|\bR\.? ?L\.?$|ASOCIACI|FUNDACI|BANCO\b|SEGUROS|CORPORACI|COMPAÑ|\b(CIA|INC|LLC|CORP|GMBH|EIRL|E\.?M\.?A)\b|SUCURSAL|CONSORCIO|UNIVERSIDAD|C[AÁ]MARA|FONDO|MUTUAL")
COM = re.compile(r"(?i)UNIPERSONAL|EMPRESA|COMERCIAL|IMPORT|CONSTRUCTOR|CONSTRUCCI|HOTEL|IMPRENTA|SERVICIO|INDUSTRIA|LIBRER|CONSULTOR|TALLER|SEGURIDAD|LIMPIEZA|TECNOLOG|SOLUCION|SISTEMAS|TRANSPORT|DISTRIBUI|EDITORIAL|GR[AÁ]FIC|FERRETER|MUEBLE|AGENCIA|TURISMO|RADIO\b|TELEVISI|CANAL\b|RESTAURANT|CATERING|SUPERMERC|FARMACIA|LABORATORIO|CL[IÍ]NICA|CENTRO|GRUPO|GROUP|ESTACI[OÓ]N|MULTISERV|ELECTR|COMPUT|SERVICE|PUBLICIDAD|PRODUC|INGENIER|MOTOR|AUTOM|AUTOP|TEXTIL|CONFECC|IMPRES|REPUEST|MADERER|CASA\b|TIENDA|STORE|DIARIO|PERI[OÓ]DIC|TELECOM|\bNET|TEC\b|CABLE|FLORER|LAVANDER|CARPINTER|PAPELER|EXTINTOR|COURIER|LOGISTIC|CONSULT|SOFT|COPIADORA")
FORMES = [(r"S\.? ?R\.? ?L\b|\bLTDA\b|RESPONSABILIDAD LIMITADA", "Sociedad de Responsabilidad Limitada"), (r"\bS\.? ?A\.? ?M\b", "Sociedad Anónima Mixta"), (r"\bS\.? ?A\b\.?|SOCIEDAD AN[OÓ]NIMA", "Sociedad Anónima"), (r"COOPERATIVA|\bR\. ?L\b", "Cooperativa"), (r"UNIPERSONAL", "Empresa Unipersonal"), (r"ASOCIACI", "Asociación"), (r"FUNDACI", "Fundación")]


def net(v):
    v = html.unescape(re.sub(r"<[^>]+>", " ", str(v or ""))); return re.sub(r"\s+", " ", unicodedata.normalize("NFC", v)).strip(" -–.,;*\"'")


def cle(v):
    v = unicodedata.normalize("NFD", v.upper()); return re.sub(r"[^A-Z0-9]", "", "".join(c for c in v if not unicodedata.combining(c)))


def tableaux_pdf(b):
    import pymupdf
    return [t.extract() for p in pymupdf.open(stream=b, filetype="pdf") for t in p.find_tables().tables]


def tableaux_html(s):
    return [[[net(c) for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)] for t in re.findall(r"(?is)<table[^>]*>(.*?)</table>", s)]


def lignes(tabs):
    """Nom, NIT, ville, activité d'après l'en-tête ; l'en-tête reste valable d'une page à l'autre pour la même largeur."""
    M, out = {}, []
    for t in tabs:
        for r in t:
            r = [net(c) for c in r]; w = len(r)
            i = next((k for k, c in enumerate(r) if re.search(NOM, c) and len(c) < 60 and not re.search(r"\d{4}", c) and not SOC.search(c)), None)
            if i is not None and all(len(c) < 60 and not re.search(r"\d{4}", c) for c in r) and any(k != i and re.search(TITRES, c) for k, c in enumerate(r)):
                g = lambda x: next((k for k, c in enumerate(r) if k != i and re.search(x, c)), None)
                M[w] = (i, g(r"(?i)\bNIT\b|IDENTIFICACI"), g(r"(?i)^(ciudad|departamento|localidad)"), g(r"(?i)^(rubro|tipo de (servicio|operador|entidad)|categor)")); continue
            if w in M and M[w][0] < w and r[M[w][0]]:
                out.append(tuple(r[k] if k is not None else "" for k in M[w]))
    return out


def collecte(R, P):
    try:
        import pymupdf
    except ImportError:
        import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True)
    D, L = list(DOCS), []
    def ajoute(src, X, act=False):
        n = 0
        for nom, nit, v, a in X:
            nit = re.sub(r"\D", "", nit); nit = nit if re.fullmatch(r"\d{4,9}02\d", nit) else None   # finale 02x : personne morale ; les autres contiennent le numéro d'identité d'une personne
            if len(cle(nom)) < 4 or len(nom) > 140 or re.fullmatch(r"[\d\W]+", nom) or re.match(r"(?i)(sub)?total|n[oó]mina|listado?\b|fuente|gesti[oó]n", nom):
                continue
            if not (nit or SOC.search(nom) or COM.search(nom)):
                continue
            L.append((nit, nom, v if re.fullmatch(r"[^\W\d][^\d]{2,30}", v or "") else None, (a or "")[:120] or None, src, "actif" if act else "autre")); n += 1
        print("   lignes", len(X), "gardées", n, "NIT société", sum(bool(re.search(r"02\d$", re.sub(r"\D", "", x[1]))) for x in X), flush=True)
    for src, u in PAGES:
        c, b = lire(R, P, u)
        if c != 200:
            continue
        s = b.decode("utf-8", "replace"); l = sorted({urllib.parse.urljoin(u, html.unescape(a)).replace(" ", "%20") for a in re.findall(r'(?i)href=["\']([^"\'#]+)', s)})
        D += [(src, x) for x in l if x.lower().endswith(".pdf") and urllib.parse.urlsplit(x).netloc == urllib.parse.urlsplit(u).netloc and re.search(r"(?i)proveed|empresa|entidades f|listado|licencia|prio|emisor|firmas|n[oó]mina|imprentas", urllib.parse.unquote(x)) and not re.search(r"(?i)reglam|manual|requisit|formular|siglas|imprentas", urllib.parse.unquote(x))]
        if "auditoria" in u:
            ajoute(src, lignes(tableaux_html(s)), True)
    for src, u in dict((u, (s, u)) for s, u in D).values():
        c, b = lire(R, P, u)
        if c != 200 or b[:4] != b"%PDF":
            continue
        try:
            TB = tableaux_pdf(b); X = lignes(TB)
            if src.startswith("Autoridad de Supervisión") and "PROVEED" not in u.upper():   # tableaux par département : toute cellule qui est une raison sociale
                X = [(n, "", "", "") for n in dict.fromkeys(net(c) for t in TB for r in t for c in r) if SOC.search(n) and 6 < len(n) < 110 and not re.search(r"(?i)supervisad|licencia|entidades|empresas de|oficina|total|asfi|\d{4}", n)]
            if len(X) < 5:   # liste sans cadre : « n° NIT nom »
                t = "\n".join(pdf(b)); X = [(m[2], m[1], "", "") for m in re.finditer(r"(?m)^\s*(?:\d{1,4}\s+)?(\d{6,12})\s+([^\W\d].{4,110}?)(?:\s{4,}\S.*)?$", t)]
            ajoute(src, X, src.startswith("Autoridad de Supervisión") and not re.search("(?i)proveedor|proceso", u))
        except Exception as x:
            print("   ", type(x).__name__, str(x)[:90], flush=True)
    for src, u in (("Ministerio de Educación", "https://www.minedu.gob.bo/index.php?option=com_content&view=article&id=3623&Itemid=1154"), ("Ministerio de Trabajo", "https://mintrabajo.gob.bo/index.php/proveedores/")):
        c, b = lire(R, P, u)
        if c == 200:
            T = tableaux_html(b.decode("utf-8", "replace")); print("   tableaux", len(T), "en-têtes", [[x[:25] for x in t[0]] for t in T[:3] if t and not re.search(r"\d{5}", " ".join(t[0]))]); ajoute(src, lignes(T))
    X, prec, vide = [], None, 0
    for p in range(0, 200):
        c, b = lire(R, P, U_ADU + f"lista-de-proveedores?page={p}"); y = lignes(tableaux_html(b.decode("utf-8", "replace"))) if c == 200 else []
        vide = 0 if y and y != prec else vide + 1
        if vide == 3:
            break
        if not vide:
            X += y; prec = y
    print("[bo] douane, pages", p); ajoute("Aduana Nacional de Bolivia", X)
    parnom, S = {}, {}
    for nit, nom, *_ in L:
        if nit:
            parnom.setdefault(cle(nom), nit)
    for nit, nom, v, a, src, st in L:
        k = nit or parnom.get(cle(nom)) or "n-" + hashlib.sha1(cle(nom).encode()).hexdigest()[:12]
        o = S.setdefault(k, dict(numero=k, nom=nom, ville=None, activite_brute=None, source=src, statut=st))
        o["ville"] = o["ville"] or v; o["activite_brute"] = o["activite_brute"] or a
        if st == "actif":
            o["statut"] = st
    d = R.pd.DataFrame(list(S.values())); d["id"] = "bo:" + d["numero"]; d["pays"] = "bo"; d["licence"] = "licence non précisée (publication officielle)"
    d["forme_brute"] = d["nom"].map(lambda n: next((f for r, f in FORMES if re.search(r, n.upper())), None))
    d["individuelle"] = [bool(k.startswith("n-") and not SOC.search(n)) for k, n in zip(d["numero"], d["nom"])]
    print("[bo] total", len(d), "avec NIT", int((~d["numero"].str.startswith("n-")).sum()), "individuelles", int(d["individuelle"].sum()), "formes", d["forme_brute"].value_counts().to_dict(), "sources", d["source"].value_counts().to_dict(), "statuts", d["statut"].value_counts().to_dict(), "longueur des noms", d["nom"].str.len().describe().round().to_dict(), "villes", int(d["ville"].notna().sum()), "activités", int(d["activite_brute"].notna().sum()), "noms avec chiffres", int(d["nom"].str.contains(r"\d{4}").sum()), "sans espace", int((~d["nom"].str.contains(" ")).sum()), flush=True)
    return d


def sonde(R):
    motif_robots(R, ["https://www.aps.gob.bo/documentos/webdocs/x.pdf", "https://gestora.bo/archivos/", "https://www.sicoes.gob.bo/portal/index.php", "https://agetic.gob.bo/sites/default/files/x.pdf", "https://www.minsalud.gob.bo/", "https://www.probolivia.gob.bo/", "https://www.sidunea.aduana.gob.bo/", "https://www.bbv.com.bo/", "https://www.economiayfinanzas.gob.bo/nomina-proveedores", "https://portal.aduana.gob.bo/infosuma/operadores.php", "https://www.gacetadecomercio.gob.bo/"])
    collecte(R, R.Poli())


def recolte(R):
    d = collecte(R, R.Poli())
    if len(d) < 1000:
        raise RuntimeError("bo : trop peu de lignes, rien n'est écrit")
    R.ecrire("bo", R.avec_ancienne("bo", d), {"source": "listes officielles boliviennes : fournisseurs de l'État (Aduana, BCB, SIN, ASFI, ATT, DAB, ministères), opérateurs du commerce extérieur, licences ASFI et ATT", "licence": "licence non précisée (publications officielles)", "lu_le": "2026-12-31", "partiel": True,
              "note": "le registre du commerce (SEPREC, environ 394 000 inscrits) refuse l'accès automatique ; statut inconnu sauf licences financières en vigueur ; numéro = NIT des personnes morales, sinon empreinte du nom"})

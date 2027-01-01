"""Uruguay : entreprises vues par l'État (RUT, dénomination), catalogue ouvert catalogodatos.gub.uy.
Registre des fournisseurs (RUPE) : dernier fichier de chaque année depuis 2018 ; achats publics (OCDS) 2002 à aujourd'hui ; organismes conventionnés de l'INAU.
PARTIEL : le registre du commerce (DGR) n'a pas de liste ouverte. Les particuliers (nom sans aucun mot de société) sont écartés, comme avant."""
import html, http.client, io, json, re, time, urllib.parse, zipfile

B = "https://catalogodatos.gub.uy"
M = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "se[pt]*iembre", "octubre", "noviembre", "diciembre"]
AUTRES = re.compile(r"(?i)\b(?:s\.?\s?a\.?\s?s|s\.?h|s\.?c|s\.?g|unipersonal|sociedad|cooperativa|coop|intendencia|liceo|escuela|colegio|club|comisi[oó]n|centro|instituto|iglesia|parroquia|federaci[oó]n|sindicato|ministerio|municipio|facultad|sucursal|uruguay|ltd|zona franca|s\s?a|s\s?r\s?l|ag|gmbh)\b\.?")
FORMES = ((r"(?i)asociaci[oó]n|\basoc\b", "Asociación"), (r"(?i)fundaci[oó]n", "Fundación"), (r"(?i)cooperativa|\bcoop\b", "Cooperativa"), (r"(?i)sociedad de hecho|\bs\.?h\.?\W*$", "Sociedad de hecho (SH)"),
          (r"(?i)\bs\.? ?a\.?\W*$|sociedad an[oó]nima", "Sociedad anónima (SA)"), (r"(?i)\bs\.? ?r\.? ?l\b|\bltda\b|limitada", "Sociedad de responsabilidad limitada (SRL)"), (r"(?i)\bs\.? ?a\.? ?s\b\.?\W*$|acciones simplificada", "Sociedad por acciones simplificada (SAS)"))


def texte(b):
    try:
        return b.decode("utf-8-sig")
    except UnicodeDecodeError:
        return b.decode("cp1252", "replace")


def lire(P, u, timeout=900):
    """le serveur coupe les gros fichiers : on redemande la suite (Range), douze essais au plus, jamais après un refus"""
    t = b""
    for n in range(12):
        try:
            c, e, b = P.lire(u, entetes={"Range": f"bytes={len(t)}-"} if t else None, timeout=timeout)
            return (200, e, t + b) if t and c == 206 else (c, e, b)
        except http.client.IncompleteRead as x:
            r = x.partial; suite = not t or len(t) > 0 and r[:4] != b"PK\x03\x04"   # sans reprise possible, le fichier repart du début
            t = t + r if suite else r
            print(f"[uy] lecture coupée, {len(t)} octets reçus, essai {n + 1}", flush=True)
        except (TimeoutError, ConnectionError) as x:
            print(f"[uy] lecture coupée ({type(x).__name__}), essai {n + 1}", flush=True)
        time.sleep(15)
    raise RuntimeError("uy : fichier coupé douze fois")


def fichiers(P, jeu):
    c, e, b = lire(P, f"{B}/dataset/{jeu}", timeout=90); t = b.decode("utf-8", "replace")
    if c != 200:
        print(f"[uy] {jeu} : code {c}", flush=True); return []
    return [urllib.parse.urljoin(B, html.unescape(x)) for x in dict.fromkeys(re.findall(r'href="([^"]+/download/[^"]+)"', t))]


def rupe(R, P):
    """dernier fichier lisible de chaque année : {rut: ligne}, le plus récent l'emporte"""
    import datetime
    an0 = datetime.date.today().year; T = []; der = None
    for an in range(2018, an0 + 1):
        F = []
        for jeu in ("acce-rupe-2018", ) if an == 2018 else (f"{p}registro-unico-de-proveedores-del-estado-rupe-{an}" for p in (("acce-", ) if an < 2023 else ("", ) if an == 2023 else ("arce-", ))):
            for u in fichiers(P, jeu):
                n = u.split("/")[-1].lower(); i = next((k + 1 for k, m in enumerate(M) if re.search(rf"rupe-{m}", n)), 0)
                if i and ".csv" in n:
                    F.append((i, u))
        for i, u in sorted(F)[-1:]:
            c, e, b = lire(P, u); t = texte(b)
            d = R.pd.read_csv(io.StringIO(t), sep=max(";,|\t", key=t[:2000].count), dtype=str, on_bad_lines="skip"); d.columns = [x.strip().lower() for x in d.columns]
            if c != 200 or not {"identificacion_prov", "denominacion_social_prov", "estado_prov"} <= set(d.columns) or len(d) < 20000:
                raise RuntimeError(f"uy : RUPE {an}-{i:02d} illisible (code {c}, {len(d)} lignes, colonnes {list(d.columns)[:8]})")
            d = d[d["pais_prov"].str.contains("uruguay", case=False, na=False)].copy(); d["mois"] = an * 100 + i; der = an * 100 + i; T.append(d)
            print(f"[uy] RUPE {an}-{i:02d} : {len(d)} fournisseurs uruguayens ; états {d['estado_prov'].value_counts().head(6).to_dict()}", flush=True)
    d = R.pd.concat(T, ignore_index=True); d["rut"] = d["identificacion_prov"].str.replace(r"\D", "", regex=True); d = d[d["rut"].str.len().eq(12) & d["denominacion_social_prov"].fillna("").str.strip().ne("")]
    return d.sort_values("mois", kind="stable").drop_duplicates("rut", keep="last"), der


def achats(R, P):
    """fournisseurs des marchés publics (OCDS, un fichier par an) : {rut: (nom, dernière année)}"""
    S = {}
    for u in sorted(fichiers(P, "arce-datos-historicos-de-compras"), key=lambda u: u.split("/")[-1]):
        m = re.search(r"ocds-(20\d\d)\.zip", u)
        if not m:
            continue
        c, e, b = lire(P, u)
        if c != 200 or b[:2] != b"PK":
            print(f"[uy] achats {m.group(1)} : code {c}, {len(b)} octets, non lu", flush=True); continue
        z = zipfile.ZipFile(io.BytesIO(b)); n = nv = 0
        for f in z.namelist():
            if not f.endswith(".json"):
                continue
            try:
                j = json.loads(z.read(f))
            except ValueError:
                print(f"[uy] achats : un mois illisible en {m.group(1)}", flush=True); continue
            for r in j.get("releases") or []:
                n += 1
                for p in [q for q in r.get("parties") or [] if "supplier" in (q.get("roles") or [])] + [q for a in r.get("awards") or [] for q in a.get("suppliers") or []]:
                    k = str(p.get("id") or "")
                    if re.fullmatch(r"R/\d{12}", k) and (p.get("name") or "").strip():
                        nv += k[2:] not in S; S[k[2:]] = (re.sub(r"\s+", " ", p["name"]).strip(), m.group(1))
        print(f"[uy] achats {m.group(1)} : {n} publications, {nv} RUT nouveaux, {len(S)} en tout", flush=True)
    return S


def inau(R, P):
    L = [u for u in fichiers(P, "inau-entidades") if re.search(r"(?i)entidades[^/]*\.csv$", u)]
    c, e, b = lire(P, L[-1]); d = R.pd.read_csv(io.StringIO(texte(b)), dtype=str, sep=max(";,", key=texte(b[:2000]).count), on_bad_lines="skip"); d.columns = [x.strip().upper() for x in d.columns]
    d["rut"] = d["RUT"].fillna("").str.replace(r"\D", "", regex=True); d = d[d["rut"].str.len().eq(12)].drop_duplicates("rut")
    print(f"[uy] INAU : {len(L)} fichiers, {len(d)} organismes avec RUT", flush=True)
    return d


def creations(R, P):
    """Empresa en el Día : entreprises créées au guichet unique (RUT, nom, type, parfois date), un fichier par mois et par département depuis 2017"""
    pd = R.pd; T = []; C = {}; rate = 0
    for u in fichiers(P, "agesic-creacion-de-empresas-a-traves-de-empresa-en-el-dia"):
        if not re.search(r"(?i)\.csv$", u):
            continue
        try:
            c, e, b = lire(P, u); t = texte(b); d = pd.read_csv(io.StringIO(t), sep=max(";,|\t", key=t[:1500].count), dtype=str, on_bad_lines="skip")
        except R.Refus:
            raise
        except Exception:
            rate += 1; continue
        k = {}
        for x in d.columns:
            n = str(x).strip().lower()
            q = "rut" if re.search(r"\brut\b", n) else "fecha" if "fecha" in n else "tipo" if "tipo" in n or "naturaleza" in n else "dep" if "depart" in n else "nom" if re.search(r"raz|nombre|denom", n) else None
            if q and q not in k:
                k[q] = x
        q = tuple(sorted(k)); C[q] = C.get(q, 0) + 1   # noms reconnus seulement : un fichier sans en-tête ne doit rien montrer
        if c != 200 or not {"rut", "nom"} <= set(k):
            rate += 1; continue
        T.append(pd.DataFrame({q: d[x] for q, x in k.items()}))
    print(f"[uy] créations : {len(T)} fichiers lus, {rate} non lus ; colonnes reconnues {C}", flush=True)
    d = pd.concat(T, ignore_index=True).reindex(columns=["rut", "nom", "tipo", "fecha", "dep"]); d["rut"] = d["rut"].fillna("").str.replace(r"\D", "", regex=True); n = len(d)
    d = d[d["rut"].str.len().eq(12) & d["nom"].fillna("").str.strip().ne("")].copy(); f = d["fecha"].fillna("").str.strip().str[:10]
    d["date"] = pd.to_datetime(f, format="%d/%m/%Y", errors="coerce").fillna(pd.to_datetime(f, format="%Y-%m-%d", errors="coerce")).dt.strftime("%Y-%m-%d"); d["tipo"] = d["tipo"].fillna("").str.strip()
    d = d.sort_values("date", na_position="last", kind="stable").drop_duplicates("rut")
    d["perso"] = d["tipo"].str.contains(r"(?i)unipersonal|monotribut|f[ií]sica|profesional|dom[eé]stic") | (d["tipo"].eq("") & ~d["nom"].map(lambda n: bool(R.SOCIETE.search(n) or AUTRES.search(n))))
    print(f"[uy] créations : {n} lignes, {len(d)} RUT, particuliers {int(d['perso'].sum())}, avec date {int(d['date'].notna().sum())} ; types de société {d.loc[~d['perso'], 'tipo'].str.upper().str.extract(r'^(S ?\.? ?[AR] ?\.? ?[SL]?|COOP|ASOC|FUND|SOC|CONS)')[0].fillna('autre').value_counts().to_dict()}", flush=True)
    return d.set_index("rut")


def sonde(R):
    P = R.Poli(pause=10.5); creations(R, P)


def recolte(R):
    P = R.Poli(pause=10.5); pd = R.pd   # robots.txt : Crawl-Delay 10
    d, mois = rupe(R, P); S = achats(R, P); E = creations(R, P)
    try:
        I = inau(R, P)
    except R.Refus:
        raise
    except Exception as x:
        print(f"[uy] INAU non lu : {type(x).__name__}", flush=True); I = pd.DataFrame(columns=["rut", "ENTIDAD_NOMBRE", "CIU_NOM", "DEPTO_NOM"])
    vide = lambda s: s.fillna("").str.strip().where(~s.fillna("").str.contains("(?i)sin dato|^\\s*$"), None); etat = f"{mois // 100}-{mois % 100:02d}"
    d["actuel"] = d["mois"].eq(mois); v = vide(d["localidad_prov"]); dep = vide(d["departamento_prov"])
    a = pd.DataFrame({"numero": d["rut"], "nom": d["denominacion_social_prov"].str.replace(r"\s+", " ", regex=True).str.strip(), "ville": v.fillna(dep), "x_region": dep, "x_adresse": vide(d["domicilio_fiscal"])})
    a["statut"] = ["radie" if e == "BAJA DGI" else "actif" if e == "ACTIVO" and k else "autre" for e, k in zip(d["estado_prov"], d["actuel"])]
    a["source"] = [f"Uruguay, ARCE, Registro Único de Proveedores del Estado ({etat if k else 'archives'}), catalogodatos.gub.uy" for k in d["actuel"]]
    b = pd.DataFrame([(k, n, an) for k, (n, an) in S.items()], columns=["numero", "nom", "an"]); an = b.set_index("numero")["an"]; b = b[~b["numero"].isin(set(a["numero"]))].drop(columns="an"); b["statut"] = "autre"; b["source"] = "Uruguay, ARCE, Datos Históricos de Compras (OCDS), catalogodatos.gub.uy"
    c = pd.DataFrame({"numero": I["rut"], "nom": I["ENTIDAD_NOMBRE"], "ville": I["CIU_NOM"], "x_region": I["DEPTO_NOM"]}); c = c[~c["numero"].isin(set(a["numero"]) | set(b["numero"]))].copy(); c["statut"] = "autre"; c["source"] = "Uruguay, INAU, Entidades, catalogodatos.gub.uy"; c["orga"] = True
    deja = set(a["numero"]) | set(b["numero"]) | set(c["numero"]); g = E[~E["perso"] & ~E.index.isin(deja)]
    g = pd.DataFrame({"numero": g.index, "nom": g["nom"].str.replace(r"\s+", " ", regex=True).str.strip(), "x_region": g["dep"], "statut": "autre", "source": "Uruguay, AGESIC, Empresa en el Día (créations), catalogodatos.gub.uy", "orga": True})
    o = pd.concat([a, b, c, g], ignore_index=True); o = o[o["nom"].fillna("").ne("")]; o["x_dernier_marche_public"] = o["numero"].map(an)
    soc = o["nom"].map(lambda n: bool(R.SOCIETE.search(n) or AUTRES.search(n))) | o["orga"].eq(True) | o["numero"].isin(set(E.index[~E["perso"]]))
    soc &= ~o["numero"].isin(set(E.index[E["perso"]]))
    print(f"[uy] RUPE {len(a)}, achats seuls {len(b)}, INAU seuls {len(c)}, créations seules {len(g)} ; sociétés ou organismes {int(soc.sum())}, noms sans mot de société écartés {int((~soc).sum())}", flush=True)
    o = o[soc].drop(columns="orga").reset_index(drop=True)
    if len(o) < 35000:
        raise RuntimeError(f"uy : {len(o)} sociétés, trop peu")
    o["forme_brute"] = "(entreprise, forme non précisée)"
    for r, k in FORMES:
        o.loc[o["nom"].str.contains(r), "forme_brute"] = k
    o["date_debut"] = o["numero"].map(E["date"]); t = o["numero"].map(E["tipo"]).fillna("").str.upper().str.replace(r"[. ]", "", regex=True); nf = o["forme_brute"].str.startswith("(")
    for r, k in ((r"^SRL|RESPONSABILIDADLIMITADA|^LTDA", "Sociedad de responsabilidad limitada (SRL)"), (r"^SAS|SIMPLIFICADA", "Sociedad por acciones simplificada (SAS)"), (r"^SA(?!S)|AN[OÓ]NIMA", "Sociedad anónima (SA)"), (r"HECHO|^SH", "Sociedad de hecho (SH)"), (r"COOPERATIVA", "Cooperativa"), (r"ASOCIACI", "Asociación"), (r"FUNDACI", "Fundación")):
        o.loc[nf & t.str.contains(r), "forme_brute"] = k
    o["pays"] = "uy"; o["id"] = "uy:" + o["numero"]; o["numero_registre"] = "RUT " + o["numero"]; o["individuelle"] = False; o["licence"] = "Licencia de Datos Abiertos Gubernamentales (DAG) de Uruguay"
    o = R.avec_ancienne("uy", R.avec_gleif("uy", o))
    print(f"[uy] sources {o['source'].value_counts().to_dict()} ; sans ville {int(o['ville'].isna().sum())} ; identifiants en double {int(o['id'].duplicated().sum())} ; formes {o['forme_brute'].value_counts().head(9).to_dict()}", flush=True)
    R.ecrire("uy", o, {"source": "Uruguay : fournisseurs de l'État (RUPE) 2018 à aujourd'hui, achats publics depuis 2002, créations Empresa en el Día depuis 2017, organismes INAU (catalogodatos.gub.uy)", "licence": "Licencia de Datos Abiertos Gubernamentales (DAG) de Uruguay", "etat": etat, "partiel": True,
                       "note": "entreprises en relation avec l'État ou créées au guichet unique (Montevideo et quelques départements) seulement ; actif : inscription active au registre des fournisseurs ; radié : fermé auprès des impôts (DGI) ; particuliers écartés"})

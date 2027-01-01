"""Uruguay : entreprises vues par l'État (RUT, dénomination), catalogue ouvert catalogodatos.gub.uy.
Registre des fournisseurs (RUPE) : dernier fichier de chaque année depuis 2018 ; achats publics (OCDS) 2002 à aujourd'hui ; organismes conventionnés de l'INAU.
PARTIEL : le registre du commerce (DGR) n'a pas de liste ouverte. Les particuliers (nom sans aucun mot de société) sont écartés, comme avant."""
import collections, html, io, json, re, urllib.parse, zipfile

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


def fichiers(P, jeu):
    c, e, b = P.lire(f"{B}/dataset/{jeu}", timeout=90); t = b.decode("utf-8", "replace")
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
        # premier et dernier fichier de la première année (les fiches anciennes), puis le dernier de chaque année
        for i, u in sorted(F)[-1:]:
            c, e, b = P.lire(u, timeout=600); t = texte(b)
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
    for u in sorted(fichiers(P, "arce-datos-historicos-de-compras")):
        m = re.search(r"ocds-(20\d\d)\.zip", u)
        if not m:
            continue
        c, e, b = P.lire(u, timeout=900)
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
    c, e, b = P.lire(L[-1], timeout=300); d = R.pd.read_csv(io.StringIO(texte(b)), dtype=str, sep=max(";,", key=texte(b[:2000]).count), on_bad_lines="skip"); d.columns = [x.strip().upper() for x in d.columns]
    d["rut"] = d["RUT"].fillna("").str.replace(r"\D", "", regex=True); d = d[d["rut"].str.len().eq(12)].drop_duplicates("rut")
    print(f"[uy] INAU : {len(L)} fichiers, {len(d)} organismes avec RUT", flush=True)
    return d


def sonde(R):
    P = R.Poli(pause=10.5)
    for u in ("https://consulta-dei.miem.gub.uy/", "https://consulta-dei.miem.gub.uy/robots.txt"):
        try:
            c, e, b = P.lire(u, timeout=60); print("==", c, u, b.decode("utf-8", "replace")[:14000])
        except Exception as x:
            print("!!", u, x)
    F = [u for u in fichiers(P, "agesic-creacion-de-empresas-a-traves-de-empresa-en-el-dia") if "montevideo" in u.lower()]
    for u in F[:1] + F[-1:]:
        print(u[-60:], texte(P.lire(u)[2])[:700])


def recolte(R):
    P = R.Poli(pause=10.5); pd = R.pd   # robots.txt : Crawl-Delay 10
    d, mois = rupe(R, P); S = achats(R, P)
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
    o = pd.concat([a, b, c], ignore_index=True); o = o[o["nom"].fillna("").ne("")]; o["x_dernier_marche_public"] = o["numero"].map(an)
    soc = o["nom"].map(lambda n: bool(R.SOCIETE.search(n) or AUTRES.search(n))) | o["orga"].eq(True)
    print(f"[uy] RUPE {len(a)}, achats seuls {len(b)}, INAU seuls {len(c)} ; sociétés ou organismes {int(soc.sum())}, noms sans mot de société écartés {int((~soc).sum())}", flush=True)
    o = o[soc].drop(columns="orga").reset_index(drop=True)
    if len(o) < 35000:
        raise RuntimeError(f"uy : {len(o)} sociétés, trop peu")
    o["forme_brute"] = "(entreprise, forme non précisée)"
    for r, k in FORMES:
        o.loc[o["nom"].str.contains(r), "forme_brute"] = k
    o["pays"] = "uy"; o["id"] = "uy:" + o["numero"]; o["numero_registre"] = "RUT " + o["numero"]; o["individuelle"] = False; o["licence"] = "Licencia de Datos Abiertos Gubernamentales (DAG) de Uruguay"
    o = R.avec_ancienne("uy", R.avec_gleif("uy", o))
    print(f"[uy] sources {o['source'].value_counts().to_dict()} ; sans ville {int(o['ville'].isna().sum())} ; identifiants en double {int(o['id'].duplicated().sum())} ; formes {o['forme_brute'].value_counts().head(9).to_dict()}", flush=True)
    R.ecrire("uy", o, {"source": "Uruguay : fournisseurs de l'État (RUPE) 2018 à aujourd'hui, achats publics depuis 2002, organismes INAU (catalogodatos.gub.uy)", "licence": "Licencia de Datos Abiertos Gubernamentales (DAG) de Uruguay", "etat": etat, "partiel": True,
                       "note": "entreprises en relation avec l'État seulement ; actif : inscription active au registre des fournisseurs ; radié : fermé auprès des impôts (DGI) ; particuliers écartés"})

"""Panama : listes officielles du Registro Público (sociétés suspendues et dissoutes, Excel), de la DGI et de la Gaceta Oficial."""
import re, html, urllib.parse


def liens(b, base):
    t = b.decode("utf-8", "replace")
    return sorted({urllib.parse.urljoin(base, html.unescape(x)) for x in re.findall(r"""(?:href|src|action)=["']([^"']+)""", t)})


def titre(b):
    t = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def essai(R, P, u, n=700, tous=False, **k):
    try:
        c, e, b = P.lire(u, **k)
    except Exception as x:
        print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
    print(f"[pa] {u} : HTTP {c}, {e.get('Content-Type')}, {len(b)} o, longueur {e.get('Content-Length')}", flush=True)
    if "html" in (e.get("Content-Type") or ""):
        L = liens(b, u); F = [x for x in L if re.search(r"(?i)[.](xlsx?|csv|zip|pdf|ods|txt|rar)|download|descarg|list", x)]
        print("   texte :", titre(b)[:n], "\n   fichiers :", F[:80], flush=True)
        if tous:
            print("   liens :", [x for x in L if x not in F][:80], flush=True)
    return b


RP = "https://registro-publico.gob.pa/descargarfoliossuspendidos/"
FICHIERS = ("Listado_PJ_a_Disolver_Bloque1.xlsx", "Listado_PJ_Disueltas_Bloque1.xlsx", "Listado_Disolver_Bloque2.xlsx", "Listado_PJ_Disueltas_Bloque2.xlsx", "Listado_PJ_a_Disolver_Etapa2-Bloque1_Ley52.xlsx")


def feuilles(R, P, f):   # une seule lecture par fichier, toutes les feuilles, sans en-tête supposé
    import io, openpyxl
    c, e, b = P.lire(RP + f, timeout=600)
    if c != 200 or b[:2] != b"PK":
        raise RuntimeError(f"{f} : HTTP {c}, {len(b)} o, pas un classeur")
    w = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True); print(f"[pa] {f} : {len(b)} o, modifié {e.get('Last-Modified')}, feuilles {len(w.sheetnames)}", flush=True)
    return [(s.title, [list(l) for l in s.iter_rows(values_only=True) if any(x is not None for x in l)]) for s in w.worksheets]


DGI = "https://dgi.mef.gob.pa/"
CNBC = "https://cnbc.mef.gob.pa/wp-content/uploads/2023/04/"


def pdf(P, u):
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    c, e, b = P.lire(urllib.parse.quote(u, safe=":/%?=&"), timeout=600)
    if c == 200 and b[:4] == b"\x00\x05\x16\x07":   # résidu macOS déposé sur le site à la place du PDF : fichier cassé, pas un refus
        raise RuntimeError("fichier cassé sur le site (résidu macOS)")
    if c != 200 or b[:5] != b"%PDF-":   # une page à la place du fichier : on la montre (texte général) et on arrête ce site
        h = urllib.parse.urlsplit(u).netloc; print(f"[pa] {u[-50:]} : HTTP {c}, {e.get('Content-Type')}, {len(b)} o, pas un PDF ; {re.sub(r'[0-9]{6,}', '#', re.sub(chr(92) + 's+', ' ', b[:2600].decode('latin-1')))[:900] if b[:1].strip() in (b'<', b'') else b[:20]}", flush=True)
        P.morts[h] = "page à la place d'un PDF"; raise P.refus(f"{h} : page à la place d'un PDF, arrêt")
    open("/tmp/pa.pdf", "wb").write(b); r = subprocess.run(["pdftotext", "-layout", "/tmp/pa.pdf", "-"], capture_output=True, timeout=900)
    return len(b), r.stdout.decode("utf-8", "replace")


CEDULE = re.compile(r"^(?:0?[1-9]|1[0-3]|PE|E|N|EE|NT)(?:-?(?:AV|PI|N|NT|E))?-[0-9]+-[0-9]+$")
RUC = r"[0-9A-Z]{1,14}(?:-[0-9A-Z]{1,6})?-[0-9]{1,6}-[0-9]{1,10}(?:-[0-9]{1,6})?"


def lignes_pdf(t):   # numéro d'ordre facultatif, RUC, chiffre de contrôle facultatif, nom ; la suite d'un nom coupé n'est pas reprise
    S = []
    for l in t.splitlines():
        m = re.match(r"^\s*(?:([0-9][0-9.,]*)\s+)?(" + RUC + r")\s+(?:(?:DV\s*)?([0-9]{1,2})\s{2,})?(\S.*?)\s*$", l)
        if m and re.search(r"[^\W\d_]", m.group(4)):
            S.append((m.group(1), m.group(2), re.split(r"\s{3,}", m.group(4))[0]))
    return S


API = "https://api.rp.gob.pa/folioanotacionapi/v1/BuscarAnotacion"


def chercher(P, nom="", folio="", ruc=""):   # recherche publique des folios suspendus et dissous (sans compte ni captcha)
    import json
    c, e, b = P.lire(API, data=json.dumps({"RUC": ruc, "Folio": folio, "Nombre_Sociedad": nom}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=300)
    j = json.loads(b)
    if c == 404 and isinstance(j, dict) and j.get("success") is False:
        return []
    if c != 200 or not isinstance(j.get("data"), list):
        raise RuntimeError(f"recherche : HTTP {c}, {len(b)} o")
    return j["data"]


RETENUS = {"SUSPENDIDO": "autre", "VIGENTE": "actif", "QUIEBRA": "autre", "TRANSFORMACIÓN": "autre"}   # les autres états de la recherche mettent fin à la société au Panama
S_RP = "Registro Público de Panamá, listas de personas jurídicas suspendidas y disueltas"
S_RECH = "Registro Público de Panamá, consulta de folios suspendidos"
S_DGI = "Dirección General de Ingresos (Panamá), listados de personas jurídicas (RUC)"
S_TASA = "Dirección General de Ingresos (Panamá), resoluciones de suspensión por tasa única"
S_CONT = "Dirección General de Ingresos (Panamá), agentes de retención y grandes contribuyentes"
LICENCE = "publication officielle, licence non précisée"
cle = lambda x: re.sub(r"[\W_]", "", str(x or "").upper())


def ruc_net(x):   # « 0001234-001-000567 » et « 1234-1-567 » sont le même RUC ; None si la forme est incomplète
    x = re.sub(r"\s+", "", str(x or "")).upper().strip("-.")
    p = [re.sub(r"^0+(?=[0-9])", "", y) for y in x.split("-")]
    return "-".join(p) if len(p) >= 3 and all(p) and re.fullmatch(r"[0-9A-Z-]{5,30}", "-".join(p)) and re.search("[0-9]", x) else None


def folios(r):   # numéros d'inscription possibles d'après le RUC, selon la génération
    p = r.split("-")
    if len(p) != 3 or not all(y.isdigit() for y in p):
        return []
    return [p[0]] if 2014 <= int(p[2]) <= 2035 and int(p[0]) > 100000 and len(p[1]) == 1 else [p[2]]


class Cache:   # listes déjà lues, gardées dans R2 (jamais public) : une reprise ne redemande pas les mêmes fichiers
    CLE = "_state/europe/pa-avance/listes.json.gz"

    def __init__(self, R, P):
        import gzip, json, time
        self.R, self.P, P.refus = R, P, R.Refus
        try:
            j = json.loads(gzip.decompress(R.r2().get_object(Bucket="openfirm-site", Key=self.CLE)["Body"].read())); self.d = j["listes"] if time.time() - j["t"] < 20 * 86400 else {}; self.t = j["t"] if self.d else time.time()
        except Exception as x:
            if "NoSuchKey" not in str(x) and "404" not in str(x):
                raise
            self.d, self.t = {}, time.time()
        print(f"[pa] {len(self.d)} listes déjà lues", flush=True)

    def garder(self):
        import gzip, json
        self.R.r2().put_object(Bucket="openfirm-site", Key=self.CLE, Body=gzip.compress(json.dumps({"t": self.t, "listes": self.d}).encode()))

    def liste(self, u):
        if u not in self.d:
            self.d[u] = [[r, n] for _, r, n in lignes_pdf(pdf(self.P, u)[1])]
        return self.d[u]


def fichiers(R, P):   # toutes les listes officielles, de la plus sûre à la moins sûre
    import io, collections, openpyxl
    B = {}; vus = collections.Counter(); C = Cache(R, P)
    def note(source, rucs, situation=None, statut=None, fin=None, perso=False):
        n = neufs = 0
        for r, nom, plus in rucs:
            r0 = ruc_net(r); nom = re.sub(r"\s+", " ", str(nom or "")).strip()
            if not r0 and plus.get("folio"):
                r0 = "F-" + plus["folio"]
            if not r0 or len(nom) < 2 or (perso and CEDULE.match(r0) and "NT" not in r0):
                vus["écartées"] += 1; continue
            n += 1; x = B.get(r0)
            if x is None:
                neufs += 1; x = B[r0] = {"nom": nom, "source": source}
            for k, v in {"statut": statut, "x_situation": situation, "date_fin": fin, **plus}.items():
                if v and not x.get(k):
                    x[k] = v
        print(f"[pa] {source[:60]} : {len(rucs)} lignes, {n} gardées, {neufs} nouvelles ; {len(B)} en tout", flush=True)
    for f, sit, st, fin in ((FICHIERS[1], "disuelta", "radie", "2026-02-27"), (FICHIERS[3], "disuelta", "radie", "2026-03-31"), (FICHIERS[0], "suspendida", "autre", None), (FICHIERS[2], "suspendida", "autre", None), (FICHIERS[4], "suspendida", "autre", None)):
        L = feuilles(R, P, f)[0][1]
        if [str(x) for x in L[0][:3]] != ["RUC_DGI", "NOMBRE_RP", "RESOLUCION_DGI"]:
            raise RuntimeError(f"{f} : colonnes changées")
        note(S_RP, [(l[0], l[1], {"x_resolution": re.sub(r"\s+", " ", str(l[2] or "")).strip(), "folio": str(l[3]).split(".")[0].strip() if len(l) > 3 and l[3] else None, "x_motif": str(l[4]).strip() if len(l) > 4 and l[4] else None}) for l in L[1:]], sit, st, fin)
    CONT = [DGI + x for x in ("itbms/Pdf-Retencion/LISTA NUEVOS DESIGNADOS PERIODO-2027.pdf", "itbms/Pdf-Retencion/LISTADO AGENTES DE RETENCION 2026.pdf", "graco/gcf/Listado de Grandes Contribuyentes 2023 - PUBLICACIÓN FINAL.pdf")]
    DEF = [DGI + x for x in ("Ruc-moroso/Anexo 1 Ruc con Duplicidad.pdf", "Ruc-moroso/Anexo 2 Ruc no identificados en el Registro Público.pdf")]
    T = [DGI + f"Novedades/Anexo-R-201-324{k}.pdf" for k in (0, 1, 2)] + [DGI + "LDRd/Resoluciones/Resolución N° 201-3447-ANEXO TOMO I-15 de abril de 2025.pdf"]
    X = {}
    for u in ("pdf/RUC_INACTIVOS_TU.xlsx", "pdf/Anexo1.xlsx"):
        c, e, b = P.lire(DGI + u, timeout=600)
        if b[:2] != b"PK":
            raise RuntimeError(f"{u} : HTTP {c}, {len(b)} o, pas un classeur")
        X[u] = list(openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True).worksheets[0].iter_rows(values_only=True))
    try:
        for u in ("resolucion-de-disolucion-de-personas-juridicas-2022/", "resolucion-de-disolucion-de-personas-juridicas-2021/", "resolucion-de-disolucion-de-personas-juridicas-suspendidas-2019/", "resoluciones-de-disolucion-de-personas-juridicas-2018/", "resoluciones-de-personas-juridicas-suspendidas-por-tasa-unica-2017/"):
            c, e, b = P.lire("https://cnbc.mef.gob.pa/" + u); T += [x for x in liens(b, "https://cnbc.mef.gob.pa/") if ".pdf" in x and "/uploads/" in x and not re.search(r"201-(?:241[2-6]|067[567]|573[2-6])-(?:DE-)?[0-9]+-DE", x)]   # ces dix-là n'ont que le texte de la résolution
    except R.Refus as x:
        print(f"[pa] {x}", flush=True)
    manque = []
    for u in CONT + DEF + T:
        try:
            C.liste(u)
        except R.Refus as x:
            manque.append(u); print(f"[pa] non lue : {u.split('/')[-1].replace('-', '_')[:60]} ({x})", flush=True)
        except Exception as x:
            manque.append(u); print(f"[pa] {u[-50:]} : {type(x).__name__} {str(x)[:120]}", flush=True)
    C.garder(); print(f"[pa] {len(manque)} listes non lues", flush=True); lues = lambda U: [(u, C.d[u]) for u in U if u in C.d]
    for u, L in lues(CONT):
        note(S_CONT, [(r, n, {"x_categorie_fiscale": "gran contribuyente" if "graco" in u else "agente de retención ITBMS"}) for r, n in L], None, "actif", perso=True)
    for u, L in lues(T):
        q = re.search(r"201[-_ ]([0-9]{4})", u); note(S_TASA, [(r, n, {"x_resolution": f"Resolución 201-{q.group(1)}" if q else None}) for r, n in L], "suspendida", "autre")
    for u, sit, k in (("pdf/RUC_INACTIVOS_TU.xlsx", "RUC inactivo", 1), ("pdf/Anexo1.xlsx", None, 2)):
        note(S_DGI, [(l[0], l[k], {"forme": str(l[2]).strip() if k == 1 and l[2] else None}) for l in X[u][1:] if l[0]], sit, None)
    for u, L in lues(DEF):
        note(S_DGI, [(r, n, {}) for r, n in L], "RUC suspendido", None)
    # même folio et même nom sous deux RUC : une seule société, la première liste (la plus sûre) l'emporte
    D = {}; doubles = 0
    for r in list(B):
        x = B[r]; k = cle(x["nom"])
        for y in ([x["folio"].lstrip("0")] if x.get("folio") else folios(r)):
            z = D.setdefault((y, k), r)
            if z != r and r in B:
                for c, v in B.pop(r).items():
                    if v and not B[z].get(c):
                        B[z][c] = v
                doubles += 1
    m = collections.Counter(cle(x["nom"]) for x in B.values()); print(f"[pa] {doubles} doublons réunis ; noms portés par plusieurs RUC : {sum(n > 1 for n in m.values())} ({sum(n - 1 for n in m.values())} lignes en plus)", flush=True)
    print(f"[pa] listes officielles : {len(B)} RUC ; {dict(vus)}", flush=True)
    return B


def recherches(noms, plafond=0.07):   # petites recherches (deux ou trois caractères) qui, réunies, couvrent toutes les raisons sociales connues
    import collections, random
    N = sorted(set(noms)); random.Random(7).shuffle(N); S = N[:60000]; G = collections.defaultdict(set)
    for i, n in enumerate(S):
        for k in range(len(n) - 1):
            g = n[k:k + 2]
            if re.fullmatch(r"[A-Z0-9]{2}", g):
                G[g].add(i)
    G = {g: v for g, v in G.items() if len(v) <= plafond * len(S)}; reste = set(range(len(S))); Q = []
    while reste and G:
        g = max(sorted(G), key=lambda g: len(G[g] & reste)); p = G.pop(g) & reste
        if not p:
            break
        Q.append(g); reste -= p
    print(f"[pa] {len(Q)} recherches prévues, {len(reste)} noms de l'échantillon sans recherche", flush=True)
    return Q[::-1]


def deja_cherche(R, jours=20):   # résultat récent de la recherche du registre, repris dans la base écrite : on ne refait pas 365 recherches pour ajouter une liste
    import datetime
    st = R.r2_json("pa/stats.json") or {}
    if "inachevée" in str(st.get("note")) or not st.get("lu_le") or (datetime.date.today() - datetime.date.fromisoformat(st.get("recherche_du") or st["lu_le"])).days > jours:
        return None, None
    try:
        R.r2().download_file("openfirm-site", "_state/europe/pa/details.parquet", "/tmp/pad.parquet"); R.r2().download_file("openfirm-site", "_state/europe/pa/entreprises.parquet", "/tmp/a.parquet")
    except Exception as x:
        print(f"[pa] détails d'avant illisibles : {type(x).__name__}", flush=True); return None, None
    t = R.pd.read_parquet("/tmp/pad.parquet")
    if "etat_registre" not in t.columns:
        return None, None
    t = t[t["etat_registre"].notna()].merge(R.pd.read_parquet("/tmp/a.parquet"), on="id"); t = t.astype(object).where(t.notna(), None)
    V = {x["id"]: [str(x["numero_registre"]), x["nom"], x["etat_registre"], x["forme_brute"], x["date_debut"], x["date_suspension"], "Personas" if x["numero"].startswith("P-") else "Mercantil", x["numero"]] for x in t.to_dict("records") if x["numero_registre"]}
    print(f"[pa] recherche du registre reprise de la base : {len(V)} fiches", flush=True)
    return (V, st.get("recherche_du") or st["lu_le"]) if len(V) > 500000 else (None, None)


def recolte(R):
    import collections, time
    P = R.Poli(pause=2.0); B = fichiers(R, P); pd = R.pd
    deja, du = deja_cherche(R); complet = True; t0 = time.time(); rate = 0; du = du or time.strftime("%Y-%m-%d"); L = None
    if not deja:
        L = R.Lente("pa", recherches([str(x["nom"]).upper() for x in B.values()]), 2.0)
    V = deja or L.e["vus"]
    while L and L.e["file"]:
        if time.time() - t0 > 3.9 * 3600:
            print(f"[pa] temps écoulé, {len(L.e['file'])} recherches restantes, avancement gardé", flush=True); complet = False; break
        q = L.e["file"][-1]
        try:
            d = chercher(P, q)
        except R.Refus as x:
            print(f"[pa] arrêt : {x}", flush=True); complet = False; break
        except Exception as x:
            rate += 1; print(f"[pa] {q} : {type(x).__name__} {str(x)[:120]}", flush=True)
            if rate > 5:
                complet = False; break
            time.sleep(60); L.e["file"].insert(0, L.e["file"].pop()); continue
        a = len(V)
        for x in d:
            V[f"{x.get('Tipo_Registro')}|{x['Numero_Folio_Real']}|{cle(x['Nombre_Sociedad'])[:12]}"] = [str(x["Numero_Folio_Real"]), re.sub(r"\s+", " ", str(x["Nombre_Sociedad"] or "")).strip(), x.get("Status"), x.get("Modulo"), x.get("Fecha_Constitucion"), x.get("Fecha_Asiento_Suspension"), x.get("Tipo_Registro")]
        L.e["file"].pop(); L.e["req"] += 1; print(f"[pa] recherche {L.e['req']} : {len(d)} fiches, {len(V) - a} nouvelles, {len(V)} en tout, reste {len(L.e['file'])}", flush=True)
        if time.time() - L.sauve > 600:
            L.garder()
    if L:
        L.garder()
    # rapprochement : folio et début du nom, sinon nom exact unique
    iso = lambda s: s if re.fullmatch(r"[0-9]{4}-[0-9]{2}-[0-9]{2}", str(s or "")) else (lambda m: f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m and 1 <= int(m.group(2)) <= 12 and 1 <= int(m.group(1)) <= 31 and 1850 < int(m.group(3)) < 2030 else None)(re.match(r"([0-9]{1,2})/([0-9]{1,2})/([0-9]{4})", str(s or "")))
    F, N = {}, collections.defaultdict(set); test = [0, 0]
    for r, x in B.items():
        f = [str(int(x["folio"]))] if str(x.get("folio") or "").isdigit() else folios(r); k = cle(x["nom"]); N[k].add(r)
        if x.get("folio") and folios(r):
            test[f == folios(r)] += 1
        for y in f:
            F.setdefault((y, k[:5]), r)
    print(f"[pa] folio déduit du RUC : {test[1]} justes, {test[0]} différents", flush=True)
    nb = collections.Counter(); seuls = collections.Counter()
    for v in sorted(V.values(), key=str):
        folio, nom, etat, module, deb, sus, typ = v[:7]; avant = v[7] if len(v) > 7 else None; folio = folio.lstrip("0") or "0"; k = cle(nom); r = (avant if avant in B else None) or F.get((folio, k[:5])) or (next(iter(N[k])) if len(N.get(k, ())) == 1 and k else None); e = str(etat or "").strip().upper(); st = RETENUS.get(e, "radie" if e else "autre")
        if r and B[r].get("vu") and B[r]["vu"] != folio:
            r = None
        if r is None:
            if len(nom) < 2:
                continue
            r = f"{'P' if typ == 'Personas' else 'M'}-{folio}"; seuls[r] += 1; r = avant or r + (f"-{seuls[r]}" if seuls[r] > 1 else ""); B[r] = {"nom": nom, "source": S_RECH}; nb["ajoutées"] += 1
        else:
            nb["rapprochées"] += 1
        x = B[r]; x["vu"] = folio; x["folio"] = folio; x["date_debut"] = iso(deb); x["x_date_suspension"] = iso(sus); x["x_etat_registre"] = e or None; nb[e] += 1
        if module:
            x["forme"] = str(module).strip()
        if x.get("statut") != "radie":
            x["statut"] = st
    print(f"[pa] recherche du registre : {len(V)} fiches ; {dict(nb)} ; numéros répétés {sum(n > 1 for n in seuls.values())}", flush=True)
    # base d'avant : rien ne disparaît, le LEI et la ville passent sur la société retrouvée
    R.r2().download_file("openfirm-site", "_state/europe/pa/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet"); garde = []; lies = 0; G, N = {}, collections.defaultdict(set)
    for r, x in B.items():
        k = cle(x["nom"]); N[k].add(r); f = [x["folio"]] if x.get("folio") else folios(r)
        for y in f:
            G.setdefault((y, k[:5]), r)
    for y in a.astype(object).where(a.notna(), None).to_dict("records"):
        k = cle(y["nom"]); f = str(y["numero_registre"] or ""); f = f if f.isdigit() else (folios(ruc_net(f)) or [""])[0] if ruc_net(f) else ""
        r = y["numero"] if y["numero"] in B else G.get((f.lstrip("0"), k[:5])) or (next(iter(N[k])) if len(N.get(k, ())) == 1 and k else None)
        if not r:
            garde.append(y); continue
        lies += 1; x = B[r]
        for c in ("lei", "ville", "code_postal", "date_debut"):
            if y.get(c) and not x.get(c):
                x[c] = y[c]
        if y.get("lei") and not x.get("statut"):
            x["statut"] = y["statut"]
    print(f"[pa] base d'avant : {len(a)} lignes, {lies} retrouvées, {len(garde)} gardées telles quelles", flush=True)
    d = pd.DataFrame([{"id": f"pa:{r}", "pays": "pa", "numero": r, "nom": x["nom"], "forme_brute": x.get("forme"), "statut": x.get("statut") or "autre", "date_debut": x.get("date_debut"), "date_fin": x.get("date_fin"), "code_postal": x.get("code_postal"), "ville": x.get("ville"), "source": x["source"], "licence": LICENCE, "individuelle": False, "lei": x.get("lei"),
                      "numero_registre": x.get("folio") or (folios(r) or [None])[0] if not r.startswith("F-") or x.get("folio") else None, "x_situation": x.get("x_situation"), "x_etat_registre": x.get("x_etat_registre"), "x_date_suspension": x.get("x_date_suspension"), "x_resolution": x.get("x_resolution"), "x_motif": x.get("x_motif"), "x_categorie_fiscale": x.get("x_categorie_fiscale")} for r, x in B.items()])
    if garde:
        d = pd.concat([d, pd.DataFrame(garde).reindex(columns=[c for c in a.columns if c in R.COLS])], ignore_index=True)
    d = d.drop_duplicates("id"); print(f"[pa] {len(d)} lignes ; remplies {d.notna().sum().to_dict()} ; statuts {d['statut'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(25).to_dict()} ; sources {d['source'].value_counts().to_dict()} ; noms répétés {int(d['nom'].str.upper().duplicated().sum())}", flush=True)
    R.ecrire("pa", d, {"source": "Registro Público de Panamá et Dirección General de Ingresos", "licence": LICENCE, "lu_le": time.strftime("%Y-%m-%d"), "recherche_du": du, "partiel": True, "note": "listes officielles du registre (sociétés suspendues et dissoutes) et du fisc ; les sociétés en règle manquent en partie" + ("" if complet else " ; recherche du registre inachevée")})
    if complet and L:
        L.fini()


def sonde(R):   # avancement de la lecture (comptes seulement)
    e = R.r2_json("pa-avance/etat.json") or {}
    print(f"[pa] avancement : {e.get('req')} recherches faites, {len(e.get('file', []))} restantes, {len(e.get('vus', {}))} fiches ; base : {R.r2_json('pa/stats.json')}", flush=True)

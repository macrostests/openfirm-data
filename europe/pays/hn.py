"""Honduras : entreprises vues dans les sources officielles ouvertes : achats publics (ONCAE, SEFIN, IAIP, format OCDS), fournisseurs certifiés par l'ONCAE, exonérations et dispenses fiscales
(SEFIN), courtiers et assureurs (CNBS). PARTIEL : le registre mercantile n'a ni liste ni recherche ouverte. Le numéro fiscal (RTN) n'est gardé que pour une personne morale (14 chiffres, le 5e est un 9) :
celui d'une personne physique contient son numéro d'identité et n'est jamais gardé."""
import collections, gzip, hashlib, html as H, json, re, unicodedata, urllib.parse

DR = "https://data.open-contracting.org/en/publication/"
PUBS = ((123, "SEFIN"), (122, "ONCAE"), (113, "IAIP"), (25, "SISOCS"))
CERT = "https://oncae.gob.hn/proveedores-certificados/"
EXO = "https://www.sefin.gob.hn/exoneraciones-y-franquicias-pameh/"
CNBS = "https://registrospublicos.cnbs.gob.hn/IntermediariosSegurosFianzas"
S_OCDS, S_CERT, S_EXO, S_CNBS = "Honduras, achats publics officiels (ONCAE, SEFIN, IAIP), Open Contracting Data Registry", "Honduras, ONCAE, proveedores certificados", "Honduras, SEFIN, exoneraciones y dispensas fiscales", "Honduras, CNBS, registro de intermediarios de seguros"
SANS = "publication officielle, licence non précisée"
VILLES = ["Tegucigalpa", "Comayagüela", "San Pedro Sula", "Choloma", "La Ceiba", "El Progreso", "Villanueva", "Choluteca", "Comayagua", "Puerto Cortés", "La Lima", "Danlí", "Siguatepeque", "Juticalpa", "Tocoa", "Tela", "Santa Rosa de Copán", "Olanchito", "San Lorenzo", "Cofradía", "El Paraíso", "La Paz", "Yoro", "Potrerillos", "Santa Bárbara", "La Entrada", "Nacaome", "Intibucá", "La Esperanza", "Trujillo", "Santa Cruz de Yojoa", "Gracias", "Roatán", "Catacamas", "Marcala", "Talanga", "Valle de Ángeles", "Santa Lucía", "Nueva Ocotepeque", "Ocotepeque", "San Marcos", "Yuscarán", "Pimienta", "San Manuel", "Puerto Lempira", "Copán Ruinas", "Guaimaca", "Amapala", "Utila", "Saba", "Sonaguera"]
DEPS = "Atlántida|Colón|Comayagua|Copán|Cortés|Choluteca|El Paraíso|Francisco Morazán|Gracias a Dios|Intibucá|Islas de la Bahía|La Paz|Lempira|Ocotepeque|Olancho|Santa Bárbara|Valle|Yoro".split("|")
sans = lambda t: "".join(c for c in unicodedata.normalize("NFD", str(t)) if unicodedata.category(c) != "Mn")
VRE = [(re.compile(r"\b" + sans(v).upper() + r"\b"), v) for v in VILLES]
ancienne_cle = lambda n: re.sub(r"\W+", " ", str(n).upper()).strip()
FORMES = [(r"\bSRLCV\b", "Sociedad de Responsabilidad Limitada de Capital Variable"), (r"\bSRL\b", "Sociedad de Responsabilidad Limitada"), (r"\bSACV\b", "Sociedad Anónima de Capital Variable"), (r"\bSA\b", "Sociedad Anónima"), (r"\bCOOPERATIVAS?\b|\bCOOP\b", "Cooperativa"),
          (r"^(?:LA )?FUNDACION\b", "Fundación"), (r"^(?:LA )?(?:ASOCIACION|ASOC)\b", "Asociación"), (r"\bSUCURSAL\b", "Sucursal"), (r"^(?:ALCALDIA|MUNICIPALIDAD|SECRETARIA DE|INSTITUTO (?:NACIONAL|HONDURENO)|EMPRESA NACIONAL|CONGRESO|TRIBUNAL|PODER JUDICIAL|MINISTERIO|UNIVERSIDAD NACIONAL|UNIVERSIDAD PEDAGOGICA)\b", "Organismo público"), (r"\b(?:LIMITED|LTD)\b", "Limited"), (r"\b(?:INC|CORP)\b", "Corporation")]


def simple(n):   # nom sans accent, forme sociale ramenée à un mot : SA, SACV, SRL, SRLCV
    n = " " + re.sub(r"[^A-Z0-9Ñ&]+", " ", sans(str(n).upper().replace("Ñ", "N"))).strip() + " "
    n = re.sub(r" SOCIEDAD DE RESP(?:ONSABILIDAD)? (?:LIMITADA|LTDA)(?= )| S ?(?:DE ?)?R ?L(?= )| SDE ?RL(?= )| S ?U ?(?:DE )?R ?L(?= )", " SRL", n); n = re.sub(r" SOCIEDAD ANONIMA(?= )| S ?A(?= (?:DE |C ?V |$))", " SA", n)
    return re.sub(r"\s+", " ", re.sub(r" (SRL|SA)(?: DE)? ?(?:CAPITAL VARIABLE|C ?V)(?= )", r" \1CV", n)).strip()


nu = lambda k: re.sub(r" ?\b(?:SRLCV|SRL|SACV|SA)\b.*$", "", k).strip()
propre = lambda n: re.sub(r"\s+", " ", re.sub(r"(?i)\*.*$|\(?\bcompra menor\b\)?|^\W*mi ?pymes?\b[\W\d]*", " ", H.unescape(str(n or "")))).strip(" .,;:-_/\"'")


def rtn(i):
    """(« M », numéro) pour une personne morale ; (« P », None) pour une personne physique ; (None, None) sinon."""
    z = re.sub(r"\D", "", str(i or ""))
    if len(z) == 13 and z[0] != "0" and z[3] == "9" and z[4] in "90":   # zéro de tête perdu
        z = "0" + z
    if len(z) == 14 and z[4] == "9" and z[5] in "90" and 1 <= int(z[:2]) <= 18 and z[8:] != "000000":
        return "M", z
    return ("P", None) if len(z) in (13, 14) and z[4] in "12" else (None, None)


class Noms:
    def __init__(self, R):
        self.R, self.M, self.N, self.c = R, {}, {}, collections.Counter()   # M : par RTN ; N : par nom

    def societe(self, n, k):
        return bool(self.R.SOCIETE.search(n) or re.search(r"\b(?:SRL|SRLCV|SA|SACV)\b", k))

    def mettre(self, nom, ident, src, rang, adresse=None, date=None, **x):
        n = propre(nom); k = simple(n)
        if len(k) < 3 or not re.search(r"[A-Z]{2}", k) or re.search(r"(?i)e-mail|@", n):
            return
        t, z = rtn(ident)
        if t != "M" and not self.societe(n, k):
            self.c["nom de personne possible, écarté"] += 1; return
        q = (self.M if t == "M" else self.N).setdefault(z if t == "M" else k, {"noms": {}, "src": set(), "adr": collections.Counter(), "der": "", "n": 0, "x": {}, "pers": 0})
        v = q["noms"].setdefault(k, [collections.Counter(), rang]); v[0][n] += 1; v[1] = min(v[1], rang); q["src"].add(src); q["n"] += 1; q["pers"] += t == "P"
        if adresse and len(adresse) > 5 and not re.search(r"@|\d{4}[- ]?\d{4}", adresse):
            q["adr"][re.sub(r"\s+", " ", adresse).strip(" ,.-")[:250]] += 1
        if date and "1990" < date[:4] <= "2027":
            q["der"] = max(q["der"], date[:10])
        for a, b in x.items():
            if b:
                q["x"][a] = max(str(q["x"].get(a, "")), str(b)) if a != "regime" else "; ".join(sorted(set(filter(None, str(q["x"].get(a, "")).split("; "))) | {str(b)}))[:200]


def licence(R, x):
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)[ >].*?</\1>", "", x))); m = re.search(r"Publisher.{1,8}s licen[sc]e\s*:?\s*(.{3,160}?)\s*(?:See permissions|Publication policy|Main language|OCID prefix)", t) or re.search(r"(?is)licen[sc]e.{0,400}?<(?:a|dd|p|td)[^>]*>\s*([^<]{3,300}?)\s*</", x)
    l = m.group(1).strip() if m else ""
    return None if not l or re.search(r"(?i)not declared a licen|without one|cannot assume permission|\bNC\b|non-?\s?commercial|\bND\b|no-?\s?deriv", l) else l[:120]


def table(t):
    return [[re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)]


def wdt(P, t, no, cols, pas=2000):   # tableau public de SEFIN, lu page par page par l'adresse que la page appelle elle-même
    m = re.search(r'name="wdtNonceFrontend(?:Edit|ServerSide)?_%d" value="([0-9a-f]+)"' % no, t); n = re.search(r'id="wdtNonceFrontendServerSide_%d"[^>]*value="([0-9a-f]+)"' % no, t) or m; d = 0; total = None; L = []
    while total is None or d < total:
        q = [("draw", str(d // pas + 1)), ("start", str(d)), ("length", str(pas)), ("search[value]", ""), ("search[regex]", "false"), ("order[0][column]", "0"), ("order[0][dir]", "asc"), ("wdtNonce", n.group(1) if n else "")]
        for i, c in enumerate(cols):
            q += [(f"columns[{i}][data]", str(i)), (f"columns[{i}][name]", c), (f"columns[{i}][searchable]", "true"), (f"columns[{i}][orderable]", "true"), (f"columns[{i}][search][value]", ""), (f"columns[{i}][search][regex]", "false")]
        c, e, b = P.lire(f"https://www.sefin.gob.hn/wp-admin/admin-ajax.php?action=get_wdtable&table_id={no}", data=urllib.parse.urlencode(q).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest", "Referer": EXO}, timeout=180)
        try:
            j = json.loads(b)
        except ValueError:
            print(f"[hn] SEFIN {no} : réponse illisible à {d}, code {c}, {len(b)} octets"); break
        r = j.get("data") or []; total = int(j.get("recordsFiltered") or 0) if total is None else total; L += r; d += len(r)
        if not r:
            break
    print(f"[hn] SEFIN tableau {no} : {len(L)} lignes sur {total}"); return L


def lire_tout(R):
    P = R.Poli(); B = Noms(R); lic = []
    for pub, sigle in PUBS:
        try:
            c, e, b = P.lire(f"{DR}{pub}"); l = licence(R, b.decode("utf-8", "replace")); u = f"{DR}{pub}/download?name=full.jsonl.gz"
            if not l or not R.permis(u):
                print(f"[hn] OCDS {pub} : licence non déclarée ou robots.txt, non lu"); continue
            ch = f"/tmp/hn{pub}.gz"; R.telecharger(u, ch); rg = {"SEFIN": 2, "ONCAE": 1, "IAIP": 4, "SISOCS": 5}[sigle]; n = 0
            for x in gzip.open(ch, "rt", encoding="utf-8", errors="replace"):
                try:
                    r = json.loads(x)
                except ValueError:
                    continue
                r = r.get("compiledRelease") or r; n += 1; d = str(r.get("date") or "")[:10]; vus = set()
                for p in r.get("parties") or []:
                    vus.add(str(p.get("id")))
                    if set(p.get("roles") or []) & {"supplier", "tenderer", "payee", "bidder"}:
                        a = p.get("address") or {}; i = p.get("identifier") or {}; y = str(a.get("countryName") or "").strip().lower()
                        if y and y not in ("hn", "honduras", "nd"):
                            B.c["autre pays"] += 1; continue
                        loc = str(a.get("locality") or ""); loc = "" if loc == "ND" or not re.search(r"[^\W\d_]{3}", loc) else loc; s = str(a.get("streetAddress") or ""); s = "" if s == "ND" else s
                        B.mettre(p.get("name"), i.get("id") if "IDCARD" not in str(i.get("scheme")) else "0000100000000", sigle, rg, ", ".join(q for q in (s, loc) if q), d)
                for a in (r.get("awards") or []) + (r.get("contracts") or []):
                    for s in a.get("suppliers") or []:
                        if str(s.get("id")) not in vus:
                            B.mettre(s.get("name"), re.sub(r"^HN-RTN-", "", str(s.get("id") or "")), sigle, rg, None, d)
            lic.append(f"{sigle} : {l}"); print(f"[hn] OCDS {pub} ({l}) : {n} dossiers ; cumul {len(B.M)} numéros fiscaux, {len(B.N)} noms sans numéro", flush=True)
        except R.Refus as x:
            print(f"[hn] OCDS {pub} : {x}")
    try:
        c, e, b = P.lire(CERT, timeout=240); n = 0
        for l in table(b.decode("utf-8", "replace")):
            if len(l) < 5 or l[0] == "Title":
                continue
            m = re.match(r"(?i)^\W*(?:mi ?pymes?)?\W*(\d{1,5}-(?:20\d\d))?[\W_]*(.*?)[\W_]*(?:\b(?:EXP|EXPEDIENTE|RESOLUCI[OÓ]N|N[O0](?:\.|\b)? ?(?:DE )?RESOLUCI[OÓ]N|MP-20)\b.*|\b\d{4,6}\W*)?$", l[0]); s = m.group(2) if m else l[0]; an = re.search(r"\b(20[12]\d)\b", (m and m.group(1)) or l[0]); n += 1
            B.mettre(s, None, "CERT", 3, None, an.group(1) + "-01-01" if an else None, certifie_oncae=an.group(1) if an else "oui")
        print(f"[hn] ONCAE : {n} certifications lues ; cumul {len(B.N)} noms sans numéro", flush=True)
    except R.Refus as x:
        print("[hn] ONCAE :", x)
    try:
        c, e, b = P.lire(EXO, timeout=240); t = b.decode("utf-8", "replace")
        for l in wdt(P, t, 137, ["idexo", "anio", "mes", "sector", "expediente", "beneficiario", "tramite", "dictamen"]):
            l = [H.unescape(re.sub(r"<[^>]+>", " ", str(q if q is not None else ""))) for q in l]
            B.mettre(l[5], None, "EXO", 3, None, f"{l[1]}-{int(l[2]):02d}-01" if l[1].isdigit() and l[2].isdigit() else None, regime=l[3].strip().title()[:80])
        for l in wdt(P, t, 48, ["PAMEH_DISPENSAS_ID", "anio", "mes", "solicitante", "beneficiario"] + [f"c{i}" for i in range(9)], 5000):
            l = [H.unescape(re.sub(r"<[^>]+>", " ", str(q if q is not None else ""))) for q in l]; d = f"{l[1]}-{int(l[2]):02d}-01" if l[1].isdigit() and l[2].isdigit() else None
            B.mettre(re.split(r" / ", l[3])[0], None, "EXO", 4, None, d)
        for q in re.findall(r"(?is)<table.*?</table>", t):
            if 'data-wpdatatable_id="271"' in q:
                for l in table(q):
                    if len(l) >= 7 and l[2] != "OBLIGADO TRIBUTARIO":
                        B.mettre(l[2], None, "EXO", 4, None, "-".join(reversed(l[6].split("/"))))
        print(f"[hn] SEFIN : cumul {len(B.N)} noms sans numéro", flush=True)
    except R.Refus as x:
        print("[hn] SEFIN :", x)
    try:
        c, e, b = P.lire(CNBS, timeout=120); n = 0
        for l in table(b.decode("utf-8", "replace")):
            for i, q in enumerate(l):
                if re.fullmatch(r"\d{13,14}", q) and rtn(q)[0] == "M" and i:
                    a = " ".join(l[i + 1:i + 3]); B.mettre(l[i - 1], q, "CNBS", 0, None, None, activite="Aseguradora" if re.search(r"(?i)aseguradora|instituci", a) else "Correduría de seguros"); n += 1
        print(f"[hn] CNBS : {n} personnes morales", flush=True)
    except R.Refus as x:
        print("[hn] CNBS :", x)
    return B, lic


def assembler(R, B, lic):
    """Une ligne par numéro fiscal de personne morale ; les noms sans numéro rejoignent la société du même nom quand elle est seule à le porter."""
    M, N = B.M, B.N; mots = lambda k: {m for m in nu(k).split() if len(m) > 3}; part = {}; detaches = 0
    for z, q in M.items():   # un numéro mal saisi peut réunir des sociétés différentes : un nom sans mot commun avec le nom principal redevient une ligne sans numéro
        K = sorted(q["noms"], key=lambda k: (q["noms"][k][1], not B.societe(k, k), -sum(q["noms"][k][0].values()), k)); q["k"] = K[0]; q["autres"] = []
        for k in K[1:]:
            if mots(k) & mots(K[0]) or nu(k).replace(" ", "") == nu(K[0]).replace(" ", ""):
                q["autres"].append(k)
            elif re.search(r"\b(?:SRL|SRLCV|SA|SACV)\b", k):
                part.setdefault(k, []).append((q, z)); detaches += 1
            else:
                q["autres"].append(k)
    P = collections.defaultdict(set); PN = collections.defaultdict(set)
    for z, q in M.items():
        for k in [q["k"]] + [a for a in q["autres"] if B.societe(a, a)]:
            P[k].add(z); PN[nu(k).replace(" ", "")].add(z)
    for k, L in part.items():
        if k not in P and k not in N:
            q = L[0][0]; N[k] = {"noms": {k: q["noms"][k]}, "src": set(q["src"]), "adr": collections.Counter(), "der": "", "n": 1, "x": {}, "pers": 0}
    joint = 0; reste = {}
    for k, q in N.items():
        c = P.get(k) or (PN.get(nu(k).replace(" ", "")) if len(nu(k)) > 5 else None)
        if c and len(c) == 1:
            m = M[next(iter(c))]; m["src"] |= q["src"]; m["n"] += q["n"]; m["der"] = max(m["der"], q["der"]); m["adr"] += q["adr"]; joint += 1; m.setdefault("alias", []).extend([k] if k != m["k"] else [])
            for a, b in q["x"].items():
                m["x"].setdefault(a, b)
        elif not c:
            reste.setdefault(nu(k).replace(" ", "") or k, []).append((k, q))
        else:
            reste.setdefault("=" + k, []).append((k, q))
    T = []
    for z, q in M.items():
        T.append((z, z, q["k"], q["noms"][q["k"]][0], q, [a for a in q["autres"]] + q.get("alias", []), False))
    for s, L in reste.items():   # même nom avec et sans forme sociale : une seule ligne
        L.sort(key=lambda e: (not re.search(r"\b(?:SRL|SRLCV|SA|SACV)\b", e[0]), -e[1]["n"], e[0])); k, q = L[0]
        for _, o in L[1:]:
            q["src"] |= o["src"]; q["n"] += o["n"]; q["pers"] += o["pers"]; q["der"] = max(q["der"], o["der"]); q["adr"] += o["adr"]; [q["x"].setdefault(a, b) for a, b in o["x"].items()]
        morale = re.search(r"\b(?:SRL|SRLCV|SA|SACV|COOPERATIVA|ASOCIACION|FUNDACION|CONSORCIO|UNIVERSIDAD|BANCO)\b", k)
        T.append(("N-" + hashlib.sha1(s.encode()).hexdigest()[:12], None, k, q["noms"][k][0], q, [e[0] for e in L[1:]], False if morale else (True if q["pers"] * 2 > q["n"] else None)))
    print(f"[hn] {len(M)} numéros fiscaux, {joint} noms réunis à un numéro, {detaches} noms détachés d'un numéro mal saisi, {len(reste)} noms sans numéro ; écartés {dict(B.c)}", flush=True)
    O = []; NOM = {"SEFIN": S_OCDS, "ONCAE": S_OCDS, "IAIP": S_OCDS, "SISOCS": S_OCDS, "CERT": S_CERT, "EXO": S_EXO, "CNBS": S_CNBS}; L1 = " ; ".join(lic)
    for num, z, k, C, q, autres, ind in T:
        adr = q["adr"].most_common(1)[0][0] if q["adr"] and ind is not True else None; U = sans(adr or "").upper(); v = next((v for r, v in VRE if r.search(U)), None); S = list(dict.fromkeys(NOM[s] for s in sorted(q["src"])))
        f = next((f for r, f in FORMES if re.search(r, k)), None) or ("Comerciante individual" if ind else "(entreprise, forme non précisée)")
        nom = sorted(C.items(), key=lambda c: (-c[1], c[0]))[0][0]; A = [a for a in dict.fromkeys(autres) if a != k and nu(a) != nu(k)][:5]
        O.append({"numero": num, "numero_registre": z, "nom": nom, "forme_brute": f, "statut": "autre", "ville": v, "individuelle": ind, "pays": "hn", "activite_brute": q["x"].get("activite"), "source": " + ".join(S), "licence": " ; ".join(([L1] if S_OCDS in S else []) + ([SANS] if set(S) - {S_OCDS} else [])),
                  "x_adresse": adr, "x_region": DEPS[int(z[:2]) - 1] if z else None, "x_autres_noms": " | ".join(A) or None, "x_derniere_mention": q["der"] or None, "x_regime_fiscal": q["x"].get("regime"), "x_certifie_oncae": q["x"].get("certifie_oncae")})
    o = R.pd.DataFrame(O); o["id"] = "hn:" + o["numero"]; connus = {ancienne_cle(n) for q in list(M.values()) + list(N.values()) for v in q["noms"].values() for n in v[0]} | {simple(n) for n in o["nom"]} | {k for q in list(M.values()) + list(N.values()) for k in q["noms"]}
    return o, connus


def avec_base(R, o, connus):   # une société de la base d'avant dont aucun nom n'a été relu est gardée
    try:
        R.r2().download_file("openfirm-site", "_state/europe/hn/entreprises.parquet", "/tmp/hn-a.parquet")
    except Exception as e:
        if "404" in str(e) or "NoSuchKey" in str(e):
            return o
        raise
    a = R.pd.read_parquet("/tmp/hn-a.parquet"); a = a[~a["source"].fillna("").str.startswith("GLEIF") & ~a["id"].isin(set(o["id"]))]; nums = set(o["numero_registre"].dropna())
    g = a[~a["nom"].map(lambda n: ancienne_cle(n) in connus or simple(propre(n)) in connus or len(simple(propre(n))) < 3)].copy(); z = g["numero_registre"].map(lambda i: rtn(i)[1]); g["numero_registre"] = z
    g = g[~z.isin(nums) | z.isna()]; print(f"[hn] base d'avant : {len(a)} sociétés, {len(g)} sans aucun nom relu, gardées", flush=True)
    return R.pd.concat([o, g.reindex(columns=[c for c in g.columns if c in R.COLS])], ignore_index=True)


def sonde(R):
    B, lic = lire_tout(R); print(lic); o, connus = assembler(R, B, lic); print("lignes", len(o), "avec RTN", int(o["numero_registre"].notna().sum()), "individuelle", o["individuelle"].value_counts(dropna=False).to_dict())
    print(o.notna().mean().round(3).to_dict()); print(o["forme_brute"].value_counts().to_dict()); print(o["source"].value_counts().head(12).to_dict()); print("villes", o["ville"].value_counts().head(8).to_dict(), "doublons id", int(o["id"].duplicated().sum()))
    c = ["numero", "nom", "forme_brute", "ville", "x_autres_noms", "x_regime_fiscal", "x_certifie_oncae", "individuelle"]; m = o["numero_registre"].notna()
    print(o[m].sample(25, random_state=1)[c].to_string(max_colwidth=70)); print(o[~m & o["individuelle"].ne(True)].sample(40, random_state=2)[["nom", "forme_brute", "x_regime_fiscal", "x_certifie_oncae", "individuelle"]].to_string(max_colwidth=70))
    a = avec_base(R, o, connus); print("total", len(a)); print(a[len(o):]["nom"].head(20).tolist())
    P = R.Poli()
    for u in ("https://sure.sinap.hn/robots.txt", "https://oficinavirtual.sar.gob.hn/robots.txt", "http://h1.honducompras.gob.hn/robots.txt", "https://www.ip.gob.hn/robots.txt", "https://datos.gob.hn/robots.txt", "https://www.gaceta.hn/robots.txt", "https://www.aduanas.gob.hn/robots.txt"):   # une vérification : pourquoi ces règles ne se lisent pas
        import urllib.request
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=30) as r:
                print("ROBOTS", u, r.status, r.read(300))
        except Exception as x:
            print("ROBOTS", u, type(x).__name__, str(x)[:160])

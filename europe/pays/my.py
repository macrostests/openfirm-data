"""31.12 : Malaisie. Le registre (SSM) est payant et son site ne répond pas à nos machines (délai dépassé). Base réunie à partir de listes officielles :
CIDB (def malaisie de recolte.py, gardée telle quelle), Suruhanjaya Tenaga ECOS (entrepreneurs électriciens, avec le numéro SSM), MyProcurement (attributaires des marchés publics),
TEDUH (promoteurs immobiliers), ministère de la Santé (pharmacie, restauration certifiée). PARTIEL. Ni téléphone, ni adresse électronique, ni personne compétente."""
# MOTAC (www.motac.gov.my, agences de voyage et hôtels) : lecture privée acceptée par Louis le 31.12.2026 à 18 h 02 (carte « Oui, ces cinq listes »), pour ce seul site. PAS LU : le 01.01.2027, connexion refusée à la
# quatrième demande d'un essai ; pas de nouvel essai sans décision. Listes : POST /wp-admin/admin-ajax.php (action motac_semakan_filter ; kategori agensi-pelancongan-tobtab, agensi-pelancongan-umrah, hotel-berdaftar, penggredan-hotel).
# Son robots.txt interdit /wp-admin/ mais autorise nommément /wp-admin/admin-ajax.php : d'après la RFC 9309, cette adresse est donc permise.
import collections, hashlib, html, io, json, re, time, urllib.error, urllib.parse, urllib.request

ECOS = "https://ecos.st.gov.my/ReportAdmin-portlet/html/reportcustom/ajax/getSenaraiKontraktorBerdaftar.jsp"
TEDUH = "https://teduh.kpkt.gov.my/api/developer-swasta?page={}&per_page=100"
MARCHES = "https://myprocurement.treasury.gov.my/procurements/fetch?type={}&category={}&itemsPerPage=100&page={}"
CATEGORIES = (("archive", "results-tender"), ("archive", "results-quotation"), ("results", "tender"), ("results", "quotation"), ("archive", "direct-negotiations"))
FSQ = "https://hq.moh.gov.my/fsq/"
MOTS = re.compile(r"(?i)\b(?:s\.?/?b|sdn|bhd|berhad|plt|resources?|jaya|maju|bina|binaan|empire|works?|karya|perniagaan|pembinaan|kejuruteraan|usaha|global|builders?|development|contractors?|kontraktor|elektrik\w*|electric\w*|mechanical|machinery|maintenance|landscape|renovation|design\w*|decor\w*|interior|air-?cond\w*|cool\w*|power|energy|steel|metal|welding|plumbing|management|marketing|network|synergy|utama|perkasa|gemilang|warisan|niaga|perusahaan|koperasi|syarikat|pertubuhan|persatuan|yayasan|concept|creative|creation|legacy|venture|vision|mega|multi\w*|teknik|techni\w*|tech|teknologi|serv[ia]s|sales|hardware|properties|projects?|partners?|integrated|dynamic|logistic\w*|tools|rental|hire|glass|aluminium|furniture|kitchen|roof\w*|paint\w*|piling|crane|scaffold\w*|security|solar|communications?|telecom\w*|infra\w*|consortium|restoran|restaurant|caf[eé]|kafe|katering|catering|bakery|roti|bakeri|food|foods|makanan|dewan|kitchen|perunding|akitek|jurutera|percetakan|print\w*|stationery|alat tulis|kedai|stationers|medic\w*|perabot|motor|auto\w*|car|agro\w*|farm|ladang|kilang|cleaning|pembersihan|pengangkutan|travel|tours|kreatif|studio|media|digital|data|computer|komputer|software|scientific|saintifik|equipment|peralatan|universiti|kolej|college|academy|akademi|institut\w*|enterprise|trading|entp?r?)\b")
PERSONNE = re.compile(r"(?i)\b(?:bin|binti|bte|bt|a/l|a/p|s/o|d/o|anak)\b")


class Refus(Exception):
    pass


POLI = []


def lire(R, u, essais=5):
    """R.Poli fait les contrôles (robots.txt, rythme, arrêt du site au premier refus) ; seules une panne de réseau ou une erreur 5xx sont retentées."""
    if not POLI:
        POLI.append(R.Poli(pause=1.3))
    for k in range(essais):
        time.sleep(40 * k)
        try:
            c, _, b = POLI[0].lire(u, entetes={"Accept": "*/*"}, timeout=240)
        except R.Refus as e:
            raise Refus(str(e))
        except Exception as e:
            print(f"[my] {type(e).__name__}, nouvel essai", flush=True); continue
        if c == 200:
            return b
        if c < 500:
            raise Refus(f"HTTP {c}")
        print(f"[my] HTTP {c}, nouvel essai", flush=True)
    raise Refus("sans réponse")


def net(c):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c or ""))).strip(" :-\u00a0")


def cle(n):   # SENDIRIAN BERHAD, SDN. BHD. et SDN BHD : même société
    return re.sub(r"\W+", "", re.sub(r"\bSDN\b\W*\bBERHAD\b", "SDN BHD", re.sub(r"\bSENDIRIAN\b\W*\b(?:BERHAD|BHD)\b", "SDN BHD", str(n or "").upper())))


def personne(n):
    return bool(PERSONNE.search(n)) and not re.search(r"(?i)\b(?:sdn|bhd|enterprise|trading|construction|resources|services|syarikat|perniagaan)\b", n)


def societe(R, n):
    return len(n) > 3 and bool(R.SOCIETE.search(n) or MOTS.search(n)) and not personne(n)


def code(prefixe, *v):
    return prefixe + "-" + hashlib.sha256("|".join(v).encode()).hexdigest()[:14].upper()


def numero_ssm(t):
    """Numéro du registre : nouveau format (12 chiffres : année 4, type 2, suite 6) ou ancien (chiffres et lettre). Un numéro d'identité de personne n'est jamais gardé."""
    t = str(t or "").upper(); m = re.search(r"(?<!\d)((?:18|19|20)\d{2}0[1-6]\d{6})(?!\d)", re.sub(r"[ -]", "", t))
    if m and int(m.group(1)[:4]) <= time.localtime().tm_year:
        return m.group(1)
    m = re.fullmatch(r"([A-Z]{0,4}\d{3,9})-?([A-Z]{1,2})", re.sub(r"[^A-Z0-9-]", "", t))
    return f"{m.group(1)}-{m.group(2)}" if m else None


def forme(n, num=None):
    if re.search(r"(?i)\b(?:SDN|SENDIRIAN|S/B)\b", n):
        return "Sendirian Berhad (Sdn. Bhd.)"
    if re.search(r"(?i)\b(?:BERHAD|BHD)\b", n):
        return "Berhad (Bhd.)"
    if re.search(r"(?i)\bPLT\b", n):
        return "Perkongsian Liabiliti Terhad (PLT)"
    if re.search(r"(?i)\bKOPERASI\b", n):
        return "Koperasi"
    return "Perniagaan (entreprise individuelle ou société de personnes)" if num and re.fullmatch(r"\d{4}03\d{6}", num) else "(entreprise, forme non précisée)"


MOIS = {"jan": 1, "feb": 2, "mac": 3, "mar": 3, "apr": 4, "mei": 5, "may": 5, "jun": 6, "jul": 7, "ogo": 8, "aug": 8, "sep": 9, "okt": 10, "oct": 10, "nov": 11, "dis": 12, "dec": 12}


def jour(t):
    e = re.search(r"(\d{1,2})[ -/]+([A-Za-z]{3})[A-Za-z]*[ -/,]+(\d{4})", str(t or "")); a = re.fullmatch(r"\s*(\d{4})/(\d{2})/(\d{2}).*", str(t or ""))
    if e and e.group(2).lower() in MOIS:
        return f"{e.group(3)}-{MOIS[e.group(2).lower()]:02d}-{int(e.group(1)):02d}"
    if a:
        return "-".join(a.groups())
    m = re.search(r"(\d{1,2})[/.-](\d{1,2})[/.-](\d{4})", str(t or "")); n = re.search(r"(\d{4})-(\d{2})-(\d{2})", str(t or ""))
    return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else (n.group(0) if n else None)


def electriciens(R):
    x = lire(R, ECOS + "?P_PEJABATST=&P_KONTRAKTOR=&P_SYARIKAT=&P_SSM=&P_NEGERI=&P_NAMA=&P_SIJIL=").decode("utf-8", "replace"); auj = time.strftime("%Y-%m-%d")
    L = []; C = collections.Counter()
    for t in re.split(r"(?i)<tr\b", x)[1:]:
        d = [net(c) for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", t)]
        if len(d) != 13:
            C["lignes d'une autre forme"] += 1; continue
        num = numero_ssm(d[5]); C["avec numéro lisible"] += bool(num); C["12 chiffres"] += bool(num and num.isdigit())
        if personne(d[4]) or not (num or societe(R, d[4])):
            C["écartées"] += 1; continue
        fin = jour(d[9]); C["date lisible"] += bool(fin)
        L.append({"nom": d[4], "numero_registre": num, "numero": num or code("ST", cle(d[4]), d[11]), "statut": "actif" if fin and fin >= auj else "autre", "ville": d[10].title() or None, "activite_brute": d[2] or None, "x_region": d[11] or None,
                  "x_licence_fin": fin, "x_classe_electricite": d[3] or None, "source": "Malaisie, Suruhanjaya Tenaga (ECOS), entrepreneurs électriciens inscrits"})
    print(f"[my] ECOS : {len(L)} lignes ; {dict(C)}", flush=True)
    if len(L) < 15000:
        raise RuntimeError("my : ECOS incomplet")
    return L


def promoteurs(R, pages=999, duree=5000):
    L = []; p = n = 1; auj = time.strftime("%Y-%m-%d"); t0 = time.time(); F = collections.Counter()
    while p <= min(n, pages):
        if time.time() - t0 > duree:
            print(f"[my] TEDUH : arrêt à la page {p} sur {n} après {duree} s", flush=True); break
        if p in (2, 3) or p % 10 == 0:
            print(f"[my] TEDUH : page {p} sur {n}, {time.time() - t0:.0f} s", flush=True)
        j = json.loads(lire(R, TEDUH.format(p))); n = j["meta"]["last_page"]; tot = j["meta"]["total_developers"]
        for d in j["data"]:
            nom = net(d.get("namaPemaju")); fin = jour(d.get("lesenTamat")); F[re.sub(r"[A-Za-z]", "a", re.sub(r"\d", "9", str(d.get("lesenTamat"))))[:30]] += 1
            if not d.get("kodPemaju") or not societe(R, nom):
                continue
            ad = net(d.get("alamatPerniagaan") or d.get("alamatDaftar")); cp = re.search(r"\b(\d{5})\b(?!.*\b\d{5}\b)", ad)
            L.append({"nom": nom, "numero": "KPKT-" + str(d["kodPemaju"]).strip(), "statut": "actif" if fin and fin >= auj else "autre", "activite_brute": "Promoteur immobilier (pemaju perumahan)", "code_postal": cp.group(1) if cp else None, "x_adresse": ad if len(ad) > 5 else None,
                      "x_site": d.get("lamanWebUrl") or None, "x_licence_fin": fin, "x_projets": str(d.get("jumlahProjek") or "") or None, "source": "Malaisie, Jabatan Perumahan Negara (TEDUH), promoteurs immobiliers"})
        p += 1
    print(f"[my] TEDUH : écriture des dates {F.most_common(4)}", flush=True); print(f"[my] TEDUH : {len(L)} promoteurs sur {tot} annoncés, {sum(l['statut'] == 'actif' for l in L)} avec une licence en cours, {sum(bool(l['x_licence_fin']) for l in L)} dates lisibles", flush=True)
    return L


def sante(R):
    L = []; an = time.localtime().tm_year
    for n, a in (("manufacturers", "Fabrication de produits pharmaceutiques"), ("importers", "Importation de produits pharmaceutiques"), ("wholesalers", "Commerce de gros de produits pharmaceutiques")):
        d = R.pd.read_csv(io.BytesIO(lire(R, f"https://storage.data.gov.my/healthcare/pharmaceutical_{n}.csv")), dtype=str).fillna(""); d = d.sort_values("license_year") if "license_year" in d else d
        for r in d.to_dict("records"):
            if societe(R, r["company"]):
                L.append({"nom": net(r["company"]), "numero": code("NPRA", cle(r["company"])), "statut": "actif" if (r.get("license_year") or str(an)) >= str(an) else "autre", "code_postal": r["postcode"] or None, "activite_brute": a, "x_region": r["state"] or None, "x_adresse": net(r["address"]) or None,
                          "source": "data.gov.my, Ministry of Health (NPRA), entreprises pharmaceutiques", "licence": "CC BY 4.0 (data.gov.my)"})
    print(f"[my] pharmacie : {len(L)} lignes", flush=True); auj = time.strftime("%Y-%m-%d")
    for w, a, s in (("senarai-pemegang-sijil-trust-mycatering", "Traiteur", "certificat Trust MyCatering"), ("senarai-premis-mendapat-pengiktirafan-bess", "Restauration", "certificat BeSS")):
        x = lire(R, FSQ + w).decode("utf-8", "replace"); q = sorted({html.unescape(v) for v in re.findall(r'href="(/fsq/xs/dl\.php\?filename=[^"]+\.xlsx)"', x) if "+" not in v})
        if not q:
            print(f"[my] {s} : fichier introuvable", flush=True); continue
        t = R.pd.read_excel(io.BytesIO(lire(R, "https://hq.moh.gov.my" + q[-1].replace(" ", "%20"))), header=None, dtype=str).fillna(""); h = next(i for i in range(12) if t.iloc[i].str.upper().str.contains("NAMA SYARIKAT").any()); E = [re.sub(r"\s+", " ", str(c)).upper() for c in t.iloc[h]]
        col = lambda *M: next((i for m in M for i, e in enumerate(E) if m in e), None); cn, cr, cd, ca = col("NAMA SYARIKAT"), col("NEGERI"), col("DAERAH"), col("ALAMAT PREMIS", "ALAMAT TEMPAT", "ALAMAT"); cf = col("TARIKH LUPUT", "TARIKH TAMAT"); k = 0
        for r in t.iloc[h + 1:].itertuples(index=False):
            nom = net(r[cn])
            if not societe(R, nom):
                continue
            ad = net(r[ca]); cp = re.search(r"\b(\d{5})\b", ad); fin = jour(r[cf]) if cf is not None else None; k += 1
            L.append({"nom": nom, "numero": code("KKM", cle(nom), r[cd].upper().strip()), "statut": "actif" if fin and fin >= auj else "autre", "code_postal": cp.group(1) if cp else None, "ville": net(r[cd]).title() or None, "activite_brute": a, "x_region": net(r[cr]).title() or None,
                      "x_adresse": ad if len(ad) > 5 else None, "x_licence_fin": fin, "source": f"Malaisie, Kementerian Kesihatan, {s}"})
        print(f"[my] {s} : {k} entreprises gardées sur {len(t) - h - 1} lignes", flush=True)
    return L


def attributaires(x):
    """[(nom, date d'affichage)] d'une page de résultats ; le tableau et la carte donnent deux fois la même chose, seul le tableau est lu."""
    S = []
    for b in re.split(r'<div x-data="\{ selected', x)[1:]:
        m = re.search(r"Tarikh (?:Paparan Keputusan|Permohonan):?\s*(\d{2}/\d{2}/\d{4})", net(b)); j = jour(m.group(1)) if m else None
        N = [net(c[1]) for c in (re.findall(r"(?is)<td[^>]*>(.*?)</td>", t) for t in re.split(r"(?i)<tr\b", b)[1:]) if len(c) >= 3] or [net(q) for q in re.findall(r"(?is)Nama Syarikat</span>(.*?)</div>", b)]
        S += [(n[:200], j) for n in N if n]
    return S


def marches(R, heures=3):
    """Environ 1 700 pages la première fois ; ensuite, seulement les résultats affichés depuis la dernière lecture. Noms gardés dans R2 (jamais public)."""
    C = "my-marches/etat.json"; E = R.r2_json(C) or {"noms": {}, "page": {}, "jusqua": {}, "vu": {}}
    garder = lambda: R.r2().put_object(Bucket="openfirm-site", Key="_state/europe/" + C, Body=json.dumps(E, ensure_ascii=False).encode()); t0 = time.time(); sauve = t0; print(f"[my] marchés : {len(E['noms'])} noms déjà lus", flush=True)
    try:
        for ty, ca in CATEGORIES:
            k = ty + "/" + ca; p = E["page"].get(k, 1); lim = E["jusqua"].get(k, "0"); n = p; lus = 0
            while p <= n:
                if time.time() - t0 > heures * 3600:
                    raise Refus("temps écoulé, suite au prochain passage")
                try:
                    j = json.loads(lire(R, MARCHES.format(ty, ca, p)))
                except ValueError:
                    raise Refus("réponse d'une autre forme")
                n = j["lastPage"]; A = attributaires(j["html"]); lus += len(A); D = [d for _, d in A if d]
                for nom, d in A:
                    E["noms"][nom] = max(E["noms"].get(nom) or "", d or "")
                if D and max(D) > E["vu"].get(k, "0"):
                    E["vu"][k] = max(D)
                if p % 100 == 1:
                    print(f"[my] {k} : page {p} sur {n}, {j['total']} marchés, {len(A)} attributaires sur la page, {len(E['noms'])} noms", flush=True)
                p += 1; E["page"][k] = p
                if time.time() - sauve > 600:
                    garder(); sauve = time.time()
                if D and max(D) < lim:
                    break
            E["jusqua"][k] = E["vu"].get(k, "0"); E["page"][k] = 1; print(f"[my] {k} : fini, {lus} attributaires lus", flush=True)
    except Refus as e:
        print(f"[my] marchés, arrêt : {e} ; {E['page']}", flush=True)
    garder(); L = []; V = {}
    for nom, d in E["noms"].items():
        for q in re.split(r"\s*;\s*", nom):
            q = re.sub(r"\s*\((?:NO\.? ?)?[\d A-Z-]*\d{4,}[\d A-Z-]*\)\s*$", "", re.sub(r"^\d+[.)]\s*", "", q)).strip(" ,.")
            if societe(R, q) and len(q) < 120 and (d or "") >= V.get(cle(q), ("", ""))[1]:
                V[cle(q)] = (q, d or "")
    for c, (q, d) in V.items():
        L.append({"nom": q, "numero": code("MP", c), "statut": "autre", "x_dernier_marche_public": d or None, "source": "Malaisie, Kementerian Kewangan (MyProcurement), attributaires de marchés publics"})
    print(f"[my] marchés : {len(E['noms'])} noms lus, {len(L)} entreprises gardées", flush=True)
    return L


def reunir(R, L):
    """Base d'avant d'abord (rien n'en disparaît), puis les listes. Même société : même numéro, ou même nom pour une société de capitaux ; pour un nom commercial, même nom et ville compatible."""
    pd = R.pd; s3 = R.r2(); s3.download_file("openfirm-site", "_state/europe/my/entreprises.parquet", "/tmp/my-av.parquet"); a = pd.read_parquet("/tmp/my-av.parquet"); av = len(a)
    try:
        s3.download_file("openfirm-site", "_state/europe/my/details.parquet", "/tmp/my-det.parquet"); t = pd.read_parquet("/tmp/my-det.parquet"); t = t.rename(columns={c: "x_" + c for c in t.columns if c != "id"}); a = a.merge(t.drop_duplicates("id"), on="id", how="left"); print(f"[my] détails d'avant : {list(t.columns)}", flush=True)
    except Exception as e:
        print(f"[my] détails d'avant : {type(e).__name__}", flush=True)
    a = a[~a["source"].fillna("").str.startswith("Annuaire Peppol")]; T = a.astype(object).where(a.notna(), None).to_dict("records"); base = len(T)
    ids = {}; nums = {}; noms = collections.defaultdict(list); C = collections.Counter()
    corp = lambda c: bool(re.search(r"(?:SDNBHD|BHD|BERHAD|PLT)$", c)); v = lambda x: re.sub(r"\W+", "", str(x or "").upper())
    def noter(r):
        ids[r["id"]] = r; noms[cle(r["nom"])].append(r)
        if v(r.get("numero_registre")):
            nums[v(r["numero_registre"])] = r
    for r in T:
        noter(r)
    for l in L:
        l["id"] = "my:" + l["numero"]; c = cle(l["nom"]); num = v(l.get("numero_registre")); r = ids.get(l["id"]) or (nums.get(num) if num else None)
        if not r:
            S = [q for q in noms.get(c, []) if not (num and v(q.get("numero_registre")) and v(q["numero_registre"]) != num)]
            if corp(c):
                r = S[0] if S else None
            else:
                S = [q for q in S if not l.get("ville") or not q.get("ville") or v(q["ville"]) == v(l["ville"])]; r = S[0] if S and (len(S) == 1 or l["numero"].startswith("MP-") or l.get("ville")) else (S[0] if S and not num else None)
        if r:
            C["reliées : " + l["source"][10:45]] += 1
            for k, x in l.items():
                if x and not r.get(k) and k not in ("id", "numero", "source", "licence", "statut"):
                    r[k] = x; C["champs ajoutés"] += 1
            if v(r.get("numero_registre")):
                nums[v(r["numero_registre"])] = r
            if l["statut"] == "actif" and r["statut"] == "autre":
                r["statut"] = "actif"
            elif r["source"] == l["source"] and l.get("x_licence_fin") and l["x_licence_fin"] >= (r.get("x_licence_fin") or ""):
                r["statut"] = l["statut"]; r["x_licence_fin"] = l["x_licence_fin"]
            continue
        r = {"pays": "my", "forme_brute": forme(l["nom"], l.get("numero_registre")), "licence": "publication officielle, licence non précisée", "individuelle": None, **l}; T.append(r); noter(r); C["ajoutées : " + l["source"][10:45]] += 1
    for r in T:
        n = v(r.get("numero_registre"))
        if re.fullmatch(r"(?:18|19|20)\d{2}0[1-6]\d{6}", n):
            r["x_annee_immatriculation"] = n[:4]
    d = pd.DataFrame(T); d = d.drop_duplicates("id").reset_index(drop=True); print(f"[my] base d'avant {av} ({base} hors Peppol), réunie {len(d)} ; {dict(C)}", flush=True)
    return d


INDIV_NOM = re.compile(r"(?i)\b(?:SDN|SENDIRIAN|S/B|BHD|BERHAD|PLT|LLP|KOPERASI|LIMITED|LTD)\b")
INDIV_FORMES = {"Sendirian Berhad (Sdn. Bhd.)", "Berhad (Bhd.)", "Perkongsian Liabiliti Terhad (PLT)", "Koperasi"}


def individuelles(R, d):
    """individuelle = False quand la source montre une société : forme dans le nom, ou numéro SSM de société (12 chiffres de type 01, 02, 04, 05 ou 06 ; LLP ; ancien numéro de 4 à 7 chiffres et une lettre, 99 % de sociétés au CIDB,
    moins net chez ECOS, donc non retenu là). Type 03 = entreprise individuelle OU société de personnes : laissé vide, comme tout le reste."""
    t = d["numero_registre"].fillna("").astype(str).str.strip(); n = d["nom"].fillna("").astype(str); ecos = d["source"].fillna("").str.contains("Suruhanjaya Tenaga"); affaire = t.str.match(r"(?:18|19|20)\d{2}03\d{6}(?!\d)")
    M = {"nom": n.str.contains(INDIV_NOM), "forme": d["forme_brute"].isin(INDIV_FORMES), "numéro": t.str.match(r"(?:18|19|20)\d{2}0[12456]\d{6}(?!\d)") | t.str.contains(r"^LLP\d|\(LLP\d") | (t.str.fullmatch(r"\d{4,7}-[A-Z]") & ~ecos)}
    m = (M["nom"] | M["forme"] | M["numéro"]) & ~(affaire & ~M["nom"]); d = d.copy(); v = d["individuelle"].astype(object).where(d["individuelle"].notna(), None); v[m] = False; d["individuelle"] = v
    print(f"[my] individuelle : {int(m.sum())} sociétés sur {len(d)} ({ {k: int(x.sum()) for k, x in M.items()} }, numéro seul {int((M['numéro'] & ~M['nom'] & ~M['forme']).sum())}), {int(d['individuelle'].isna().sum())} vides", flush=True)
    return d


def listes(R, avec_marches):
    L = []; E = R.r2_json("my-marches/etat.json") or {}; suite = avec_marches and any(ty + "/" + ca not in E.get("jusqua", {}) for ty, ca in CATEGORIES)   # première lecture des marchés pas finie : tout le temps pour elle ; les promoteurs (77 minutes) gardent leur ligne d'avant
    for f in (electriciens, sante) + (() if suite else (promoteurs,)) + (((lambda R: marches(R, 4.2)) if suite else marches,) if avec_marches else ()):
        try:
            t0 = time.time(); L += f(R, 4) if f is promoteurs and not avec_marches else f(R); print(f"[my] {f.__name__} : {time.time() - t0:.0f} s", flush=True)
        except Refus as e:
            print(f"[my] {f.__name__} : arrêt, {e}", flush=True)
    return L


def sonde(R):
    """Essai de individuelles() sur la base en place ; rien n'est écrit."""
    E = R.r2_json("my-marches/etat.json") or {}; print("[my] marchés", len(E.get("noms", {})), E.get("page"), E.get("jusqua"), "délai demandé", R.robots("https://myprocurement.treasury.gov.my/").delai)
    R.r2().download_file("openfirm-site", "_state/europe/my/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); d = individuelles(R, a); print(R.pd.crosstab(d["source"].str[:60], d["individuelle"].isna()).to_string())
    d.to_parquet("/tmp/b.parquet", index=False); print(R.pd.read_parquet("/tmp/b.parquet")["individuelle"].value_counts(dropna=False).to_dict())


def recolte(R):
    d = individuelles(R, reunir(R, listes(R, True))); print(f"[my] sources {d['source'].value_counts().to_dict()} ; colonnes {[(c, int(d[c].notna().sum())) for c in d.columns]}", flush=True)
    R.ecrire("my", d, {"source": "listes officielles réunies (CIDB, Suruhanjaya Tenaga, Kementerian Kewangan, KPKT, Kementerian Kesihatan)", "licence": "publications officielles, licence non précisée ; data.gov.my : CC BY 4.0", "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "le registre (SSM) est payant ; entreprises du bâtiment, électriciens, promoteurs, attributaires de marchés publics, pharmacie et restauration certifiée, annuaire Peppol, LEI ; actif veut dire inscription ou licence en cours dans une de ces listes"})
    f = f"{R.SORTIE}/my/entreprises.parquet"; individuelles(R, R.pd.read_parquet(f)).to_parquet(f, index=False, compression="zstd")   # R.ecrire vient d'ajouter les lignes de l'annuaire Peppol

"""31.12 : Malaisie. Le registre (SSM) est payant et son site ne répond pas à nos machines (délai dépassé). Base réunie à partir de listes officielles :
CIDB (def malaisie de recolte.py, gardée telle quelle), Suruhanjaya Tenaga ECOS (entrepreneurs électriciens, avec le numéro SSM), MyProcurement (attributaires des marchés publics),
TEDUH (promoteurs immobiliers), ministère de la Santé (pharmacie, restauration certifiée). PARTIEL. Ni téléphone, ni adresse électronique, ni personne compétente."""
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


def lire(R, u, essais=5):
    if not R.permis(u):
        raise Refus("robots.txt")
    for k in range(essais):
        time.sleep(1.3 if not k else 40 * k)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, "Accept": "*/*"}), timeout=240) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 404, 429):
                raise Refus(f"HTTP {e.code}")
            print(f"[my] HTTP {e.code}, nouvel essai", flush=True)
        except Exception as e:
            print(f"[my] {type(e).__name__}, nouvel essai", flush=True)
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


def marches(R):
    """Environ 1 700 pages la première fois ; ensuite, seulement les résultats affichés depuis la dernière lecture. Noms gardés dans R2 (jamais public)."""
    C = "my-marches/etat.json"; E = R.r2_json(C) or {"noms": {}, "page": {}, "jusqua": {}, "vu": {}}
    garder = lambda: R.r2().put_object(Bucket="openfirm-site", Key="_state/europe/" + C, Body=json.dumps(E, ensure_ascii=False).encode()); t0 = time.time(); sauve = t0; print(f"[my] marchés : {len(E['noms'])} noms déjà lus", flush=True)
    try:
        for ty, ca in CATEGORIES:
            k = ty + "/" + ca; p = E["page"].get(k, 1); lim = E["jusqua"].get(k, "0"); n = p; lus = 0
            while p <= n:
                if time.time() - t0 > 3 * 3600:
                    raise Refus("temps écoulé, suite au prochain passage")
                j = json.loads(lire(R, MARCHES.format(ty, ca, p))); n = j["lastPage"]; A = attributaires(j["html"]); lus += len(A); D = [d for _, d in A if d]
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


def listes(R, avec_marches):
    L = []
    for f in (electriciens, sante, promoteurs) + ((marches,) if avec_marches else ()):
        try:
            t0 = time.time(); L += f(R, 4) if f is promoteurs and not avec_marches else f(R); print(f"[my] {f.__name__} : {time.time() - t0:.0f} s", flush=True)
        except Refus as e:
            print(f"[my] {f.__name__} : arrêt, {e}", flush=True)
    return L


def sonde(R):
    """MOTAC : conditions du site et forme des cartes ; base actuelle : numéros SSM et formes."""
    pd = R.pd; s3 = R.r2(); s3.download_file("openfirm-site", "_state/europe/my/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
    print("base", len(a), a["individuelle"].isna().sum(), a["forme_brute"].value_counts(dropna=False).head(12).to_dict())
    f = a["numero_registre"].fillna("").map(lambda t: "type " + t[4:6] if re.fullmatch(r"\d{12}", t) else re.sub(r"[A-Z]", "A", re.sub(r"\d", "9", t))); corp = a["nom"].fillna("").str.contains(r"(?i)\b(?:SDN|BHD|BERHAD|PLT)\b")
    print(pd.crosstab([a["source"].str[:45], f], corp).sort_values(True, ascending=False).head(45).to_string())
    E = R.r2_json("my-marches/etat.json") or {}; print("marchés", len(E.get("noms", {})), E.get("page"), E.get("jusqua"), E.get("vu"))
    P = R.Poli(pause=2, accord=("www.motac.gov.my",)); B = "https://www.motac.gov.my/"
    c, _, b = P.lire(B + "robots.txt"); print("robots", c, b[:800].decode("utf-8", "replace"))
    c, _, b = P.lire(B + "kategori-semakan-new/hotel-berdaftar/"); x = b.decode("utf-8", "replace"); U = sorted({u for u in re.findall(r'href="([^"]+)"', x) if re.search(r"(?i)dasar|penafian|terma|hak-?cipta|disclaimer|policy|privasi", u)}); print("page", c, len(b), "recaptcha" in x.lower(), U)
    for u in U[:6]:
        u = urllib.parse.urljoin(B, u)
        if urllib.parse.urlsplit(u).netloc == "www.motac.gov.my":
            c, _, b = P.lire(u); t = net(re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", b.decode("utf-8", "replace"))); print("==", u, c, [t[max(0, m.start() - 300):m.end() + 400] for m in re.finditer(r"(?i)hak ?cipta|salin|disalin|copyright|reproduc", t)][:5])
    for k in ("agensi-pelancongan-tobtab", "agensi-pelancongan-umrah", "hotel-berdaftar", "penggredan-hotel"):
        c, _, b = P.lire(B + "wp-admin/admin-ajax.php", data=urllib.parse.urlencode({"action": "motac_semakan_filter", "kategori": k, "search": "", "negeri": "", "klasifikasi": "", "jenis": "", "page": 1, "per_page": 200}).encode())
        d = json.loads(b)["data"]; h = d["html"]; K = h.split('<div class="motac-card">')[1:]; print("##", k, c, d.get("total"), len(K))
        for q in K[:3]:
            print(re.sub(r"\s+", " ", re.sub(r'(?is)<svg.*?</svg>|<div class="company-phone">.*?</div>', "", q))[:1300])


def recolte(R):
    d = reunir(R, listes(R, True)); print(f"[my] sources {d['source'].value_counts().to_dict()} ; colonnes {[(c, int(d[c].notna().sum())) for c in d.columns]}", flush=True)
    R.ecrire("my", d, {"source": "listes officielles réunies (CIDB, Suruhanjaya Tenaga, Kementerian Kewangan, KPKT, Kementerian Kesihatan)", "licence": "publications officielles, licence non précisée ; data.gov.my : CC BY 4.0", "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "le registre (SSM) est payant ; entreprises du bâtiment, électriciens, promoteurs, attributaires de marchés publics, pharmacie et restauration certifiée, annuaire Peppol, LEI ; actif veut dire inscription ou licence en cours dans une de ces listes"})

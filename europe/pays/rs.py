"""Serbie : le registre (APR) refuse nos demandes. Base partielle : organismes cités avec leur numéro (matični broj ou PIB) dans les jeux
ouverts d'autres administrations (data.gov.rs, data.poverenik.rs)."""
import hashlib, io, json, re, time, zipfile, urllib.error, urllib.parse, urllib.request

ARRET = set()


def lire(R, u, m=3000000, entetes=None):
    """robots.txt d'abord, une demande par seconde au plus, arrêt du site au premier 403 ou 429."""
    h = urllib.parse.urlsplit(u).netloc
    if h in ARRET:
        return None, "site arrêté"
    if not R.permis(u):
        return None, "robots.txt : non"
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(entetes or {})}), timeout=90) as r:
            return r.read(m), f"{r.status} {r.headers.get('Content-Type')} {r.headers.get('Content-Length')}"
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            ARRET.add(h)
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, f"{type(e).__name__} {str(e)[:100]}"


MOTS = re.compile(r"прив?ред|privred|preduze|предузе|друштв|drustv|društv|компаниј|kompanij|регист|regist|рачун|racun|račun|дужни|dužni|duzni|обвезни|obvezni|ПДВ|PDV|набавк|nabavk|корисни|korisni|подстица|podstic|субвенц|subvenc|лиценц|licenc|дозвол|dozvol|оператор|operator|увозни|uvozni|извозни|izvozni|послодав|poslodav|апотек|apotek|објек|objek|удруже|udruž|понуђа|добављ|dobavlj", re.I)


def catalogue(R):
    tout = []
    for p in range(1, 80):
        b, s = lire(R, f"https://data.gov.rs/api/1/datasets/?page_size=100&page={p}", 60000000)
        if not b:
            raise RuntimeError(f"catalogue data.gov.rs : page {p}, {s}")
        j = json.loads(b); tout += j["data"]
        if not j.get("next_page"):
            return tout


SODL = "Licence de données ouvertes serbe (sodl, data.gov.rs)"
CYR = dict(zip("абвгдђежзијклљмнњопрстћуфхцчџш", "a b v g d đ e ž z i j k l lj m n nj o p r s t ć u f h c č dž š".split()))


def lat(t):
    t = "".join(CYR.get(c, c) for c in str(t).lower())
    return t.translate(str.maketrans("čćžšđ", "cczsd"))


def cle(t):
    return re.sub(r"[^a-z0-9]", "", lat(t))


# rôle de chaque colonne, d'après son nom en lettres latines sans espaces ; le premier motif trouvé gagne
ROLES = {
    "mb": [r"mb", r"mbr", r"maticnibroj(organizacije|organizacij.*|preduzeca|firme|pravnoglica|produkcij.*)?", r"maticnibr", r"operatoridentificationnumber"],
    "pib": [r"pib", r"operatortaxidentificationnumber"],
    "nom": [r"punoposlovnoime", r"poslovnoime", r"nazivpreduzeca", r"preduzece", r"nazivnarucioca", r"operator", r"punnaziv(organizacije)?", r"nazivorganizacije", r"nazivsaveza.*", r"nazivudruzenja", r"nazivoperatera", r"produkcijaizdavac", r"naziv", r"ustanova"],
    "ville": [r"mesto", r"operatorcity", r"gradmesto", r"sediste(organizacije|sportske.*)?"],
    "region": [r"opstina", r"operatormunicipality"],
    "adresse": [r"adresa(organizacije|ibroj)?", r"ulicaibroj", r"operatoraddress"],
    "cp": [r"postanskibroj", r"operatorpostalcode"],
    "act": [r"sifradelatnosti", r"operatoractivitycode", r"sifrapreteznedelatnosti", r"preteznadelatnost"],
    "lieu_id": [r"identifikatormesta"], "debut": [r"datumregistracije"], "annee": [r"godina", r"createdate", r"datumposlednjeizmene"]}


def roles(L):
    K = [cle(c) if isinstance(c, str) else "" for c in L]; o = {}
    for r, M in ROLES.items():
        for m in M:
            i = next((i for i, k in enumerate(K) if re.fullmatch(m, k)), None)
            if i is not None:
                o[r] = i; break
    return o if "nom" in o and ("mb" in o or "pib" in o) else None


def pib_ok(v):   # clé de contrôle du numéro fiscal (ISO 7064, 11-10)
    if not re.fullmatch(r"\d{9}", v or ""):
        return False
    p = 10
    for c in v[:8]:
        p = ((int(c) + p) % 10 or 10) * 2 % 11
    return (11 - p) % 10 == int(v[8])


def tables(R, b, f):
    pd = R.pd
    if f == "zip" or (f == "csv" and b[:2] == b"PK"):
        with zipfile.ZipFile(io.BytesIO(b)) as z:
            for i in z.infolist():
                if i.filename.lower().endswith(".csv") and i.file_size < 200000000:
                    yield from tables(R, z.read(i), "csv")
        return
    if f == "csv":
        try:
            t = b.decode("utf-8-sig")
        except UnicodeDecodeError:
            t = b.decode("cp1250", "replace")
        l = t.split("\n", 1)[0]; sep = max("|;,\t", key=l.count)
        yield "csv", pd.read_csv(io.StringIO(t), sep=sep, header=None, dtype=str, engine="python", on_bad_lines="skip", names=range(l.count(sep) + 1), index_col=False)
    else:
        for k, t in pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str, engine="odf" if f == "ods" else None).items():
            yield k, t


GARDER = re.compile(r"udruz|privrednik|podstic|sufinans|javnog-interesa|javni-interes|poplave|otpad|zavrsni-racun-opstine-medvedja|spisak-nepokretnosti-opstine-raska")
ECARTER = re.compile(r"статистик|јавно здравље|одрживог|привредне регистре|електронске комуник|геодетски")


def construire(R):
    import collections
    pd = R.pd; V, bilan, sans = {}, collections.Counter(), {}; lieux = {}; t0 = time.time()

    def prendre(t, src, lic, date, rang):
        """Ajoute les lignes d'un tableau ; seulement nom, numéros, adresse, activité. Jamais de contact ni de responsable."""
        o = None
        for i in range(min(10, len(t))):
            o = roles(t.iloc[i].tolist())
            if o:
                break
        if not o:
            return 0
        n = 0; val = lambda l, r: re.sub(r"\s+", " ", str(l[o[r]])).strip() if r in o and isinstance(l[o[r]], str) else ""
        for l in t.iloc[i + 1:].itertuples(index=False, name=None):
            nom = val(l, "nom").strip(' ,;-"\'„“') if val(l, "nom").count('"') == 1 else val(l, "nom")
            m = re.sub(r"\.0$|[\s-]", "", val(l, "mb")); p = re.sub(r"\.0$|[\s-]", "", val(l, "pib"))
            m = m.zfill(8) if re.fullmatch(r"\d{7,8}", m) and m.strip("0") else ""   # 13 chiffres = numéro personnel : jamais gardé
            p = p if pib_ok(p) else ""
            if len(nom) < 3 or not re.search(r"[^\W\d_]{2}", nom) or not (m or p) or re.search(r"poljoprivredno gazdinstvo|^\d", lat(nom)):
                bilan["écartées"] += 1; continue
            a = re.search(r"(?:19|20)\d\d", val(l, "annee")); d = max(date if not a else a.group(0), "")
            x = {"nom": nom, "mb": m, "pib": p, "ville": val(l, "ville") or lieux.get(val(l, "lieu_id"), ""), "region": val(l, "region"), "adresse": val(l, "adresse"), "cp": val(l, "cp"), "act": val(l, "act"), "debut": val(l, "debut"), "src": src, "lic": lic, "vu": d, "rang": rang}
            V.setdefault((src, m or "P" + p), []).append(x); n += 1
        bilan[src] += n
        return n

    cat = catalogue(R)
    # 1. Commissaire à l'information : registre central des traitements (tenu à jour), catalogue des autorités
    for u, nom in (("https://data.poverenik.rs/dataset/d04be914-131a-4f9d-b80d-efa133c1ac0c/resource/b561f660-f9ce-4661-9492-2e962b8f73b6/download/centralniregistar.csv", "Poverenik, registre central des fichiers"),
                   ("https://data.poverenik.rs/dataset/c27210a9-571f-4434-9212-890c5209e4d6/resource/968d9630-adcc-4a57-978f-0f6b3e895a02/download/katalog.csv", "Poverenik, catalogue des autorités publiques")):
        b, s = lire(R, u, 200000000)
        if not b:
            raise RuntimeError(f"{nom} : {s}")
        for k, t in tables(R, b, "csv"):
            print("[rs]", nom, t.shape, [str(c)[:25] for c in t.iloc[0].tolist()][:30], "retenues", prendre(t, nom, "CC BY 4.0", "", 1), flush=True)
    # 2. Jeux de data.gov.rs
    fichiers = 0
    for d in cat:
        o = (d.get("organization") or {}).get("name") or "-"; ville = re.match(r"(Град|Општина|Градска) ", o); asso = d["slug"].startswith("periodichni-izveshtaj-o-broju-i-strukturi-organiza"); nab = d["slug"].startswith("podatsi-iz-oglasa-javnikh-nabavki")
        if ECARTER.search(o) or (ville and not GARDER.search(d["slug"])) or re.search(r"tsenovni|cenovni", d["slug"]):
            continue
        L = sorted(d["resources"], key=lambda x: 0 if "sifarnik-mesta" in x["url"] else 1)
        for x in L:
            f, u = str(x.get("format")).lower(), x["url"]
            if f not in ("csv", "xls", "xlsx", "ods", "zip") or not u.startswith("https://data.gov.rs/s/") or (x.get("filesize") or 0) > 45000000 or (f == "zip" and not nab):
                continue
            b, s = lire(R, u, 50000000); fichiers += 1
            if not b:
                print("[rs] non lu", d["slug"][:50], s); continue
            try:
                if "sifarnik-mesta.csv" in u:
                    for k, t in tables(R, b, "csv"):
                        h = [cle(c) for c in t.iloc[0].tolist()]; print("[rs] lieux", t.shape, h)
                        i = next((j for j, c in enumerate(h) if "identifikatormesta" in c or c in ("id", "idmesta", "identifikator")), 0); j = next(j for j, c in enumerate(h) if "naziv" in c and "opstin" not in c and "okrug" not in c)
                        lieux.update({str(l[i]).strip(): str(l[j]).strip() for l in t.iloc[1:].itertuples(index=False, name=None)})
                    continue
                src = "Associations et fondations (APR, publié par le Bureau pour la société civile)" if asso else "Bureau des marchés publics" if nab else f"data.gov.rs, {o}"
                a = re.findall(r"20[012]\d", x.get("title") or "")
                if nab:
                    a = re.findall(r"20[012]\d", u.rsplit("/", 1)[-1])
                n = sum(prendre(t, src, SODL, a[-1] if a else str(x.get("last_modified"))[:4] if not asso else "2019", 3 if nab else 2) for k, t in tables(R, b, f))
                if n > 300:
                    print("[rs]", o[:35], "|", d["slug"][:50], "|", f, "retenues", n, flush=True)
            except Exception as e:
                print("[rs] illisible", d["slug"][:50], f, type(e).__name__, str(e)[:80], flush=True)
    # 3. Un numéro d'inscription par numéro fiscal, puis une ligne par société
    P = {}
    for L in V.values():
        for x in L:
            if x["mb"] and x["pib"]:
                P.setdefault(x["pib"], collections.Counter())[x["mb"]] += 1
    S = {}
    for L in V.values():
        for x in L:
            m = x["mb"] or (P[x["pib"]].most_common(1)[0][0] if x["pib"] in P else "PIB" + x["pib"]); S.setdefault(m, []).append(x)
    out = []
    for m, L in S.items():
        L.sort(key=lambda x: (x["rang"], -int(x["vu"] or 0))); z = L[0]
        def un(c):   # valeur de la meilleure source ; les listes d'installations ne donnent un lieu que s'il est unique
            for r in L:
                if r[c] and ("заштиту животне" not in r["src"] or c in ("act", "pib") or len({cle(y[c]) for y in L if y[c]}) == 1):
                    return r[c]
            return None
        deb = next((r["debut"][:10] for r in L if re.match(r"\d{4}-\d\d-\d\d", r["debut"])), None); cp = un("cp"); ac = un("act")
        out.append({"id": "rs:" + m, "pays": "rs", "numero": m, "nom": z["nom"], "forme_brute": "Association ou fondation" if any(r["src"].startswith("Associations") for r in L) else None, "statut": "autre", "date_debut": deb, "date_fin": None,
                    "code_postal": cp if cp and re.fullmatch(r"\d{5}", cp) else None, "ville": un("ville"), "activite_brute": ac, "source": z["src"], "licence": z["lic"], "individuelle": bool(re.match(r"[56]\d{7}$", m) or re.search(r"\b(pr|preduzetnik|szr|str|sur|ztr|sztr)\b", lat(z["nom"]))),
                    "x_pib": un("pib"), "x_adresse": un("adresse"), "x_region": un("region"), "x_vu_le": max(r["vu"] for r in L) or None})
    df = pd.DataFrame(out)
    print("[rs] fichiers", fichiers, f"{time.time() - t0:.0f}s ; lignes par source", bilan.most_common(40))
    print("[rs] sociétés", len(df), "; numéro fiscal seul", int(df["numero"].str.startswith("PIB").sum()), "; individuelles", int(df["individuelle"].sum()), "; premiers chiffres", df["numero"].str[:1].value_counts().to_dict())
    print("[rs] remplissage", {c: round(float(df[c].notna().mean()), 3) for c in df.columns}, "; sources", df["source"].value_counts().head(25).to_dict(), "; noms en double", int(df["nom"].map(cle).duplicated().sum()), "; vu", df["x_vu_le"].value_counts().head(15).to_dict(), flush=True)
    return df


def sonde(R):
    construire(R)


def recolte(R):
    df = construire(R)
    if len(df) < 30000:
        raise RuntimeError(f"rs : {len(df)} sociétés seulement, une source manque, rien n'est écrit")
    df = R.avec_ancienne("rs", df)
    R.ecrire("rs", df, {"source": "Jeux ouverts d'administrations serbes (data.gov.rs, data.poverenik.rs)", "licence": SODL + " ; CC BY 4.0 (Poverenik)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                        "note": "partiel : organismes et entreprises cités avec leur numéro dans des jeux ouverts (associations actives en 2019, déclarants de déchets, acheteurs publics, registre des fichiers de données) ; statut inconnu ; registre APR non lu"})

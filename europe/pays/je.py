"""Jersey (et île de Man : im.py appelle ce fichier). Les deux registres sont fermés à la lecture automatique (Jersey répond 403, île de Man : contrôle anti-robot).
Base PARTIELLE réunie à partir de publications officielles d'autres pays, toutes ouvertes :
- Companies House (Royaume-Uni), personnes ayant le contrôle : les SOCIÉTÉS de Jersey ou de l'île de Man, avec leur numéro au registre d'origine (les personnes physiques ne sont jamais lues) ;
- Companies House, fichier des sociétés : sociétés et entités étrangères dont c'est le pays d'origine ;
- IRS (États-Unis), liste FATCA des institutions financières ; SEC (États-Unis), déclarants immatriculés dans le territoire ;
- GLEIF : la base d'avant, dont aucune ligne ne disparaît."""
import collections, csv, io, json, re, zipfile

CH, IRS, SEC = "https://download.companieshouse.gov.uk/", "https://apps.irs.gov/app/fatcaFfiList/data/FFIListFullCsv.zip", "https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip"
T = {"je": dict(nom="JERSEY", ici=re.compile(r"(?i)(?<!new )\bjersey\b|\bjfsc\b"), octets=(b"jersey", b"jfsc"), cp=re.compile(r"(?i)^JE\d"), sec="Y9", num=re.compile(r"\d{1,6}")),
     "im": dict(nom="ISLE OF MAN", ici=re.compile(r"(?i)\bisle of man\b|\bIOM\b|\bmanx\b"), octets=(b"isle of man", b"iom", b"manx"), cp=re.compile(r"(?i)^IM\d"), sec="Y8", num=re.compile(r"\d{1,6}[A-Z]"))}
NEUTRE = re.compile(r"(?i)united kingdom|\buk\b|great britain|england|wales|scotland|channel islands|^\W*$")
SOCIETE = re.compile(r"(?i)\b(?:limited|ltd|plc|p\.l\.c|llp|l\.l\.p|lp|l\.p|llc|l\.l\.c|inc|incorporated|corp|corporation|company|co|partnership|partners|pcc|icc|ic|pc|cell|fund|funds|unit trust|jput|gput|foundation|bank|holdings?|investments?|spv|s\.?a\.?r\.?l|gmbh|ag|n\.?v|b\.?v|s\.?a|sicav|scsp)\b")
PRIVE = re.compile(r"(?i)\b(?:settlements?|will trust|family trust|family|as trustees?|trustees? (?:of|for)|(?:the )?estate of|pension|retirement|rbs|employee benefit|ebt|mr|mrs|ms|miss|dr)\b")
FORMEL = re.compile(r"(?i)\b(?:limited|ltd|plc|llp|lp|llc|inc|corp|corporation|company|partnership|pcc|icc)\b\.?\W*$")


def cle(s):
    s = re.sub(r"[.'’]", "", (s or "").upper().replace("&", " AND "))
    for a, b in (("LIMITED PARTNERSHIP", "LP"), ("LIMITED", "LTD"), ("COMPANY", "CO"), ("CORPORATION", "CORP"), ("INCORPORATED", "INC"), ("PUBLIC LTD CO", "PLC")):
        s = re.sub(rf"\b{a}\b", b, s)
    return re.sub(r"[^\w]", "", re.sub(r"^\W*THE\b", "", s))


def numero(cc, v, forme="", nom=""):   # numéro au registre d'origine, ou None si la valeur n'en a pas la forme
    v = re.sub(r"[^A-Z0-9]", "", (v or "").upper()); part = bool(re.search(r"(?i)partnership|\bl\.?l?\.?p\b", f"{forme} {nom}"))
    if cc == "je":
        m = re.fullmatch(r"(LP|LLP|SLP|ILP|RC|JE)?0*([1-9]\d{0,5})", v)
        if not m:
            return None
        p = "" if m.group(1) in (None, "JE", "RC") else m.group(1)
        return (p or ("LP" if part else "")) + m.group(2)
    m = re.fullmatch(r"(?:IM|IOM)?0*([1-9]\d{0,5})([CVLFPB])", v)   # île de Man : six chiffres et une lettre (C : loi de 1931, V : loi de 2006, L : LLC, F : société étrangère)
    return m.group(1).zfill(6) + m.group(2) if m else None


propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" ,;") or None


def ville(s):
    s = propre(re.sub(r"(?i)\b(?:JE|IM)\d\w?\s*\d\w\w\b|,.*$", "", s or "")); s = re.sub(r"(?i)^(?:st\b\.?|saint\b) ?", "St ", s or "").strip(" .")
    s = re.sub(r"(?i) city$", "", s)
    if not s or re.fullmatch(r"(?i)(?:jersey|isle of man|iom|channel islands|not applicable|n/?a|\W*)", s):
        return None
    return " ".join(m if re.search("[a-z]", m) and not m.islower() else m.capitalize() for m in s.split(" "))


def psc(R, P, cc):   # seules les lignes de sociétés sont décodées
    t = T[cc]; page = P.lire(CH + "en_pscdata.html")[2].decode(); f = re.search(r'href="(persons-with-significant-control-snapshot-[\d-]+\.zip)"', page).group(1)
    if not R.permis(CH + f):
        raise R.Refus("robots.txt")
    R.telecharger(CH + f, "/tmp/psc.zip"); n = vus = ecart = 0; L = []
    with zipfile.ZipFile("/tmp/psc.zip") as z:
        for nom in z.namelist():
            for l in z.open(nom):
                n += 1
                if b'"kind":"corporate-entity' not in l:
                    continue
                b = l.lower()
                if not any(o in b for o in t["octets"]):
                    continue
                d = json.loads(l)["data"]; i = d.get("identification") or {}; a = d.get("address") or {}; pays = propre(i.get("country_registered")) or ""; lieu = f"{i.get('place_registered') or ''} | {i.get('legal_authority') or ''}"; vus += 1
                no = numero(cc, i.get("registration_number"), i.get("legal_form") or "", d.get("name") or ""); chez = bool(t["cp"].match(a.get("postal_code") or "")) or bool(t["ici"].search(a.get("country") or ""))
                # immatriculée ici : le pays le dit, ou il est vide ou vague et le registre cité le dit ; l'adresse seule ne suffit pas
                if not (t["ici"].search(pays) or (NEUTRE.search(pays) and (t["ici"].search(lieu) or (cc == "im" and no and chez)))):
                    ecart += 1; continue
                nm = propre(d.get("name"))
                if not nm or not (no or SOCIETE.search(nm)) or re.match(r"(?i)(?:mr|mrs|ms|miss|dr)\b", nm):
                    ecart += 1; continue
                L.append(dict(nom=nm, no=no, forme_brute=propre(i.get("legal_form")), code_postal=propre(a.get("postal_code")) if chez else None, ville=ville(a.get("locality")) if chez else None,
                              x_adresse=propre(", ".join(str(a[k]) for k in ("premises", "address_line_1", "address_line_2") if a.get(k))), x_loi=propre(i.get("legal_authority")), quand=d.get("notified_on") or "", cite=(json.loads(l).get("company_number"))))
    print(f"[{cc}] contrôle (Companies House) : {n} lignes, {vus} sociétés citant le territoire, {ecart} écartées, {len(L)} gardées, {sum(1 for q in L if q['no'])} avec numéro d'origine", flush=True)
    if n < 5_000_000 or not L:
        raise RuntimeError("fichier des personnes ayant le contrôle incomplet")
    G = collections.defaultdict(list)
    par = {}
    for q in L:   # le nom retrouve le numéro quand une autre ligne le donne
        if q["no"]:
            par.setdefault(cle(q["nom"]), collections.Counter())[q["no"]] += 1
    for q in L:
        k = cle(q["nom"]); G[par[k].most_common(1)[0][0] if k in par else "N:" + k].append(q)
    S = []
    for k, v in G.items():
        v.sort(key=lambda q: q["quand"], reverse=True); noms = collections.Counter(cle(q["nom"]) for q in v); best = max(noms, key=lambda c: noms[c]); r = dict(next(q for q in v if cle(q["nom"]) == best))
        for c in ("forme_brute", "code_postal", "ville", "x_adresse", "x_loi"):
            r[c] = r[c] or next((q[c] for q in v if q[c]), None)
        r["no"] = None if k.startswith("N:") else k; r["autres"] = set(noms) - {best}; r["x_societes_controlees_gb"] = str(len({q["cite"] for q in v}))
        r["source"] = "Companies House (Royaume-Uni), sociétés ayant le contrôle d'une société britannique"; r["licence"] = "données ouvertes gratuites de Companies House"; r["numero"] = r["no"] or "NOM-" + best[:60]; S.append(r)
    print(f"[{cc}]   {len(S)} sociétés différentes, {sum(1 for r in S if r['no'])} avec numéro, {sum(1 for r in S if r['autres'])} numéros portés par plusieurs noms", flush=True)
    return S


def etrangeres(R, P, cc):
    page = P.lire(CH + "en_output.html")[2].decode(); f = re.search(r'href="(BasicCompanyDataAsOneFile-[0-9-]+\.zip)"', page).group(1)
    if not R.permis(CH + f):
        raise R.Refus("robots.txt")
    R.telecharger(CH + f, "/tmp/gb.zip"); S = []; t = T[cc]; cat = collections.Counter()
    with zipfile.ZipFile("/tmp/gb.zip") as z, z.open(z.namelist()[0]) as h:
        for d in R.pd.read_csv(h, dtype=str, chunksize=400000):
            d.columns = [c.strip() for c in d.columns]; d = d[d["CountryOfOrigin"].fillna("").str.upper().str.strip().eq(t["nom"])]
            for q in d.to_dict("records"):
                g = lambda c: propre(q[c]) if isinstance(q.get(c), str) else None; cp = g("RegAddress.PostCode"); chez = bool(t["cp"].match(cp or "")); cat[g("CompanyCategory")] += 1; an = (g("IncorporationDate") or "")
                S.append(dict(nom=g("CompanyName"), no=None, numero="GB-" + q["CompanyNumber"], code_postal=cp if chez else None, ville=ville(g("RegAddress.PostTown")) if chez else None, x_adresse=propre(", ".join(x for x in (g("RegAddress.AddressLine1"), g("RegAddress.AddressLine2")) if x)),
                              x_numero_gb=q["CompanyNumber"], x_inscrite_gb_le="-".join(reversed(an.split("/"))) if an else None, x_activites=g("SICCode.SicText_1"), source="Companies House (Royaume-Uni), sociétés et entités étrangères inscrites", licence="données ouvertes gratuites de Companies House"))
    print(f"[{cc}] étrangères inscrites au Royaume-Uni : {len(S)} {dict(cat)}", flush=True)
    return S


def giin(R, P, cc):
    b = P.lire(IRS, timeout=900)[2]; z = zipfile.ZipFile(io.BytesIO(b)); S = []; n = ec = br = 0
    for q in csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8-sig", errors="replace")):
        if (q["CountryNm"] or "").strip().upper() != T[cc]["nom"]:
            continue
        n += 1; nm = propre(q["FINm"]); g = q["GIIN"].strip()
        if ".BR." in g:   # succursale d'une société d'ailleurs
            br += 1; continue
        if not nm or not SOCIETE.search(nm) or (PRIVE.search(nm) and not FORMEL.search(nm)) or re.search(r"(?i)\b(?:as )?trustees? (?:of|for)\b|estate of", nm):   # trusts et successions de particuliers : jamais gardés
            ec += 1; continue
        S.append(dict(nom=nm, no=None, numero="GIIN-" + g, x_giin=g, source="IRS (États-Unis), liste FATCA des institutions financières étrangères", licence="domaine public (gouvernement des États-Unis)"))
    print(f"[{cc}] liste FATCA : {n} lignes, {br} succursales et {ec} trusts ou noms sans forme de société écartés, {len(S)} gardées", flush=True)
    return S


def sec(R, P, cc):
    P.lire(SEC, maxi=1000); R.telecharger(SEC, "/tmp/sec.zip"); z = zipfile.ZipFile("/tmp/sec.zip"); S = []; c = T[cc]["sec"]; n = 0
    for f in z.namelist():
        if not f.startswith("CIK") or "-submissions-" in f:
            continue
        n += 1; h = z.open(f).read(6000).decode("utf-8", "replace")
        if f'"stateOfIncorporation":"{c}"' not in h:
            continue
        d = json.loads(z.read(f)); a = (d.get("addresses") or {}).get("business") or {}; chez = a.get("stateOrCountry") == c; nm = propre(d.get("name"))
        if not nm:
            continue
        S.append(dict(nom=nm, no=None, numero="CIK-" + str(int(d["cik"])), lei=propre(d.get("lei")), activite_brute=propre(d.get("sicDescription")), code_postal=propre(a.get("zipCode")) if chez else None, ville=ville(a.get("city")) if chez else None,
                      x_adresse=propre(", ".join(x for x in (a.get("street1"), a.get("street2")) if x)), x_cik=str(int(d["cik"])), autres={cle(q.get("name")) for q in d.get("formerNames") or []} - {""}, source="SEC EDGAR (États-Unis), déclarants immatriculés dans le territoire", licence="domaine public (gouvernement des États-Unis)"))
    print(f"[{cc}] SEC : {n} déclarants, {len(S)} immatriculés dans le territoire", flush=True)
    return S


def assembler(R, cc):
    pd = R.pd; P = R.Poli(); R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet")
    a = a[a["source"].fillna("").str.startswith("GLEIF")]; R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet")
    neuf = R.avec_gleif(cc, pd.DataFrame({c: pd.Series(dtype="object") for c in R.COLS})); neuf = neuf[~neuf["id"].isin(set(a["id"]))]; print(f"[{cc}] socle GLEIF : {len(a)} sociétés de la base d'avant, {len(neuf)} nouvelles", flush=True)
    B = [{k: (v if isinstance(v, (str, bool)) else None) for k, v in q.items()} for q in pd.concat([a, neuf], ignore_index=True).reindex(columns=R.COLS).to_dict("records")]
    nom, num, lei = {}, {}, {}
    def inscrire(r, n, autres=()):
        for k in (cle(r["nom"]), *autres):
            if k:
                nom.setdefault(k, r)
        if n:
            num.setdefault(n, r)
        if r.get("lei"):
            lei.setdefault(r["lei"], r)
    for r in B:
        r["individuelle"] = False if r["individuelle"] is None else r["individuelle"]; inscrire(r, numero(cc, r["numero_registre"], r["forme_brute"] or "", r["nom"] or ""))
    for lire in (psc, etrangeres, giin, sec):
        S = lire(R, P, cc); pn = pm = nv = 0
        for q in S:
            n = q.pop("no", None); autres = q.pop("autres", ()); r = num.get(n) if n else None
            if r is not None:
                pn += 1
            else:
                r = lei.get(q.get("lei")) if q.get("lei") else None; r = r if r is not None else nom.get(cle(q["nom"])); pm += r is not None
            if r is None:
                r = {**{c: None for c in R.COLS}, "pays": cc, "statut": "autre", "individuelle": False, **{k: v for k, v in q.items() if k not in ("quand", "cite")}, "id": f"{cc}:{q['numero']}", "numero_registre": n}; B.append(r); nv += 1
            else:
                for k, v in q.items():
                    if v and not r.get(k) and k not in ("numero", "source", "licence", "quand", "cite", "nom", "ville", "code_postal"):
                        r[k] = v
                if q.get("ville") and not r.get("ville") and not r.get("code_postal"):
                    r["ville"], r["code_postal"] = q["ville"], q.get("code_postal")
                if n and not r.get("numero_registre"):
                    r["numero_registre"] = n
            inscrire(r, n, autres)
        print(f"[{cc}] {lire.__name__} : {len(S)} lues, {pn} déjà connues par le numéro, {pm} par le nom ou le LEI, {nv} ajoutées ; base {len(B)}", flush=True)
    d = pd.DataFrame(B, dtype="object"); d = d.where(d.notna(), None); d = d.drop_duplicates("id"); d["ville"] = [ville(v) if isinstance(v, str) else None for v in d["ville"]]; X = [c for c in d.columns if c.startswith("x_")]; d = d[R.COLS + X]
    print(f"[{cc}] total {len(d)}, avec numéro de registre {int(d['numero_registre'].notna().sum())}, sans nom {int(d['nom'].isna().sum())}, ville {int(d['ville'].notna().sum())}, statuts {d['statut'].value_counts().to_dict()} ; remplissage {({c: int(d[c].notna().sum()) for c in X})}", flush=True)
    return d


def ecrire(R, cc):
    R.ecrire(cc, assembler(R, cc), {"source": "Companies House (Royaume-Uni), IRS et SEC (États-Unis), GLEIF", "licence": "données ouvertes de Companies House ; domaine public (États-Unis) ; CC0 1.0 (GLEIF)", "lu_le": __import__("time").strftime("%Y-%m-%d"), "partiel": True,
             "note": "le registre du territoire est fermé à la lecture automatique ; sociétés connues par des publications officielles étrangères : contrôle de sociétés britanniques, sociétés étrangères inscrites au Royaume-Uni, listes FATCA et SEC, LEI ; situation au registre connue seulement pour les sociétés avec LEI ; la liste FATCA et le LEI disent où la société est établie, parfois immatriculée ailleurs"})


def sonde(R):
    for cc in ("im", "je"):
        d = assembler(R, cc); n = d[~d["source"].str.startswith("GLEIF")]
        for s, g in n.groupby("source"):
            print(s, len(g)); print(g.sample(min(12, len(g)), random_state=1)[["numero", "nom", "forme_brute", "code_postal", "ville"]].to_string())
        print("villes", d["ville"].value_counts().head(25).to_dict()); print("lettres", d["numero_registre"].fillna("").str.replace(r"\d+", "9", regex=True).value_counts().head(20).to_dict())


def recolte(R):
    ecrire(R, "je")

"""Népal. Le registre (OCR) n'est pas lisible : la recherche publique de camis.ocr.gov.np répond « Currently this Feature is Not Available ».
Base partielle, réunie à partir de listes officielles publiques : agences de recrutement (DoFE), titulaires d'une licence de change (banque centrale),
sociétés exclues des marchés (PPMO), industries enregistrées (Department of Industry, annuaires statistiques). Ni dirigeant, ni propriétaire, ni téléphone, ni e-mail."""
import re, json, io, hashlib, collections, subprocess, urllib.parse

net = lambda v: re.sub(r"\s+", " ", str(v or "")).strip()
FORME = re.compile(r"(?i)\b(?:pvt|p\.?\s*v\.?\s*t|private|p\.?\s*ltd|ltd|limited|company|corporation|inc)\b|प्रा\.?\s*लि|प्रा\.?\s*ली|लिमिटेड|कम्पनी")
LICENCE = "non précisée (publication officielle népalaise)"
S_DOFE, S_NRB, S_PPMO, S_DOI = ("Department of Foreign Employment, agences de recrutement", "Nepal Rastra Bank, titulaires d'une licence de change",
                                "Public Procurement Monitoring Office, entreprises exclues des marchés", "Department of Industry, Industrial Statistics")
FX = ["https://www.nrb.org.np/contents/uploads/2026/11/List-of-FX-Licensed-Entities-Ashoj-2083.pdf", "https://www.nrb.org.np/contents/uploads/2026/05/FX-Licensed-Entities-2082_Chaitra-End-1.pdf"]
DOI = "20261201102607160 2025020420250239 20210424175309817 20210424175040797 2021042417484791 20210424174705980 2021042417452673 20210424174247519 2021042417444059 20210424174026606 20210424173833620 202104241733286 2021042417313575 20210424172905754 20210424172552267".split()
DISTRICTS = ("Achham Arghakhanchi Baglung Baitadi Bajhang Bajura Banke Bara Bardiya Bhaktapur Bhojpur Chitwan Dadeldhura Dailekh Dang Darchula Dhading Dhankuta Dhanusha Dolakha Dolpa Doti Gorkha Gulmi Humla Ilam Jajarkot Jhapa "
             "Jumla Kailali Kalikot Kanchanpur Kapilvastu Kaski Kathmandu Kavrepalanchok Khotang Lalitpur Lamjung Mahottari Makwanpur Manang Morang Mugu Mustang Myagdi Nawalparasi Nuwakot Okhaldhunga Palpa Panchthar Parbat Parsa Pyuthan "
             "Ramechhap Rasuwa Rautahat Rolpa Rukum Rupandehi Salyan Sankhuwasabha Saptari Sarlahi Sindhuli Sindhupalchok Siraha Solukhumbu Sunsari Surkhet Syangja Tanahun Taplejung Terhathum Udayapur").split()


def outils():
    subprocess.run("pip install -q pdfplumber", shell=True)


def cle(n):
    """Nom réduit : sans ponctuation ni forme (« Pvt. Ltd. », « P. Ltd. »), pour réunir la même société d'une liste à l'autre."""
    n = re.sub(r"&", " and ", net(n).lower()); n = re.sub(r"[.']", "", n); n = re.sub(r"[^a-z0-9\u0900-\u097f]+", " ", n)
    n = re.sub(r"\b(?:pvt|pvtltd|private|p|ltd|limited|lt)\b", " ", n); return re.sub(r"\s+", "", n)


def ville(a):
    a = net(a)
    m = re.match(r"([A-Z][A-Za-z ]{2,40}?)\s*(?:Sub-?\s*)?(?:Metropolit\w*|Municipality|Rural|Nagarpalika|N\.?P\.?)\b", a)
    if m: return m.group(1).strip()
    for d in DISTRICTS:
        if re.search(r"(?i)\b" + d + r"\b", a): return d
    for d, v in (("Tanahu", "Tanahun"), ("Bardia", "Bardiya"), ("Kavre", "Kavrepalanchok"), ("Dhanusa", "Dhanusha"), ("Chitawan", "Chitwan"), ("Sindhupalchowk", "Sindhupalchok"), ("Illam", "Ilam"), ("Pokhara", "Pokhara"), ("Birgunj", "Birgunj"), ("Biratnagar", "Biratnagar")):
        if re.search(r"(?i)\b" + d + r"\b", a): return v
    return None


def tableaux(b):
    import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as d:
        for i, p in enumerate(d.pages):
            T = p.extract_tables(); yield i + 1, (p.extract_text() or "") if T else "", T
            p.flush_cache()


def serre(l):
    """Cellules non vides, doublons voisins retirés (le nom est souvent répété en entier puis coupé)."""
    o = []
    for c in map(net, l):
        if not c: continue
        if o and not re.fullmatch(r"[\d,.]+", c) and (o[-1].startswith(c) or c.startswith(o[-1])): o[-1] = max(o[-1], c, key=len)
        elif not (o and o[-1] == c): o.append(c)
    return o


def dofe(P):
    U = "https://foreignjob.dofe.gov.np/Home/"; P.lire(U + "RecruitmentAgency"); j = json.loads(P.lire(U + "Get_RecruitmentAgency?PermissionNo=&Name=&StatusID=")[2]); print(f"[np] DoFE : {len(j)} agences", flush=True)
    for q in j:
        n, p = net(q.get("name")), net(q.get("permissionNo"))
        if len(n) < 3 or not p: continue
        a = net(q.get("address")); s = net(q.get("statusName"))
        yield {"numero": "DOFE-" + re.sub(r"[^\w]+", "-", p).strip("-"), "nom": n, "statut": "actif" if s == "Active" else "autre", "ville": ville(a), "activite_brute": "Agence de recrutement pour l'étranger", "source": S_DOFE, "individuelle": False, "x_adresse": a or None, "x_licence": p, "x_etat_licence": s or None}


def nrb(P):
    for k, u in enumerate(FX):
        c, e, b = P.lire(u, timeout=300)
        if b[:4] != b"%PDF": print("[np] NRB : pas de PDF", c, len(b)); continue
        n = 0; act = None
        for i, t, T in tableaux(b):
            for tb in T:
                for l in tb:
                    o = serre(l)
                    d = re.search(r"(\d\d?)/(\d\d?)/(\d{4})$", o[-1]) if o else None
                    if len(o) >= 3 and re.fullmatch(r"\d{1,4}\.?", o[0]) and re.search(r"[A-Za-z]{3}", o[1]) and d:
                        n += 1; a = o[2] if len(o) > 3 else None; fin = f"{d.group(3)}-{int(d.group(1)):02d}-{int(d.group(2)):02d}"
                        yield {"nom": o[1], "statut": "actif" if k == 0 and fin >= "2026-10-17" else "autre", "ville": ville(a), "activite_brute": None, "source": S_NRB, "x_adresse": a, "x_licence_change_jusqu_au": fin}
        print(f"[np] NRB : liste {k + 1}, {n} lignes", flush=True)


def ppmo(P):
    j = json.loads(P.lire("https://blacklist.ppmo.gov.np/api/info/company-list")[2])["data"]; print(f"[np] PPMO : {len(j)} lignes", flush=True)
    for q in j:
        n = re.sub(r"^श्री\s+", "", net(q.get("company_name")))
        if len(n) < 4 or re.search(r"(?i)\bJ\.?V\b|joint venture|/|जे\.?\s*भी|जे\.?\s*वी|संयुक्त उपक्रम", n): continue
        soc = bool(FORME.search(n)); a = net(q.get("address")); v = re.sub(r"\D", "", str(q.get("vat_pan_no") or ""))
        yield {"nom": n, "statut": "autre", "ville": ville(a), "activite_brute": net(q.get("procurement_category")) or None, "source": S_PPMO, "x_adresse": a or None, "x_pan": v if soc and len(v) == 9 else None}


def doi(P):
    for n in DOI:
        c, e, b = P.lire("https://doind.gov.np/uploads/notices/Notices-" + n + ".pdf", timeout=300); k = 0
        if b[:4] != b"%PDF": print("[np] DOI", n, c, "pas de PDF"); continue
        for i, t, T in tableaux(b):
            for tb in T:
                for l in tb:
                    o = serre(l)
                    if len(o) < 5 or not re.fullmatch(r"\d{1,4}\.?", o[0]): continue
                    deux = bool(re.search(r"(?i)(?:ltd|limited)\.?$", o[2]))   # certaines années donnent le propriétaire d'abord, parfois une société : la seconde colonne est alors la bonne
                    for r in ((2,) if deux else (1, 2)):
                        nom = re.sub(r"(?i)((?:pvt|p)\.?\s*\.?\s*ltd\.?).*$", r"\1", o[r])
                        if re.search(r"[\u0900-\u097f]|\(cid|\d{4}|[^\x00-\x7f]|(?i:\b(?:mr|ms|mrs|dr|incl)\b)", nom) or not re.search(r"[A-Za-z]{3}", nom): continue
                        if not re.search(r"(?i)(?:ltd|limited)\.?$", nom) or len(cle(nom)) < 6: continue
                        a = o[r + 1] if re.fullmatch(r"[A-Za-z .,()/0-9-]{4,60}", o[r + 1]) and re.search(r"[A-Za-z]{3}", o[r + 1]) and not FORME.search(o[r + 1]) else None
                        k += 1; yield {"nom": nom, "statut": "autre", "ville": ville(re.sub(r"-\s", "", a or "")), "activite_brute": None, "source": S_DOI, "individuelle": False, "x_adresse": a}
                        break
        print(f"[np] DOI {n} : {k} sociétés", flush=True)


def construit(R, P):
    L = []
    for f in (dofe, nrb, ppmo, doi):
        try:
            for q in f(P): L.append(q)
        except R.Refus as x:
            print(f"[np] {f.__name__} arrêté : {x}", flush=True)
            raise
    V = collections.OrderedDict()
    for q in L:
        q["nom"] = net(re.sub(r"(?i)^m/s\.?\s+", "", q["nom"])).strip(" ,;"); k = cle(q["nom"])
        if len(k) < 3: continue
        if k not in V: V[k] = q; continue
        v = V[k]
        if "numero" in q and v.get("numero") and q["numero"] != v["numero"]:   # deux permis au même nom : deux lignes
            V[k + "|" + q["numero"]] = q; continue
        for c, z in q.items():
            if z is not None and v.get(c) is None: v[c] = z
        if q["statut"] == "actif" and v["source"] != S_DOFE: v["statut"] = "actif"
    for k, q in V.items():
        q.setdefault("numero", "L-" + hashlib.sha1(k.encode()).hexdigest()[:12])
        if q.get("individuelle") is None and FORME.search(q["nom"]): q["individuelle"] = False
    d = R.pd.DataFrame(list(V.values())); d["pays"] = "np"; d["id"] = "np:" + d["numero"]; d["licence"] = LICENCE
    d["forme_brute"] = d["nom"].map(lambda n: "Private Limited" if re.search(r"(?i)\b(?:pvt|private|p)\b\.?\s*\.?\s*(?:ltd|limited)", n) else "Limited" if re.search(r"(?i)\b(?:ltd|limited)\b", n) else None)
    d = d.drop_duplicates("id"); print("[np] réuni", len(L), "->", len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict(), "avec ville", int(d["ville"].notna().sum()), "forme", int(d["forme_brute"].notna().sum()), flush=True)
    return d


def sonde(R):
    outils(); P = R.Poli(); d = construit(R, P)
    for s, g in d.groupby("source"): print("\n##", s); print(g[["numero", "nom", "statut", "ville", "x_adresse"]].sample(min(15, len(g)), random_state=2).to_string())


def recolte(R):
    outils(); d = construit(R, R.Poli())
    if len(d) < 6000 or d["source"].nunique() < 4:
        raise RuntimeError("np : listes incomplètes, rien n'est écrit")
    d = R.avec_ancienne("np", d)
    R.ecrire("np", d, {"source": "Listes officielles népalaises (DoFE, Nepal Rastra Bank, PPMO, Department of Industry)", "licence": LICENCE, "lu_le": "2027-01-01", "partiel": True,
                       "note": "Base partielle : le registre (Office of the Company Registrar) a fermé sa recherche publique. Statut inconnu pour les industries et les entreprises exclues des marchés ; « actif » = licence en cours. Avec les titulaires de contrats de la Banque mondiale et les LEI de la base d'avant."})

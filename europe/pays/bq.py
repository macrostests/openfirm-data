"""01.01.2027 : Pays-Bas caribéens (Bonaire, Saba, Saint-Eustache). Pas de registre ouvert : registres publics du secteur financier de la DNB (CSV) et de l'AFM (PDF),
réunis avec la base d'avant. Ne sont gardés que les établissements qui ont leur siège ou une adresse aux îles BES. Partiel, mensuel."""
import csv, hashlib, io, re, subprocess, sys

DNB = "https://www.dnb.nl/nl-NL/registerdownload/csv/"
AFM = "https://www.afm.nl/~/profmedia/files/doelgroepen/caribisch-nederland/register-caribisch-nederland.pdf"
S_DNB, S_AFM = "De Nederlandsche Bank, registres publics Caribisch Nederland", "AFM, registre Wfm BES"
ILES = r"(?i)bonair|kralendijk|\bsaba\b|eustatius|caribisch nederland"
cle = lambda s: re.sub(r"[\W_]", "", str(s or "").upper())
net = lambda s: re.sub(r"\s+", " ", str(s or "")).strip()


def ville(t):
    return "Saba" if re.search(r"(?i)\bsaba\b|windward ?side|the bottom", t) else "Oranjestad" if re.search(r"(?i)eustatius", t) else "Kralendijk" if re.search(r"(?i)kralendijk|bonaire", t) else None


def jour(t):
    m = re.fullmatch(r"(\d{1,2})-(\d{1,2})-(\d{4})", net(t)); return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m else None


def lire(R):
    P = R.Poli(); L = {}
    def poser(nom, adresse, siege, source, **x):
        k = cle(nom)
        if k and k not in L:
            f = re.search(r"\b(N\.V\.|B\.V\.|B\.A\.|Ltd)", nom)
            L[k] = {"numero": "R-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": nom, "forme_brute": f.group(1) if f else None, "ville": ville(adresse) or ville(siege), "source": source, "individuelle": False, "x_adresse": adresse or None, "x_siege": siege or None, **x}
    for c in ("WFMBESKI", "WFMBESGTK", "WFMBESPNF", "WFMBESTK", "WFMBESVE"):
        code, e, b = P.lire(DNB + c); t = b.decode("utf-8-sig", "replace"); n = 0
        if code != 200 or not t.startswith("Deelregister;"):
            raise RuntimeError(f"bq : {c}, réponse inattendue (code {code}, {len(t)} car.)")
        for r in csv.DictReader(io.StringIO(t), delimiter=";"):
            n += 1; a = net(f"{r['AdresVestiging']} {r['PlaatsVestiging']}"); s = net(f"{r['StatutairePlaats']}, {r['StatutairLand']}")
            if r["LandCodeVestiging"] == "BQ" or re.search(ILES, a + " " + s):
                poser(net(r["StatutaireNaam"]), a, s, S_DNB, statut="autre" if r["Inliquidatie"] == "Ja" or r["Einddatum"] else "actif", activite_brute=net(r["Deelregister"]), x_date_licence=jour(r["Begindatum"]), x_nom_commercial=net(r["Handelsnaam"]) or None)
        print(f"[bq] DNB {c} : {n} lignes, {len(L)} retenues au total", flush=True)
    code, e, b = P.lire(AFM)
    if code != 200 or b[:4] != b"%PDF":
        raise RuntimeError(f"bq : AFM, réponse inattendue (code {code})")
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber; n = 0
    with pdfplumber.open(io.BytesIO(b)) as p:
        for l in (l for g in p.pages for T in g.extract_tables() for l in T):
            if len(l) != 8 or net(l[0]) in ("", "Naam"):
                continue
            n += 1; a, s, br = net(l[2]), net(l[3]), net(l[7])
            if re.search(ILES, a + " " + s + " " + br):
                poser(net(l[0]), a if re.search(ILES, a) or not br else br, s, S_AFM, statut="actif", activite_brute="Services financiers (Wfm BES)", x_date_licence=jour(l[4]))
    if n < 30:
        raise RuntimeError(f"bq : AFM, {n} lignes seulement")
    print(f"[bq] AFM : {n} lignes, {len(L)} retenues au total", flush=True); return R.pd.DataFrame(L.values())


def sonde(R):
    d = lire(R); print(len(d), d["ville"].value_counts(dropna=False).to_dict(), d["source"].value_counts().to_dict()); print(d[["nom", "ville", "x_siege"]].to_string())


def recolte(R):
    pd = R.pd; d = lire(R); d["pays"] = "bq"; d["id"] = "bq:" + d["numero"]; d["licence"] = "non précisée (registres publics officiels)"
    R.r2().download_file("openfirm-site", "_state/europe/bq/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
    try:   # champs de détail déjà connus
        R.r2().download_file("openfirm-site", "_state/europe/bq/details.parquet", "/tmp/ad.parquet"); x = pd.read_parquet("/tmp/ad.parquet"); a = a.merge(x.rename(columns={c: "x_" + c for c in x.columns if c != "id"}), on="id", how="left")
    except Exception as e:
        if "404" not in str(e) and "NoSuchKey" not in str(e):
            raise
    a = a[~a["source"].isin([S_DNB, S_AFM])]; n = len(d); d = d[~d["nom"].map(cle).isin(set(a["nom"].map(cle)))]
    print(f"[bq] base d'avant {len(a)} ; lues {n} ; ajoutées {len(d)}", flush=True)
    R.ecrire("bq", pd.concat([a, d], ignore_index=True), {"source": "GLEIF ; DNB et AFM, registres Caribisch Nederland", "licence": "CC0 (GLEIF) ; non précisée (DNB, AFM)", "lu_le": "2027-01-01", "partiel": True,
             "note": "Pas le registre du commerce : identifiants LEI et établissements financiers surveillés aux îles BES, sièges et succursales."})

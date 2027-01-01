"""01.01.2027 : Pays-Bas caribéens (Bonaire, Saba, Saint-Eustache). Pas de registre ouvert : registres publics du secteur financier de la DNB (CSV) et de l'AFM (PDF),
bénéficiaires de subventions de l'État (ministère des Finances, CSV annuel),
réunis avec la base d'avant. Ne sont gardés que les établissements qui ont leur siège ou une adresse aux îles BES. Partiel, mensuel."""
import csv, hashlib, io, os, re, subprocess, sys, unicodedata

DNB = "https://www.dnb.nl/nl-NL/registerdownload/csv/"
AFM = "https://www.afm.nl/~/profmedia/files/doelgroepen/caribisch-nederland/register-caribisch-nederland.pdf"
FIN = "https://www.rijksfinancien.nl/open-data/Financi%C3%ABle%20Instrumenten"
S_FIN = "Ministère néerlandais des Finances, bénéficiaires des instruments financiers"
S_DNB, S_AFM = "De Nederlandsche Bank, registres publics Caribisch Nederland", "AFM, registre Wfm BES"
ILES = r"(?i)bonair|kralendijk|\bsaba\b|eustatius|caribisch nederland"
def cle(s):   # sans accents ni nom d'usage entre parenthèses, ni « Stichting », ni forme juridique finale
    s = re.sub(r"(?i)^\s*stichting\s+|[\s,]+[NB]\.?\s?[VA]?\.?(?:\s+stuco)?\s*$", "", re.sub(r"\s*\([^()]*\)\s*$", "", str(s or "")))
    return re.sub(r"[\W_]", "", unicodedata.normalize("NFKD", s).encode("ascii", "ignore").decode().upper())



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
        elif k and not L[k]["ville"]:
            L[k]["ville"] = ville(adresse)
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
    print(f"[bq] AFM : {n} lignes, {len(L)} retenues au total", flush=True)
    b = P.lire(FIN)[2].decode("utf-8", "replace"); u = re.findall(r'href="(https://www\.rijksfinancien\.nl/[^"]+\.csv)"', b)
    if not u or not R.permis(u[0]):
        raise RuntimeError("bq : fichier des instruments financiers introuvable")
    R.telecharger(u[0], "/tmp/fi.csv"); d = R.pd.read_csv("/tmp/fi.csv", sep=";", dtype=str, encoding="utf-8-sig", encoding_errors="replace", on_bad_lines="skip", usecols=["Ontvanger", "KVKnummer", "Rechtsvorm", "Plaats"]).drop_duplicates(); os.remove("/tmp/fi.csv"); n = len(d); o = d["Ontvanger"].fillna("")
    local = d["Plaats"].fillna("").str.contains(r"(?i)bonair|kralendijk|^saba$|eustatius|the bottom"); nomme = o.str.contains(r"(?i)\bbonair|\bsaba\b|\bstatia\b|eustatius|caribisch nederland") & d["KVKnummer"].fillna("").str.strip("0 ").eq("") & d["Plaats"].fillna("").str.strip().eq("")
    d = d[(local | nomme) & ~o.str.contains(r"(?i)geanonimiseerd|bestuurscollege|openbaar lichaam|public entity|ontvanger|rijksdienst|^cft\b|natuurlijk persoon|particulier|^(?:dhr|mevr|mw|mr|mrs)\b")]
    for r in d.to_dict("records"):
        poser(net(r["Ontvanger"]), net(r["Plaats"]) if r["Plaats"] == r["Plaats"] else "", net(r["Ontvanger"]) if not ville(net(r["Plaats"])) else "", S_FIN, statut="autre")
    for v in L.values():
        v["x_siege"] = None if v["source"] == S_FIN else v["x_siege"]
    print(f"[bq] Finances : {n} bénéficiaires distincts, {len(d)} aux îles, {len(L)} retenues au total", flush=True); return R.pd.DataFrame(L.values())


def sonde(R):
    d = lire(R); R.r2().download_file("openfirm-site", "_state/europe/bq/entreprises.parquet", "/tmp/a.parquet"); print("avant", R.pd.read_parquet("/tmp/a.parquet")["nom"].tolist()); print(len(d), d["ville"].value_counts(dropna=False).to_dict(), d["source"].value_counts().to_dict()); print(d[["nom", "ville", "source"]].assign(source=d["source"].str[:12]).to_string())


def recolte(R):
    pd = R.pd; d = lire(R); d["pays"] = "bq"; d["id"] = "bq:" + d["numero"]; d["licence"] = "non précisée (registres publics officiels)"
    R.r2().download_file("openfirm-site", "_state/europe/bq/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
    try:   # champs de détail déjà connus
        R.r2().download_file("openfirm-site", "_state/europe/bq/details.parquet", "/tmp/ad.parquet"); x = pd.read_parquet("/tmp/ad.parquet"); a = a.merge(x.rename(columns={c: "x_" + c for c in x.columns if c != "id"}), on="id", how="left")
    except Exception as e:
        if "404" not in str(e) and "NoSuchKey" not in str(e):
            raise
    a = a[~a["source"].isin([S_DNB, S_AFM, S_FIN])]; n = len(d); d = d[~d["nom"].map(cle).isin(set(a["nom"].map(cle)))]
    print(f"[bq] base d'avant {len(a)} ; lues {n} ; ajoutées {len(d)}", flush=True)
    R.ecrire("bq", pd.concat([a, d], ignore_index=True), {"source": "GLEIF ; DNB et AFM, registres Caribisch Nederland ; ministère des Finances, instruments financiers", "licence": "CC0 (GLEIF) ; non précisée (DNB, AFM, Finances)", "lu_le": "2027-01-01", "partiel": True,
             "note": "Pas le registre du commerce : identifiants LEI et établissements financiers surveillés aux îles BES, sièges et succursales ; bénéficiaires de subventions de l'État (statut inconnu)."})

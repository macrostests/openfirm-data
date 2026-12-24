"""OpenFirm Europe — récolte des registres ouverts (19.12.2026).

Chaque pays : téléchargement officiel complet, lecture, mise au modèle commun, fichier Parquet par pays.
Sortie : sortie/<cc>/entreprises.parquet + sortie/<cc>/stats.json. Le journal (dépôt public) ne montre que des comptes.
Modèle commun : id (pays:numéro), pays, numero, nom, forme_brute, statut (actif|radie|autre), date_debut, date_fin,
code_postal, ville, activite_brute, source, licence.
"""
import gzip, io, json, os, re, sys, time, zipfile, urllib.request, urllib.parse
import pandas as pd

SORTIE = os.environ.get("OF_EU_SORTIE", "sortie")
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}
COLS = ["id", "pays", "numero", "nom", "forme_brute", "statut", "date_debut", "date_fin", "code_postal", "ville",
        "activite_brute", "source", "licence", "individuelle", "lei", "numero_registre"]
# 20.12 (Louis) : les entreprises individuelles sont des entreprises (comme les RI suisses) : on garde leur nom,
# avec individuelle=True. Oppositions respectées (France : diffusion partielle) et numéros personnels retirés (Brésil : CPF).


def get(url, timeout=600):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def telecharger(url, chemin):
    """20.12 : reprise si le serveur coupe avant la fin (DGII coupait à 8 Mio) : on redemande la suite (Range)."""
    attendu, essais = None, 0
    open(chemin, "wb").close()
    while True:
        fait = os.path.getsize(chemin)
        h = dict(UA, **({"Range": f"bytes={fait}-"} if fait else {}))
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=1800) as r, open(chemin, "ab") as f:
                if fait and r.status != 206:   # le serveur ne sait pas reprendre : on recommence du début
                    f.truncate(0); fait = 0
                cl = r.headers.get("Content-Length")
                if attendu is None and cl and r.status == 200:
                    attendu = int(cl)
                elif r.status == 206 and r.headers.get("Content-Range", "").split("/")[-1].isdigit():
                    attendu = int(r.headers["Content-Range"].split("/")[-1])
                while True:
                    b = r.read(1 << 22)
                    if not b:
                        break
                    f.write(b)
        except Exception as e:
            if not os.path.getsize(chemin) or essais >= 20:
                raise
            print(f"[télécharger] coupure ({type(e).__name__}) à {os.path.getsize(chemin)} o, reprise", flush=True)
        essais += 1
        taille = os.path.getsize(chemin)
        if attendu is None or taille >= attendu or essais > 20:
            return taille
        print(f"[télécharger] {taille} / {attendu} o, reprise", flush=True)


def r2():
    """Client R2, ou None hors du workflow (22.12 : l'étape « Récolte » a maintenant l'accès)."""
    if not os.environ.get("R2_ACCESS_KEY_ID"):
        return None
    import boto3
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                        region_name="auto")


def r2_json(cle, defaut=None):
    from botocore.exceptions import ClientError
    try:
        return json.loads(r2().get_object(Bucket="openfirm-site", Key="_state/europe/" + cle)["Body"].read())
    except ClientError as e:   # seule l'absence est acceptée ; une panne R2 lève une erreur
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return defaut
        raise


def garde_fou(cc, total, seuil=0.8):
    """22.12 : une récolte incomplète ne remplace jamais une base existante (moins de 80 % du total précédent = refus)."""
    if r2() is None or os.environ.get("OF_FORCER") == "1":
        return
    a = (r2_json(f"{cc}/stats.json") or {})
    a = a.get("total") or a.get("lignes") or 0
    if cc == "hr" and a == 14991:   # 23.12 : base à remplacer (elle contenait une publication OCDS sans licence déclarée)
        return
    if total < seuil * a:
        raise RuntimeError(f"{cc} : {total} lignes contre {a} avant, récolte jugée incomplète, rien n'est écrit")


def complement_ohada(cc, df):
    """23.12 : les bases nationales de Guinée, du Niger, etc. gardent, à chaque mise à jour, les sociétés que seul le fichier régional OHADA donne (partie gardée dans _state/europe/ohada/<cc>.parquet)."""
    if cc not in OHADA17 or r2() is None or df["source"].fillna("").str.contains("OHADA").any():
        return df
    from botocore.exceptions import ClientError
    try:
        r2().download_file("openfirm-site", f"_state/europe/ohada/{cc}.parquet", f"/tmp/oh-{cc}.parquet")
    except ClientError as e:   # seule l'absence est acceptée
        if e.response["Error"]["Code"] in ("NoSuchKey", "404"):
            return df
        raise
    o = pd.read_parquet(f"/tmp/oh-{cc}.parquet"); cle = lambda x: x.fillna("").astype(str).str.upper().str.replace(r"[^\w]", "", regex=True)
    df = df.reindex(columns=COLS); vus = (set(cle(df["numero"])) | set(cle(df["numero_registre"]))) - {""}; o = o[~cle(o["numero"]).isin(vus) & ~cle(o["nom"]).isin(set(cle(df["nom"])))]
    print(f"[{cc}] {len(o)} sociétés ajoutées depuis le fichier régional OHADA", flush=True)
    return pd.concat([df, o.reindex(columns=COLS)], ignore_index=True)


OHADA17 = set("bj bf cm cf km cg ci ga gn gw gq ml ne cd sn td tg".split())


def ecrire(cc, df, extra=None):
    df = complement_ohada(cc, df); garde_fou(cc, len(df))
    if len(df) and df["nom"].isna().mean() > 0.5:   # 22.12 : la colonne du nom n'a pas été reconnue (Pennsylvanie, 1er essai)
        raise RuntimeError(f"{cc} : plus de la moitié des lignes sans nom, rien n'est écrit")
    os.makedirs(f"{SORTIE}/{cc}", exist_ok=True)
    df = df.reindex(columns=COLS)
    df.to_parquet(f"{SORTIE}/{cc}/entreprises.parquet", index=False, compression="zstd")
    st = {"pays": cc, "total": int(len(df)), "actives": int((df["statut"] == "actif").sum()),
          "radiees": int((df["statut"] == "radie").sum()), "lu_le": time.strftime("%Y-%m-%d")}
    st.update(extra or {})
    json.dump(st, open(f"{SORTIE}/{cc}/stats.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(st, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- Royaume-Uni (Companies House, fichier mensuel gratuit)
def royaume_uni():
    page = get("https://download.companieshouse.gov.uk/en_output.html").decode("utf-8", "replace")
    m = re.search(r'href="(BasicCompanyDataAsOneFile-[0-9-]+\.zip)"', page)
    if not m:
        raise RuntimeError("lien du fichier Companies House introuvable")
    z = "/tmp/gb.zip"; telecharger("https://download.companieshouse.gov.uk/" + m.group(1), z)
    with zipfile.ZipFile(z) as zf:
        nom_csv = zf.namelist()[0]
        with zf.open(nom_csv) as f:
            d = pd.read_csv(f, dtype=str, usecols=lambda c: c.strip() in {
                "CompanyName", "CompanyNumber", "RegAddress.PostTown", "RegAddress.PostCode", "CompanyCategory",
                "CompanyStatus", "IncorporationDate", "DissolutionDate", "SICCode.SicText_1"})
    d.columns = [c.strip() for c in d.columns]
    st = d["CompanyStatus"].fillna("").str.lower()
    out = pd.DataFrame({
        "pays": "gb", "numero": d["CompanyNumber"], "nom": d["CompanyName"], "forme_brute": d["CompanyCategory"],
        "statut": st.map(lambda s: "actif" if s.startswith("active") else ("radie" if "dissolved" in s else "autre")),
        "date_debut": pd.to_datetime(d["IncorporationDate"], format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d"),
        "date_fin": pd.to_datetime(d["DissolutionDate"], format="%d/%m/%Y", errors="coerce").dt.strftime("%Y-%m-%d"),
        "code_postal": d["RegAddress.PostCode"], "ville": d["RegAddress.PostTown"], "activite_brute": d["SICCode.SicText_1"],
        "source": "Companies House, " + m.group(1), "licence": "Open Government Licence v3.0"})
    out["id"] = "gb:" + out["numero"].astype(str)
    os.remove(z)
    ecrire("gb", out, {"fichier": m.group(1)})


# ---------------------------------------------------------------- Norvège (Brønnøysund, NLOD, sans inscription)
def norvege():
    z = "/tmp/no.json.gz"
    req = urllib.request.Request("https://data.brreg.no/enhetsregisteret/api/enheter/lastned",
                                 headers={**UA, "Accept": "application/vnd.brreg.enhetsregisteret.enhet.v2+gzip;charset=UTF-8"})
    with urllib.request.urlopen(req, timeout=1800) as r, open(z, "wb") as f:
        f.write(r.read())
    with gzip.open(z, "rt", encoding="utf-8") as f:
        data = json.load(f)
    rows = []
    for e in data:
        adr = e.get("forretningsadresse") or e.get("postadresse") or {}
        fin = e.get("slettedato") or e.get("nedleggelsesdato")
        statut = "radie" if (e.get("slettedato") or e.get("konkurs") or e.get("underAvvikling")) else "actif"
        rows.append({"pays": "no", "numero": e.get("organisasjonsnummer"), "nom": e.get("navn"),
                     "forme_brute": (e.get("organisasjonsform") or {}).get("kode"), "statut": statut,
                     "date_debut": e.get("stiftelsesdato") or e.get("registreringsdatoEnhetsregisteret"), "date_fin": fin,
                     "code_postal": adr.get("postnummer"), "ville": adr.get("poststed"),
                     "activite_brute": (e.get("naeringskode1") or {}).get("kode"),
                     "source": "Brønnøysundregistrene, Enhetsregisteret", "licence": "NLOD 2.0"})
    out = pd.DataFrame(rows); out["id"] = "no:" + out["numero"].astype(str)
    os.remove(z)
    ecrire("no", out)


# ---------------------------------------------------------------- Irlande (CRO, CC BY 4.0, via le catalogue data.gov.ie)
def irlande():
    meta = json.loads(get("https://data.gov.ie/api/3/action/package_show?id=companies"))
    res = [r for r in meta["result"]["resources"] if (r.get("format") or "").lower() in ("csv", "zip")]
    if not res:
        raise RuntimeError("aucune ressource CSV pour les sociétés CRO")
    url = res[0]["url"]; z = "/tmp/ie.bin"; telecharger(url, z)
    if zipfile.is_zipfile(z):
        with zipfile.ZipFile(z) as zf:
            nom = [n for n in zf.namelist() if n.lower().endswith(".csv")][0]
            d = pd.read_csv(zf.open(nom), dtype=str, encoding_errors="replace")
    else:
        d = pd.read_csv(z, dtype=str, encoding_errors="replace")
    d.columns = [c.lower().strip() for c in d.columns]
    st = d["company_status"].fillna("").str.lower().str.strip()
    def statut(x):
        if x == "normal":
            return "actif"
        if x.startswith(("dissolved", "struck off", "ceased", "deleted", "de-registered")):
            return "radie"
        return "autre"   # radiation annoncée, liquidation…
    out = pd.DataFrame({"pays": "ie", "numero": d["company_num"], "nom": d["company_name"], "forme_brute": d["company_type"],
                        "statut": st.map(statut), "date_debut": d["company_reg_date"], "date_fin": d["comp_dissolved_date"],
                        "code_postal": d["eircode"], "ville": d["company_address_3"], "activite_brute": d["nace_v2_code"],
                        "source": "Companies Registration Office (data.gov.ie)", "licence": "CC BY 4.0"})
    out["id"] = "ie:" + out["numero"].astype(str)
    os.remove(z)
    ecrire("ie", out, {"colonnes_source": len(d.columns)})


# ---------------------------------------------------------------- France (INSEE Sirene, Licence Ouverte 2.0)
def france():
    meta = json.loads(get("https://www.data.gouv.fr/api/1/datasets/5b7ffc618b4c4169d30727e0/"))
    res = [r for r in meta["resources"] if "unitelegale" in (r.get("title", "") + r.get("url", "")).lower().replace(" ", "")
           and "histori" not in (r.get("title", "") + r.get("url", "")).lower() and r.get("url", "").lower().endswith(".parquet")]
    if not res:
        raise RuntimeError("fichier Parquet StockUniteLegale introuvable")
    z = "/tmp/fr.parquet"; telecharger(res[0]["url"], z)
    import pyarrow.parquet as pq
    cols = ["siren", "denominationUniteLegale", "nomUniteLegale", "nomUsageUniteLegale", "prenomUsuelUniteLegale",
            "denominationUsuelle1UniteLegale", "categorieJuridiqueUniteLegale",
            "etatAdministratifUniteLegale", "dateCreationUniteLegale", "dateDernierTraitementUniteLegale",
            "activitePrincipaleUniteLegale", "statutDiffusionUniteLegale"]
    t = pq.read_table(z, columns=[c for c in cols if c in pq.ParquetFile(z).schema.names])
    d = t.to_pandas()
    # entreprises individuelles : nom commercial s'il existe, sinon « Prénom NOM » ; diffusion partielle (P) = pas de nom
    personne = d["denominationUniteLegale"].isna()
    print(f"[fr] colonnes lues : {list(d.columns)} ; diffusion : {d.get('statutDiffusionUniteLegale', pd.Series(dtype=str)).value_counts().to_dict()}", flush=True)
    g = lambda c: d[c].fillna("").astype(str).str.strip() if c in d else pd.Series([""] * len(d), index=d.index)
    nom_pers = (g("prenomUsuelUniteLegale").str.title() + " " + g("nomUsageUniteLegale").where(g("nomUsageUniteLegale") != "", g("nomUniteLegale"))).str.strip()
    nom_ei = g("denominationUsuelle1UniteLegale").where(g("denominationUsuelle1UniteLegale") != "", nom_pers)
    oppose = g("statutDiffusionUniteLegale").eq("P") | nom_ei.str.contains(r"\[ND\]", regex=True)
    nom = d["denominationUniteLegale"].where(~personne, nom_ei.where(~oppose & (nom_ei != ""), None))
    out = pd.DataFrame({"pays": "fr", "numero": d["siren"], "individuelle": personne,
                        "nom": nom,
                        "forme_brute": d["categorieJuridiqueUniteLegale"],
                        "statut": d["etatAdministratifUniteLegale"].map({"A": "actif", "C": "radie"}).fillna("autre"),
                        "date_debut": d["dateCreationUniteLegale"], "date_fin": None, "code_postal": None, "ville": None,
                        "activite_brute": d["activitePrincipaleUniteLegale"], "source": "INSEE, base Sirene (stock unités légales)",
                        "licence": "Licence Ouverte 2.0"})
    out["id"] = "fr:" + out["numero"].astype(str)
    os.remove(z)
    print(f"[fr] entreprises individuelles avec un nom : {int((personne & out['nom'].notna()).sum())}", flush=True)
    ecrire("fr", out, {"individuelles": int(personne.sum()), "individuelles_opposees_sans_nom": int((personne & oppose).sum())})

# ---------------------------------------------------------------- outils communs pour les nouveaux pays (20.12.2026)
STATUT_MOTS = ("status", "statut", "staatus", "stat_", "closed", "terminated", "stare", "state", "forma", "form", "type")


def explorer(cc, d):
    """Journal public : noms de colonnes et catégories des colonnes de statut ou de forme (jamais de nom ni d'adresse)."""
    print(f"[{cc}] {len(d)} lignes ; colonnes : {list(d.columns)}", flush=True)
    for c in d.columns:
        if any(m in c.lower() for m in STATUT_MOTS):
            vc = d[c].fillna("(vide)").astype(str).str[:40].value_counts()
            if len(vc) <= 60:
                print(f"[{cc}] {c} : {vc.head(25).to_dict()}", flush=True)


def lire_csv(chemin, sep=None, enc="utf-8"):
    if zipfile.is_zipfile(chemin):
        with zipfile.ZipFile(chemin) as zf:
            nom = max((n for n in zf.namelist() if n.lower().endswith((".csv", ".txt"))), key=lambda n: zf.getinfo(n).file_size)
            return pd.read_csv(zf.open(nom), sep=sep, dtype=str, encoding=enc, encoding_errors="replace",
                               engine="python" if sep is None else "c", on_bad_lines="skip")
    return pd.read_csv(chemin, sep=sep, dtype=str, encoding=enc, encoding_errors="replace",
                       engine="python" if sep is None else "c", on_bad_lines="skip")


def col(d, *noms):
    low = {c.lower().strip(): c for c in d.columns}
    for n in noms:
        if n.lower() in low:
            return d[low[n.lower()]]
    return pd.Series([None] * len(d), index=d.index)


# ---------------------------------------------------------------- Estonie (e-äriregister, avaandmed, CC BY 4.0)
def estonie():
    z = "/tmp/ee.zip"
    telecharger("https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__lihtandmed.csv.zip", z)
    d = lire_csv(z, sep=";"); d.columns = [c.strip().lower() for c in d.columns]; explorer("ee", d)
    st = col(d, "ettevotja_staatus").fillna("").str.strip().str.upper()
    personne = col(d, "ettevotja_oiguslik_vorm").fillna("").str.contains("Füüsilisest isikust", case=False)
    out = pd.DataFrame({"pays": "ee", "numero": col(d, "ariregistri_kood"), "nom": col(d, "nimi"), "individuelle": personne,
                        "forme_brute": col(d, "ettevotja_oiguslik_vorm"),
                        "statut": st.map({"R": "actif", "K": "radie"}).fillna("autre"),
                        "date_debut": col(d, "ettevotja_esmakande_kpv"), "date_fin": None,
                        "code_postal": col(d, "indeks_ettevotja_aadressis"), "ville": col(d, "asukoht_ettevotja_aadressis", "asukoha_ehak_tekstina"),
                        "activite_brute": None, "source": "Registrite ja Infosüsteemide Keskus (e-äriregister, avaandmed)",
                        "licence": "CC BY 4.0"})
    out["id"] = "ee:" + out["numero"].astype(str); os.remove(z)
    ecrire("ee", out, {"individuelles": int(personne.sum()), "note": "fichier = entités inscrites seulement (radiées absentes)"})


# ---------------------------------------------------------------- Lettonie (Uzņēmumu reģistrs, data.gov.lv, CC0)
def lettonie():
    z = "/tmp/lv.csv"
    telecharger("https://data.gov.lv/dati/dataset/4de9697f-850b-45ec-8bba-61fa09ce932f/resource/25e80bf3-f107-4ab4-89ef-251b5b9374e9/download/register.csv", z)
    d = lire_csv(z, sep=";"); d.columns = [c.strip().lower() for c in d.columns]; explorer("lv", d)
    fin = col(d, "terminated").fillna("").str.strip()
    personne = col(d, "type").fillna("").isin(["IK", "IND"])   # commerçants et entreprises individuels : nom de personne
    out = pd.DataFrame({"pays": "lv", "numero": col(d, "regcode"), "nom": col(d, "name"), "individuelle": personne,
                        "forme_brute": col(d, "type_text", "type"), "statut": fin.eq("").map({True: "actif", False: "radie"}),
                        "date_debut": col(d, "registered"), "date_fin": col(d, "terminated"),
                        "code_postal": col(d, "index"), "ville": col(d, "city", "region"), "activite_brute": None,
                        "source": "Uzņēmumu reģistrs (data.gov.lv)", "licence": "CC0 1.0"})
    out["id"] = "lv:" + out["numero"].astype(str); os.remove(z); ecrire("lv", out, {"individuelles": int(personne.sum())})


# ---------------------------------------------------------------- Lituanie (Registrų centras, JAR, données ouvertes)
def lituanie():
    parts = []
    for byla, defaut in (("JAR_IREGISTRUOTI.csv", "actif"), ("JAR_ISREGISTRUOTI.csv", "radie")):
        z = f"/tmp/lt_{defaut}.csv"
        rel = os.path.join(os.environ.get("OF_RELAIS", "relais"), "lt", byla + ".gz")
        if os.path.exists(rel):   # 21.12 : le site bloque GitHub ; fichiers officiels relayés depuis le Chrome de Louis
            with gzip.open(rel, "rb") as g, open(z, "wb") as f:
                f.write(g.read())
            print(f"[lt] {byla} : relais", flush=True)
        else:
          try:
              req = urllib.request.Request(f"https://www.registrucentras.lt/aduomenys/?byla={byla}", headers={
                  "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0 Safari/537.36",
                  "Accept": "text/csv,*/*", "Referer": "https://www.registrucentras.lt/p/1094"})
              with urllib.request.urlopen(req, timeout=1800) as r, open(z, "wb") as f:
                  f.write(r.read())
          except Exception as e:
              print(f"[lt] {byla} : {type(e).__name__} {str(e)[:120]}", flush=True)
              if defaut != "actif":
                  continue
              try:   # portail national de données ouvertes (Spinta)
                  telecharger("https://get.data.gov.lt/datasets/gov/rc/jar/iregistruoti/JuridinisAsmuo/:format/csv", z)
                  print("[lt] secours get.data.gov.lt ok", flush=True)
              except Exception as e2:
                  print(f"[lt] secours : {type(e2).__name__} {str(e2)[:120]}", flush=True); continue
        d = lire_csv(z, sep="|"); d.columns = [c.strip().lower() for c in d.columns]; explorer("lt", d)
        parts.append(pd.DataFrame({"pays": "lt", "numero": col(d, "ja_kodas"), "nom": col(d, "ja_pavadinimas"),
                                   "forme_brute": col(d, "form_pavadinimas", "form_kodas"), "statut": defaut,
                                   "date_debut": col(d, "ja_reg_data"), "date_fin": col(d, "isreg_data", "ja_isreg_data"),
                                   "code_postal": None, "ville": None, "activite_brute": col(d, "stat_pavadinimas"),
                                   "source": "Registrų centras (Juridinių asmenų registras, atvirieji duomenys)",
                                   "licence": "CC BY 4.0"}))
        os.remove(z)
    if not parts:
        raise RuntimeError("aucun fichier JAR lisible")
    out = pd.concat(parts, ignore_index=True)
    rel = os.path.join(os.environ.get("OF_RELAIS", "relais"), "lt", "JAR_ADRESAI.csv.gz")
    if os.path.exists(rel):   # adresses : « Ville, rue, LT-12345 » -> code postal et première partie (ville ou commune)
        a = pd.read_csv(rel, sep="|", dtype=str, on_bad_lines="skip"); a.columns = [c.strip().lower() for c in a.columns]
        a = a.drop_duplicates("ja_kodas", keep="last").set_index("ja_kodas")["adresas"]
        adr = out["numero"].astype(str).map(a)
        out["code_postal"] = adr.str.extract(r"LT-(\d{5})")[0]
        out["ville"] = adr.str.split(",").str[0].str.strip()
        print(f"[lt] adresses trouvées : {int(adr.notna().sum())} / {len(out)}", flush=True)
    out["id"] = "lt:" + out["numero"].astype(str); ecrire("lt", out)


# ---------------------------------------------------------------- Finlande (PRH / YTJ, avoindata API v3, CC BY 4.0)
def finlande():
    z = "/tmp/fi.zip"
    telecharger("https://avoindata.prh.fi/opendata-ytj-api/v3/all_companies", z)
    if zipfile.is_zipfile(z):
        with zipfile.ZipFile(z) as zf:
            nom = max(zf.namelist(), key=lambda n: zf.getinfo(n).file_size)
            brut = json.load(zf.open(nom))
    else:
        brut = json.load(open(z))
    lignes = brut if isinstance(brut, list) else brut.get("companies", [])
    print(f"[fi] {len(lignes)} entrées ; clés : {sorted(lignes[0].keys()) if lignes else []}", flush=True)
    def nom_actuel(e):
        ns = [n for n in (e.get("names") or []) if not n.get("endDate")] or (e.get("names") or [])
        ns = sorted(ns, key=lambda n: str(n.get("type", "")))
        return ns[0].get("name") if ns else None
    def adresse(e):
        for a in e.get("addresses") or []:
            po = (a.get("postOffices") or [{}])[0]
            return a.get("postCode"), po.get("city")
        return None, None
    rows = []
    stat = {}
    for e in lignes:
        bid = (e.get("businessId") or {}).get("value")
        sts = str(e.get("status", "")); trs = str(e.get("tradeRegisterStatus", ""))
        stat[(sts, trs)] = stat.get((sts, trs), 0) + 1
        cp, ville = adresse(e)
        forme = ((e.get("companyForms") or [{}])[0].get("descriptions") or [{}])
        forme = next((x.get("description") for x in forme if str(x.get("languageCode")) == "3"), None) or \
            ((e.get("companyForms") or [{}])[0].get("type"))
        perso = "elinkeinonharjoittaja" in str(forme).lower() or str(forme).lower() in ("sole trader", "26")
        rows.append({"pays": "fi", "numero": bid, "nom": nom_actuel(e), "individuelle": perso, "forme_brute": forme,
                     "statut": "radie" if e.get("endDate") else ("actif" if sts == "2" else "autre"),
                     "date_debut": e.get("registrationDate"), "date_fin": e.get("endDate"), "code_postal": cp, "ville": ville,
                     "activite_brute": (e.get("mainBusinessLine") or {}).get("type"),
                     "source": "Patentti- ja rekisterihallitus (YTJ, avoindata)", "licence": "CC BY 4.0"})
    fs = pd.Series([r["forme_brute"] for r in rows]).fillna("(vide)").astype(str).str[:40].value_counts()
    print(f"[fi] formes : {fs.head(20).to_dict()}", flush=True)
    print(f"[fi] statuts (status, tradeRegisterStatus) : {dict(sorted(stat.items(), key=lambda x: -x[1])[:15])}", flush=True)
    out = pd.DataFrame(rows); out["id"] = "fi:" + out["numero"].astype(str); os.remove(z); ecrire("fi", out)


# ---------------------------------------------------------------- Tchéquie (ČSÚ, registre RES, CC BY 4.0)
def tchequie():
    z = "/tmp/cz.csv"
    telecharger("https://opendata.czso.cz/data/od_org03/res_data.csv", z)
    d = lire_csv(z, sep=","); d.columns = [c.strip().lower() for c in d.columns]; explorer("cz", d)
    forme = col(d, "forma").fillna("")
    personne = forme.str.startswith("10")   # 1xx : personnes physiques (entrepreneurs individuels) -> pas de nom
    fin = col(d, "ddatzan", "datzan").fillna("").str.strip()
    out = pd.DataFrame({"pays": "cz", "numero": col(d, "ico"), "nom": col(d, "firma"), "individuelle": personne,
                        "forme_brute": forme, "statut": fin.eq("").map({True: "actif", False: "radie"}),
                        "date_debut": col(d, "ddatvzn", "datvzn"), "date_fin": col(d, "ddatzan", "datzan"),
                        "code_postal": col(d, "psc"), "ville": col(d, "obec_text"),
                        "activite_brute": col(d, "nace"), "source": "Český statistický úřad (Registr ekonomických subjektů)",
                        "licence": "CC BY 4.0"})
    out["id"] = "cz:" + out["numero"].astype(str); os.remove(z)
    ecrire("cz", out, {"individuelles": int(personne.sum())})


# ---------------------------------------------------------------- Monde : GLEIF (identifiants LEI, CC0) + liens mère-fille
def gleif():
    base = "https://goldencopy.gleif.org/api/v2/golden-copies/publishes"
    z = "/tmp/lei.zip"; telecharger(f"{base}/lei2/latest.csv", z)
    garder = ["LEI", "Entity.LegalName", "Entity.LegalAddress.Country", "Entity.LegalAddress.City", "Entity.LegalAddress.PostalCode",
              "Entity.LegalJurisdiction", "Entity.LegalForm.EntityLegalFormCode", "Entity.EntityStatus", "Entity.EntityCategory",
              "Entity.RegistrationAuthority.RegistrationAuthorityID", "Entity.RegistrationAuthority.RegistrationAuthorityEntityID",
              "Registration.InitialRegistrationDate", "Registration.RegistrationStatus"]
    with zipfile.ZipFile(z) as zf:
        nom = max(zf.namelist(), key=lambda n: zf.getinfo(n).file_size)
        d = pd.read_csv(zf.open(nom), dtype=str, usecols=lambda c: c in garder, low_memory=False)
    os.remove(z)
    os.makedirs(f"{SORTIE}/monde", exist_ok=True)
    d.to_parquet(f"{SORTIE}/monde/lei.parquet", index=False, compression="zstd")
    pays = d["Entity.LegalAddress.Country"].value_counts()
    actifs = d[d["Entity.EntityStatus"] == "ACTIVE"]["Entity.LegalAddress.Country"].value_counts()
    ch = d[d["Entity.LegalAddress.Country"] == "CH"]
    # 20.12 (Louis : « TOUS les pays ») : socle mondial. Chaque pays sans registre national récolté reçoit ses entités GLEIF.
    NATIONAUX = {"cg", "ga", "td", "ch", "gb", "fr", "no", "ie", "ee", "lv", "fi", "cz", "sk", "se", "si", "au", "br", "ca", "sg", "jp", "ar", "pe", "ec",
                 "py", "il", "tw", "cl", "md", "cy", "mt", "mx", "co", "es", "pl", "us", "do",
                 "de", "lt", "ua", "is", "ro", "mn", "ba", "lu", "al", "hk", "tg", "li", "cm", "gn", "so", "am", "ws", "sb", "uz", "pf", "ne", "cu", "kr", "be", "ge", "bs", "pr", "mk", "nu", "ai", "na", "iq", "bb", "la", "cw", "vi", "lc", "dm", "vc", "gp", "mq", "gf", "re", "pm", "yt", "bl", "mf", "ax", "sj", "nf", "cx", "cc", "mu", "ml",
                 "lk", "fk", "uy", "fj", "ao", "bt", "jm", "gh", "ng", "lr", "gr", "pt", "dk", "hu", "hr", "id", "th", "in", "ug", "to", "cr", "kz", "aw", "fo", "me", "mc", "gg", "ls", "at", "bf", "ci"}   # 21.12 : sans eux, la mise à jour GLEIF du samedi écrasait leur registre national
    socle = {}; proteges = []
    for cc, g in d.groupby(d["Entity.LegalAddress.Country"].fillna("").str.lower()):
        if len(cc) != 2 or cc in NATIONAUX:
            continue
        a_nous = r2_json(f"{cc}/stats.json")   # 23.12 : une base nationale, même oubliée dans NATIONAUX, n'est jamais remplacée par le socle (une panne R2 arrête la tâche)
        if a_nous and "GLEIF" not in (a_nous.get("source") or ""):
            proteges.append(cc); continue
        out = pd.DataFrame({"pays": cc, "numero": g["LEI"], "nom": g["Entity.LegalName"], "forme_brute": g["Entity.LegalForm.EntityLegalFormCode"],
                            "statut": g["Entity.EntityStatus"].map({"ACTIVE": "actif", "INACTIVE": "radie"}).fillna("autre"),
                            "date_debut": g["Registration.InitialRegistrationDate"].str[:10], "date_fin": None,
                            "code_postal": g["Entity.LegalAddress.PostalCode"], "ville": g["Entity.LegalAddress.City"], "activite_brute": None,
                            "source": "GLEIF, Golden Copy (identifiants LEI)", "licence": "CC0 1.0", "individuelle": None,
                            "lei": g["LEI"], "numero_registre": g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"]})
        out["id"] = cc + ":" + out["numero"].astype(str)
        os.makedirs(f"{SORTIE}/{cc}", exist_ok=True)
        out.reindex(columns=COLS).to_parquet(f"{SORTIE}/{cc}/entreprises.parquet", index=False, compression="zstd")
        sc = {"pays": cc, "total": int(len(out)), "actives": int((out["statut"] == "actif").sum()), "radiees": int((out["statut"] == "radie").sum()),
              "lu_le": time.strftime("%Y-%m-%d"), "source": "GLEIF (socle mondial, en attendant le registre national)"}
        json.dump(sc, open(f"{SORTIE}/{cc}/stats.json", "w"), ensure_ascii=False)
        socle[cc] = sc["actives"]
    print(f"[monde] bases nationales gardées hors de la liste : {proteges}", flush=True)
    print(f"[monde] socle GLEIF : {len(socle)} pays sans registre national ; actives : {json.dumps(dict(sorted(socle.items(), key=lambda x: -x[1])))}", flush=True)
    st = {"pays": "monde", "total": int(len(d)), "actives": int((d["Entity.EntityStatus"] == "ACTIVE").sum()),
          "pays_couverts": int(pays.size), "par_pays_actives": {k: int(v) for k, v in actifs.items()},
          "suisse_avec_numero_registre": int(ch["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].notna().sum()),
          "lu_le": time.strftime("%Y-%m-%d"), "source": "GLEIF Golden Copy (LEI niveau 1)", "licence": "CC0 1.0"}
    # niveau 2 : qui détient qui (mère directe et mère ultime)
    try:
        z = "/tmp/rr.zip"; telecharger(f"{base}/rr/latest.csv", z)
        with zipfile.ZipFile(z) as zf:
            nom = max(zf.namelist(), key=lambda n: zf.getinfo(n).file_size)
            r = pd.read_csv(zf.open(nom), dtype=str, low_memory=False,
                            usecols=lambda c: c in ("Relationship.StartNode.NodeID", "Relationship.EndNode.NodeID",
                                                    "Relationship.RelationshipType", "Relationship.RelationshipStatus"))
        os.remove(z)
        r.to_parquet(f"{SORTIE}/monde/liens_lei.parquet", index=False, compression="zstd")
        st["liens"] = int(len(r)); st["liens_par_type"] = {k: int(v) for k, v in r["Relationship.RelationshipType"].value_counts().items()}
        lei_ch = set(ch["LEI"])
        st["liens_touchant_la_suisse"] = int((r["Relationship.StartNode.NodeID"].isin(lei_ch) | r["Relationship.EndNode.NodeID"].isin(lei_ch)).sum())
    except Exception as e:
        st["liens_erreur"] = f"{type(e).__name__}: {str(e)[:150]}"
    json.dump(st, open(f"{SORTIE}/monde/stats.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps({k: v for k, v in st.items() if k != "par_pays_actives"}, ensure_ascii=False), flush=True)
    print("[monde] 25 premiers pays (actives) :", dict(list(st["par_pays_actives"].items())[:25]), flush=True)


# ---------------------------------------------------------------- Suède (Bolagsverket, données de grande valeur, fichier hebdomadaire)
def suede():
    z = "/tmp/se.zip"
    # Le serveur coupe parfois le transfert : on reprend (Range) jusqu'à la taille annoncée.
    url = "https://vardefulla-datamangder.bolagsverket.se/bolagsverket/bolagsverket_bulkfil.zip"
    attendu = None
    for essai in range(12):
        deja = os.path.getsize(z) if os.path.exists(z) else 0
        h = dict(UA); h["Range"] = f"bytes={deja}-" if deja else "bytes=0-"
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=1800) as r, open(z, "ab" if deja else "wb") as f:
                cr = r.headers.get("Content-Range") or ""
                if "/" in cr:
                    attendu = int(cr.rsplit("/", 1)[1])
                elif r.headers.get("Content-Length") and not deja:
                    attendu = int(r.headers["Content-Length"])
                if deja and r.status == 200:   # pas de reprise possible : on recommence
                    f.truncate(0); f.seek(0)
                while True:
                    b = r.read(1 << 22)
                    if not b:
                        break
                    f.write(b)
        except Exception as e:
            print(f"[se] coupure ({type(e).__name__}), reprise", flush=True)
        if attendu and os.path.getsize(z) >= attendu:
            break
    print(f"[se] reçu {os.path.getsize(z)} octets sur {attendu}", flush=True)
    if attendu and os.path.getsize(z) < attendu:
        raise RuntimeError("fichier incomplet")
    if not zipfile.is_zipfile(z):
        tete = open(z, "rb").read(300)
        print(f"[se] pas un zip ({os.path.getsize(z)} octets), début : {tete[:300]!r}", flush=True)
        import struct, zlib
        z2 = "/tmp/se.txt"
        with open(z, "rb") as f, open(z2, "wb") as o:
            h = f.read(30); n, m = struct.unpack("<HH", h[26:30]); f.read(n + m)
            dec = zlib.decompressobj(-15)
            while True:
                b = f.read(1 << 22)
                if not b:
                    break
                o.write(dec.decompress(b))
                if dec.eof:
                    break
        print(f"[se] décompressé en flux : {os.path.getsize(z2)//1_000_000} Mo", flush=True)
        # Lignes : les 9 premiers champs sont courts ; la description d'activité peut contenir des retours à la ligne.
        # On découpe chaque ligne sur les 9 premiers « ; » et on ne garde que les lignes qui commencent par un numéro.
        tete_cols, lignes, sautees, motifs = None, [], 0, {}
        debut = re.compile(r'^"?\d{6,}')
        with open(z2, encoding="utf-8", errors="replace") as f:
            for ligne in f:
                if tete_cols is None:
                    tete_cols = [c.strip().strip('"') for c in ligne.rstrip("\n").split(";")]
                    continue
                if not debut.match(ligne):
                    sautees += 1
                    m = re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "a", ligne[:14]))
                    motifs[m] = motifs.get(m, 0) + 1
                    continue
                parts = ligne.rstrip("\n").split(";")
                champs = [x.strip().strip('"') for x in parts[:9]]
                champs.append(parts[-1].strip().strip('"') if len(parts) >= 11 else "")
                lignes.append(champs)
        print(f"[se] en-tête : {tete_cols} ; débuts de lignes ignorées : {dict(sorted(motifs.items(), key=lambda x: -x[1])[:8])}", flush=True)
        d = pd.DataFrame(lignes, columns=tete_cols[:9] + ["postadress"])
        print(f"[se] lignes gardées {len(d)}, lignes de suite ignorées {sautees}", flush=True)
        os.remove(z2)
        return _suede_suite(d, z)
    with zipfile.ZipFile(z) as zf:
        nom = max(zf.namelist(), key=lambda n: zf.getinfo(n).file_size)
        d = pd.read_csv(zf.open(nom), sep=";", dtype=str, quotechar='"', escapechar="\\", on_bad_lines="skip", low_memory=False)
    return _suede_suite(d, z)


def _suede_suite(d, z):
    d.columns = [c.strip().lower() for c in d.columns]; explorer("se", d)
    for c in ("avregistreringsorsak", "pagandeavvecklingselleromstruktureringsforfarande", "registreringsland"):
        if c in d.columns:
            print(f"[se] {c} : {d[c].fillna('(vide)').replace('', '(vide)').str[:30].value_counts().head(12).to_dict()}", flush=True)
    print(f"[se] avregistreringsdatum vide : {int((col(d, 'avregistreringsdatum').fillna('') == '').sum())}", flush=True)
    fin = col(d, "avregistreringsdatum").fillna("").str.strip()
    num = col(d, "organisationsidentitet").fillna("").str.split("$").str[0]
    perso = col(d, "organisationsform").fillna("").str.startswith("E-")   # enskild firma = personne
    adr = col(d, "postadress").fillna("")
    motif = adr.str.replace(r"[A-Za-zÅÄÖåäöÉé]+", "a", regex=True).str.replace(r"\d+", "9", regex=True).str[:40]
    print(f"[se] formes d'adresse : {motif.value_counts().head(6).to_dict()}", flush=True)
    cp = adr.str.extract(r"(?:^|[$|])(\d{3}\s?\d{2})(?:$|[$|])")[0].str.replace(" ", "")
    ville = adr.str.extract(r"([^$|]+)[$|]\d{3}\s?\d{2}(?:$|[$|])")[0].str.strip().str.title()   # « rue$c/o$VILLE$12345$SE-LAND »
    out = pd.DataFrame({"pays": "se", "numero": num, "nom": col(d, "organisationsnamn").fillna("").str.split("$").str[0], "individuelle": perso,
                        "forme_brute": col(d, "organisationsform"), "statut": fin.eq("").map({True: "actif", False: "radie"}),
                        "date_debut": col(d, "registreringsdatum"), "date_fin": col(d, "avregistreringsdatum"),
                        "code_postal": cp, "ville": ville, "activite_brute": None,
                        "source": "Bolagsverket (värdefulla datamängder, bulkfil)", "licence": "CC BY 4.0 (présumée, à confirmer)"})
    out["id"] = "se:" + out["numero"].astype(str); os.remove(z); ecrire("se", out, {"individuelles": int(perso.sum())})


# ---------------------------------------------------------------- Slovaquie (RPO, export JSON du ministère de l'Intérieur) : sonde
def slovaquie():
    base = "https://frkqbrydxwdp.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/susr-rpo/"
    x = get(base).decode("utf-8", "replace")
    cles = re.findall(r"<Key>([^<]+)</Key>", x); tailles = re.findall(r"<Size>(\d+)</Size>", x)
    print(f"[sk] {len(cles)} fichiers dans le seau", flush=True)
    autres = [(k, t) for k, t in zip(cles, tailles) if not k.startswith("batch-daily/")]
    print(f"[sk] hors quotidiens : {len(autres)} ; marqueur suite : {re.findall(r'<NextMarker>([^<]+)', x)[:1]} {re.findall(r'<IsTruncated>([^<]+)', x)[:1]}", flush=True)
    inits = sorted(k for k, t in autres if k.startswith("batch-init/init_") and k.endswith(".json.gz"))
    dernier = max(k.split("_")[1] for k in inits)
    parts = [k for k in inits if k.split("_")[1] == dernier]
    print(f"[sk] export complet du {dernier} : {len(parts)} morceaux", flush=True)

    def v(x):   # valeur actuelle d'une liste historisée [{value, validFrom, validTo}]
        if isinstance(x, list):
            cur = [e for e in x if isinstance(e, dict) and not e.get("validTo")] or x
            x = cur[-1] if cur else None
        if isinstance(x, dict):
            x = x.get("value", x)
            if isinstance(x, dict):
                return x.get("value") or x.get("code")
        return x
    def code(x):
        if isinstance(x, list):
            cur = [e for e in x if isinstance(e, dict) and not e.get("validTo")] or x
            x = cur[-1] if cur else None
        if isinstance(x, dict):
            x = x.get("value", x)
            if isinstance(x, dict):
                return x.get("code")
        return None
    rows, montre = [], False
    for k in parts:
        z = "/tmp/sk.json.gz"; telecharger(base + k, z)
        brut = gzip.open(z, "rb").read(); os.remove(z)
        try:
            data = json.loads(brut)
        except ValueError:
            data = [json.loads(l) for l in brut.splitlines() if l.strip()]
        if isinstance(data, dict):
            data = next((val for val in data.values() if isinstance(val, list)), [])
        if not montre and data:
            e = data[0]; montre = True
            print(f"[sk] clés d'une entité : {sorted(e.keys())}", flush=True)
            for cle in ("legalForms", "identifiers", "addresses", "fullNames", "establishment", "termination", "statisticalCodes"):
                if cle in e:
                    x = e[cle]; x0 = x[0] if isinstance(x, list) and x else x
                    print(f"[sk]   {cle} : type {type(x).__name__}, clés {sorted(x0.keys()) if isinstance(x0, dict) else type(x0).__name__}", flush=True)
        for e in data:
            forme = code(e.get("legalForms")); forme_txt = v(e.get("legalForms"))
            perso = str(forme or "").startswith("10")   # 101-109 : personnes physiques ; 112 s.r.o., 121 a.s.
            adr = e.get("addresses") or []
            adr = ([a for a in adr if isinstance(a, dict) and not a.get("validTo")] or adr or [{}])[-1]
            mun = adr.get("municipality") if isinstance(adr, dict) else None
            cp = adr.get("postalCodes") if isinstance(adr, dict) else None
            rows.append({"pays": "sk", "numero": v(e.get("identifiers")), "nom": v(e.get("fullNames")), "individuelle": perso,
                         "forme_brute": forme_txt or forme, "statut": "radie" if e.get("termination") else "actif",
                         "date_debut": e.get("establishment"), "date_fin": e.get("termination"),
                         "code_postal": (cp[0] if isinstance(cp, list) and cp else cp),
                         "ville": (mun.get("value") if isinstance(mun, dict) else mun),
                         "activite_brute": None, "source": "Ministerstvo vnútra SR (RPO, export complet)", "licence": "CC BY 4.0 (à confirmer)",
                         "_perso": perso})
        print(f"[sk] {k} : {len(rows)} entités cumulées", flush=True)
    out = pd.DataFrame(rows); perso = int(out.pop("_perso").sum())
    print(f"[sk] formes : {out['forme_brute'].fillna('(vide)').astype(str).str[:45].value_counts().head(15).to_dict()}", flush=True)
    out["id"] = "sk:" + out["numero"].astype(str)
    ecrire("sk", out, {"individuelles": perso, "export": dernier})


# ---------------------------------------------------------------- sondes CKAN (portails nationaux) : liste des ressources + colonnes
def ckan_sonde(cc, base, pkg=None, q=None, telecharge=True):
    if pkg:
        paquets = [json.loads(get(f"{base}/api/3/action/package_show?id={pkg}"))["result"]]
    else:
        paquets = json.loads(get(f"{base}/api/3/action/package_search?q={urllib.parse.quote(q)}&rows=8"))["result"]["results"]
    meilleur = None
    for pk in paquets:
        print(f"[{cc}] paquet {pk.get('name')} | {pk.get('title','')[:90]} | modifié {pk.get('metadata_modified','')[:10]} | licence {pk.get('license_id')}", flush=True)
        for r in pk.get("resources", []):
            print(f"[{cc}]    {(r.get('format') or '?'):6} {(r.get('name') or '')[:70]} | {r.get('url')} | {r.get('size')}", flush=True)
            if (r.get("format") or "").lower() in ("csv", "zip", "xlsx", "xls") and meilleur is None:
                meilleur = r
    if telecharge and meilleur:
        z = f"/tmp/{cc}.bin"; t = telecharger(meilleur["url"], z)
        print(f"[{cc}] téléchargé {t//1_000_000} Mo : {meilleur['url']}", flush=True)
        try:
            if (meilleur.get("format") or "").lower().startswith("xls"):
                d = pd.read_excel(z, dtype=str)
            else:
                d = lire_csv(z)
            d.columns = [str(c).strip().lower() for c in d.columns]; explorer(cc, d)
        except Exception as e:
            print(f"[{cc}] lecture : {type(e).__name__} {str(e)[:200]}", flush=True)
    raise RuntimeError("sonde seulement")


def roumanie():   # 21.12 soir : ONRC (data.gov.ro, CC BY 4.0). Le portail bloque GitHub : fichier préparé puis relayé (branche relais-monde).
    import glob
    f = sorted(glob.glob(os.path.join(os.environ.get("OF_RELAIS", "relais"), "ro", "partie*.parquet")))
    if len(f) != 2:
        raise RuntimeError("[ro] fichiers relayés absents ou incomplets : rien n'est écrit")
    ecrire("ro", pd.concat([pd.read_parquet(x) for x in f], ignore_index=True))


def slovenie():
    z = "/tmp/si.csv"
    telecharger("https://podatki.gov.si/dataset/9ee1a9aa-c224-4995-b2ad-3760d7af0748/resource/beb70929-3d0d-41c6-9af2-25d525d906d3/download/opsiprs.csv", z)
    tete = open(z, "rb").read(400)
    print(f"[si] début brut : {tete[:160]!r}", flush=True)
    enc = "utf-16" if tete[:2] in (b"\xff\xfe", b"\xfe\xff") else ("utf-8-sig" if tete[:3] == b"\xef\xbb\xbf" else "cp1250")
    try:
        tete.decode("utf-8"); enc = "utf-8-sig" if enc == "cp1250" else enc
    except UnicodeDecodeError:
        pass
    d = lire_csv(z, sep=",", enc=enc); d.columns = [str(c).strip().lower() for c in d.columns]; explorer("si", d)
    forme = col(d, "pravnoorganizacijska oblika").fillna("")
    print(f"[si] formes : {forme.str[:50].value_counts().head(25).to_dict()}", flush=True)
    perso = forme.str.contains("podjetnik|fizična oseba|kmet|samostojni|sobodajal|odvetnik|notar|zasebn", case=False, regex=True)
    out = pd.DataFrame({"pays": "si", "numero": col(d, "matična številka"), "nom": col(d, "popolno ime"), "individuelle": perso,
                        "forme_brute": forme, "statut": "actif", "date_debut": None, "date_fin": None,
                        "code_postal": col(d, "poštna št"), "ville": col(d, "pošta", "naselje"), "activite_brute": None,
                        "source": "AJPES, Poslovni register Slovenije (podatki.gov.si)", "licence": "CC BY 4.0"})
    out["id"] = "si:" + out["numero"].astype(str); os.remove(z)
    ecrire("si", out, {"individuelles": int(perso.sum()), "note": "liste des entités inscrites (actives) seulement"})


def ukraine():   # 21.12 soir : EDR du ministère de la Justice (CC BY), personnes morales seulement (uo.zip), pas les entrepreneurs individuels
    import xml.etree.ElementTree as ET
    j = json.loads(get("https://data.gov.ua/api/3/action/package_show?id=03cc1239-3988-4451-aa0d-aadb77448714", 120))["result"]
    u = next(r for r in j["resources"] if r["url"].lower().endswith("/uo.zip"))
    z = "/tmp/uo.zip"; print(f"[ua] {telecharger(u['url'], z)//1_000_000} Mo, modifié {(u.get('last_modified') or '')[:10]}, licence {j.get('license_id')}", flush=True)
    lignes, tags, statuts = [], {}, {}
    prem = lambda r, *k: next((r[x] for x in k if r.get(x)), None)
    with zipfile.ZipFile(z) as zf:
        print("[ua] fichiers :", [(i.filename, i.file_size // 1_000_000) for i in zf.infolist()][:12], flush=True)
        for nom in [i.filename for i in zf.infolist() if i.filename.lower().endswith(".xml")]:
            with zf.open(nom) as f:
                pile = []
                for ev, el in ET.iterparse(f, events=("start", "end")):
                    if ev == "start":
                        pile.append(el); continue
                    pile.pop()
                    if len(pile) != 1:
                        continue
                    r = {}
                    for c in el:
                        r.setdefault(c.tag.upper(), (c.text or "").strip())
                        if len(lignes) < 20000:
                            tags[c.tag.upper()] = tags.get(c.tag.upper(), 0) + 1
                    n, num = prem(r, "NAME", "NAME_OBJ", "SHORT_NAME"), prem(r, "EDRPOU", "EDRPOU_OBJ", "CODE")
                    st = r.get("STAN") or ""; statuts[st] = statuts.get(st, 0) + 1
                    adr = r.get("ADDRESS") or ""
                    cp = re.search(r"\b(\d{5})\b", adr); v = re.search(r"(?:місто|м\.|село|селище міського типу|селище|смт)\s+([^,]+)", adr)
                    if n and num:
                        lignes.append((num, n, r.get("OPF"), st, cp.group(1) if cp else None, v.group(1).strip() if v else None,
                                       (r.get("REGISTRATION") or "").split(";")[0].strip()[:10] or None))
                    el.clear(); pile[0].clear()
    os.remove(z)
    print(f"[ua] balises : {sorted(tags.items(), key=lambda x: -x[1])[:40]} ; statuts : {sorted(statuts.items(), key=lambda x: -x[1])[:8]}", flush=True)
    d = pd.DataFrame(lignes, columns=["numero", "nom", "forme_brute", "st", "code_postal", "ville", "date_debut"]).drop_duplicates("numero")
    if len(d) < 500000:
        raise RuntimeError(f"[ua] {len(d)} lignes seulement, structure à revoir, rien n'est écrit")
    d["statut"] = d["st"].str.lower().map(lambda x: "actif" if x.startswith("зареєстровано") else ("radie" if x.startswith("припинено") else "autre"))
    d["date_debut"] = pd.to_datetime(d["date_debut"], format="%d.%m.%Y", errors="coerce").dt.strftime("%Y-%m-%d")
    d["pays"] = "ua"; d["id"] = "ua:" + d["numero"].astype(str); d["individuelle"] = False
    d["source"] = "Ministère de la Justice d'Ukraine, EDR (data.gov.ua)"; d["licence"] = "CC BY"
    print(f"[ua] ville trouvée {int(d['ville'].notna().sum())} ; formes {d['forme_brute'].value_counts().head(5).to_dict()}", flush=True)
    ecrire("ua", d)


# ---------------------------------------------------------------- Moldavie (Agenția Servicii Publice, dataset.gov.md, XLSX hebdomadaire)
def moldavie():
    pk = json.loads(get("https://dataset.gov.md/api/3/action/package_show?id=a1f38191-f35c-4180-8d80-297851a08f60"))["result"]
    res = sorted([r for r in pk["resources"] if (r.get("format") or "").lower().startswith("xls")], key=lambda r: r.get("created") or "")
    r = res[-1]; print(f"[md] ressource : {r.get('name')} ({r.get('created','')[:10]}), licence {pk.get('license_id')}", flush=True)
    z = "/tmp/md.xlsx"; telecharger(r["url"], z)
    brut = pd.read_excel(z, dtype=str, header=None, nrows=15)
    ligne_tete = next(i for i in range(len(brut)) if brut.iloc[i].notna().sum() >= 4)
    d = pd.read_excel(z, dtype=str, header=ligne_tete); d.columns = [str(c).strip().lower() for c in d.columns]
    explorer("md", d); os.remove(z)
    c = list(d.columns)
    def trouve(*mots):
        return next((x for x in c if any(m in x for m in mots)), None)
    cn, cnum, cforme, cdate, cstat, cadr = trouve("denumire"), trouve("idno", "cod fiscal"), trouve("forma"), trouve("data înreg", "data inreg", "data"), trouve("statut", "lichid"), trouve("adres")
    print(f"[md] colonnes choisies : nom={cn} num={cnum} forme={cforme} date={cdate} statut={cstat} adresse={cadr}", flush=True)
    st = d[cstat].fillna("").str.lower() if cstat else pd.Series([""] * len(d))
    out = pd.DataFrame({"pays": "md", "numero": d[cnum] if cnum else None, "nom": d[cn] if cn else None,
                        "forme_brute": d[cforme] if cforme else None,
                        "statut": st.map(lambda x: "radie" if ("radiat" in x or "lichidat" in x) else ("autre" if "lichid" in x or "insolv" in x else "actif")),
                        "date_debut": d[cdate] if cdate else None, "date_fin": None, "code_postal": None,
                        "ville": d[cadr].fillna("").str.split(",").str[0] if cadr else None, "activite_brute": None,
                        "source": "Agenția Servicii Publice (Registrul de stat al unităților de drept)", "licence": "non précisée (portail de données ouvertes)"})
    out["id"] = "md:" + out["numero"].astype(str); ecrire("md", out)


# ---------------------------------------------------------------- Singapour (ACRA, data.gov.sg, Singapore Open Data Licence)
def singapour():
    did = "d_3f960c10fed6145404ca7b821f263b87"
    url = None
    for _ in range(30):
        j = json.loads(get(f"https://api-open.data.gov.sg/v1/public/api/datasets/{did}/poll-download"))
        url = (j.get("data") or {}).get("url")
        if url:
            break
        get(f"https://api-open.data.gov.sg/v1/public/api/datasets/{did}/initiate-download"); time.sleep(5)
    if not url:
        raise RuntimeError("lien de téléchargement non obtenu")
    z = "/tmp/sg.csv"; telecharger(url, z)
    d = pd.read_csv(z, dtype=str); d.columns = [c.strip().lower() for c in d.columns]; explorer("sg", d); os.remove(z)
    st = col(d, "uen_status_desc").fillna("").str.lower()
    out = pd.DataFrame({"pays": "sg", "numero": col(d, "uen"), "nom": col(d, "entity_name"), "forme_brute": col(d, "entity_type_desc"),
                        "statut": st.map(lambda x: "actif" if x in ("registered", "live") else ("radie" if x else "autre")),
                        "date_debut": col(d, "uen_issue_date"), "date_fin": None, "code_postal": col(d, "reg_postal_code"), "ville": "Singapore",
                        "activite_brute": None, "source": "ACRA (data.gov.sg)", "licence": "Singapore Open Data Licence"})
    out["id"] = "sg:" + out["numero"].astype(str); ecrire("sg", out)


def canada():
    base = "https://d4bf66bykfyaf.cloudfront.net/"
    parts = []
    for f, defaut in (("corporations-active-cbca-en.csv", "actif"), ("corporations-active-non-cbca-en.csv", "actif"),
                      ("corporations-inactive-or-dissolved-cbca-en.csv", "radie"), ("corporations-inactive-or-dissolved-non-cbca-en.csv", "radie")):
        z = "/tmp/ca.csv"; telecharger(base + f, z)
        d = pd.read_csv(z, dtype=str, encoding_errors="replace", on_bad_lines="skip", low_memory=False); os.remove(z)
        d.columns = [c.strip().lower() for c in d.columns]
        if not parts:
            explorer("ca", d)
        c = list(d.columns)
        def trouve(*mots):
            return next((x for x in c if all(m in x for m in mots)), None)
        cnum = trouve("corporation", "number") or trouve("number"); cnom = trouve("name")
        cst = trouve("status"); cdate = trouve("date"); cville = trouve("city"); ccp = trouve("postal"); cprov = trouve("province")
        print(f"[ca] {f} : {len(d)} lignes ; num={cnum} nom={cnom} statut={cst} date={cdate} ville={cville} cp={ccp}", flush=True)
        parts.append(pd.DataFrame({"pays": "ca", "numero": d[cnum], "nom": d[cnom] if cnom else None,
                                   "forme_brute": f.replace("-en.csv", "").replace("corporations-", ""), "statut": defaut,
                                   "date_debut": None, "date_fin": None,
                                   "code_postal": d[ccp] if ccp else None, "ville": d[cville] if cville else None,
                                   "activite_brute": d[cprov] if cprov else None,
                                   "source": "Corporations Canada (ISED, open.canada.ca)", "licence": "Open Government Licence – Canada"}))
    out = pd.concat(parts, ignore_index=True); out["id"] = "ca:" + out["numero"].astype(str); ecrire("ca", out)


def lituanie_sonde():
    x = json.loads(get("https://data.gov.lt/public/api/1/action/package_search?q=juridini%C5%B3%20asmen%C5%B3%20registras&rows=8"))
    for pk in x.get("result", {}).get("results", []):
        print(f"[lt] {pk.get('name')} | {pk.get('title','')[:80]}", flush=True)
        for r in pk.get("resources", []):
            print(f"[lt]    {r.get('format')} {r.get('url')}", flush=True)
    raise RuntimeError("sonde seulement")


# ---------------------------------------------------------------- sondes monde : Brésil (Receita Federal, CNPJ) et Australie (ABN)
def bresil_sonde():
    base = "https://arquivos.receitafederal.gov.br/dados/cnpj/dados_abertos_cnpj/"
    x = get(base).decode("utf-8", "replace")
    mois = sorted(set(re.findall(r'href="(\d{4}-\d{2})/?"', x)))
    print(f"[br] mois disponibles : {mois[-4:]}", flush=True)
    y = get(base + mois[-1] + "/").decode("utf-8", "replace")
    for nom, taille in re.findall(r'href="([^"]+\.zip)".*?(\d+(?:\.\d+)?[KMG])', y, re.S)[:40]:
        print(f"[br]   {nom} {taille}", flush=True)
    raise RuntimeError("sonde seulement")


def australie_sonde():
    ckan_sonde("au", "https://data.gov.au/data", pkg="abn-bulk-extract", telecharge=False)


# ---------------------------------------------------------------- Australie (ABR, ABN Bulk Extract, CC BY 3.0 AU) : XML en flux
def australie():
    import xml.etree.ElementTree as ET
    import pyarrow as pa, pyarrow.parquet as pq
    base = "https://data.gov.au/data/dataset/5bd7fcab-e315-42cb-8daf-50b7efc2027e/resource/"
    parts = ["0ae4d427-6fa8-4d40-8e76-c6909b5a071b/download/public_split_1_10.zip",
             "635fcb95-7864-4509-9fa7-a62a6e32b62d/download/public_split_11_20.zip"]
    os.makedirs(f"{SORTIE}/au", exist_ok=True)
    schema = pa.schema([(c, pa.bool_() if c == "individuelle" else pa.string()) for c in COLS])
    w = pq.ParquetWriter(f"{SORTIE}/au/entreprises.parquet", schema, compression="zstd")
    tot = act = perso = 0; types = {}
    for part in parts:
        z = "/tmp/au.zip"; telecharger(base + part, z)
        with zipfile.ZipFile(z) as zf:
            for nom in sorted(n for n in zf.namelist() if n.lower().endswith(".xml")):
                lot = []
                for ev, el in ET.iterparse(zf.open(nom), events=("end",)):
                    if el.tag != "ABR":
                        continue
                    abn = el.find("ABN"); et = el.findtext("EntityType/EntityTypeInd") or ""
                    txt = el.findtext("EntityType/EntityTypeText") or et
                    est_perso = et == "IND"
                    nomr = (el.findtext("MainEntity/NonIndividualName/NonIndividualNameText") or
                            el.findtext("LegalEntity/NonIndividualName/NonIndividualNameText"))
                    if est_perso:
                        ind = el.find("LegalEntity/IndividualName")
                        if ind is not None:
                            parts = [x.text for x in ind.findall("GivenName") if x.text] + [ind.findtext("FamilyName") or ""]
                            nomr = " ".join(p for p in parts if p).strip().title() or None
                        commercial = el.findtext("OtherEntity/NonIndividualName/NonIndividualNameText")
                        if commercial:
                            nomr = commercial
                    adr = el.find("MainEntity/BusinessAddress/AddressDetails") or el.find("LegalEntity/BusinessAddress/AddressDetails")
                    st = (abn.get("status") if abn is not None else "") or ""
                    lot.append({"id": "au:" + (abn.text if abn is not None else ""), "pays": "au", "numero": abn.text if abn is not None else None,
                                "nom": nomr, "individuelle": est_perso, "forme_brute": txt, "statut": "actif" if st == "ACT" else ("radie" if st == "CAN" else "autre"),
                                "date_debut": abn.get("ABNStatusFromDate") if abn is not None else None, "date_fin": None,
                                "code_postal": adr.findtext("Postcode") if adr is not None else None,
                                "ville": adr.findtext("State") if adr is not None else None, "activite_brute": None,
                                "source": "Australian Business Register (ABN Bulk Extract, data.gov.au)", "licence": "CC BY 3.0 AU"})
                    tot += 1; act += st == "ACT"; perso += est_perso; types[txt[:40]] = types.get(txt[:40], 0) + 1
                    el.clear()
                    if len(lot) >= 200000:
                        w.write_table(pa.Table.from_pylist(lot, schema=schema)); lot = []
                if lot:
                    w.write_table(pa.Table.from_pylist(lot, schema=schema))
                print(f"[au] {nom} : {tot} entrées cumulées", flush=True)
        os.remove(z)
    w.close()
    st = {"pays": "au", "total": tot, "actives": act, "radiees": None, "individuelles": perso, "lu_le": time.strftime("%Y-%m-%d"),
          "note": "ville = État (adresse publique limitée à l'État et au code postal)"}
    json.dump(st, open(f"{SORTIE}/au/stats.json", "w"), ensure_ascii=False, indent=1)
    print(f"[au] types : {dict(sorted(types.items(), key=lambda x: -x[1])[:12])}", flush=True)
    print(json.dumps(st, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- Brésil (Receita Federal, CNPJ, dados abertos) : DuckDB, fichier par fichier
def bresil():
    import base64, subprocess, duckdb
    base = "https://arquivos.receitafederal.gov.br/public.php/webdav/"
    auth = {"Authorization": "Basic " + base64.b64encode(b"YggdBLfdninEJX9:").decode()}   # jeton public du partage officiel
    def dl(url, chemin):   # avec reprise (le serveur peut couper)
        attendu = None
        for essai in range(10):
            deja = os.path.getsize(chemin) if os.path.exists(chemin) else 0
            h = {**UA, **auth, "Range": f"bytes={deja}-"}
            try:
                with urllib.request.urlopen(urllib.request.Request(url, headers=h), timeout=3600) as r, open(chemin, "ab" if deja else "wb") as f:
                    cr = r.headers.get("Content-Range") or ""
                    attendu = int(cr.rsplit("/", 1)[1]) if "/" in cr else (int(r.headers["Content-Length"]) if r.headers.get("Content-Length") and not deja else attendu)
                    if deja and r.status == 200:
                        f.truncate(0); f.seek(0)
                    while True:
                        b = r.read(1 << 22)
                        if not b:
                            break
                        f.write(b)
            except Exception as e:
                print(f"[br] coupure {type(e).__name__}, reprise", flush=True)
            if attendu is None or os.path.getsize(chemin) >= attendu:
                return
        raise RuntimeError("téléchargement incomplet")
    mois = None
    for m in ("2026-12", "2026-11", "2026-10"):
        try:
            urllib.request.urlopen(urllib.request.Request(base + m + "/Municipios.zip", headers={**UA, **auth}, method="HEAD"), timeout=60)
            mois = m; break
        except Exception as e:
            print(f"[br] {m} : {type(e).__name__} {str(e)[:80]}", flush=True)
    if not mois:
        raise RuntimeError("aucun mois trouvé")
    print(f"[br] mois : {mois}", flush=True)
    os.makedirs("/tmp/br", exist_ok=True)
    con = duckdb.connect("/tmp/br/br.duckdb"); con.execute("SET memory_limit='10GB'; SET threads=4")
    def csv_utf8(nom):
        z = f"/tmp/br/{nom}"; dl(base + mois + "/" + nom, z)
        sortie = z.replace(".zip", ".csv")
        # iconv -c renvoie 1 dès qu'il saute un caractère invalide : on vérifie le résultat plutôt que le code de retour
        r = subprocess.run(f"unzip -p '{z}' | iconv -f CP1252 -t UTF-8 -c > '{sortie}'; echo ${{PIPESTATUS[0]}}", shell=True,
                           executable="/bin/bash", capture_output=True, text=True)
        code_unzip = (r.stdout.strip().splitlines() or ["?"])[-1]
        print(f"[br] {nom} : zip {os.path.getsize(z)//1_000_000} Mo -> csv {os.path.getsize(sortie)//1_000_000} Mo (unzip {code_unzip})", flush=True)
        os.remove(z)
        if os.path.getsize(sortie) == 0 or code_unzip not in ("0", "1"):
            raise RuntimeError(f"{nom} illisible")
        return sortie
    c = csv_utf8("Municipios.zip")
    con.execute(f"CREATE TABLE mun AS SELECT * FROM read_csv('{c}', delim=';', header=false, quote='\"', all_varchar=true, columns={{'code':'VARCHAR','nom':'VARCHAR'}})"); os.remove(c)
    con.execute("CREATE TABLE emp (cnpj VARCHAR, nom VARCHAR, nat VARCHAR)")
    con.execute("CREATE TABLE est (cnpj VARCHAR, sit VARCHAR, dsit VARCHAR, debut VARCHAR, cep VARCHAR, uf VARCHAR, mun VARCHAR, cnae VARCHAR)")
    for i in range(10):
        c = csv_utf8(f"Empresas{i}.zip")
        con.execute(f"INSERT INTO emp SELECT column0, column1, column2 FROM read_csv('{c}', delim=';', header=false, quote='\"', all_varchar=true, ignore_errors=true)")
        os.remove(c)
        c = csv_utf8(f"Estabelecimentos{i}.zip")
        con.execute(f"INSERT INTO est SELECT column00, column05, column06, column10, column18, column19, column20, column11 FROM read_csv('{c}', delim=';', header=false, quote='\"', all_varchar=true, ignore_errors=true) WHERE column03 = '1'")
        os.remove(c)
        print(f"[br] lot {i} : {con.execute('SELECT count(*) FROM emp').fetchone()[0]} sociétés, {con.execute('SELECT count(*) FROM est').fetchone()[0]} sièges", flush=True)
    print(f"[br] natures : {con.execute('SELECT nat, count(*) n FROM emp GROUP BY 1 ORDER BY 2 DESC LIMIT 12').fetchall()}", flush=True)
    os.makedirs(f"{SORTIE}/br", exist_ok=True)
    # 2135 Empresário individual, 4xxx personnes physiques : pas de nom (le nom contient souvent le CPF)
    con.execute(f"""COPY (SELECT 'br:' || e.cnpj AS id, 'br' AS pays, e.cnpj AS numero,
        CASE WHEN e.nat = '2135' OR e.nat LIKE '4%' THEN trim(regexp_replace(e.nom, '[\s.\-]*[0-9]{3}\.?[0-9]{3}\.?[0-9]{3}-?[0-9]{2}\s*$', ''))
             ELSE e.nom END AS nom, e.nat AS forme_brute, (e.nat = '2135' OR e.nat LIKE '4%') AS individuelle,
        CASE s.sit WHEN '02' THEN 'actif' WHEN '2' THEN 'actif' WHEN '08' THEN 'radie' WHEN '8' THEN 'radie' ELSE 'autre' END AS statut,
        s.debut AS date_debut, CASE WHEN s.sit IN ('08','8') THEN s.dsit END AS date_fin, s.cep AS code_postal, m.nom AS ville,
        s.cnae AS activite_brute, 'Receita Federal do Brasil (dados abertos CNPJ, {mois})' AS source, 'ODbL (dados.gov.br)' AS licence
        FROM emp e LEFT JOIN est s USING (cnpj) LEFT JOIN mun m ON m.code = s.mun)
        TO '{SORTIE}/br/entreprises.parquet' (FORMAT parquet, COMPRESSION zstd)""")
    r = con.execute(f"SELECT count(*), sum(statut='actif')::BIGINT, sum(statut='radie')::BIGINT, sum(individuelle::INT)::BIGINT FROM '{SORTIE}/br/entreprises.parquet'").fetchone()
    st = {"pays": "br", "total": int(r[0]), "actives": int(r[1]), "radiees": int(r[2]), "individuelles": int(r[3]), "mois": mois,
          "lu_le": time.strftime("%Y-%m-%d")}
    json.dump(st, open(f"{SORTIE}/br/stats.json", "w"), ensure_ascii=False, indent=1)
    print(json.dumps(st, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- outil générique (20.12) : fichier tabulaire + colonnes devinées
def trouve(d, *groupes):
    """Première colonne dont le nom contient tous les mots d'un des groupes (« entity name », « name »…)."""
    cs = list(d.columns)
    for g in groupes:   # nom exact d'abord (« estado matricula » = « estado_matricula »)
        for c in cs:
            if c.lower().replace("_", " ").strip() == g.lower().replace("_", " ").strip():
                return c
    for g in groupes:
        mots = g.lower().split()
        for c in cs:
            if all(m in c.lower() for m in mots):
                return c
    return None


def generique(cc, d, source, licence, num=(), nom=(), forme=(), statut=(), debut=(), fin=(), cp=(), ville=(), act=(),
              actif=None, perso=None, extra=None):
    d.columns = [str(c).strip().lower() for c in d.columns]; explorer(cc, d)
    cnum, cnom, cfor, cst, cdeb, cfin, ccp, cvil, cact = (trouve(d, *g) for g in (num, nom, forme, statut, debut, fin, cp, ville, act))
    print(f"[{cc}] colonnes choisies : num={cnum} nom={cnom} forme={cfor} statut={cst} début={cdeb} fin={cfin} cp={ccp} ville={cvil}", flush=True)
    vide = pd.Series([None] * len(d), index=d.index)
    g = lambda c: d[c] if c else vide
    st = g(cst).fillna("").astype(str)
    if actif is None:
        statut_s = g(cfin).fillna("").astype(str).str.strip().eq("").map({True: "actif", False: "radie"}) if cfin else pd.Series(["actif"] * len(d), index=d.index)
    else:
        statut_s = st.map(actif)
    ind = perso(d) if perso else vide
    out = pd.DataFrame({"pays": cc, "numero": g(cnum), "nom": g(cnom), "forme_brute": g(cfor), "statut": statut_s,
                        "date_debut": g(cdeb), "date_fin": g(cfin), "code_postal": g(ccp), "ville": g(cvil), "activite_brute": g(cact),
                        "source": source, "licence": licence, "individuelle": ind})
    out["id"] = cc + ":" + out["numero"].astype(str)
    ecrire(cc, out, extra)


def socrata(cc, domaine, ident, **k):
    z = f"/tmp/{cc}.csv"
    try:   # nouvelle adresse Socrata (l'ancienne répond 410)
        telecharger(f"https://{domaine}/api/v3/views/{ident}/export.csv?accessType=DOWNLOAD", z)
    except Exception as e:
        print(f"[{cc}] export v3 : {type(e).__name__} {str(e)[:80]} ; essai /resource", flush=True)
        telecharger(f"https://{domaine}/resource/{ident}.csv?$limit=50000000", z)
    d = pd.read_csv(z, dtype=str, low_memory=False, on_bad_lines="skip"); os.remove(z)
    prep = k.pop("prep", None)
    if prep:
        d = prep(d)
    generique(cc, d, **k)


# États-Unis : pas de registre national ; registres des États publiés en données ouvertes (Socrata)
def us_ny():
    socrata("us-ny", "data.ny.gov", "n9v6-gdp6", source="New York Department of State (Active Corporations, data.ny.gov)",
            licence="données publiques de l'État de New York", num=("dos id",), nom=("current entity name", "entity name"),
            forme=("entity type",), debut=("initial dos filing date", "filing date"), cp=("dos process zip", "zip"),
            ville=("dos process city", "city"))


def us_co():
    socrata("us-co", "data.colorado.gov", "4ykn-tg5h", source="Colorado Secretary of State (Business Entities, data.colorado.gov)",
            licence="données publiques de l'État du Colorado", num=("entityid", "entity id"), nom=("entityname", "entity name"),
            forme=("entitytype", "entity type"), statut=("entitystatus", "status"), debut=("entityformdate", "form date"),
            cp=("principalzipcode", "zip"), ville=("principalcity", "city"),
            actif=lambda x: "actif" if x.strip().lower() in ("good standing", "exists", "active") else ("radie" if x else "autre"))


def us_or():
    socrata("us-or", "data.oregon.gov", "tckn-sxa6", source="Oregon Secretary of State (Active Businesses, data.oregon.gov)",
            licence="données publiques de l'État de l'Oregon", num=("registry number",), nom=("business name",),
            forme=("entity type",), debut=("registry date",), cp=("zip",), ville=("city",))


def us_ct():
    socrata("us-ct", "data.ct.gov", "n7gp-d28j", source="Connecticut Secretary of the State (Business Registry, data.ct.gov)",
            licence="données publiques de l'État du Connecticut", num=("accountnumber", "account number", "id"), nom=("name",),
            forme=("business_type", "type"), statut=("status",), debut=("date_registration", "registration date"),
            cp=("billingpostalcode", "zip"), ville=("billingcity", "city"),
            actif=lambda x: "actif" if x.strip().lower() == "active" else ("radie" if x else "autre"))


def us_ia():
    socrata("us-ia", "data.iowa.gov", "ez5t-3qay", source="Iowa Secretary of State (Active Business Entities, data.iowa.gov)",
            licence="données publiques de l'État de l'Iowa", num=("corp number", "number"), nom=("legal name", "name"),
            forme=("corporation type", "type"), debut=("effective date", "date"), cp=("zip",), ville=("city",))


# Pérou : SUNAT, padrón reducido du RUC (tous les contribuables ; RUC 10… = personnes physiques)
def perou():
    z = "/tmp/pe.zip"; telecharger("https://www.sunat.gob.pe/descargaPRR/padron_reducido_ruc.zip", z)
    with zipfile.ZipFile(z) as zf:
        nom = max(zf.namelist(), key=lambda n: zf.getinfo(n).file_size)
        d = pd.read_csv(zf.open(nom), sep="|", dtype=str, encoding="latin-1", on_bad_lines="skip", quoting=3, low_memory=False)
    os.remove(z)
    generique("pe", d, source="SUNAT (padrón reducido del RUC)", licence="données publiques SUNAT",
              num=("ruc",), nom=("nombre", "razón social", "razon social"), statut=("estado",), cp=("ubigeo",),
              actif=lambda x: "actif" if x.strip().upper() == "ACTIVO" else ("radie" if "BAJA" in x.upper() else "autre"),
              perso=lambda d: d[trouve(d, "ruc")].fillna("").str.startswith("10"))


# Argentine : Registro Nacional de Sociedades (ministère de la Justice, CKAN, CC BY 4.0)
def argentine():
    pk = json.loads(get("https://datos.jus.gob.ar/api/3/action/package_show?id=registro-nacional-de-sociedades"))["result"]
    res = [r for r in pk["resources"] if (r.get("format") or "").lower() in ("zip", "csv") and "muestreo" not in (r.get("name") or "").lower()
           and "asociaciones" not in (r.get("name") or "").lower()]
    for r in res[:12]:
        print(f"[ar] ressource : {r.get('name')} | {r.get('format')} | {r.get('created','')[:10]}", flush=True)
    r = sorted(res, key=lambda r: r.get("created") or "")[-1]
    z = "/tmp/ar.bin"; telecharger(r["url"], z)
    d = lire_csv(z, sep=None, enc="utf-8"); os.remove(z)
    d["_statut"] = "inconnu"   # le fichier ne donne pas l'état (en activité ou non)
    generique("ar", d, source="Registro Nacional de Sociedades (datos.jus.gob.ar)", licence="CC BY 4.0", statut=("_statut",), actif=lambda x: "autre",
              extra={"note": "statut non fourni par le registre : toutes les sociétés inscrites"},
              num=("cuit",), nom=("razon social", "razón social", "denominacion"), forme=("tipo societario", "tipo"),
              debut=("fecha hora contrato social", "fecha"), cp=("dom fiscal cp", "cp"), ville=("dom fiscal localidad", "localidad"),
              act=("actividad codigo", "actividad"))


# Israël : registre des sociétés (ministère de la Justice, data.gov.il, CKAN)
def israel():
    x = json.loads(get("https://data.gov.il/api/3/action/package_search?q=%D7%A8%D7%A9%D7%9D%20%D7%94%D7%97%D7%91%D7%A8%D7%95%D7%AA&rows=10"))
    best = None
    for pk in x["result"]["results"]:
        print(f"[il] paquet {pk.get('name')} | {pk.get('title','')[:70]}", flush=True)
        for r in pk.get("resources", []):
            print(f"[il]    {r.get('format')} {(r.get('name') or '')[:60]} {r.get('url')}", flush=True)
            if best is None and (r.get("format") or "").lower() == "csv" and "חבר" in (pk.get("title") or ""):
                best = r
    if not best:
        raise RuntimeError("ressource CSV introuvable")
    z = "/tmp/il.csv"
    try:
        req = urllib.request.Request(best["url"], headers={"User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36"})
        with urllib.request.urlopen(req, timeout=1800) as r, open(z, "wb") as f:
            f.write(r.read())
        d = lire_csv(z, sep=",", enc="utf-8"); os.remove(z)
    except Exception as e:
        print(f"[il] fichier : {type(e).__name__} {str(e)[:80]} ; essai API datastore", flush=True)
        rid = best["url"].split("/resource/")[1].split("/")[0]; lignes, off = [], 0
        while True:
            j = json.loads(get(f"https://data.gov.il/api/3/action/datastore_search?resource_id={rid}&limit=32000&offset={off}"))["result"]
            lignes += j["records"]; off += 32000
            if off >= j.get("total", 0) or not j["records"]:
                break
        d = pd.DataFrame(lignes).astype(str)
    generique("il", d, source="Rasham HaChavarot, registre des sociétés (data.gov.il)", licence="données ouvertes data.gov.il",
              num=("מספר חברה",), nom=("שם חברה",), forme=("סוג תאגיד",), statut=("סטטוס חברה", "סטטוס"),
              debut=("תאריך התאגדות",), cp=("מיקוד",), ville=("שם עיר", "עיר"),
              actif=lambda x: "actif" if x.strip() == "פעילה" else ("radie" if x.strip() else "autre"))


# Chili : Registro de Empresas y Sociedades (ministère de l'Économie, datos.gob.cl)
def chili_res():   # Registro de Empresas y Sociedades : sociétés créées par le registre électronique depuis 2013 (forme et date exactes)
    x = json.loads(get("https://datos.gob.cl/api/3/action/package_search?q=registro%20de%20empresas%20y%20sociedades&rows=5"))
    urls = []
    for pk in x["result"]["results"]:
        print(f"[cl] paquet {pk.get('name')} | {pk.get('title','')[:70]}", flush=True)
        for r in pk.get("resources", []):
            if (r.get("format") or "").lower() in ("csv", "xlsx", "zip"):
                urls.append(r["url"]); print(f"[cl]    {r.get('format')} {(r.get('name') or '')[:60]}", flush=True)
        if urls:
            break
    parts = []
    for u in urls:
        z = "/tmp/cl.bin"; telecharger(u, z)
        try:
            parts.append(lire_csv(z, sep=None, enc="utf-8") if not u.lower().endswith("xlsx") else pd.read_excel(z, dtype=str))
        except Exception as e:
            print(f"[cl] lecture {u[-60:]} : {type(e).__name__}", flush=True)
        os.remove(z)
    d = pd.concat(parts, ignore_index=True); d.columns = [str(c).strip().lower().lstrip("\ufeff") for c in d.columns]
    print(f"[cl] actes : {d['tipo de actuacion'].fillna('(vide)').str[:30].value_counts().head(10).to_dict()}", flush=True)
    dissoutes = set(d.loc[d["tipo de actuacion"].fillna("").str.upper().str.contains("DISOLUC"), "rut"])
    d = d.sort_values("fecha de registro (ultima firma)").drop_duplicates("rut", keep="first")
    d["fin"] = d["rut"].map(lambda r: "dissoute" if r in dissoutes else "")
    return d


def chili():
    """22.12 : SII (administration fiscale), listes officielles de TOUTES les personnes morales (sii.cl, régénérées chaque mois) :
    raison sociale, début et fin d'activité, domicile, activités. Complété par le registre électronique des sociétés (forme, date de création).
    Les successions et indivisions (noms de familles) ne sont pas gardées ; l'adresse se limite à la commune."""
    B = "https://www.sii.cl/estadisticas/nominas/"
    def txt(zf, nom, cols):
        with zf.open(nom) as f:
            tete = f.read(4 << 20)
        try:
            tete[:-8].decode("utf-8"); enc = "utf-8"
        except UnicodeDecodeError:
            enc = "latin-1"
        with zf.open(nom) as f:
            d = pd.read_csv(f, sep="\t", dtype=str, encoding=enc, encoding_errors="replace", quoting=3, on_bad_lines="skip", usecols=lambda c: c.strip() in cols)
        d.columns = [c.strip() for c in d.columns]; print(f"[cl] {nom} : {len(d)} lignes ({enc})", flush=True); return d
    def lot(n):
        z = f"/tmp/{n}.zip"; telecharger(B + n + ".zip", z); time.sleep(3); return zipfile.ZipFile(z)
    propre = lambda c: c.fillna("").str.replace(r"\s+", " ", regex=True).str.strip()
    q = lot("PUB_NOMBRES_PJ"); codes = next(n for n in q.namelist() if "CODIGO" in n.upper()); noms = next(n for n in q.namelist() if "NOMBRES" in n.upper())
    st = txt(q, codes, ("COD_SUBTIPO", "SUBTIPO", "TIPO")); d = txt(q, noms, ("RUT", "DV", "COD_SUBTIPO", "RAZON_SOCIAL", "FECHA_INICIO_VIG", "FECHA_TG_VIG"))
    for c in d.columns:
        d[c] = propre(d[c])
    d["numero"] = d["RUT"].str.lstrip("0") + "-" + d["DV"].str.upper()
    st["cle"] = propre(st["COD_SUBTIPO"]); nb = d["COD_SUBTIPO"].value_counts(); st["nb"] = st["cle"].map(nb).fillna(0).astype(int)
    print(f"[cl] sous-types (libellés officiels, nombre) : {[(r.SUBTIPO.strip(), r.TIPO.strip(), r.nb) for r in st.sort_values('nb', ascending=False).fillna('').itertuples()]} ; sans code {int((~d['COD_SUBTIPO'].isin(st['cle'])).sum())}", flush=True)
    print(f"[cl] dates : début {d['FECHA_INICIO_VIG'].ne('').sum()}, fin {d['FECHA_TG_VIG'].ne('').sum()} ; doublons de numéro {int(d['numero'].duplicated().sum())} ; sans nom {int(d['RAZON_SOCIAL'].eq('').sum())}", flush=True)
    d["forme_brute"] = d["COD_SUBTIPO"].map(st.drop_duplicates("cle").set_index("cle")["SUBTIPO"].str.strip()); t = d["COD_SUBTIPO"].map(st.drop_duplicates("cle").set_index("cle")["TIPO"].str.strip())
    famille = (d["forme_brute"].fillna("") + " " + t.fillna("")).str.contains(r"SUCESI|HEREDITARIA|COMUNIDAD|PERSONA NATURAL", case=False) | d["RAZON_SOCIAL"].str.contains(r"^SUC(?:ESI[OÓ]N)?\b|\bSUCESI[OÓ]N\b", case=False)
    print(f"[cl] successions et indivisions écartées : {int(famille.sum())}", flush=True); d = d[~famille & d["RAZON_SOCIAL"].ne("")].drop_duplicates("numero", keep="last")
    iso = lambda c: pd.to_datetime(c, errors="coerce", format="mixed", dayfirst=not c[c.ne("")].head(50).str.match(r"\d{4}-").all()).dt.strftime("%Y-%m-%d")
    d["date_debut"] = iso(d["FECHA_INICIO_VIG"]); d["date_fin"] = iso(d["FECHA_TG_VIG"]); d["nom"] = d["RAZON_SOCIAL"]
    q = lot("PUB_NOM_DIRECCIONES"); a = txt(q, next(n for n in q.namelist() if "DOMICILIO" in n.upper()), ("RUT", "VIGENCIA", "FECHA", "COMUNA"))
    a["RUT"] = propre(a["RUT"]).str.lstrip("0"); a = a[propre(a["COMUNA"]).ne("")].sort_values(["VIGENCIA", "FECHA"]).drop_duplicates("RUT", keep="last"); d["ville"] = d["RUT"].str.lstrip("0").map(a.set_index("RUT")["COMUNA"].str.strip().str.title()); del a
    q = lot("PUB_NOM_ACTECOS"); a = txt(q, q.namelist()[0], ("RUT", "CODIGO ACTIVIDAD", "DESC. ACTIVIDAD ECONOMICA")); a["RUT"] = propre(a["RUT"]).str.lstrip("0"); a = a.drop_duplicates("RUT")
    d["activite_brute"] = d["RUT"].str.lstrip("0").map(a.set_index("RUT")["DESC. ACTIVIDAD ECONOMICA"].str.strip()); del a
    if len(d) < 2000000:
        raise RuntimeError(f"Chili : {len(d)} personnes morales seulement, rien n'est écrit")
    # registre électronique (RES) : forme et date de création exactes, dissolutions, sociétés trop récentes pour la liste du SII
    r = chili_res(); r["numero"] = r["rut"].fillna("").str.upper().str.replace(r"[^0-9K]", "", regex=True).str.replace(r"^0*(\d+)([0-9K])$", r"\1-\2", regex=True)
    r = r[r["numero"].str.match(r"^\d+-[0-9K]$")].drop_duplicates("numero"); cf, cd, cn, cv = (next(c for c in r.columns if m(c)) for m in (lambda c: "codigo de sociedad" in c, lambda c: "fecha de registro" in c, lambda c: "razon social" in c or "razón social" in c, lambda c: "comuna tributaria" in c))
    r["d"] = iso(propre(r[cd])); r = r.set_index("numero"); k = d["numero"]; dans = k.isin(r.index); viv = set(r.index[r["fin"].eq("")]); mort = set(r.index) - viv
    d["forme_brute"] = k.map(r[cf]).where(dans, d["forme_brute"]); d["date_debut"] = k.map(r["d"]).fillna(d["date_debut"])
    d["statut"] = ["radie" if f or n in mort else ("actif" if i or n in viv else "autre") for f, i, n in zip(d["FECHA_TG_VIG"].ne(""), d["FECHA_INICIO_VIG"].ne(""), k)]
    d["source"] = "SII, Nóminas de personas jurídicas (sii.cl)"; d["licence"] = "publication officielle, licence non précisée"
    n = r[~r.index.isin(set(k))]; n = pd.DataFrame({"numero": n.index, "nom": n[cn].values, "forme_brute": n[cf].values, "date_debut": n["d"].values, "ville": n[cv].values, "statut": ["actif" if x in viv else "radie" for x in n.index], "source": "Registro de Empresas y Sociedades (datos.gob.cl)", "licence": "données ouvertes datos.gob.cl"})
    print(f"[cl] SII {len(d)} ; reliées au registre électronique {int(dans.sum())} ; ajoutées {len(n)} ; statuts {d['statut'].value_counts().to_dict()} ; avec commune {int(d['ville'].notna().sum())}, activité {int(d['activite_brute'].notna().sum())}, date {int(d['date_debut'].notna().sum())}", flush=True)
    d = pd.concat([d, n], ignore_index=True); d["pays"] = "cl"; d["id"] = "cl:" + d["numero"]; d["individuelle"] = d["forme_brute"].fillna("").str.upper().str.contains(r"^EIRL|INDIVIDUAL", regex=True)
    ecrire("cl", d, {"note": "toutes les personnes morales connues de l'administration fiscale ; radiée = fin d'activité déclarée ou dissolution publiée ; autre = numéro attribué, aucun début d'activité déclaré"})


# Taïwan : registre fiscal des entreprises (財政部財政資訊中心, données ouvertes ; licence Open Government Data v1)
def taiwan():
    parts = []
    for f, defaut in (("BGMOPEN1", "actif"), ("BGMOPEN1X", "autre"), ("BGMOPEN1Y", "autre")):
        for ext in (".zip", ".csv"):
            z = f"/tmp/tw{ext}"
            try:
                telecharger(f"https://eip.fia.gov.tw/data/{f}{ext}", z)
            except Exception as e:
                print(f"[tw] {f}{ext} : {type(e).__name__}", flush=True); continue
            d = lire_csv(z, sep=",", enc="utf-8"); os.remove(z); d["_defaut"] = defaut
            print(f"[tw] {f}{ext} : {len(d)} lignes", flush=True); parts.append(d); break
    d = pd.concat(parts, ignore_index=True)
    generique("tw", d, source="財政部財政資訊中心 (全國營業(稅籍)登記資料集)", licence="Open Government Data License v1 (Taïwan)",
              num=("統一編號",), nom=("營業人名稱",), forme=("組織別名稱", "組織別"), statut=("_defaut",), debut=("設立日期",),
              ville=("營業地址",), act=("行業代號",), actif=lambda x: x if x in ("actif", "autre") else "autre",
              perso=lambda d: d[trouve(d, "組織別名稱", "組織別") or d.columns[0]].fillna("").str.contains("獨資"))


# Équateur : SRI, catastre du RUC par province (CC BY)
PROV_EC = ["Azuay", "Bolivar", "Canar", "Carchi", "Chimborazo", "Cotopaxi", "El_Oro", "Esmeraldas", "Galapagos", "Guayas", "Imbabura",
           "Loja", "Los_Rios", "Manabi", "Morona_Santiago", "Napo", "Orellana", "Pastaza", "Pichincha", "Santa_Elena",
           "Santo_Domingo_de_los_Tsachilas", "Sucumbios", "Tungurahua", "Zamora_Chinchipe"]
def equateur():
    parts = []
    VARIANTES = {"Canar": ["Canar", "Ca%C3%B1ar", "Canyar"], "Santo_Domingo_de_los_Tsachilas": ["Santo_Domingo_de_los_Tsachilas", "Santo_Domingo",
                 "Santo_Domingo_De_Los_Tsachilas", "Sto_Dgo_Tsachilas"]}
    for pr in PROV_EC:
        z = "/tmp/ec.csv"; ok = False
        for v in VARIANTES.get(pr, [pr]):
            try:
                telecharger(f"https://descargas.sri.gob.ec/download/datosAbiertos/SRI_RUC_{v}.csv", z)
                parts.append(lire_csv(z, sep="|", enc="latin-1")); os.remove(z); ok = True; break
            except Exception as e:
                last = f"{type(e).__name__} {str(e)[:60]}"
        if not ok:
            print(f"[ec] {pr} : {last}", flush=True)
    d = pd.concat(parts, ignore_index=True)
    # 20.12 : le SRI ne dit que « PERSONA NATURAL » ou « SOCIEDAD ». Pour les sociétés, la forme se lit à la fin
    # de la raison sociale (S.A., CIA. LTDA., S.A.S., fondation…), ce que la loi impose d'y écrire.
    ct, cn = trouve(d, "tipo contribuyente"), trouve(d, "razon social")
    nomu = d[cn].fillna("").str.upper().str.replace(r"[.,]", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()
    def f_ec(t, n):
        if "NATURAL" in t: return "PERSONA NATURAL"
        for motif, f in ((r"\bS ?A ?S$|SOCIEDAD POR ACCIONES SIMPLIFICADA", "SOCIEDAD POR ACCIONES SIMPLIFICADA"),
                         (r"\bC(IA|ÍA)? ?LTDA$|LIMITADA$|RESPONSABILIDAD LIMITADA", "COMPAÑIA DE RESPONSABILIDAD LIMITADA"),
                         (r"\bS ?A$|SOCIEDAD ANONIMA|ANÓNIMA", "SOCIEDAD ANONIMA"), (r"\bEP$|EMPRESA PUBLICA|EMPRESA PÚBLICA", "EMPRESA PUBLICA"),
                         (r"COOPERATIVA", "COOPERATIVA"), (r"FUNDACI", "FUNDACION"), (r"ASOCIACI|CORPORACI|CLUB|COMITE|COMITÉ|FEDERACI|SINDICATO", "ASOCIACION"),
                         (r"\bGOBIERNO|MUNICIPIO|MINISTERIO|PREFECTURA|UNIVERSIDAD", "PUBLIC"), (r"\bE ?U$|UNIPERSONAL", "EMPRESA UNIPERSONAL LIMITADA")):
            if re.search(motif, n): return f
        return "SOCIEDAD"
    d["forme_ec"] = [f_ec(str(t).upper(), n) for t, n in zip(d[ct].fillna(""), nomu)]
    print(f"[ec] formes : {d['forme_ec'].value_counts().head(12).to_dict()}", flush=True)
    generique("ec", d, source="Servicio de Rentas Internas (catastro RUC, datos abiertos)", licence="CC BY",
              num=("numero ruc", "ruc"), nom=("razon social",), forme=("forme_ec",), statut=("estado contribuyente",),
              debut=("fecha inicio actividades",), fin=("fecha suspension definitiva",), ville=("descripcion canton", "canton"),
              act=("actividad economica",),
              actif=lambda x: "actif" if x.strip().upper() == "ACTIVO" else ("radie" if x.strip() else "autre"),
              perso=lambda d: d[trouve(d, "tipo contribuyente") or d.columns[0]].fillna("").str.upper().str.contains("NATURAL"))


# Japon : numéros d'entreprise (国税庁, fichier complet) : sonde de la page de téléchargement
def japon():
    import http.cookiejar
    cj = http.cookiejar.CookieJar(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(cj))
    op.addheaders = [("User-Agent", "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/131 Safari/537.36")]
    base = "https://www.houjin-bangou.nta.go.jp/download/zenken/index.html"
    x = op.open(base, timeout=120).read().decode("utf-8", "replace")
    tok_nom, tok = re.search(r'name="([^"]*CNSFWTokenProcessor[^"]*)" value="([^"]+)"', x).groups()
    # numéros de fichiers : appels JavaScript avec un nombre, dans la section CSV Unicode
    sec = x[x.find("Unicode"):] if "Unicode" in x else x
    nums = re.findall(r"doDownload\((\d+)\)", sec) or re.findall(r"\((\d{4,6})\)", sec)
    print(f"[jp] {len(nums)} fichiers trouvés ; extraits onclick : {re.findall(r'onclick=\"([^\"]{0,60})', x)[:6]}", flush=True)
    if not nums:
        raise RuntimeError("numéros de fichiers introuvables")
    # le fichier complet « 00_zenkoku » est le premier de la liste Unicode
    n = nums[0]
    data = urllib.parse.urlencode({tok_nom: tok, "event": "download", "selDlFileNo": n}).encode()
    z = "/tmp/jp.zip"
    with op.open(urllib.request.Request(base, data=data), timeout=3600) as r, open(z, "wb") as f:
        while True:
            b = r.read(1 << 22)
            if not b:
                break
            f.write(b)
    print(f"[jp] fichier {n} : {os.path.getsize(z)//1_000_000} Mo", flush=True)
    with zipfile.ZipFile(z) as zf:
        nom = max((k for k in zf.namelist() if k.lower().endswith(".csv")), key=lambda k: zf.getinfo(k).file_size)
        cols = ["seq", "numero", "process", "correct", "update", "change", "nom", "nom_img", "kind", "pref", "city", "street", "addr_img",
                "pref_code", "city_code", "cp", "addr_out", "addr_out_img", "close_date", "close_cause", "successor", "change_cause",
                "assign_date", "latest", "en_name", "en_pref", "en_addr", "en_addr_out", "furigana", "hihyoji"]
        tete = zf.open(nom).read(4)
        enc = "utf-8-sig" if tete[:3] == b"\xef\xbb\xbf" else ("utf-16" if tete[:2] in (b"\xff\xfe", b"\xfe\xff") else "cp932")
        try:
            d = pd.read_csv(zf.open(nom), header=None, names=cols, dtype=str, encoding=enc, on_bad_lines="skip", low_memory=False)
        except UnicodeDecodeError:
            d = pd.read_csv(zf.open(nom), header=None, names=cols, dtype=str, encoding="utf-8", encoding_errors="replace", on_bad_lines="skip", low_memory=False)
        print(f"[jp] {nom} lu en {enc} : {len(d)} lignes", flush=True)
    os.remove(z)
    print(f"[jp] types (kind) : {d['kind'].value_counts().head(12).to_dict()}", flush=True)
    d["_fin"] = d["close_date"].fillna("")
    generique("jp", d, source="国税庁 法人番号公表サイト (全件データ)", licence="Government of Japan Standard Terms of Use (CC BY 4.0 compatible)",
              num=("numero",), nom=("nom",), forme=("kind",), fin=("_fin",), debut=("assign_date",), cp=("cp",), ville=("city",))


# Chypre : registre des organisations (data.gov.cy) : sonde
def chypre():
    for q in ("organisations", "registered organisations", "companies"):
        try:
            x = json.loads(get(f"https://www.data.gov.cy/api/3/action/package_search?q={urllib.parse.quote(q)}&rows=5"))
            for pk in x["result"]["results"]:
                print(f"[cy] {pk.get('name')} | {pk.get('title','')[:70]}", flush=True)
                for r in pk.get("resources", []):
                    print(f"[cy]    {r.get('format')} {r.get('url')}", flush=True)
        except Exception as e:
            print(f"[cy] {q} : {type(e).__name__} {str(e)[:80]}", flush=True)
    raise RuntimeError("sonde seulement")


# Paraguay : DNIT, listado de RUC con sus equivalencias (10 fichiers ruc0…ruc9 ; RUC < 80 000 000 = personnes)
def paraguay():
    page = get("https://www.dnit.gov.py/web/portal-institucional/listado-de-ruc-con-sus-equivalencias").decode("utf-8", "replace")
    liens = sorted(set(re.findall(r'href="([^"]+ruc\d\.zip[^"]*)"', page)))
    print(f"[py] {len(liens)} fichiers : {[l[-40:] for l in liens]}", flush=True)
    parts = []
    for l in liens:
        u = l if l.startswith("http") else "https://www.dnit.gov.py" + l
        z = "/tmp/py.zip"; telecharger(u, z)
        with zipfile.ZipFile(z) as zf:
            nom = zf.namelist()[0]
            parts.append(pd.read_csv(zf.open(nom), sep="|", header=None, dtype=str, encoding="latin-1", on_bad_lines="skip", quoting=3))
        os.remove(z)
    d = pd.concat(parts, ignore_index=True)
    d = d.iloc[:, :5]; d.columns = ["ruc", "nombre", "dv", "ruc anterior", "estado"]
    generique("py", d, source="DNIT (listado de RUC con sus equivalencias)", licence="données publiques DNIT",
              num=("ruc",), nom=("nombre",), statut=("estado",),
              actif=lambda x: "actif" if x.strip().upper() == "ACTIVO" else ("radie" if "CANCEL" in x.upper() else "autre"),
              perso=lambda d: pd.to_numeric(d["ruc"], errors="coerce").fillna(0) < 80000000)


# Mexique : INEGI, DENUE (établissements ; pas un registre juridique)
def mexique():
    # 20.12 : l'ancien fichier national unique n'existe plus. Le DENUE se publie en fichiers par secteur.
    # 1) on lit les liens .zip de la page de téléchargement ; 2) sinon, on essaie les noms connus par secteur.
    liens = []
    for page in ("https://www.inegi.org.mx/app/descarga/?ti=6", "https://www.inegi.org.mx/app/descarga/?ag=00&ti=6",
                 "https://www.inegi.org.mx/app/mapa/denue/default.aspx"):
        try:
            x = get(page, timeout=120).decode("utf-8", "replace")
            liens += re.findall(r'(?:https?://www\.inegi\.org\.mx)?/contenidos/masiva/denue/[^"\' <>]+?csv\.zip', x)
        except Exception as e:
            print(f"[mx] page {page} : {type(e).__name__} {str(e)[:60]}", flush=True)
    liens = sorted(set(("https://www.inegi.org.mx" + l) if l.startswith("/") else l for l in liens))
    print(f"[mx] {len(liens)} liens trouvés : {liens[:8]}", flush=True)
    if not liens:
        SECT = ["11", "21", "22", "23", "31-33", "43", "46111", "46112-46311", "46321-46531", "46591-46911", "48-49", "51", "52",
                "53", "54", "55", "56", "61", "62", "71", "72_1", "72_2", "81_1", "81_2", "93"]
        liens = [f"https://www.inegi.org.mx/contenidos/masiva/denue/denue_00_{s}_csv.zip" for s in SECT]
    parts = []
    for u in liens:
        z = "/tmp/mx.zip"
        try:
            telecharger(u, z)
            with zipfile.ZipFile(z) as zf:
                for n in zf.namelist():
                    if n.lower().endswith(".csv") and "diccionario" not in n.lower():
                        x = pd.read_csv(zf.open(n), dtype=str, encoding="latin-1", on_bad_lines="skip", low_memory=False)
                        x.columns = [str(c).replace("\ufeff", "").replace("ï»¿", "").strip().lower() for c in x.columns]
                        parts.append(x)
            os.remove(z); print(f"[mx] ok {u.rsplit('/', 1)[-1]}", flush=True)
        except Exception as e:
            print(f"[mx] {u.rsplit('/', 1)[-1]} : {type(e).__name__} {str(e)[:60]}", flush=True)
    if not parts:
        raise RuntimeError("aucun fichier DENUE")
    d = pd.concat(parts, ignore_index=True)
    # 20.12 : la raison sociale est vide pour beaucoup d'établissements (personnes physiques) : on prend alors le nom
    # de l'établissement (enseigne), jamais vide.
    print(f"[mx] colonnes : {list(d.columns)[:8]}", flush=True)
    crs, cne = trouve(d, "raz social", "razon social"), trouve(d, "nom estab", "nombre")
    rs = d[crs].fillna("").astype(str).str.strip() if crs else pd.Series([""] * len(d), index=d.index)
    d["nom_mx"] = rs.where(rs != "", d[cne].fillna("").astype(str).str.strip() if cne else "")
    print(f"[mx] raison sociale vide : {int((rs == '').sum())} sur {len(d)}", flush=True)
    generique("mx", d, source="INEGI, Directorio Estadístico Nacional de Unidades Económicas (DENUE)", licence="Términos de libre uso INEGI",
              num=("id",), nom=("nom_mx",), forme=("__sans_forme__",), debut=("fecha_alta",), cp=("cod_postal",),
              ville=("municipio",), act=("codigo_act",),
              extra={"note": "établissements (unités économiques), pas un registre des sociétés"})


# Inde : MCA, Company Master Data (data.gov.in ; clé publique d'essai du portail)
def inde():
    page = get("https://www.data.gov.in/resource/registrars-companies-roc-wise-company-master-data").decode("utf-8", "replace")
    ids = sorted(set(re.findall(r'[0-9a-f]{8}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{4}-[0-9a-f]{12}', page)))
    print(f"[in] identifiants trouvés : {ids[:8]}", flush=True)
    cle = "579b464db66ec23bdd000001cdd3946e44ce4aad7209ff7b23ac571b"   # clé d'essai publiée par data.gov.in
    for rid in ids:
        try:
            j = json.loads(get(f"https://api.data.gov.in/resource/{rid}?api-key={cle}&format=json&limit=1"))
            print(f"[in] {rid} : total {j.get('total')} ; champs {[f.get('id') for f in j.get('field', [])][:12]}", flush=True)
        except Exception as e:
            print(f"[in] {rid} : {type(e).__name__} {str(e)[:60]}", flush=True)
    raise RuntimeError("sonde seulement")


# ---------------------------------------------------------------- 20.12 après-midi : pays trouvés par les recherches par région
def colombie():   # RUES (Confecámaras), datos.gov.co, CC BY-SA 4.0
    socrata("co", "www.datos.gov.co", "c82u-588k", source="Confecámaras, Registro Único Empresarial y Social (datos.gov.co)",
            licence="CC BY-SA 4.0", num=("numero identificacion", "nit"), nom=("razon social",), forme=("organizacion juridica", "tipo sociedad"),
            statut=("estado matricula", "estado"), debut=("fecha matricula",), fin=("fecha cancelacion",), ville=("ville co",),
            # 20.12 : pas de commune dans le fichier ; la chambre de commerce (« CAMARA DE COMERCIO DE CALI ») donne la ville
            prep=lambda d: d.assign(ville_co=d["camara_comercio"].fillna("").str.upper().str.replace(r"^C[AÁ]MARA DE COMERCIO (DE |DEL )?", "", regex=True).str.title()),
            act=("cod ciiu act econ pri", "ciiu"),
            actif=lambda x: "actif" if x.strip().upper() in ("ACTIVA", "MATRICULA ACTIVA", "ACTIVO") else ("radie" if "CANCEL" in x.upper() else "autre"),
            perso=lambda d: d[trouve(d, "organizacion juridica", "tipo sociedad") or d.columns[0]].fillna("").str.upper().str.contains("NATURAL"))


def us_ia():   # Iowa Data Hub (CC BY 4.0)
    z = "/tmp/ia.csv"; telecharger("https://idh-be.iowa.gov/api/v1/datasets/554/rows.csv", z)
    d = pd.read_csv(z, dtype=str, low_memory=False, on_bad_lines="skip", encoding="latin-1"); os.remove(z)
    generique("us-ia", d, source="Iowa Secretary of State (Active Business Entities, Iowa Data Hub)", licence="CC BY 4.0",
              num=("corp number", "number", "corp_number"), nom=("legal name", "name"), forme=("corporation type", "type"),
              debut=("effective date", "date"), cp=("zip",), ville=("city",))


def rep_dominicaine():   # DGII, registre des contribuables (RNC)
    # 23.12 : les serveurs du site ne donnent pas tous le même fichier (12.12 et 19.12 à quelques minutes d'écart) : on garde le plus récent, et jamais un plus ancien que la base
    z = "/tmp/do.zip"; vu = ""; avant = (r2_json("do/stats.json") or {}).get("fichier_du") or ""
    for k, u in enumerate(("https://www.dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip", "https://dgii.gov.do/app/WebApps/Consultas/RNC/DGII_RNC.zip") * 3):
        try:
            time.sleep(5 if k else 0); telecharger(u, "/tmp/do1.zip")
            with zipfile.ZipFile("/tmp/do1.zip") as zf:
                q = "%04d-%02d-%02d" % max(zf.infolist(), key=lambda n: n.file_size).date_time[:3]
            print(f"[do] {u} : fichier du {q}, {os.path.getsize('/tmp/do1.zip')} o", flush=True)
            if q > vu:
                os.replace("/tmp/do1.zip", z); vu = q
            if vu > avant and (pd.Timestamp.now() - pd.Timestamp(vu)).days <= 6:
                break
        except Exception as e:
            print(f"[do] {u} : {type(e).__name__} {str(e)[:80]}", flush=True)
    if not vu:
        raise RuntimeError("aucun zip RNC")
    if vu < avant:
        raise RuntimeError(f"do : fichier du {vu}, plus ancien que la base ({avant}), rien n'est écrit")
    with zipfile.ZipFile(z) as zf:
        nom = max(zf.namelist(), key=lambda n: zf.getinfo(n).file_size)
        d = pd.read_csv(zf.open(nom), sep="|", header=None, dtype=str, encoding="latin-1", on_bad_lines="skip", quoting=3)
    os.remove(z)
    d = d.iloc[:, :11]; d.columns = ["rnc", "nombre", "comercial", "categoria", "c5", "c6", "c7", "c8", "fecha", "estado", "regimen"][:d.shape[1]]
    # 20.12 : pour une personne physique, le RNC est son numéro de cédula (11 chiffres, pièce d'identité nationale).
    # On ne publie pas d'identifiants personnels en masse (même règle que le CPF brésilien) : seules les personnes
    # morales (RNC à 9 chiffres) sont gardées.
    perso = d["rnc"].fillna("").str.strip().str.len().eq(11)
    print(f"[do] personnes physiques écartées (cédula) : {int(perso.sum())} ; personnes morales : {int((~perso).sum())}", flush=True)
    d = d[~perso].copy()
    d["forme_do"] = "PERSONA JURIDICA"
    m = d["nombre"].fillna("").str.upper().str.replace(r"[.,]", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()   # 23.12 : le fichier ne donne pas la forme, on la lit à la fin du nom
    for r, f in ((r"\bE ?I ?R ?L\b", "EIRL"), (r"\bS ?A ?S\b", "SAS"), (r"\bS ?R ?L\b", "SRL"), (r"\bC ?POR ?A\b|\bCXA\b|\bC X A\b|\bS ?A$|\bS ?A\b(?= |$)(?!.*\bS ?R ?L\b)", "SA"), (r"\b(?:IGLESIA|FUNDACION|FUNDACIÓN)\b", "FUNDACION O IGLESIA"), (r"\bCOOPERATIVA\b|^COOP", "COOPERATIVA"),
                 (r"^(?:ASOCIACION|ASOCIACIÓN|JUNTA DE|CLUB|SINDICATO|FEDERACION|FEDERACIÓN|CENTRO DE MADRES|ASOC)\b", "ASOCIACION"), (r"^CONDOMINIO\b|^RESIDENCIAL\b|^CONSORCIO\b", "CONDOMINIO O CONSORCIO"), (r"^(?:AYUNTAMIENTO|MINISTERIO|ESCUELA|LICEO|DIRECCION GENERAL|HOSPITAL)\b", "ENTIDAD PUBLICA")):
        d.loc[d["forme_do"].eq("PERSONA JURIDICA") & m.str.contains(r, regex=True), "forme_do"] = f
    generique("do", d, source="DGII, Registro Nacional de Contribuyentes (RNC)", licence="données publiques DGII",
              num=("rnc",), nom=("nombre",), forme=("forme_do",), statut=("estado",), debut=("fecha",), act=("categoria",),
              actif=lambda x: "actif" if x.strip().upper() == "ACTIVO" else ("radie" if x.strip().upper() in ("DADO DE BAJA", "ANULADO") else "autre"),
              perso=lambda d: pd.Series([False] * len(d), index=d.index),
              extra={"note": "personnes morales seulement ; personnes physiques écartées (leur RNC est la cédula)", "fichier_du": vu})


def malte():   # Malta Business Registry, données ouvertes
    z = "/tmp/mt.csv"; telecharger("https://openapi.baros.mbr.mt/api/v1/companies/download/companies_opendata.csv", z)
    d = lire_csv(z, sep=None, enc="utf-8"); os.remove(z)
    generique("mt", d, source="Malta Business Registry (données ouvertes)", licence="données ouvertes portal.data.gov.mt",
              num=("registration_number", "registration number", "company number"), nom=("name", "company name"), forme=("type", "company type"),
              statut=("state",), cp=("postcode",), ville=("locality", "town"), act=("area_of_activity",),
              actif=lambda x: "actif" if x.strip().lower() == "active" else ("radie" if x.strip().lower().startswith("struck off") else "autre"))


def moldavie2():   # Agenția Servicii Publice, registre d'État des personnes morales (XLSX)
    z = "/tmp/md.xlsx"
    for an in (time.strftime("%Y"), str(int(time.strftime("%Y")) - 1)):
        try:
            telecharger(f"https://www.asp.gov.md/sites/default/files/date-deschise/date-statistice/{an}/rsud/company.xlsx", z); break
        except Exception as e:
            print(f"[md] {an} : {type(e).__name__}", flush=True)
    brut = pd.read_excel(z, dtype=str, header=None, nrows=15)
    tete = next(i for i in range(len(brut)) if brut.iloc[i].notna().sum() >= 4)
    d = pd.read_excel(z, dtype=str, header=tete); os.remove(z)
    # 20.12 : la ville est dans l'adresse (« MD-2001, mun. Chişinău, str. … ») : on prend le nom après mun./or./s./com.
    ca = trouve(d, "adresa", "adres")
    if ca:
        ad = d[ca].fillna("").astype(str)
        print(f"[md] adresses (exemples) : {ad.head(5).tolist()}", flush=True)
        loc = ad.str.extract(r"(?:\bmun\.|\bor\.|\bs\.|\bcom\.|\bsat\b|\boraşul\b|\bmunicipiul\b)\s*([^,;]+)", expand=False)
        d["ville_md"] = loc.fillna(ad.str.split(",").str[1]).str.strip()
        d["cp_md"] = ad.str.extract(r"MD-?\s*(\d{4})", expand=False)
    generique("md", d, source="Agenția Servicii Publice (Registrul de stat al persoanelor juridice)", licence="données ouvertes ASP",
              num=("idno", "cod fiscal"), nom=("denumirea completă", "denumire"), forme=("forma org./jurid.", "forma"),
              debut=("data înregistrării", "data inreg"), fin=("data lichidării",), ville=("ville_md", "adresa"), cp=("cp_md",),
              perso=lambda d: d["forma org./jurid."].fillna("").str.contains("individual"))


def chypre():   # Registrar of Companies (data.gov.cy) : lien CSV pris dans les métadonnées DCAT
    meta = json.loads(get("https://data.gov.cy/el/dataset/1026/dcat-ap-2.0/json"))
    urls = sorted(set(re.findall(r'https?://[^"\s]+\.csv', json.dumps(meta))))
    print(f"[cy] fichiers CSV : {urls[:10]}", flush=True)
    u = next((x for x in urls if "/organisations_" in x.lower()), urls[0] if urls else None)
    z = "/tmp/cy.csv"; telecharger(u, z)
    d = lire_csv(z, sep=None, enc="utf-8"); os.remove(z)
    d.columns = [str(c).replace("\ufeff", "").strip() for c in d.columns]
    # 20.12 : forme = type + sous-type (« Εταιρεία Ιδιωτική ») ; ville = fichier des sièges (registered_office), même numéro
    print(f"[cy] colonnes : {[repr(c) for c in d.columns]}", flush=True)
    cty = next((c for c in d.columns if c.lower().endswith("organisation_type")), None)
    cst = next((c for c in d.columns if "sub_type" in c.lower()), None)
    vide = pd.Series([""] * len(d), index=d.index)
    d["forme_cy"] = ((d[cty].fillna("") if cty else vide) + " " + (d[cst].fillna("") if cst else vide)).str.strip()
    print(f"[cy] formes : {d['forme_cy'].value_counts().head(10).to_dict()}", flush=True)
    uo = next((x for x in urls if "registered_office" in x.lower()), None)
    if uo:
        try:
            telecharger(uo, z); o = lire_csv(z, sep=None, enc="utf-8"); os.remove(z)
            o.columns = [re.sub(r"[^a-z_]", "", str(c).lower()) for c in o.columns]
            d.columns = [re.sub(r"[^a-z_]", "", str(c).lower()) or c for c in d.columns]
            print(f"[cy] clés : d={[c for c in d.columns if 'seq' in c]} o={[c for c in o.columns if 'seq' in c]}", flush=True)
            print(f"[cy] sièges : {len(o)} lignes ; colonnes {list(o.columns)}", flush=True)
            cv = trouve(o, "town", "city", "municipality", "district", "parish", "territory")
            cle = [c for c in ("address_seq_no",) if c in o.columns and c in d.columns]
            if cv and cle:
                o = o.drop_duplicates(cle)[cle + [cv]].rename(columns={cv: "adr_cy"})
                d = d.merge(o, on=cle, how="left")
                # « 1065, Λευκωσία, Κύπρος » : code postal, ville, pays
                parts_ = d["adr_cy"].fillna("").astype(str).str.split(",")
                d["ville_cy"] = parts_.map(lambda p: next((x.strip() for x in reversed(p[:-1]) if x.strip() and not x.strip().isdigit()), None) if len(p) > 1 else (p[0].strip() or None))
                d["cp_cy"] = d["adr_cy"].fillna("").astype(str).str.extract(r"\b(\d{4})\b", expand=False)
            print(f"[cy] ville : {cv} ; jointure {cle} ; trouvées {int(d.get('ville_cy', pd.Series(dtype=str)).notna().sum())}", flush=True)
        except Exception as e:
            print(f"[cy] sièges : {type(e).__name__} {str(e)[:80]}", flush=True)
    generique("cy", d, source="Department of Registrar of Companies (data.gov.cy)", licence="données ouvertes data.gov.cy",
              num=("registration_no", "registration no", "reg no"), nom=("organisation_name", "name"), forme=("forme_cy",),
              statut=("organisation_status", "status"), debut=("registration_date", "date"), ville=("ville_cy",), cp=("cp_cy",),
              perso=lambda d: pd.Series([False] * len(d), index=d.index),
              actif=lambda x: "actif" if x.strip().lower() in ("εγγεγραμμένη", "registered", "active", "ενεργή") else ("radie" if x.strip() else "autre"))


def jordanie():   # Companies Control Department (opendata.gov.jo), sociétés actives inscrites depuis 2010
    z = "/tmp/jo.xls"
    telecharger("https://opendata.gov.jo/dataset/MIGRATED-134-2018/resource/ff792f28-ea90-4dfc-91ad-11c1fe27e6b6/download/registered-companeis-after-2010-and-still-active.xls", z)
    d = pd.read_excel(z, dtype=str); os.remove(z)
    generique("jo", d, source="Companies Control Department (opendata.gov.jo)", licence="Open Jordanian License",
              num=("رقم", "number"), nom=("اسم", "name"), forme=("نوع", "type"), debut=("تاريخ", "date"), ville=("محافظة", "governorate"),
              extra={"note": "sociétés inscrites depuis 2010 et encore actives (fichier de juillet 2025)"})


def sondes_monde():   # sondes (20.12 soir : Bulgarie, Luxembourg, Islande)
    for nom, u in (("bg", "https://data.egov.bg/api/listDatasets"),
                   ("bg2", "https://data.egov.bg/organisation/agentsiya-po-vpisvaniyata"),
                   ("bg3", "https://portal.registryagency.bg/CR/en/Reports/VerificationPersonOrg"),
                   ("lu", "https://data.public.lu/api/1/datasets/?q=registre%20de%20commerce&page_size=20"),
                   ("is", "https://www.skatturinn.is/fyrirtaekjaskra/"),
                   ("kz", "https://data.egov.kz/api/v4/gbd_ul/v1?source={\"size\":1}"),
                   ("sa", "https://open.data.gov.sa/api/datasets/11e72da4-c81b-4e1e-b8a4-00c61742d663"),
                   ("us-wa", "https://apps.sos.wa.gov/corps/AllData.aspx"),
                   ("lt", "https://www.registrucentras.lt/atviri-duomenys-ir-statistika/jar-pirminiai-duomenys-raw-data"),
                   ("ua", "https://nais.gov.ua/pass_opendata")):
        try:
            x = get(u, timeout=120).decode("utf-8", "replace")
            liens = sorted(set(re.findall(r'(?:href|"url"|"downloadUrl")\s*[=:]\s*"([^"]+\.(?:zip|csv|xlsx?|json|xml)[^"]*)"', x)))
            print(f"[{nom}] {len(x)} caractères ; liens fichiers : {liens[:12]} ; début : {x[:160]!r}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:100]}", flush=True)
    raise RuntimeError("sondes seulement")


def thailande():   # DBD : fichiers mensuels des sociétés créées (et dissoutes) -> cumul
    x = json.loads(get("https://opendata.dbd.go.th/api/3/action/package_search?rows=200"))
    res = []
    for pk in x["result"]["results"]:
        for r in pk.get("resources", []):
            u = r.get("url") or ""
            if u.lower().endswith(".csv") and "juristic_person" in u:
                res.append((pk.get("name"), u))
    print(f"[th] {len(res)} fichiers ; paquets : {sorted(set(p for p, _ in res))[:20]}", flush=True)
    print(f"[th] exemples : {[u for _, u in res[:6]]}", flush=True)
    crees, dissoutes = [], []
    for p, u in res:
        z = "/tmp/th.csv"
        try:
            telecharger(u, z); d = lire_csv(z, sep=None, enc="utf-8"); os.remove(z)
        except Exception as e:
            print(f"[th] {u[-40:]} : {type(e).__name__}", flush=True); continue
        (dissoutes if ("dissol" in u or "cancel" in u or "dissolution" in (p or "")) else crees).append(d)
    d = pd.concat(crees, ignore_index=True); d.columns = [str(c).strip().lower() for c in d.columns]
    explorer("th", d)
    cnum = trouve(d, "jp_no", "registration no", "เลขทะเบียน", "juristic id", "id")
    fin = set()
    for x in dissoutes:
        x.columns = [str(c).strip().lower() for c in x.columns]
        c = trouve(x, "jp_no", "registration no", "เลขทะเบียน", "juristic id", "id")
        if c:
            fin |= set(x[c].astype(str))
    d = d.drop_duplicates(cnum) if cnum else d
    d["_fin"] = d[cnum].astype(str).map(lambda v: "dissoute" if v in fin else "") if cnum else ""
    generique("th", d, source="Department of Business Development (opendata.dbd.go.th), créations mensuelles cumulées", licence="Open Data Common (DBD)",
              num=(cnum or "jp_no",), nom=("jp_tname", "name", "ชื่อ"), forme=("jp_type", "type"), debut=("reg_date", "registration date", "date"),
              fin=("_fin",), ville=("province", "จังหวัด"), act=("objective", "purpose"),
              extra={"note": "sociétés créées depuis le début des fichiers mensuels ouverts, moins celles publiées comme dissoutes"})


def allemagne():   # 21.12 (Louis : registres complets, zone grise ok). Socle : OffeneRegister.de (OKF DE + OpenCorporates), état fin 2018.
    import bz2
    z = "/tmp/de.jsonl.bz2"; telecharger("https://daten.offeneregister.de/de_companies_ocdata.jsonl.bz2", z)
    FORMES = [("gmbh & co. kg", "GmbH & Co. KG"), ("ug (haftungsbeschränkt)", "UG"), ("gmbh", "GmbH"), (" ag", "AG"), (" se", "SE"),
              (" kgaa", "KGaA"), (" ohg", "OHG"), (" kg", "KG"), ("e.k.", "e.K."), ("e. k.", "e.K."), ("eingetragener kaufmann", "e.K."),
              ("eingetragene kauffrau", "e.K."), (" eg", "eG"), ("partg", "PartG"), (" gbr", "GbR"), ("stiftung", "Stiftung"), (" e.v.", "e.V.")]
    def forme(n):
        n = " " + (n or "").lower()
        for k, v in FORMES:
            if k in n:
                return v
        return None
    lignes, vus = [], 0
    with bz2.open(z, "rt", encoding="utf-8") as f:
        for l in f:
            vus += 1
            try:
                x = json.loads(l)
            except Exception:
                continue
            a = x.get("all_attributes") or {}
            st = (x.get("current_status") or "").lower()
            adr = x.get("registered_address") or ""
            m = re.search(r"\b(\d{5})\s+([^,.]+)", adr)
            ville = m.group(2).strip() if m else (a.get("registered_office") or None)
            num = a.get("native_company_number") or x.get("company_number")
            lignes.append((num, x.get("name"), forme(x.get("name")),
                           "actif" if st.startswith("currently registered") else ("radie" if st in ("removed", "deleted", "closed") else "autre"),
                           m.group(1) if m else None, ville, a.get("_registerArt"), a.get("registrar")))
            if vus % 1000000 == 0:
                print(f"[de] {vus} lignes lues", flush=True)
    os.remove(z)
    d = pd.DataFrame(lignes, columns=["numero", "nom", "forme_brute", "statut", "code_postal", "ville", "art", "tribunal"])
    print(f"[de] statuts : {d['statut'].value_counts().to_dict()} ; formes : {d['forme_brute'].value_counts().head(12).to_dict()} ; "
          f"registres : {d['art'].value_counts().head(8).to_dict()}", flush=True)
    d = d.drop_duplicates("numero")
    d["id"] = "de:" + d["numero"].astype(str); d["pays"] = "de"; d["numero_registre"] = d["tribunal"]
    d["individuelle"] = d["forme_brute"].eq("e.K.")
    d["source"] = "Handelsregister (copie OffeneRegister.de / OpenCorporates, état fin 2018)"
    d["licence"] = "ODbL (OffeneRegister.de) : à confirmer"
    ecrire("de", d, {"note": "socle 2018 ; mise à jour par les annonces du registre à faire"})


def sondes2():   # 21.12 : sondes des registres « recherche seulement » (Louis : tous les pays, zone grise ok)
    for nom, u in (("de-hr", "https://www.handelsregister.de/rp_web/welcome.xhtml"),
                   ("de-bek", "https://www.handelsregister.de/rp_web/bekanntmachungen.xhtml"),
                   ("pt", "https://publicacoes.mj.pt/"), ("hu", "https://www.e-cegjegyzek.hu/"),
                   ("it", "https://www.registroimprese.it/"), ("bg", "https://portal.registryagency.bg/CR/en/Reports/VerificationPersonOrg"),
                   ("rs", "https://pretraga.apr.gov.rs/"), ("tr", "https://www.ticaretsicil.gov.tr/"),
                   ("za", "https://bizportal.gov.za/"), ("ke", "https://brs.go.ke/"), ("ng", "https://search.cac.gov.ng/"),
                   ("ph", "https://crs.sec.gov.ph/"), ("vn", "https://dangkykinhdoanh.gov.vn/"), ("id", "https://ahu.go.id/"),
                   ("ma", "https://www.directinfo.ma/"), ("tn", "https://www.registre-entreprises.tn/"), ("ae-difc", "https://www.difc.ae/public-register"),
                   ("li", "https://www.oera.li/"), ("is", "https://www.skatturinn.is/fyrirtaekjaskra/"), ("ge", "https://enreg.reestri.gov.ge/"),
                   ("al", "https://qkb.gov.al/"), ("ba", "https://bizreg.pravosudje.ba/"), ("uy", "https://www.gub.uy/"),
                   ("pa", "https://www.rp.gob.pa/"), ("cr", "https://www.rnpdigital.com/"), ("lk", "https://eroc.drc.gov.lk/"),
                   ("bd", "https://roc.gov.bd/"), ("np", "https://ocr.gov.np/"), ("mu", "https://onlinesearch.mns.mu/"),
                   ("gh", "https://orc.gov.gh/"), ("eg", "https://www.gafi.gov.eg/"), ("et", "https://etrade.gov.et/"),
                   ("bw", "https://www.cipa.co.bw/"), ("ug", "https://ursb.go.ug/"), ("zm", "https://www.pacra.org.zm/"),
                   ("sn", "https://www.creationdentreprise.sn/"), ("kh", "https://www.businessregistration.moc.gov.kh/"),
                   ("pk", "https://eservices.secp.gov.pk/"), ("by", "https://egr.gov.by/"), ("uz", "https://new.birdarcha.uz/"),
                   ("bo", "https://www.seprec.gob.bo/"), ("gt", "https://www.registromercantil.gob.gt/"), ("qa", "https://www.qfc.qa/"),
                   ("bh", "https://www.sijilat.bh/"), ("kw", "https://www.moci.gov.kw/"), ("pg", "https://www.ipa.gov.pg/"),
                   ("ws", "https://www.businessregistries.gov.ws/"), ("to", "https://www.businessregistries.gov.to/"),
                   ("vu", "https://www.vfsc.vu/"), ("sb", "https://www.solomonbusinessregistry.gov.sb/")):
        t = time.time()
        try:
            x = get(u, timeout=40).decode("utf-8", "replace")
            low = x.lower()
            print(f"[{nom}] ok {len(x)} car. {time.time()-t:.1f}s ; captcha={'captcha' in low or 'recaptcha' in low} ; cloudflare={'cf-chl' in low or 'just a moment' in low} ; "
                  f"api={sorted(set(re.findall(r'/api/[a-z0-9_/.-]{3,40}', low)))[:6]} ; fichiers={sorted(set(re.findall(r'href=\"([^\"]+\.(?:zip|csv|xlsx?|json|xml|gz))\"', x)))[:6]}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:90]}", flush=True)
    raise RuntimeError("sondes seulement")


def sondes3():   # 21.12 : Bulgarie (données ouvertes du Търговски регистър), Hongrie, Islande, Viêt Nam
    def post(u, d):
        req = urllib.request.Request(u, data=json.dumps(d).encode(), headers=dict(UA, **{"Content-Type": "application/json"}))
        with urllib.request.urlopen(req, timeout=60) as r:
            return r.read().decode("utf-8", "replace")
    essais = [("bg-api", lambda: post("https://data.egov.bg/api/searchDataset", {"criteria": {"keywords": "Търговски регистър"}, "records_per_page": 20})),
              ("bg-api2", lambda: post("https://data.egov.bg/api/listDatasets", {"criteria": {"keywords": "търговски регистър"}, "records_per_page": 20})),
              ("bg-web", lambda: get("https://data.egov.bg/data?q=%D1%82%D1%8A%D1%80%D0%B3%D0%BE%D0%B2%D1%81%D0%BA%D0%B8+%D1%80%D0%B5%D0%B3%D0%B8%D1%81%D1%82%D1%8A%D1%80", 60).decode("utf-8", "replace")),
              ("bg-ra", lambda: get("https://www.registryagency.bg/bg/registri/targovski-registar-i-registar-na-yuridicheskite-litsa-s-nestopanska-tsel/", 60).decode("utf-8", "replace")),
              ("bg-portal-api", lambda: get("https://portal.registryagency.bg/CR/api/Deeds/Summary?uic=831642181", 60).decode("utf-8", "replace")),
              ("is-rss", lambda: get("https://www.skatturinn.is/fyrirtaekjaskra/rss.xml", 60).decode("utf-8", "replace")),
              ("is-leit", lambda: get("https://www.skatturinn.is/fyrirtaekjaskra/leit?nafn=a", 60).decode("utf-8", "replace")),
              ("hu-kozlony", lambda: get("https://www.e-cegjegyzek.hu/?cegkozlony", 60).decode("utf-8", "replace")),
              ("vn-search", lambda: get("https://dangkykinhdoanh.gov.vn/vn/Pages/Trangchu.aspx", 60).decode("utf-8", "replace"))]
    for nom, f in essais:
        try:
            x = f(); low = x.lower()
            print(f"[{nom}] ok {len(x)} car. captcha={'captcha' in low} ; extrait : {re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', x))[:700]}", flush=True)
            for m in sorted(set(re.findall(r'href=["\']([^"\']+)["\']', x)))[:200]:
                if re.search(r"(xml|csv|zip|json|resource|dataset|opendata|otvoreni|rss|api)", m, re.I):
                    print(f"[{nom}]   lien {m}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:150]}", flush=True)
    raise RuntimeError("sondes seulement")


class Lente:
    """22.12 : récolte lente en plusieurs passages (une seule requête à la fois). L'avancement est gardé dans R2 (_state/europe/<cc>-avance/etat.json,
    jamais public). Le dernier passage rend la main ; tant que ce n'est pas fini, la tâche s'arrête en échec et n'écrit aucune base."""
    def __init__(self, cc, file, pause, budget_s=4.4 * 3600):
        self.cc, self.pause, self.t0, self.budget = cc, pause, time.time(), budget_s
        self.e = r2_json(f"{cc}-avance/etat.json") or {"debut": time.strftime("%Y-%m-%d"), "file": file, "vus": {}, "req": 0}
        self.dernier = 0.0; self.sauve = time.time()
        print(f"[{cc}] cycle commencé le {self.e['debut']} : {len(self.e['file'])} recherches à faire, {len(self.e['vus'])} entités déjà lues", flush=True)

    def garder(self):
        r2().put_object(Bucket="openfirm-site", Key=f"_state/europe/{self.cc}-avance/etat.json", Body=json.dumps(self.e, ensure_ascii=False).encode())
        self.sauve = time.time()

    def attendre(self):
        time.sleep(max(0, self.pause - (time.time() - self.dernier))); self.dernier = time.time(); self.e["req"] += 1

    def stop(self, motif):
        self.garder()
        raise RuntimeError(f"{self.cc} : {motif} ; {len(self.e['file'])} recherches restantes, {len(self.e['vus'])} entités lues, avancement gardé, base non touchée")

    def tour(self):
        """Vrai tant qu'il reste une recherche et du temps ; sauvegarde toutes les 10 minutes."""
        if not self.e["file"]:
            return False
        if time.time() - self.t0 > self.budget:
            self.stop("temps du passage écoulé")
        if time.time() - self.sauve > 600:
            self.garder(); print(f"[{self.cc}] {self.e['req']} requêtes, {len(self.e['vus'])} entités, reste {len(self.e['file'])}", flush=True)
        return True

    def fini(self):
        """Base écrite : on efface l'avancement, le prochain passage recommence un cycle."""
        r2().delete_object(Bucket="openfirm-site", Key=f"_state/europe/{self.cc}-avance/etat.json")


def islande():   # 23.12, 9 h 07 : Louis a autorisé cette lecture malgré le robots.txt de skatturinn.is (carte « Tous, sauf anti-robot et captcha »). Lecture lente, arrêt sur 403/429.
    # 22.12 : recherche par début de numéro (kennitala), 1 requête toutes les 12 s, en plusieurs passages.
    # Sociétés : jour + 40 (41 à 71), donc aucune personne physique. Le site répond vide quand on va trop vite (21.12) : on s'arrête alors aussitôt.
    import html as H, calendar
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    base = "https://www.skatturinn.is/fyrirtaekjaskra/leit?kt="
    L = Lente("is", [f"{j:02d}{m:02d}{d}" for m in range(1, 13) for j in range(41, 41 + calendar.monthrange(2024, m)[1]) for d in range(10)], 12.0)
    def page(p):
        for essai in range(3):
            L.attendre()
            try:
                return get(base + p, 60).decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                print(f"[is] HTTP {e.code}", flush=True); time.sleep(60 * (essai + 1))
            except Exception as e:
                print(f"[is] {type(e).__name__} {str(e)[:80]}", flush=True); time.sleep(60 * (essai + 1))
        L.stop("le site ne répond plus")
    def controle():   # numéro public connu (la fiche contient « ZZ22 ») : s'il manque, le site nous freine
        return "ZZ22" in page("440822")
    if not controle():
        L.stop("contrôle vide dès le départ : le site freine encore")
    L.e["file"][:0] = L.e.get("attente", []); L.e["attente"] = []   # recherches vides non confirmées au passage précédent
    while L.tour():
        p = L.e["file"][0]; x = page(p); k = 0
        t = re.search(r"<table.*?</table>", x, re.S)
        for l in re.findall(r"<tr[^>]*>(.*?)</tr>", t.group(0), re.S) if t else []:
            td = [propre(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", l, re.S)]
            if len(td) < 2 or not re.fullmatch(r"\d{10}", td[0]) or not td[0].startswith(p):
                continue
            k += 1; nom, st = td[1], "actif"
            m = re.search(r"\(([^)]*)\)\s*$", nom)
            if m and re.search("afskr", m.group(1), re.I):
                st = "radie"; nom = nom[:m.start()].strip()
            L.e["vus"][td[0]] = [nom, st, td[2] if len(td) > 2 else ""]
        if k == 0:   # un seul résultat : le site ouvre directement la fiche
            h = re.search(r"<h1[^>]*>(.*?)\((\d{10})\)\s*</h1>", x, re.S)
            if h and h.group(2).startswith(p):
                td = [propre(c) for c in re.findall(r"<td[^>]*>(.*?)</td>", t.group(0), re.S)] if t else []
                L.e["vus"][h.group(2)] = [propre(h.group(1)), "radie" if "Félag afskráð" in x else "actif", td[0] if td else ""]
                k = 1
        L.e["file"].pop(0)
        if k >= 100 and len(p) < 8:   # liste coupée à 100 : on précise d'un chiffre
            L.e["file"][:0] = [p + c for c in "0123456789"]
        if k == 0:   # recherches vides : confirmées par le contrôle, sinon remises dans la file
            L.e["attente"].append(p)
            if len(L.e["attente"]) >= 12:
                if not controle():
                    L.stop("le site freine (contrôle vide), arrêt")
                L.e["attente"] = []
        else:
            L.e["attente"] = []
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "statut", "adresse"])
    print(f"[is] parcours fini : {L.e['req']} requêtes ; statuts {d['statut'].value_counts().to_dict()}", flush=True)
    if len(d) < 50000:
        L.stop(f"{len(d)} sociétés seulement, récolte jugée incomplète")
    m = d["adresse"].str.extract(r"(\d{3})\s+([^\d,]+)$")
    d["code_postal"], d["ville"] = m[0], m[1].str.strip()
    d["forme_brute"] = d["nom"].str.lower().str.extract(r"\s(ehf|ohf|slhf|svf|slf|ses|hf|sf)\.?$")[0].map(lambda v: v + "." if isinstance(v, str) else None)
    d["pays"] = "is"; d["id"] = "is:" + d["numero"]
    d["source"] = "Skatturinn, Fyrirtækjaskrá (recherche publique)"; d["licence"] = "consultation publique (zone grise acceptée)"
    ecrire("is", d); L.fini()


def sondes4():   # 21.12 soir : recherche groupée dans les portails de données ouvertes (métadonnées publiques seulement)
    import urllib.parse as U
    from concurrent.futures import ThreadPoolExecutor
    Q = U.quote
    def lire(u, t=45):
        return get(u, t).decode("utf-8", "replace")
    def ckan(nom, base, mots):
        out = []
        for m in mots:
            try:
                j = json.loads(lire(f"{base}/api/3/action/package_search?rows=6&q={Q(m)}"))["result"]
                out.append(f"[{nom}] « {m} » : {j['count']} jeux")
                for r in j["results"]:
                    fic = [((x.get("format") or "?") + " " + (x.get("url") or ""))[:150] for x in r.get("resources", [])[:3]]
                    out.append(f"[{nom}]   {r.get('title') or r.get('name')} | {r.get('license_id')} | {(r.get('metadata_modified') or '')[:10]} | {fic}")
            except Exception as e:
                out.append(f"[{nom}] « {m} » : {type(e).__name__} {str(e)[:80]}")
        return out
    def eu(cc):
        try:
            f = Q(json.dumps({"country": [cc], "is_hvd": ["true"], "hvdCategory": ["http://data.europa.eu/bna/c_a9135398"]}))
            j = json.loads(lire(f"https://data.europa.eu/api/hub/search/search?filter=dataset&limit=12&facets={f}"))["result"]
            o = [f"[eu-{cc}] jeux « entreprises » de grande valeur : {j.get('count')}"]
            for r in j.get("results", []):
                t = r.get("title") or {}
                d = [(((x.get("format") or {}).get("label") or "?") + " " + str((x.get("access_url") or [""])[0]))[:150] for x in (r.get("distributions") or [])[:3]]
                o.append(f"[eu-{cc}]   {t.get('en') or next(iter(t.values()), '')} | {d}")
            return o
        except Exception as e:
            return [f"[eu-{cc}] {type(e).__name__} {str(e)[:100]}"]
    def page(nom, u):
        try:
            x = lire(u)
            l = [h for h in sorted(set(re.findall(r'href=["\']([^"\']+)["\']', x))) if re.search(r"\.(zip|csv|xlsx?|json|xml|gz|7z)(\?|$)|dataset|opendata", h, re.I)]
            return [f"[{nom}] ok {len(x)} car. ; {l[:12]}"]
        except Exception as e:
            return [f"[{nom}] {type(e).__name__} {str(e)[:100]}"]
    C = [("ro", "https://data.gov.ro", ["firme inregistrate registrul comertului"]), ("ua", "https://data.gov.ua", ["Єдиний державний реєстр юридичних осіб"]),
         ("hr", "https://data.gov.hr/ckan", ["sudski registar"]), ("gr", "https://data.gov.gr", ["ΓΕΜΗ"]), ("al", "https://opendata.gov.al", ["biznes"]),
         ("xk", "https://opendata.rks-gov.net", ["biznes", "ARBK"]), ("kg", "https://data.gov.kg", ["юридических лиц"]), ("am", "https://data.gov.am", ["company"]),
         ("hk", "https://data.gov.hk/en-data", ["companies registry"]), ("ph", "https://data.gov.ph", ["company registration"]), ("lk", "https://data.gov.lk", ["companies"]),
         ("np", "https://opendatanepal.com", ["company"]), ("pk", "https://opendata.com.pk", ["companies"]), ("id", "https://data.go.id", ["perusahaan"]),
         ("th", "https://data.go.th", ["นิติบุคคล"]), ("th-dbd", "https://opendata.dbd.go.th", ["นิติบุคคล"]), ("my", "https://archive.data.gov.my/data", ["company"]),
         ("za", "https://data.gov.za", ["companies"]), ("gh", "https://data.gov.gh", ["companies"]), ("tn", "https://catalog.data.gov.tn", ["entreprises", "registre"]),
         ("ma", "https://data.gov.ma/data", ["entreprises", "registre de commerce"]), ("bf", "https://data.gov.bf", ["entreprises"]), ("ci", "https://data.gouv.ci", ["entreprises"]),
         ("africa", "https://open.africa", ["company register", "registered companies"]), ("uy", "https://catalogodatos.gub.uy", ["empresas", "registro de comercio"]),
         ("cr", "https://datosabiertos.gob.go.cr", ["empresas"]), ("pa", "https://www.datosabiertos.gob.pa", ["empresas", "aviso de operacion"]),
         ("gt", "https://datos.gob.gt", ["empresas", "registro mercantil"]), ("sv", "https://datos.gob.sv", ["empresas"]), ("hn", "https://datos.gob.hn", ["empresas"]),
         ("bo", "https://datos.gob.bo", ["empresas"]), ("ve", "https://datos.gob.ve", ["empresas"]), ("jm", "https://data.gov.jm", ["companies"]),
         ("tt", "https://data.gov.tt", ["companies"]), ("jo", "https://opendata.gov.jo", ["companies"]), ("qa", "https://www.data.gov.qa", ["companies"]),
         ("pt", "https://dados.gov.pt", ["empresas"]), ("rs", "https://data.gov.rs", ["privrednih"]), ("is", "https://opingogn.is", ["fyrirtækjaskrá"]),
         ("nz", "https://catalogue.data.govt.nz", ["companies register", "NZBN"]), ("humdata", "https://data.humdata.org", ["registered companies"])]
    UE = ["at", "be", "bg", "hr", "dk", "gr", "hu", "it", "lu", "nl", "pt", "ro", "de", "lt", "is", "li"]
    P = [("rs-udata", "https://data.gov.rs/api/1/datasets/?q=privredn&page_size=10"), ("pt-udata", "https://dados.gov.pt/api/1/datasets/?q=empresas%20registo&page_size=10"),
         ("lu-udata", "https://data.public.lu/api/1/datasets/?q=registre%20de%20commerce&page_size=10"), ("ru-msp", "https://www.nalog.gov.ru/opendata/7707329152-rsmp/"),
         ("kz-stat", "https://stat.gov.kz/ru/juridical/"), ("ge-stat", "https://www.geostat.ge/en/modules/categories/64/business-register"), ("by-egr", "https://egr.gov.by/egrn/"),
         ("az", "https://www.opendata.az/"), ("mn", "https://opendata.burtgel.gov.mn/"), ("ba", "https://bizreg.pravosudje.ba/pls/apex/f?p=183:20"), ("me", "https://www.crps.me/"),
         ("gg", "https://portal.guernseyregistry.com/"), ("je", "https://www.jerseyfsc.org/registry/"), ("im", "https://services.gov.im/ded/services/companiesregistry/companysearch.iom"),
         ("gi", "https://www.companieshouse.gi/"), ("at-hvd", "https://justizonline.gv.at/jop/web/iwg"), ("hu-hvd", "https://hvd.gov.hu/")]
    t = [lambda c=c: ckan(*c) for c in C] + [lambda c=c: eu(c) for c in UE] + [lambda p=p: page(*p) for p in P]
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(lambda f: f(), t):
            print("\n".join(x[:520] for x in o), flush=True)
    # Islande : que répond le site aux recherches de deux lettres ?
    for p in ("a", "ab", "ar", "zz"):
        try:
            x = lire("https://www.skatturinn.is/fyrirtaekjaskra/leit?nafn=" + Q(p)); tb = re.search(r"<table.*?</table>", x, re.S)
            i = x.find("<main"); print(f"[is] {p} : {len(x)} car. ; lignes {len(re.findall('<tr', tb.group(0))) if tb else None} ; "
                  f"{re.sub(r'\\s+', ' ', re.sub(r'<[^>]+>', ' ', x[max(i,0):]))[:400]}", flush=True)
        except Exception as e:
            print(f"[is] {p} : {type(e).__name__} {str(e)[:120]}", flush=True)
        time.sleep(3)


def espagne():   # 22.12 : ajout des nouveaux jours du BORME, puis réassemblage (borme.py)
    import borme
    borme.maj()


def pologne():   # 22.12 : bulletin quotidien des numéros modifiés, API KRS (krs.py)
    import krs
    krs.maj()


def allemagne_lei():   # 22.12 : socle 2018 + sociétés allemandes du fichier GLEIF, à jour (partiel : seulement celles qui ont un LEI)
    cli = r2(); B = "openfirm-site"; P = "_state/europe/"
    if r2_json("de/socle.json") is None:   # copie du socle 2018, gardée telle quelle
        cli.copy({"Bucket": B, "Key": P + "de/entreprises.parquet"}, B, P + "de-socle/entreprises-2018.parquet")
        cli.put_object(Bucket=B, Key=P + "de/socle.json", Body=json.dumps({"copie": time.strftime("%Y-%m-%d")}).encode())
    cli.download_file(B, P + "de-socle/entreprises-2018.parquet", "/tmp/de.parquet")
    cli.download_file(B, P + "monde/lei.parquet", "/tmp/lei.parquet")
    d = pd.read_parquet("/tmp/de.parquet").reset_index(drop=True); avant = len(d)
    g = pd.read_parquet("/tmp/lei.parquet"); g = g[g["Entity.LegalAddress.Country"] == "DE"]
    rx = r"(HRB|HRA|GNR|GSR|PR|VR)\s*0*(\d+)\s*([A-Z]{0,4})\b"
    x = d["numero"].fillna("").astype(str).str.upper().str.extract(rx)
    d["_t"], d["_n"], d["_s"] = x[0], x[1], x[2].fillna("")
    y = g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].fillna("").astype(str).str.upper().str.extract(rx)
    g = pd.DataFrame({"lei": g["LEI"], "nom": g["Entity.LegalName"], "cp": g["Entity.LegalAddress.PostalCode"], "ville": g["Entity.LegalAddress.City"],
                      "actif": g["Entity.EntityStatus"].eq("ACTIVE"), "frais": g["Registration.RegistrationStatus"].isin(["ISSUED", "PENDING_TRANSFER", "PENDING_ARCHIVAL"]),
                      "ra": g["Entity.RegistrationAuthority.RegistrationAuthorityID"], "_t": y[0], "_n": y[1], "_s": y[2].fillna("")})
    lus = len(g); g = g[g["_t"].notna() & g["ra"].notna()]
    cle = lambda s: s.fillna("").str.lower().str.replace(r"[^a-z0-9äöüß]+", "", regex=True)
    d["_k"], g["_k"] = cle(d["nom"]), cle(g["nom"])
    # tribunal de chaque autorité GLEIF, appris sur les sociétés trouvées avec le même numéro ET le même nom
    m = g.merge(d[["_t", "_n", "_k", "numero_registre"]], on=["_t", "_n", "_k"])
    v = m.groupby(["ra", "numero_registre"]).size().reset_index(name="n").sort_values("n", ascending=False)
    tot = v.groupby("ra")["n"].transform("sum"); v = v[(v["n"] >= 5) & (v["n"] >= 0.8 * tot)].drop_duplicates("ra")
    g["trib"] = g["ra"].map(dict(zip(v["ra"], v["numero_registre"])))
    print(f"[de] GLEIF : {lus} sociétés, {len(g)} avec un numéro de registre lisible ; {len(v)} tribunaux reconnus ; {int(g['trib'].notna().sum())} rattachées", flush=True)
    g = g[g["trib"].notna()].drop_duplicates(["trib", "_t", "_n", "_s"])
    idx, unique = {}, {}
    for i, t, a, n, s in zip(d.index, d["numero_registre"], d["_t"], d["_n"], d["_s"]):
        if isinstance(a, str):
            idx[(t, a, n, s)] = i; unique.setdefault((t, a, n), []).append(i)
    pos, neuves = [], []
    for r in g.itertuples(index=False):
        t, a, n, s = r.trib, r[g.columns.get_loc("_t")], r[g.columns.get_loc("_n")], r[g.columns.get_loc("_s")]
        i = idx.get((t, a, n, s))
        if i is None and len(unique.get((t, a, n), [])) == 1:
            i = unique[(t, a, n)][0]
        (pos if i is not None else neuves).append((i, r))
    src = "Handelsregister (OffeneRegister.de, fin 2018), mis à jour par GLEIF (CC0)"
    p = pd.DataFrame([(i, r.nom, r.cp, r.ville, r.lei, "actif" if r.actif else "radie", r.frais) for i, r in pos],
                     columns=["i", "nom", "code_postal", "ville", "lei", "statut", "frais"]).drop_duplicates("i").set_index("i")
    d["lei"] = d["lei"].astype(object); d.loc[p.index, "lei"] = p["lei"]
    f = p[p["frais"] | p["statut"].eq("radie")]   # LEI non renouvelé : fiche peut-être ancienne, on ne change pas l'état
    change = int((d.loc[f.index, "statut"] != f["statut"]).sum())
    for c in ("nom", "code_postal", "ville", "statut"):
        d.loc[f.index, c] = f[c]
    d.loc[f.index, "source"] = src
    n = pd.DataFrame([{"numero": f"{r.trib} {r[g.columns.get_loc('_t')]} {r[g.columns.get_loc('_n')]}" + (f" {r[g.columns.get_loc('_s')]}" if r[g.columns.get_loc('_s')] else ""),
                       "nom": r.nom, "code_postal": r.cp, "ville": r.ville, "lei": r.lei, "statut": "actif" if r.actif else "radie",
                       "numero_registre": r.trib} for _, r in neuves])
    if len(n):
        n["id"] = "de:" + n["numero"]; n["pays"] = "de"; n["individuelle"] = False
        n["source"] = "GLEIF, Golden Copy (identifiants LEI)"; n["licence"] = "CC0 1.0"
        n = n[~n["numero"].isin(set(d["numero"]))]
    out = pd.concat([d, n], ignore_index=True)
    ecrire("de", out, {"socle": avant, "mises_a_jour_gleif": int(len(f)), "etat_change": change, "ajoutees_gleif": int(len(n)),
                       "note": "socle fin 2018 (périmé) ; seules les sociétés avec un LEI sont à jour"})


def sondes5():   # 22.12 : nouvelles pistes (Hong Kong, Texas, Pennsylvanie, Alaska, Kazakhstan, Tadjikistan, Bosnie…)
    H = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/json/local/search?query%5B0%5D%5Bkey1%5D={}&query%5B0%5D%5Bkey2%5D=begins_with&query%5B0%5D%5Bkey3%5D={}"
    L = [("hk-brn1", H.format("Brn", "1000")), ("hk-brn2", H.format("Brn", "7")), ("hk-nom", H.format("Comp_name", "ZY")), ("hk-robots", "https://data.cr.gov.hk/robots.txt"),
         ("tx-n", "https://data.texas.gov/resource/9cir-efmm.json?$select=count(*)"), ("tx", "https://data.texas.gov/resource/9cir-efmm.json?$limit=1"),
         ("tx-meta", "https://data.texas.gov/api/views/9cir-efmm.json"),
         ("pa-n", "https://data.pa.gov/resource/3urc-uaba.json?$select=count(*)"), ("pa", "https://data.pa.gov/resource/3urc-uaba.json?$limit=1"),
         ("pa2-n", "https://data.pa.gov/resource/xvd7-5r2c.json?$select=count(*)"), ("pa2-col", "https://data.pa.gov/api/views/xvd7-5r2c.json"),
         ("kz-liste", "https://stat.gov.kz/ru/industries/business-statistics/stat-org/spreadsheets/?name=19407"), ("kz-jur", "https://stat.gov.kz/ru/juridical/"),
         ("tj", "https://andoz.tj/ForTaxpayer/UnifiedStateRegister"), ("tj-robots", "https://andoz.tj/robots.txt"),
         ("ba", "https://bizreg.pravosudje.ba/pls/apex/f?p=186"), ("ba-rs", "https://www.apif.net/index.php?option=com_content&view=article&id=7:registar-poslovnih-subjekata&catid=9:registri&Itemid=118&lang=sr"),
         ("mn", "https://opendata.burtgel.gov.mn/"), ("wa", "https://apps.sos.wa.gov/corps/AllData.aspx"),
         ("is-robots", "https://www.skatturinn.is/robots.txt"), ("bg-robots", "https://portal.registryagency.bg/robots.txt"),
         ("kg", "https://register.minjust.gov.kg/register/SearchAction.seam"), ("pr", "https://rcp.estado.pr.gov/en/search"),
         ("ns", "https://data.novascotia.ca/api/catalog/v1?q=joint%20stock%20companies"), ("socrata", "https://api.us.socrata.com/api/catalog/v1?q=business%20entities%20secretary%20of%20state&only=datasets&limit=40")]
    for nom, u in L:
        time.sleep(1.5); t = time.time()
        try:
            req = urllib.request.Request(u, headers=UA)
            with urllib.request.urlopen(req, timeout=60) as r:
                b = r.read(3000000); ty = r.headers.get("Content-Type")
            x = b.decode("utf-8", "replace")
            if nom in ("tx-meta", "pa2-col"):
                j = json.loads(x); print(f"[{nom}] {j.get('name')} ; maj {time.strftime('%Y-%m-%d', time.gmtime(j.get('rowsUpdatedAt', 0)))} ; {[c['fieldName'] for c in j['columns']]} ; licence {j.get('licenseId')}", flush=True); continue
            if nom in ("ns", "socrata"):
                for r in json.loads(x)["results"]:
                    print(f"[{nom}] {r['metadata']['domain']} {r['resource']['id']} {r['resource']['name'][:90]} maj {r['resource']['updatedAt'][:10]}", flush=True)
                continue
            if nom.startswith("hk-") and x[:1] in "[{":   # comptes et noms de champs seulement
                j = json.loads(x); l = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), [])
                print(f"[{nom}] {time.time()-t:.1f}s {len(b)} o ; {len(l)} lignes ; champs {list(l[0]) if l else None} ; clés {list(j)[:8] if isinstance(j, dict) else ''}", flush=True); continue
            if nom in ("tx", "pa"):
                print(f"[{nom}] champs {list(json.loads(x)[0])}", flush=True); continue
            txt = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", x)))
            print(f"[{nom}] {ty} {len(b)} o {time.time()-t:.1f}s captcha={'captcha' in x.lower()} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+?).[ >]', x)[:25]} ; "
                  f"fichiers {sorted(set(re.findall(r'(?:href|src)=.([^ >]+?(?:zip|csv|xlsx?|json|xml|/file/ru/|/api/[^ >]*?)).[ >]', x)))[:12]} ; texte : {txt[:500]}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:120]}", flush=True)
    try:   # Alaska : en-tête seulement
        with urllib.request.urlopen(urllib.request.Request("https://www.commerce.alaska.gov/cbp/DBDownloads/CorporationsDownload.CSV", headers=UA), timeout=60) as r:
            print(f"[ak] {r.status} {r.headers.get('Content-Length')} o ; maj {r.headers.get('Last-Modified')} ; {r.readline()[:600]!r}", flush=True)
    except Exception as e:
        print(f"[ak] {type(e).__name__} {str(e)[:120]}", flush=True)
    try:   # Kazakhstan : que contient le fichier mensuel ? (en-têtes et dimensions seulement)
        import openpyxl
        w = openpyxl.load_workbook(io.BytesIO(get("https://stat.gov.kz/api/iblock/element/358492/file/ru/", 120)), read_only=True)
        for f in w.worksheets[:6]:
            print(f"[kz-xlsx] {f.title} {f.max_row}x{f.max_column} : {[[str(c)[:40] for c in l if c] for l in f.iter_rows(min_row=1, max_row=6, values_only=True)]}", flush=True)
    except Exception as e:
        print(f"[kz-xlsx] {type(e).__name__} {str(e)[:120]}", flush=True)


def us_tx():   # 22.12 : Texas Comptroller, assujettis actifs à la franchise tax (toutes les sociétés, LLC, LP), domaine public
    def prep(d):
        d.columns = [c.strip().lower().replace(" ", "_") for c in d.columns]
        t = d["taxpayer_number"].fillna("").str.strip()
        ssn = t.str.startswith("2") & t.str.len().eq(11)   # numéro bâti sur le numéro de sécurité sociale d'une personne : jamais gardé
        sos = next((c for c in d.columns if "sos" in c and "file" in c), None)
        d["num_of"] = t.where(~ssn, "SOS " + d[sos].fillna("").str.strip() if sos else "")
        print(f"[us-tx] numéros bâtis sur un numéro personnel, retirés : {int(ssn.sum())}", flush=True)
        d = d[d["num_of"].str.replace("SOS", "").str.strip().ne("")].drop_duplicates("num_of")
        return d.drop(columns=["taxpayer_number"])
    socrata("us-tx", "data.texas.gov", "9cir-efmm", source="Texas Comptroller of Public Accounts (Active Franchise Taxpayers, data.texas.gov)",
            licence="domaine public (data.texas.gov)", num=("num_of",), nom=("taxpayer_name",), forme=("taxpayer_organizational_type",),
            debut=("sos_charter_date", "responsibility_beginning_date"), cp=("taxpayer_zip",), ville=("taxpayer_city",), prep=prep)


def us_pa():   # 22.12 : Pennsylvania Department of State ; une ligne par dirigeant : on ne lit aucune colonne de personne
    z = "/tmp/pa.csv"
    try:
        telecharger("https://data.pa.gov/api/v3/views/xvd7-5r2c/export.csv?accessType=DOWNLOAD", z)
    except Exception as e:
        print(f"[us-pa] export v3 : {type(e).__name__} {str(e)[:80]} ; essai /resource", flush=True)
        telecharger("https://data.pa.gov/resource/xvd7-5r2c.csv?$limit=50000000&$select=business_name,filing_number,city,state,zip,typeofbusinessregistration,creationdate", z)
    norme = lambda c: re.sub(r"[^a-z]", "", c.lower())
    ok = {"businessname", "filingnumber", "city", "state", "zip", "typeofbusinessregistration", "creationdate"}
    entete = list(pd.read_csv(z, dtype=str, nrows=0).columns); print(f"[us-pa] colonnes du fichier : {entete}", flush=True)
    cn = next(c for c in sorted(entete, key=lambda c: "source" in c.lower()) if "business" in c.lower() and "name" in c.lower())
    d = pd.read_csv(z, dtype=str, usecols=lambda c: norme(c) in ok or c == cn, on_bad_lines="skip"); os.remove(z)
    d.columns = ["businessname" if c == cn else norme(c) for c in d.columns]
    print(f"[us-pa] {len(d)} lignes lues (une par dirigeant)", flush=True)
    d = d.drop_duplicates("filingnumber")
    generique("us-pa", d, source="Pennsylvania Department of State (Registered Businesses in PA, data.pa.gov)", licence="données publiques (US Government Works)",
              num=("filingnumber",), nom=("businessname",), forme=("typeofbusinessregistration",), debut=("creationdate",), cp=("zip",), ville=("city",))


def us_ak():   # 22.12 : Alaska, fichier quotidien des sociétés (commerce.alaska.gov)
    z = "/tmp/ak.csv"; telecharger("https://www.commerce.alaska.gov/cbp/DBDownloads/CorporationsDownload.CSV", z)
    d = pd.read_csv(z, dtype=str, encoding="utf-8", encoding_errors="replace", on_bad_lines="skip",
                    usecols=["CORPTYPE", "ENTITYNUMBER", "LEGALNAME", "STATUS", "AKFORMEDDATE", "ENTITYPHYSCITY", "ENTITYPHYSZIP", "ENTITYMAILINGCITY", "ENTITYMAILINGZIP"]); os.remove(z)
    d["ville"] = d["ENTITYPHYSCITY"].fillna(d["ENTITYMAILINGCITY"]); d["cpost"] = d["ENTITYPHYSZIP"].fillna(d["ENTITYMAILINGZIP"])
    d = d.drop_duplicates("ENTITYNUMBER")
    generique("us-ak", d, source="Alaska Division of Corporations (Corporations Download)", licence="données publiques de l'État de l'Alaska",
              num=("entitynumber",), nom=("legalname",), forme=("corptype",), statut=("status",), debut=("akformeddate",), cp=("cpost",), ville=("ville",),
              actif=lambda x: "actif" if x.strip().lower() in ("good standing", "active", "non-compliant", "delinquent", "active name", "active name reservation", "pending") else ("radie" if x.strip() else "autre"))


def sondes6():   # 22.12 : précisions (Hong Kong, Colombie-Britannique, Mongolie, Bosnie)
    def voir(nom, u, data=None, h=None, brut=False):
        time.sleep(2); t = time.time()
        try:
            with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=dict(UA, **(h or {}))), timeout=90) as r:
                return r.read(6000000), dict(r.headers), time.time() - t
        except urllib.error.HTTPError as e:
            print(f"[{nom}] HTTP {e.code} {e.read()[:200]!r}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:120]}", flush=True)
        return None, {}, 0
    B = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/{}/local/search?query%5B0%5D%5Bkey1%5D=Comp_name&query%5B0%5D%5Bkey2%5D={}&query%5B0%5D%5Bkey3%5D={}{}"
    for nom, f, op, k, s in (("hk A", "json", "begins_with", "A", ""), ("hk ZYX", "json", "begins_with", "ZYX", ""), ("hk A csv", "csv", "begins_with", "A", ""), ("hk A p2", "json", "begins_with", "A", "&page=2"),
                             ("hk A limit", "json", "begins_with", "A", "&limit=1000"), ("hk 中", "json", "begins_with", urllib.parse.quote("中國"), "")):
        b, h, d = voir(nom, B.format(f, op, k, s))
        if b:
            if f == "json":
                l = json.loads(b); print(f"[hk] {nom} : {len(l)} lignes, {d:.1f}s, premier numéro {(l[0].get('Brn') if l else None)} dernier {(l[-1].get('Brn') if l else None)}", flush=True)
            else:
                print(f"[hk] {nom} : {b.count(10)} lignes csv, {d:.1f}s", flush=True)
    b, h, d = voir("hk-dico", "https://www.cr.gov.hk/datagovhk/dict/data_dictionary_RO_PPB_en.docx")
    if b:
        with zipfile.ZipFile(io.BytesIO(b)) as zf:
            print(f"[hk-dico] {re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', zf.read('word/document.xml').decode()))[:3500]}", flush=True)
    b, h, d = voir("hk-page", "https://data.cr.gov.hk/searchResultLocal?lang=en")
    if b:
        print(f"[hk-page] {len(b)} o ; {re.findall(r'src=.([^ >]+?js)', b.decode('utf-8', 'replace'))[:6]}", flush=True)
    O = "https://orgbook.gov.bc.ca/api"
    for nom, u in (("bc-topic4", O + "/v4/topic?page_size=100&page=2"), ("bc-topic2", O + "/v2/topic?page_size=100&page=2"), ("bc-topic3", O + "/v3/topic?page_size=100"), ("bc-pref", O + "/v4/search/topic?q=BC07000&page_size=100"),
                   ("bc-num", O + "/v4/search/topic?q=BC0700001&page_size=10"), ("bc-id", O + "/v4/topic/1000"), ("bc-schema", O + "/schema/"), ("bc-robots", "https://orgbook.gov.bc.ca/robots.txt"), ("bc-cred", O + "/v4/credential?page_size=100")):
        b, h, d = voir(nom, u)
        if b:
            try:
                j = json.loads(b); l = j.get("results") or j.get("objects") or []
                print(f"[{nom}] {d:.1f}s total {j.get('total') or j.get('count')} ; {len(l)} ; ids {[x.get('id') for x in l[:3]]} ; source {[x.get('source_id') for x in l[:4]]} ; clés {list((l[0] if l else j))[:14]} ; suite {str(j.get('next'))[:120]}", flush=True)
            except Exception:
                print(f"[{nom}] {d:.1f}s {len(b)} o ; chemins {sorted(set(re.findall(r'/api/v4/[a-z_/{}.-]+', b.decode('utf-8', 'replace'))))[:40]} ; {b[:150]!r}", flush=True)
    for nom, base in (("mn", "https://opendata.burtgel.gov.mn/"),):
        b, h, d = voir(nom, base)
        for js in re.findall(r'src=.([^ >"\']+?js)', (b or b"").decode("utf-8", "replace"))[:4]:
            b2, _, _ = voir("mn-js", urllib.parse.urljoin(base, js))
            if b2:
                x = b2.decode("utf-8", "replace")
                print(f"[mn] {js} {len(x)} car. ; {sorted(set(re.findall(r'[\"\'`](/?(?:api|v1|rest)[^\"\'`\s]{2,80})', x)))[:40]} ; hôtes {sorted(set(re.findall(r'https?://[a-z0-9.-]+burtgel[a-z0-9./_-]*', x)))[:10]}", flush=True)
    b, h, d = voir("ba", "https://bizreg.pravosudje.ba/pls/apex/f?p=186")
    if b:
        x = b.decode("utf-8", "replace")
        print(f"[ba] liens {sorted(set(re.findall(r'href=.([^ >\"\']*f.p=[^ >\"\']+)', x)))[:20]} ; textes {re.findall(r'<a [^>]*>([^<]{3,40})</a>', x)[:20]}", flush=True)
    for nom, u in (("ba-robots", "https://bizreg.pravosudje.ba/robots.txt"), ("gr-ae", "https://data.gov.gr/dataset/c0df9c70-8903-46d0-9068-afe90f67e551/resource/a6ec2d16-2b7b-457f-99fb-e2e2e678fa46/download/mitroo-ae.csv"),
                   ("za-robots", "https://bizportal.gov.za/robots.txt"), ("lk-robots", "https://eroc.drc.gov.lk/robots.txt"), ("mu-robots", "https://onlinesearch.mns.mu/robots.txt"), ("hu-robots", "https://www.e-cegjegyzek.hu/robots.txt"),
                   ("vn-robots", "https://dangkykinhdoanh.gov.vn/robots.txt"), ("al-robots", "https://qkb.gov.al/robots.txt"), ("sb-robots", "https://www.solomonbusinessregistry.gov.sb/robots.txt"), ("ws-robots", "https://www.businessregistries.gov.ws/robots.txt"),
                   ("kh-robots", "https://www.businessregistration.moc.gov.kh/robots.txt"), ("pt-robots", "https://publicacoes.mj.pt/robots.txt"), ("ee", "https://www.jerseyfsc.org/robots.txt"), ("gi-robots", "https://www.companieshouse.gi/robots.txt"), ("im-robots", "https://services.gov.im/robots.txt")):
        b, h, d = voir(nom, u)
        if b:
            print(f"[{nom}] {h.get('Content-Type')} {len(b)} o ; {re.sub(r'\s+', ' ', b[:350].decode('utf-8', 'replace')) if nom != 'gr-ae' else (b.count(10), b.split(chr(10).encode())[0][:400].decode('utf-8', 'replace'))}", flush=True)


def voir(nom, u, data=None, h=None, pause=2.0, taille=8000000):
    """Une requête de sonde : (octets, en-têtes, secondes) ou (None, {}, 0) ; l'erreur est notée au journal."""
    time.sleep(pause); t = time.time()
    try:
        with urllib.request.urlopen(urllib.request.Request(u, data=data, headers=dict(UA, **(h or {}))), timeout=90) as r:
            return r.read(taille), dict(r.headers), time.time() - t
    except urllib.error.HTTPError as e:
        print(f"[{nom}] HTTP {e.code} {re.sub(rb'<[^>]+>', b' ', e.read()[:1500])[:300]!r}", flush=True)
    except Exception as e:
        print(f"[{nom}] {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, {}, 0


def simuler_prefixes():   # 22.12 : Hong Kong ne rend que 100 sociétés par recherche ; combien de recherches faudrait-il ? (noms britanniques comme modèle)
    cli = r2(); cli.download_file("openfirm-site", "_state/europe/gb/entreprises.parquet", "/tmp/gb.parquet")
    d = pd.read_parquet("/tmp/gb.parquet", columns=["nom", "statut"]); n = d[d["statut"] == "actif"]["nom"].dropna().str.upper().sample(1350000, random_state=1).tolist()
    for lim in (100,):
        file, req, vides, internes = [("", n)], 0, 0, 0; prof = {}
        while file:
            p, l = file.pop(); g = {}
            for x in l:
                if len(x) > len(p):
                    g.setdefault(x[len(p)], []).append(x)
            for c, m in g.items():
                req += 1; prof[len(p) + 1] = prof.get(len(p) + 1, 0) + 1
                if len(m) >= lim:
                    internes += 1; file.append((p + c, m))
        print(f"[hk-simul] {len(n)} noms, limite {lim} : {req} recherches utiles, {internes} à préciser, donc {internes * 42} recherches avec 42 caractères ; par longueur {dict(sorted(prof.items())[:15])}", flush=True)


def sondes7():
    try:
        simuler_prefixes()
    except Exception as e:
        print(f"[hk-simul] {type(e).__name__} {str(e)[:150]}", flush=True)
    b, _, _ = voir("tx-dico", "https://data.texas.gov/api/views/9cir-efmm.json")
    if b:
        for c in json.loads(b)["columns"]:
            if "organizational" in c["fieldName"] or "right" in c["fieldName"] or "record_type" in c["fieldName"]:
                print(f"[tx-dico] {c['fieldName']} : {str(c.get('description'))[:2500]}", flush=True)
    M = "https://opendata.burtgel.gov.mn"
    for nom, u in (("mn-stats", "/api/v1/stats"), ("mn-dl", "/api/v1/downloads"), ("mn-facets", "/api/v1/facets?"), ("mn-ent", "/api/v1/entities?page=1&pageSize=20"), ("mn-ent100", "/api/v1/entities?page=1&pageSize=1000"),
                   ("mn-loin", "/api/v1/entities?page=5000&pageSize=20"), ("mn-robots", "/robots.txt"), ("mn-plans", "/api/admin/plans")):
        b, h, d = voir(nom, M + u)
        if b:
            try:
                j = json.loads(b)
                if "ent" in nom or "loin" in nom:
                    l = next((v for v in j.values() if isinstance(v, list)), []) if isinstance(j, dict) else j
                    print(f"[{nom}] {d:.1f}s ; {len(l)} lignes ; champs {list(l[0]) if l else None} ; reste {({k: v for k, v in j.items() if not isinstance(v, list)} if isinstance(j, dict) else '')} ; en-têtes {({k: v for k, v in h.items() if 'limit' in k.lower()})}", flush=True)
                else:
                    print(f"[{nom}] {d:.1f}s ; {json.dumps(j, ensure_ascii=False)[:1500]}", flush=True)
            except Exception:
                print(f"[{nom}] {len(b)} o ; {b[:300]!r}", flush=True)
    b, h, d = voir("mn-js", M + "/assets/index-k2RaP0BL.js")
    if b:
        x = b.decode("utf-8", "replace")
        for m in ("requests", "хүсэлт", "лиценз", "нөхцөл", "үнэгүй", "Нээлттэй өгөгдл"):
            for i in [i.start() for i in re.finditer(m, x)][:4]:
                print(f"[mn-js] « {m} » : {x[max(0, i - 120):i + 220]!r}", flush=True)
    # applications JavaScript : quelles API utilisent-elles ?
    for nom, base in (("lk", "https://eroc.drc.gov.lk/"), ("mu", "https://onlinesearch.mns.mu/"), ("cr", "https://www.rnpdigital.com/"), ("kh", "https://www.businessregistration.moc.gov.kh/"), ("za", "https://bizportal.gov.za/"),
                      ("je", "https://www.jerseyfsc.org/registry/"), ("bo", "https://www.seprec.gob.bo/"), ("np", "https://ocr.gov.np/"), ("al", "https://qkb.gov.al/en/"), ("hu", "https://www.e-cegjegyzek.hu/"), ("vn", "https://dangkykinhdoanh.gov.vn/")):
        b, h, d = voir(nom, base)
        if not b:
            continue
        x = b.decode("utf-8", "replace"); api = set()
        js = [u for u in re.findall(r'<script[^>]+src=.([^ >"\']+?js[^ >"\']*)', x) if "google" not in u and "jquery" not in u.lower()]
        for u in js[:8]:
            b2, _, _ = voir(nom + "-js", urllib.parse.urljoin(base, u), pause=1.0)
            if b2:
                y = b2.decode("utf-8", "replace")
                api |= set(re.findall(r'["\'`]((?:https?://[a-z0-9.-]+)?/?(?:[a-z0-9_-]+/)*(?:api|rest|services?|search|consulta)[a-z0-9_-]*/[a-zA-Z0-9_/${}.?=&-]{2,80})["\'`]', y))
                if "captcha" in y.lower():
                    api.add("(captcha dans " + u[-30:] + ")")
        print(f"[{nom}] {len(js)} scripts ; api {sorted(api)[:45]} ; liens recherche {sorted(set(u for u in re.findall(r'href=.([^ >\"\']+)', x) if re.search('search|busca|consulta|kerk|registry', u, re.I)))[:15]}", flush=True)
    b, h, d = voir("mu-robots", "https://onlinesearch.mns.mu/robots.txt")
    print(f"[mu-robots] {(b or b'')[-250:]!r}", flush=True)
    b, h, d = voir("ba", "https://bizreg.pravosudje.ba/pls/apex/f?p=186:3:0::NO:RP,3:P3_FIRSTTIME,P3_VISIBLE:TRUE,FALSE")
    if b:
        x = b.decode("cp1250", "replace")
        print(f"[ba] recherche : {len(x)} car. ; captcha={'captcha' in x.lower()} ; champs {re.findall(r'<(?:input|select)[^>]*id=.(P3[^ >\"]+)', x)} ; listes {[(a, b.count('<option')) for a, b in re.findall(r'(?s)<select[^>]*id=.(P3[^ >\"]+)(.*?)</select>', x)]}", flush=True)


def sondes8():   # 22.12 : Mongolie (en-têtes des CSV ouverts), Bosnie (formulaire de recherche)
    M = "https://opendata.burtgel.gov.mn/api/v1/downloads"
    b, _, _ = voir("mn", M)
    print(f"[mn] fichiers {[(f['name'], f['size']) for f in json.loads(b)['files']]}", flush=True)
    for f in ("entities", "addresses", "address_places", "aimag_city", "soum_district", "company_types", "deregistrations", "closures", "industries", "activities"):
        b, h, d = voir("mn-" + f, f"{M}/{f}.csv", pause=10.0, taille=6000)
        if b:
            l = b.decode("utf-8", "replace").splitlines()
            montrer = l[:1] if f in ("entities", "addresses", "deregistrations", "closures", "activities", "address_places") else l[:6]   # tables de personnes ou d'adresses : en-tête seul
            print(f"[mn-{f}] {montrer}", flush=True)
    U = "https://bizreg.pravosudje.ba/pls/apex/"
    b, h, d = voir("ba", U + "f?p=186:3:0::NO:RP,3:P3_FIRSTTIME,P3_VISIBLE:TRUE,FALSE")
    x = (b or b"").decode("cp1250", "replace")
    print(f"[ba] cookies {str(h.get('Set-Cookie'))[:60]}", flush=True)
    for m in re.findall(r"<(?:input|select|textarea)[^>]*>", x)[:90]:
        print(f"[ba] {re.sub(r'value=.([^ >]{40})[^ >]*', r'value=\1…', m)[:230]}", flush=True)
    for m in sorted(set(re.findall(r"(?:onclick|href)=.([^>]{0,200}?(?:submit|doSubmit|apex|javascript)[^>]{0,160})", x)))[:25]:
        print(f"[ba] action {m[:300]}", flush=True)


def mongolie():   # 22.12 : Улсын бүртгэлийн ерөнхий газар, CSV complets et gratuits (CC BY 4.0). Le robots.txt renvoie vers ces fichiers, 10 s entre deux.
    M = "https://opendata.burtgel.gov.mn/api/v1/downloads/"
    def lire(f, cols):
        time.sleep(10); z = f"/tmp/mn_{f}"; telecharger(M + f, z)
        d = pd.read_csv(z, dtype=str, encoding="utf-8-sig", usecols=cols, on_bad_lines="skip"); os.remove(z); return d
    d = lire("entities.csv", ["recordId", "entityType", "name", "registerNumber", "stateRegNumber", "foundingDate", "dissolutionDate", "status", "companyTypeName"])
    a = lire("addresses.csv", ["recordId", "city"]).dropna(subset=["city"]).drop_duplicates("recordId", keep="last")   # ni courriel ni adresse complète
    c = lire("activities.csv", ["recordId", "code"]).dropna().drop_duplicates("recordId")
    print(f"[mn] {len(d)} entités ; {len(a)} avec une adresse ; {len(c)} avec une activité ; entityType {d['entityType'].value_counts().to_dict()} ; provinces {a['city'].nunique()}", flush=True)
    d["province"] = d["recordId"].map(a.set_index("recordId")["city"]).str.strip(); d["activite"] = d["recordId"].map(c.set_index("recordId")["code"])
    # le numéro d'une entité a 7 chiffres ; un numéro de personne commence par deux lettres : jamais gardé
    reg = d["registerNumber"].fillna("").str.strip(); d["num_of"] = reg.where(reg.str.fullmatch(r"\d{7}"), "R" + d["recordId"])
    print(f"[mn] numéros à 7 chiffres : {int(reg.str.fullmatch(r'[0-9]{7}').sum())}", flush=True)
    d = d.drop(columns=["registerNumber", "recordId", "stateRegNumber"]).drop_duplicates("num_of", keep="last")
    if len(d) < 300000:
        raise RuntimeError(f"Mongolie : {len(d)} entités seulement, rien n'est écrit")
    ACTIF = {"Хэвийн", "Хориг тавьсан", "Хэсэгчилсэн хориг тавьсан"}   # normal ; restriction ; restriction partielle
    generique("mn", d, source="Улсын бүртгэлийн ерөнхий газар (registre d'État, opendata.burtgel.gov.mn)", licence="CC BY 4.0",
              num=("num_of",), nom=("name",), forme=("companytypename",), statut=("status",), debut=("foundingdate",), fin=("dissolutiondate",),
              ville=("province",), act=("activite",), actif=lambda x: "actif" if x.strip() in ACTIF else ("autre" if x.strip() in ("", "Татан бууж байна") else "radie"),
              extra={"note": "ville = ville d'Oulan-Bator ou province (aimag) du siège"})


class Bizreg:
    """Bosnie-Herzégovine, registres des tribunaux (bizreg.pravosudje.ba, APEX) : même déroulé que le bouton « Search » de la page."""
    U = "https://bizreg.pravosudje.ba/pls/apex/"; REG = "16339113485096783"
    def __init__(self, pause=2.0):
        self.pause = pause; self.dernier = 0.0; self.n = 0
        x = self.lire("f?p=186:3:0::NO:RP,3:P3_FIRSTTIME,P3_VISIBLE:TRUE,FALSE", ouvrir=True)
        self.ses = re.search(r'name="p_instance" value="(\d+)"', x).group(1)
        self.sel = {}
        for i, o in re.findall(r'(?s)<select[^>]*id="(P3_(?:TIP_REGISTRA|OBLIK_ORG|STRANAZEMLJA|KAPITAL_UGOV|KAPITAL_UPL))"[^>]*>(.*?)</select>', x):
            self.sel[i] = re.findall(r'(?i)<option[^>]*?value\s*=\s*["\']?([^"\' >]*)[^>]*>([^<]*)', o)

    def lire(self, u, data=None, ouvrir=False):
        for essai in range(4):
            time.sleep(max(0, self.pause - (time.time() - self.dernier))); self.dernier = time.time(); self.n += 1
            h = dict(UA, **({} if ouvrir else {"Cookie": self.ck}))
            try:
                with urllib.request.urlopen(urllib.request.Request(self.U + u, data=urllib.parse.urlencode(data).encode() if data else None, headers=h), timeout=90) as r:
                    if ouvrir:
                        self.ck = str(r.headers.get("Set-Cookie")).split(";")[0]
                    return r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    raise RuntimeError(f"Bosnie : le site répond {e.code}, arrêt")
                time.sleep(20 * (essai + 1))
            except Exception:
                time.sleep(20 * (essai + 1))
        raise RuntimeError("Bosnie : le site ne répond plus")

    def processus(self, nom, **x):
        return self.lire("wwv_flow.show", {"p_flow_id": "186", "p_flow_step_id": "0", "p_instance": self.ses, "p_request": "APPLICATION_PROCESS=" + nom, **x})

    def chercher(self, du, au, forme=None, lignes=500):
        d = lambda i: (self.sel.get(i) or [("-1", "")])[0][0]
        self.processus("NAPREDNA_PRETRAGA_PARAMS", x01="", x02=forme or d("P3_OBLIK_ORG"), x03=d("P3_STRANAZEMLJA"), x04="", x05=f"{du:%d/%m/%Y}", x06=f"{au:%d/%m/%Y}",
                       x07=d("P3_KAPITAL_UGOV"), x08=d("P3_KAPITAL_UPL"), x09="")
        self.processus("NAPREDNA_PRETRAGA_PARAMS_2", x01="-1", x02="-1", x03="-1")
        return self.lire(f"f?p=186:3:{self.ses}:FLOW_PPR_OUTPUT_R{self.REG}_pg_R_{self.REG}:NO&pg_max_rows={lignes}&pg_min_row=1&pg_rows_fetched=undefined")


def bosnie():   # 22.12 : registres des tribunaux (Fédération de BiH et district de Brčko ; la Republika Srpska a son propre registre)
    import datetime, html as H
    B = Bizreg(pause=1.5); B.processus("SET_TIP_REGISTRA", x01="-1")
    B.lire(f"f?p=186:3:{B.ses}::NO::P3_FIRSTTIME,P3_VISIBLE:FALSE,FALSE")
    MAX, vus, coupes, stat = 500, {}, [], {"recherches": 0}
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    def chercher(du, au, raye, forme="-1"):
        B.processus("NAPREDNA_PRETRAGA_PARAMS", x01="", x02=forme, x03="-1", x04="", x05=f"{du:%d/%m/%Y}" if du else "", x06=f"{au:%d/%m/%Y}" if au else "", x07="-1", x08="-1", x09="")
        B.processus("NAPREDNA_PRETRAGA_PARAMS_2", x01="-1", x02=raye, x03="-1")
        x = B.lire(f"f?p=186:3:{B.ses}:FLOW_PPR_OUTPUT_R{B.REG}_pg_R_{B.REG}:NO&pg_max_rows={MAX}&pg_min_row=1&pg_rows_fetched=undefined")
        if "report error" in x:
            raise RuntimeError("Bosnie : erreur du site " + re.sub(r"<[^>]+>|\s+", " ", x)[:120])
        stat["recherches"] += 1; k = 0
        for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x):
            td = [propre(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]
            i = next((i for i, c in enumerate(td) if re.fullmatch(r"\d{2}-\d{2}-\d{2,6}-\d{2}|\d+-\d+(?:-\d+)*|[UF]/I-[\w/-]+|1-\d+(?:-\d+)?", c)), None)
            if i is None or len(td) < i + 4:
                continue
            k += 1; vus[td[i]] = (td[i + 1], td[i + 3], td[i + 4] if len(td) > i + 4 else "", raye)
        return k, x.count("<tr")
    def plage(du, au, raye):
        k, tr = chercher(du, au, raye)
        if stat["recherches"] % 40 == 0:
            print(f"[ba] {stat['recherches']} recherches, {len(vus)} sujets", flush=True)
        if k < MAX - 1 and tr < MAX:
            return
        if du < au:
            m = du + (au - du) / 2; plage(du, m, raye); plage(m + datetime.timedelta(days=1), au, raye)
        else:
            for f in ("1", "2", "3", "4", "5", "6"):
                k2, tr2 = chercher(du, au, raye, f)
                if tr2 >= MAX:
                    coupes.append(f"{du} {f}")
    k, tr = chercher(datetime.date(2021, 3, 1), datetime.date(2021, 3, 31), "0"); print(f"[ba] essai mars 2021, non rayés : {k} sujets lus, {tr} lignes", flush=True)
    if not k:
        raise RuntimeError("Bosnie : aucune ligne lue, rien n'est écrit")
    auj = datetime.date.today()
    for raye in ("0", "1"):
        for a in range(1960, auj.year + 1, 1):
            plage(datetime.date(a, 1, 1), min(datetime.date(a, 12, 31), auj), raye)
        k, tr = chercher(None, None, raye); print(f"[ba] sans date (rayés={raye}) : {k} lus ; total {len(vus)} ; {stat['recherches']} recherches", flush=True)
    d = pd.DataFrame([(n, *v) for n, v in vus.items()], columns=["numero", "nom", "adresse", "decision", "raye"])
    print(f"[ba] {len(d)} sujets, dont rayés {int((d['raye'] == '1').sum())} ; jours encore coupés à {MAX} : {len(coupes)} {coupes[:5]} ; forme des adresses {[re.sub(r'[^\W\d_]', 'x', re.sub(r'\d', '9', x)) for x in d['adresse'].head(3)]}", flush=True)
    if len(d) < 40000:
        raise RuntimeError(f"Bosnie : {len(d)} sujets seulement (environ 53 000 attendus), rien n'est écrit")
    ad = d["adresse"].str.split(",")   # « commune, localité, rue »
    d["ville"] = [(x[1] if len(x) >= 3 else x[0]).strip() if isinstance(x, list) and x[0].strip() else None for x in ad]
    d["statut"] = d["raye"].map({"0": "actif", "1": "radie"}); n = d["nom"].str.lower()
    f = n.str.extract(r"\b(d\.? ?o\.? ?o|d\.? ?d|k\.? ?d|d\.? ?n\.? ?o|j\.? ?p|j\.? ?u|z\.? ?z)\b\.?")[0].str.replace(r"[ .]", "", regex=True)
    for motif, code in (("ograničen|ogranicen", "doo"), ("dioničk|dionick", "dd"), ("zadrug", "zz"), ("javno predu", "jp"), ("javna ustanova|ustanova", "ju"), ("komandit", "kd")):
        f = f.mask(f.isna() & n.str.contains(motif), code)
    d["forme_brute"] = f
    print(f"[ba] villes {d['ville'].value_counts().head(12).to_dict()} ; formes {d['forme_brute'].value_counts().head(10).to_dict()}", flush=True)
    d["pays"] = "ba"; d["id"] = "ba:" + d["numero"]
    d["source"] = "Registri poslovnih subjekata u BiH (bizreg.pravosudje.ba)"; d["licence"] = "consultation publique, à titre d'information"
    ecrire("ba", d, {"note": "Fédération de BiH et Brčko ; Republika Srpska absente (registre séparé)"})


def sondes10():   # 22.12 : Serbie (API ouverte de l'APR), autres pistes de données ouvertes
    for nom, u in (("rs", "https://openapi.apr.gov.rs/api/opendata/companies"), ("rs-e", "https://openapi.apr.gov.rs/api/opendata/entrepreneurs"), ("rs-doc", "https://openapi.apr.gov.rs/swagger/v1/swagger.json"), ("rs-robots", "https://openapi.apr.gov.rs/robots.txt"),
                   ("rs-udata", "https://data.gov.rs/api/1/datasets/?q=APR&page_size=20"), ("rs-udata2", "https://data.gov.rs/api/1/datasets/?q=privredna%20dru%C5%A1tva&page_size=20"),
                   ("lu-udata", "https://data.public.lu/api/1/datasets/?tag=companies-and-company-ownership&page_size=20"), ("lu-udata2", "https://data.public.lu/api/1/datasets/?q=entreprises&page_size=20"),
                   ("pt-udata", "https://dados.gov.pt/api/1/datasets/?q=empresas&page_size=20")):
        b, h, d = voir(nom, u, taille=3000000)
        if not b:
            continue
        x = b.decode("utf-8", "replace")
        if "udata" in nom:
            try:
                for r in json.loads(x)["data"]:
                    print(f"[{nom}] {r['title'][:90]} | {r.get('license')} | {str(r.get('last_modified'))[:10]} | {[(q.get('format'), q.get('url', '')[:140]) for q in r.get('resources', [])[:3]]}", flush=True)
            except Exception as e:
                print(f"[{nom}] {type(e).__name__} {x[:200]!r}", flush=True)
            continue
        m = re.search(r"\{[^{}]{20,3000}", x)
        print(f"[{nom}] {h.get('Content-Type')} {len(b)} o (taille annoncée {h.get('Content-Length')}) {d:.1f}s ; clés {re.findall(r'\"([A-Za-z_]+)\" *:', m.group(0))[:30] if m else None} ; début {re.sub(r'[^\W\d_]{3,}(?=[^\":]*\")', 'x', x[:200]) if nom in ('rs', 'rs-e') else x[:900]!r}", flush=True)


def sondes11():   # 22.12 : jeux « Companies and company ownership » (données de grande valeur, règlement UE 2023/138), par pays
    vus = {}
    for pg in (1, 2, 3):
        b, h, d = voir("lu", f"https://data.public.lu/api/1/datasets/?q=HVD%20Annex%205&page_size=50&page={pg}")
        for r in (json.loads(b)["data"] if b else []):
            vus[r["title"]] = [(q.get("title"), q.get("format"), q.get("filesize"), q.get("url")) for q in r.get("resources", [])[:4]]
    for t in sorted(vus):
        if "deposit" not in t.lower():
            print(f"[lu] {t} | {vus[t]}", flush=True)
    print(f"[lu] {len(vus)} jeux ; exemples de dépôts : {[(t, v[0][2]) for t, v in vus.items() if 'deposit' in t.lower()][:3]}", flush=True)
    Q = """PREFIX dcat: <http://www.w3.org/ns/dcat#> PREFIX dct: <http://purl.org/dc/terms/> PREFIX r5r: <http://data.europa.eu/r5r/>
SELECT ?c (SAMPLE(STR(?t)) AS ?titre) (SAMPLE(STR(?u)) AS ?url) (SAMPLE(STR(?f)) AS ?fmt) ?d WHERE { ?d r5r:hvdCategory <http://data.europa.eu/bna/c_a9135398> ; dct:title ?t . ?c dcat:dataset ?d .
OPTIONAL { ?d dcat:distribution ?x . OPTIONAL { ?x dcat:accessURL ?u } OPTIONAL { ?x dct:format ?f } } } GROUP BY ?c ?d LIMIT 1500"""
    b, h, d = voir("eu", "https://data.europa.eu/sparql?" + urllib.parse.urlencode({"query": Q, "format": "application/sparql-results+json"}))
    if b:
        L = json.loads(b)["results"]["bindings"]; par = {}
        for r in L:
            par.setdefault(r["c"]["value"].rsplit("/", 1)[-1], []).append((r["titre"]["value"][:90], r.get("url", {}).get("value", "")[:130], r.get("fmt", {}).get("value", "").rsplit("/", 1)[-1]))
        print(f"[eu] {len(L)} jeux ; catalogues {({k: len(v) for k, v in par.items()})}", flush=True)
        for k, v in sorted(par.items()):
            for t in v[:14]:
                print(f"[eu] {k} | {t}", flush=True)


def sondes12():   # 22.12 : Lituanie par get.data.gov.lt ; Luxembourg, dépôts annuels (structure seulement)
    G = "https://get.data.gov.lt/datasets/gov/rc/jar"
    for nom, u in (("lt-ns", G + "/:ns"), ("lt-robots", "https://get.data.gov.lt/robots.txt"), ("lt-ir-ns", G + "/iregistruoti/:ns"), ("lt-is-ns", G + "/isregistruoti/:ns"), ("lt-csv", G + "/iregistruoti/JuridinisAsmuo/:format/csv?limit(2)"),
                   ("lu-api", "https://hvdapi.data.public.lu/nonspatial/hvd_annualdeposits2026"), ("lu-fichier", "https://data.public.lu/fr/datasets/r/3153817b-f9c0-45c6-b1d0-4e5a70d1b769")):
        b, h, d = voir(nom, u, taille=20000)
        if not b:
            continue
        x = b.decode("utf-8", "replace")
        if nom.startswith("lu"):
            x = re.sub(r'(:\s*)"([^"]*)"', lambda m: m.group(1) + '"' + re.sub(r"[^\W\d_]", "x", m.group(2))[:40] + '"', x)
            print(f"[{nom}] {h.get('Content-Type')} {h.get('Content-Length')} o ; {x[:1800]!r}", flush=True)
        else:
            t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))
            print(f"[{nom}] {h.get('Content-Type')} {d:.1f}s ; liens {sorted(set(re.findall(r'href=.(/?[^ >\"\']*jar[^ >\"\']*)', x)))[:40]} ; {t[:300] if nom != 'lt-csv' else x.splitlines()[:1]}", flush=True)


def luxembourg():   # 22.12 : données de grande valeur (UE), annexe 5 : dépôts annuels au RCS de 2012 à aujourd'hui (CC BY) + adresses GLEIF
    vus = {}
    for pg in (1, 2):
        b, _, _ = voir("lu", f"https://data.public.lu/api/1/datasets/?tag=companies-and-company-ownership&page_size=50&page={pg}")
        for r in (json.loads(b)["data"] if b else []):
            m = re.search(r"Annual deposits (\d{4})", r["title"])
            if m and r.get("resources"):
                vus[m.group(1)] = r["resources"][0]["url"]
    print(f"[lu] années trouvées : {sorted(vus)}", flush=True)
    if len(vus) < 14:
        raise RuntimeError("Luxembourg : il manque des années, rien n'est écrit")
    soc, dep = {}, {}
    ent = re.compile(r"RcsNumber : ([A-Z]\d+), LegalUnitName : (.*?), Declarations :"); dat = re.compile(r"RCSDepositDate : (\d{4}-\d\d-\d\d)")
    for a in sorted(vus):
        z = "/tmp/lu.json"; time.sleep(2); telecharger(vus[a], z); n = sans = 0
        with open(z, encoding="utf-8", errors="replace") as f:
            for l in f:
                if "RcsNumber" not in l:
                    continue
                m = ent.search(l)
                if not m:
                    sans += 1; continue
                n += 1; j = max(dat.findall(l) or [a + "-01-01"]); num = m.group(1)
                if j >= dep.get(num, ""):
                    dep[num] = j; soc[num] = m.group(2).replace('\\"', '"').strip()
        os.remove(z); print(f"[lu] {a} : {n} sociétés avec un nom, {sans} sans dépôt ; total {len(soc)}", flush=True)
    d = pd.DataFrame({"numero": list(soc), "nom": list(soc.values()), "depot": [dep[k] for k in soc]})
    r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet")
    g = pd.read_parquet("/tmp/lei.parquet"); g = g[g["Entity.LegalAddress.Country"] == "LU"].copy()
    g["num"] = g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].fillna("").str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    rc = g[g["num"].str.fullmatch(r"[A-Z]\d{1,7}")].drop_duplicates("num").set_index("num")
    m = d["numero"].map(rc["LEI"]); print(f"[lu] GLEIF : {len(g)} entités, {len(rc)} avec un numéro RCS, {int(m.notna().sum())} reliées", flush=True)
    d["lei"] = m; d["code_postal"] = d["numero"].map(rc["Entity.LegalAddress.PostalCode"]); d["ville"] = d["numero"].map(rc["Entity.LegalAddress.City"])
    etat = d["numero"].map(rc["Entity.EntityStatus"])
    limite = f"{int(time.strftime('%Y')) - 2}-01-01"   # pas de radiation dans ces fichiers : un dépôt depuis deux ans = société en vie (estimation)
    d["statut"] = [("radie" if e == "INACTIVE" else "actif" if e == "ACTIVE" or j >= limite else "autre") for e, j in zip(etat, d["depot"])]
    d["source"] = "Luxembourg Business Registers, dépôts annuels (data.public.lu)"; d["licence"] = "CC BY 4.0"
    n = g[~g["num"].isin(set(d["numero"]))]   # entités GLEIF sans dépôt de comptes (fonds, sociétés récentes)
    n = pd.DataFrame({"numero": [a if re.fullmatch(r"[A-Z]\d{1,7}", a) else b for a, b in zip(n["num"], n["LEI"])], "nom": n["Entity.LegalName"], "lei": n["LEI"], "code_postal": n["Entity.LegalAddress.PostalCode"], "ville": n["Entity.LegalAddress.City"],
                      "statut": n["Entity.EntityStatus"].map({"ACTIVE": "actif", "INACTIVE": "radie"}).fillna("autre"), "source": "GLEIF, Golden Copy (identifiants LEI)", "licence": "CC0 1.0"}).drop_duplicates("numero")
    d = pd.concat([d.drop(columns=["depot"]), n], ignore_index=True)
    d["forme_brute"] = d["nom"].fillna("").str.upper().str.replace(".", "", regex=False).str.replace(r"\bS ?[ÀA] ?R ?L(?:-S)?\b", "SARL", regex=True).str.extract(r"\b(SARL|SA|SCA|SCSP|SCS|SAS|SE|SCI|ASBL|SENC|SC|SICAV|SICAF)\b(?!.*\b(?:SARL|SA|SCA|SCSP|SCS|SAS|SCI|ASBL|SENC)\b)")[0]
    d["pays"] = "lu"; d["id"] = "lu:" + d["numero"].astype(str); d["numero_registre"] = d["numero"]
    print(f"[lu] formes {d['forme_brute'].value_counts().head(10).to_dict()} ; ajoutées par GLEIF {len(n)}", flush=True)
    if len(d) < 100000:
        raise RuntimeError(f"Luxembourg : {len(d)} sociétés seulement, rien n'est écrit")
    ecrire("lu", d, {"note": "sociétés ayant déposé des comptes au RCS depuis 2012 ou ayant un LEI ; actives = dépôt depuis deux ans ou LEI actif (estimation)"})


def sondes13():   # 22.12 : petits registres, y a-t-il une recherche sans captcha et une API ?
    from concurrent.futures import ThreadPoolExecutor
    S = [("xk", "https://arbk.rks-gov.net/"), ("me", "https://crps.me/"), ("mk", "https://www.crm.com.mk/"), ("am", "https://www.e-register.am/en/search"), ("al", "https://qkb.gov.al/site/index.php/kerko-per-subjekt/"),
         ("hu", "https://www.e-cegjegyzek.hu/?cegkereses"), ("je", "https://www.jerseyfsc.org/registry/registry-entities/"), ("mv", "https://business.egov.mv/BusinessRegistry"), ("bt", "https://www.moice.gov.bt/"), ("fj", "https://www.businessnow.gov.fj/"),
         ("rw", "https://org.rdb.rw/"), ("tz", "https://ors.brela.go.tz/"), ("et", "https://etrade.gov.et/business-license-checker"), ("na", "https://www.bipa.na/"), ("mw", "https://www.registrargeneral.gov.mw/"), ("zw", "https://www.dcip.gov.zw/"),
         ("cv", "https://portondinosilhas.gov.cv/"), ("fo", "https://www.skraseting.fo/"), ("gl", "https://cvr.dk/"), ("mc", "https://teleservices.gouv.mc/rci/"), ("sm", "https://registroimprese.sm/"), ("ad", "https://www.govern.ad/"), ("mo", "https://www.dsaj.gov.mo/"),
         ("ps", "https://www.mne.gov.ps/"), ("lb", "http://cr.justice.gov.lb/search/res_list.aspx"), ("iq", "https://tasjeel.mot.gov.iq/"), ("jm", "https://www.orcjamaica.com/"), ("tt", "https://rgd.legalaffairs.gov.tt/"), ("bs", "https://cris.rgd.gov.bs/"), ("bz", "https://obrs.bz/"),
         ("sv", "https://www.cnr.gob.sv/"), ("ni", "https://www.registropublico.gob.ni/"), ("uy", "https://www.dgi.gub.uy/"), ("tj", "https://andoz.tj/"), ("la", "https://www.ned.moic.gov.la/en/enterprise"), ("mm", "https://www.myco.dica.gov.mm/"), ("af", "https://acbr.gov.af/"),
         ("tl", "https://www.serve.gov.tl/"), ("ck", "https://registry.justice.gov.ck/"), ("nu", "https://companies.gov.nu/"), ("ki", "https://www.mcic.gov.ki/"), ("mh", "https://www.register-iri.com/"), ("sc", "https://www.fsaseychelles.sc/"), ("gg", "https://portal.guernseyregistry.com/e-commerce/companySearch"),
         ("az", "https://www.taxes.gov.az/"), ("ru", "https://bo.nalog.gov.ru/"), ("ar-igj", "https://datos.jus.gob.ar/"), ("dz", "https://sidjilcom.cnrc.dz/"), ("ci", "https://www.cepici.gouv.ci/"), ("rdc", "https://guichetunique.cd/"), ("cm", "https://www.mybusiness.cm/")]
    def une(t):
        nom, u = t
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=35) as r:
                x = r.read(1500000).decode("utf-8", "replace"); fin = r.geturl()
        except urllib.error.HTTPError as e:
            return f"[{nom}] HTTP {e.code}"
        except Exception as e:
            return f"[{nom}] {type(e).__name__} {str(e)[:70]}"
        ti = re.search(r"(?s)<title[^>]*>(.*?)</title>", x); l = sorted(set(q for q in re.findall(r'(?:href|action|src)=.([^ >\"\']{4,120})', x) if re.search(r"search|kerko|k[ëe]rk|registry|entit|compan|empres|busca|pretraga|opendata|\.csv|\.xlsx?|/api/", q, re.I)))
        return f"[{nom}] ok {len(x)} car. captcha={'captcha' in x.lower() or 'turnstile' in x.lower()} fin={fin[:70] if fin != u else ''} titre={(ti.group(1).strip()[:60] if ti else '')!r} liens {[q[:70] for q in l[:7]]}"
    with ThreadPoolExecutor(8) as ex:   # une seule requête par site
        for o in ex.map(une, S):
            print(o[:560], flush=True)


def sondes14():   # 22.12 : Maldives, Timor oriental, Kosovo, Albanie, Hongrie : forme des pages (lettres et chiffres masqués)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    for nom, u in (("mv", "https://business.egov.mv/BusinessRegistry"), ("mv-p2", "https://business.egov.mv/BusinessRegistry?page=2"), ("mv-robots", "https://business.egov.mv/robots.txt"), ("tl", "https://serve.gov.tl/listcompaniesregistered"), ("tl-robots", "https://serve.gov.tl/robots.txt"),
                   ("al", "https://format.qkb.gov.al/kerko-per-subjekt/"), ("al-robots", "https://format.qkb.gov.al/robots.txt"), ("hu", "https://www.e-cegjegyzek.hu/?cegkereses"), ("xk", "https://arbk.rks-gov.net/"), ("xk-robots", "https://arbk.rks-gov.net/robots.txt")):
        b, h, d = voir(nom, u)
        if not b:
            continue
        x = b.decode("utf-8", "replace")
        if "robots" in nom:
            print(f"[{nom}] {x[:250]!r}", flush=True); continue
        lg = [l for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
        print(f"[{nom}] {len(x)} car. ; en-têtes {[txt(t) for t in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:14]} ; {len(lg)} lignes ; exemple masqué {[masque(txt(t))[:40] for t in re.findall(r'(?s)<td[^>]*>(.*?)</td>', lg[2] if len(lg) > 2 else '')][:9]} ; "
              f"formulaires {[f[:200] for f in re.findall(r'<form[^>]*>', x)][:4]} ; champs {[c[:90] for c in re.findall(r'<(?:input|select)[^>]*>', x)][:12]} ; pages {sorted(set(re.findall(r'href=.([^ >\"\']*(?:page|Page|pg)=?[^ >\"\']*)', x)))[:6]} ; total {re.findall(r'(?i)(?:showing|total|of)[^<]{0,40}[0-9,]{3,}[^<]{0,20}', x)[:3]}", flush=True)
        for sc in re.findall(r'<script[^>]+src=.([^ >"\']+)', x)[:14]:
            if not re.search(r"google|jquery|bootstrap|wp-includes|polyfill", sc, re.I) and nom in ("xk", "al", "hu", "mv"):
                b2, _, _ = voir(nom + "-js", urllib.parse.urljoin(u, sc), pause=1.0)
                if b2:
                    y = b2.decode("utf-8", "replace")
                    print(f"[{nom}] {sc[:60]} {len(y)} car. captcha={'captcha' in y.lower()} ; {sorted(set(q[:80] for q in re.findall(r'[\"\'`]([^\"\'`\s]*(?:/api/|admin-ajax|[Ss]earch|[Kk]erko)[^\"\'`\s]*)[\"\'`]', y)))[:14]}", flush=True)


def sondes15():   # 22.12 : Albanie, recherche par dates d'inscription (structure seulement, texte masqué)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); U = "https://format.qkb.gov.al/kerko-per-subjekt/"
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    b, h, d = voir("al", U); x = b.decode("utf-8", "replace"); ck = "; ".join(c.split(";")[0] for c in [h.get("Set-Cookie") or ""] if c)
    f = x[x.find('<form id="searchForm"'):]; f = f[:f.find("</form>")]
    noms = [(re.search(r'name="([^"]+)"', c).group(1), (re.search(r'value="([^"]*)"', c) or [None, ""])[1]) for c in re.findall(r"<(?:input|select|button)[^>]*>", f) if 'name="' in c]
    print(f"[al] champs {noms} ; formes {re.findall(r'<option[^>]*value=.([^\"\' >]*)[^>]*>([^<]*)', f)[:30]} ; aide date {re.findall(r'placeholder=.([^\"]*)', f)}", flush=True)
    for m in re.findall(r"(?s)<script[^>]*>(.*?)</script>", x):
        if re.search("searchForm|flatpickr|dataNga|ajax", m):
            print(f"[al] js {re.sub(r'\s+', ' ', m)[:1200]}", flush=True)
    for du, au in (("2021-03-02", "2021-03-02"), ("02/03/2021", "02/03/2021"), ("02.03.2021", "02.03.2021")):
        q = dict(noms); q.update({"dataNga": du, "dataNe": au})
        b, h, d = voir("al-post", U, data=urllib.parse.urlencode(q).encode(), h={"Cookie": ck} if ck else {}, pause=5.0)
        if b:
            y = b.decode("utf-8", "replace"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)
            print(f"[al] {du} : {len(y)} car. {d:.1f}s ; en-têtes {[txt(t) for t in re.findall(r'(?s)<th[^>]*>(.*?)</th>', y)][:16]} ; {len(lg)} lignes ; exemple {[masque(txt(t))[:45] for t in re.findall(r'(?s)<td[^>]*>(.*?)</td>', lg[1] if len(lg) > 1 else '')]} ; total {re.findall(r'(?i)[^<>]{0,30}(?:rezultat|gjithsej|total|faqe)[^<>]{0,40}', y)[:5]} ; pages {re.findall(r'(?:paged?|faqe)=?[^ <>\"]{1,20}', y)[:5]}", flush=True)
            if len(lg) < 2:
                i = y.find("</form>", y.find("searchForm")); print(f"[al]   après le formulaire : {masque(re.sub(r'\s+', ' ', y[i:i + 1200]))}", flush=True)


def js_json(t):
    """Texte entre guillemets donné à JSON.parse(…) dans une page -> objet. 23.12 : une seule fiche mal écrite (barre oblique inverse isolée) rendait tout un jour illisible (Albanie, 15.01.2018).
    Lecture stricte d'abord, puis réparation, puis fiche par fiche : les fiches illisibles sont comptées, jamais inventées."""
    D = {"n": "\n", "r": "\r", "t": "\t", "b": "\b", "f": "\f", "v": " ", "0": ""}
    def un(m):
        c = m.group(1); return chr(int(c[1:], 16)) if len(c) > 1 else D.get(c, c)
    x = re.sub(r"\\(x[0-9a-fA-F]{2}|u[0-9a-fA-F]{4}|(?s:.))", un, t[1:-1])
    for v in (x, re.sub(r'\\(?!["\\/bfnrtu])|\\u(?![0-9a-fA-F]{4})', r"\\\\", x)):
        try:
            return json.loads(v, strict=False), 0
        except ValueError:
            pass
    ok, rate = [], 0
    for o in re.findall(r"\{[^{}]*\}", x):
        try:
            ok.append(json.loads(o, strict=False))
        except ValueError:
            rate += 1
    if not ok:
        raise ValueError("aucune fiche lisible")
    return ok, rate


def albanie():
    """22.12 : QKB (Centre national des entreprises), recherche publique par dates d'inscription ; ni captcha ni interdiction (robots.txt lu).
    La page rend 50 sujets au plus. Par jour : ordre croissant puis décroissant (100 sujets), et par préfecture si le jour est encore plus chargé.
    1er essai (22.12, 2h) raté : la réponse est dans JSON.parse("…"), le code lisait « null » et n'a rien trouvé pendant tout le passage ; d'où le contrôle de départ."""
    import datetime, calendar
    U = "https://format.qkb.gov.al/kerko-per-subjekt/"; D = datetime.date; J = datetime.timedelta; auj = D.today(); MAX = 50
    CH = ("orderColumn", "orderDir", "nipt", "emriISubjektit", "emriTregtar", "statusiIBiznesit", "formeLigjore", "pronesia", "dataNga", "dataNe", "numriId", "administrator", "aksionerOrtak", "sektoriIVeprimtarise", "qarku", "qyteti", "adresa")
    L = Lente("al", [], 2.0)
    def lire(du, au, sens="asc", qarku=""):
        """Liste des sujets (dictionnaires), [] si aucun, None si la page est illisible."""
        q = dict.fromkeys(CH, ""); q.update(orderColumn="0", orderDir=sens, dataNga=f"{du:%d/%m/%Y}", dataNe=f"{au:%d/%m/%Y}", qarku=qarku)
        for essai in range(4):
            L.attendre()
            try:
                with urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode(q).encode(), headers=UA), timeout=180) as r:
                    x = r.read().decode("utf-8", "replace")
                m = re.search(r"response\s*=\s*JSON\.parse\(\s*(?=\")", x)
                if m:
                    t = re.match(r'"(?:[^"\\]|\\.)*"', x[m.end():], re.S).group(0); j, rate = js_json(t)
                    if rate:
                        L.e["fiches_illisibles"] = L.e.get("fiches_illisibles", 0) + rate; print(f"[al] {du} : {rate} fiches illisibles sur {rate + len(j)}", flush=True)
                    return j if isinstance(j, list) else list(j.values())
                if "var response = null" in x:
                    return []
                raise ValueError("page sans résultat lisible")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except Exception as e:
                err = type(e).__name__
            print(f"[al] {du} {au} : {err}", flush=True); time.sleep(20 * (essai + 1))
        return None
    if L.e.get("v") != 2:
        jours, d = [], auj
        while d >= D(2007, 9, 1):   # ouverture du QKB : un jour ouvré à la fois, le week-end groupé
            if d.weekday() == 6:
                jours.append(f"{d - J(1)}|{d}"); d -= J(2)
            else:
                jours.append(f"{d}|{d}"); d -= J(1)
        mois = [f"{D(a, m, 1)}|{D(a, m, calendar.monthrange(a, m)[1])}" for a in range(2007, 1990, -1) for m in range(12, 0, -1) if D(a, m, 1) < D(2007, 9, 1)]
        L.e = {"v": 2, "debut": time.strftime("%Y-%m-%d"), "file": jours + mois + ["1900-01-01|1990-12-31"], "vus": {}, "req": 0, "coupes": []}
    temoin = lire(D(2021, 3, 1), D(2021, 3, 31))   # contrôle : ce mois a plus de 50 inscriptions
    if not temoin or len(temoin) < MAX:
        L.stop("contrôle de départ : aucun résultat lisible")
    if "qarku" not in L.e:
        x = get(U, 120).decode("utf-8", "replace"); s = re.search(r'(?s)<select[^>]*name="qarku"[^>]*>(.*?)</select>', x); L.attendre()
        L.e["qarku"] = [v.strip() for v in re.findall(r'<option[^>]*value="([^"]+)"', s.group(1)) if v.strip()] if s else []
    print(f"[al] {len(L.e['file'])} périodes à lire ; {len(L.e['qarku'])} préfectures", flush=True)
    def garder(l):
        for o in l:   # jamais les colonnes administrateur, associé, nationalité
            k = str(o.get("nipti") or "").strip()
            if k:
                L.e["vus"][k] = [o.get("emriISubjektit") or o.get("emriTregtar"), o.get("formaLigjore"), o.get("statusiISubjektit"), o.get("dataERegjistrimit"), o.get("qyteti"), o.get("tipiISubjektit")]
    def deux_sens(du, au, premier, qarku=""):
        """Complète une liste pleine par l'ordre inverse ; vrai si tout est lu."""
        inv = lire(du, au, "desc", qarku)
        if inv is None:
            return False
        garder(inv); a, b = [o.get("nipti") for o in premier], [o.get("nipti") for o in inv]
        return a[:1] != b[:1] and len(set(a) | set(b)) < 2 * MAX   # ordre inversé pour de vrai, et les deux moitiés se recouvrent
    vides = muets = 0
    while L.tour():
        du, au = (D.fromisoformat(v) for v in L.e["file"][0].split("|")); l = lire(du, au)
        if l is None:   # 23.12 : une période sans réponse passe à la fin de la file ; trois de suite = panne
            muets += 1; L.e["file"].append(L.e["file"].pop(0))
            if muets >= 3:
                L.stop(f"pas de réponse pour {du}")
            continue
        muets = 0
        garder(l); vides = 0 if l else vides + 1
        if vides >= 60:
            L.stop("60 périodes vides de suite, anormal")
        if len(l) >= MAX and not deux_sens(du, au, l):
            if (au - du).days > 1:   # période longue : on la coupe en deux
                m = du + (au - du) // 2; L.e["file"][1:1] = [f"{du}|{m}", f"{m + J(1)}|{au}"]
            else:
                for q in L.e["qarku"]:
                    l = lire(du, au, "asc", q)
                    if l is None:
                        L.stop(f"pas de réponse pour {du}")
                    garder(l)
                    if len(l) >= MAX and not deux_sens(du, au, l, q):
                        L.e["coupes"].append(f"{du} {q}")
        L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "forme_brute", "etat", "date_debut", "ville", "tipi"])
    print(f"[al] {len(d)} sujets ; jours incomplets {len(L.e['coupes'])} ; statuts {d['etat'].value_counts().head(10).to_dict()} ; formes {d['forme_brute'].value_counts().head(14).to_dict()} ; types {d['tipi'].value_counts().head(6).to_dict()} ; villes {d['ville'].value_counts().head(8).to_dict()}", flush=True)
    if len(d) < 150000:
        L.stop(f"{len(d)} sujets seulement, récolte jugée incomplète")
    e = d["etat"].fillna("").str.lower()
    d["statut"] = ["actif" if x.startswith("aktiv") else ("radie" if re.search("regjistruar|mbyll", x) and not x.startswith("regj") else "autre") for x in e]
    d["date_debut"] = pd.to_datetime(d["date_debut"], errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d")
    d["individuelle"] = (d["forme_brute"].fillna("") + d["tipi"].fillna("")).str.contains("Person Fizik", case=False)
    d["pays"] = "al"; d["id"] = "al:" + d["numero"]; d["source"] = "Qendra Kombëtare e Biznesit (QKB), recherche publique"; d["licence"] = "consultation publique"
    ecrire("al", d, {"jours_incomplets": len(L.e["coupes"])}); L.fini()


def sondes16():   # 22.12 : Dubaï (Dubai Pulse, licences DED) ; Panama, liens de fichiers
    for nom, u in (("ae-lic", "https://www.dubaipulse.gov.ae/data/ded-licenses/ded_license_master-open"), ("ae-rc", "https://www.dubaipulse.gov.ae/data/ded-registration/ded_commerce_registry-open"), ("ae-robots", "https://www.dubaipulse.gov.ae/robots.txt")):
        b, h, d = voir(nom, u)
        if not b:
            continue
        x = b.decode("utf-8", "replace")
        if "robots" in nom:
            print(f"[{nom}] {x[-700:]!r}", flush=True); continue
        l = sorted(set(q for q in re.findall(r'(?:href|data-[a-z-]+|value|action)=.([^ >\"\']{6,220})', x) if re.search(r"\.csv|\.zip|/download|resource|api", q, re.I)))
        print(f"[{nom}] {len(x)} car. captcha={'captcha' in x.lower()} connexion={'login' in x.lower()} ; liens {l[:14]}", flush=True)
        for q in [q for q in l if ".csv" in q][:1]:
            q = urllib.parse.urljoin(u, q)
            try:
                with urllib.request.urlopen(urllib.request.Request(q, headers=UA), timeout=60) as r:
                    print(f"[{nom}] {r.status} {r.headers.get('Content-Length')} o maj {r.headers.get('Last-Modified')} ; colonnes {r.readline()[:900]!r}", flush=True)
            except Exception as e:
                print(f"[{nom}] fichier : {type(e).__name__} {str(e)[:100]}", flush=True)


def sondes17():   # 22.12 : Bulgarie, profondeur des pages et rythme accepté (6 demandes, 20 s entre deux)
    B = "https://portal.registryagency.bg/CR/api/Deeds/Summary?page={}&pageSize={}&count=0&name={}&selectedSearchFilter=1&includeHistory=false"
    for p, t, n in ((1, 25, "ЕООД"), (2, 25, "ЕООД"), (1, 25, "АА"), (400, 25, "ЕООД"), (20000, 25, "ЕООД"), (1, 25, "А")):
        b, h, d = voir("bg", B.format(p, t, urllib.parse.quote(n)), pause=20.0)
        if b:
            j = json.loads(b); l = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), [])
            print(f"[bg] page {p} « {n} » : {len(l)} lignes, total {({k: v for k, v in h.items() if k.lower() in ('count', 'x-total-count', 'retry-after') or 'limit' in k.lower()})}, {d:.1f}s ; champs {list(l[0]) if l else None} ; physiques {sum(1 for o in l if o.get('isPhysical'))}", flush=True)


def sondes18():   # 22.12 : Sri Lanka, recherche publique par début de nom, sans jeton (celui du site n'est ni lu ni envoyé)
    U = "https://eroc.drc.gov.lk/api/v1/eroc/name/search"
    for q, p in (("AB", 1), ("AB", 2)):
        b, h, d = voir("lk", f"{U}?page={p}", data=json.dumps({"criteria": 2, "searchtext": q, "token": ""}).encode(), h={"Content-Type": "application/json", "Accept": "application/json"}, pause=5.0)
        if not b:
            break
        try:
            j = json.loads(b); a = j.get("availableData") or {}; l = a.get("data") if isinstance(a, dict) else a
            print(f"[lk] {q} page {p} : {d:.1f}s ; clés {list(j)[:8]} ; {len(l or [])} lignes ; champs {list(l[0]) if l else None} ; meta {str(a.get('meta') if isinstance(a, dict) else None)[:300]}", flush=True)
        except Exception as e:
            print(f"[lk] {type(e).__name__} ; {len(b)} o ; {b[:160]!r}", flush=True)


def structure(x):
    """Forme d'une page, sans aucun texte de ligne : titre, formulaires, champs, liens de fichiers, captcha."""
    ti = re.search(r"(?s)<title[^>]*>(.*?)</title>", x)
    f = [re.sub(r"\s+", " ", q)[:150] for q in re.findall(r"<form[^>]*>", x)][:4]
    c = [m for m in re.findall(r'<(?:input|select)[^>]*?name=.([^ >"\']+)', x) if not m.startswith("__")][:16]
    l = sorted(set(q for q in re.findall(r'(?:href|action|src)=["\']([^"\']{4,200})', x) if re.search(r"search|recherch|registr|entit|compan|entrepri|annonc|empres|busca|consult|pretraga|opendata|download|\.csv|\.zip|\.xlsx?|/api/|page=", q, re.I) and not re.search(r"\.css|fonts|jquery|bootstrap", q)))
    return f"{len(x)} car. captcha={'captcha' in x.lower() or 'turnstile' in x.lower()} titre={(re.sub(r'\s+', ' ', ti.group(1)).strip()[:60] if ti else '')!r} tr={x.count('<tr')} formulaires {f} champs {c} liens {[q[:110] for q in l[:12]]}"


def sondes19():   # 22.12 (6h) : Hong Kong par numéro, États américains en fichier libre, petits registres à annonces publiques
    from concurrent.futures import ThreadPoolExecutor
    B = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/json/local/search?query%5B0%5D%5Bkey1%5D={}&query%5B0%5D%5Bkey2%5D={}&query%5B0%5D%5Bkey3%5D={}"
    for k, op, v in (("Brn", "begins_with", "700"), ("Brn", "begins_with", "70012"), ("Brn", "equal", "70012345"), ("Date_of_Incorporation", "begins_with", "2020-01-02"), ("Date_of_Incorporation", "equal", "2020-01-02"), ("Comp_name", "ends_with", "LIMITED"), ("Comp_name", "contains", "SWISS")):
        b, h, d = voir("hk " + k, B.format(k, op, v))
        if b:
            try:
                l = json.loads(b); print(f"[hk] {k} {op} {v} : {len(l)} lignes, {d:.1f}s ; champs {list(l[0]) if l else None} ; numéros {[o.get('Brn') for o in l[:3]]}", flush=True)
            except Exception as e:
                print(f"[hk] {k} {op} {v} : {type(e).__name__} {b[:200]!r}", flush=True)
    b, h, d = voir("hk-robots", "https://data.cr.gov.hk/robots.txt"); print(f"[hk-robots] {(b or b'')[:300]!r}", flush=True)
    for q in ("business entities", "registered businesses secretary of state", "corporations", "business registry", "corporate registry"):
        b, h, d = voir("socrata", "https://api.us.socrata.com/api/catalog/v1?only=dataset&limit=40&q=" + urllib.parse.quote(q))
        for r in (json.loads(b)["results"] if b else []):
            print(f"[socrata] {r['metadata']['domain']} | {r['resource']['id']} | {r['resource']['name'][:80]} | {str(r['resource'].get('data_updated_at'))[:10]} | {len(r['resource'].get('columns_name', []))} col", flush=True)
    S = [("va", "https://cis.scc.virginia.gov/DataSales/DownloadBEDataSalesFile"), ("va-robots", "https://cis.scc.virginia.gov/robots.txt"), ("oh", "https://publicfiles.ohiosos.gov/"), ("oh2", "https://www.ohiosos.gov/businesses/business-reports/download-business-report/"),
         ("wa", "https://ccfs.sos.wa.gov/"), ("wa2", "https://www.sos.wa.gov/corporations-charities/corporations-data-extract"), ("pr", "https://rceweb.estado.pr.gov/en/search"), ("vt", "https://bizfilings.vermont.gov/online/DatabaseBrokerLogin"), ("nh", "https://quickstart.sos.nh.gov/online/BusinessInquire"),
         ("ma", "https://corp.sec.state.ma.us/corpweb/CorpSearch/CorpSearch.aspx"), ("hi", "https://hbe.ehawaii.gov/documents/search.html"), ("li", "https://www.oera.li/"), ("li2", "https://www.oera.li/robots.txt"),
         ("bj", "https://monentreprise.bj/"), ("bj2", "https://monentreprise.bj/page/annonces"), ("tg", "https://www.cfetogo.tg/"), ("tg2", "https://cfetogo.tg/annonces-legales.html"), ("ci", "https://www.cepici.gouv.ci/web/fr/annonces-legales"), ("ci2", "https://www.cepici.gouv.ci/annonces-legales"),
         ("gn", "https://synergui.apipguinee.com/fr/utilisateurs/annonces/"), ("gn2", "https://apip.gov.gn/"), ("sn", "https://creationdentreprise.sn/"), ("bf", "https://creerentreprise.me.bf/"), ("ml", "https://apimali.gov.ml/"), ("tn", "https://www.registre-entreprises.tn/"), ("cm", "https://www.mybusiness.cm/"),
         ("kg", "https://register.minjust.gov.kg/register/SearchAction.seam"), ("kg2", "https://data.gov.kg/api/3/action/package_search?q=company"), ("kg-robots", "https://register.minjust.gov.kg/robots.txt"), ("om", "https://www.business.gov.om/"), ("ps", "https://www.mne.gov.ps/"), ("pt", "https://publicacoes.mj.pt/Pesquisa.aspx"), ("pt-robots", "https://publicacoes.mj.pt/robots.txt"),
         ("vn", "https://bocaodientu.dkkd.gov.vn/egazette/Forms/Egazette/DefaultAnnouncements.aspx"), ("vn2", "https://dichvuthongtin.dkkd.gov.vn/inf/default.aspx"), ("vn-robots", "https://bocaodientu.dkkd.gov.vn/robots.txt"), ("gh", "https://orc.gov.gh/"), ("zm", "https://www.pacra.org.zm/"), ("ws", "https://www.businessregistries.gov.ws/"),
         ("sb", "https://www.solomonbusinessregistry.gov.sb/"), ("kh", "https://www.businessregistration.moc.gov.kh/"), ("qfc", "https://eservices.qfc.qa/qfcpublicregister/publicregister.aspx"), ("adgm", "https://www.adgm.com/public-registers"), ("difc", "https://www.difc.com/business/public-register"), ("lc", "https://efile.rocip.gov.lc/"),
         ("fo", "https://www.skraseting.fo/"), ("nl", "https://www.kvk.nl/robots.txt"), ("pe-ca", "https://data.princeedwardisland.ca/api/catalog/v1?q=corporat"), ("ns", "https://rjsc.novascotia.ca/"), ("tt", "https://www.legalaffairs.gov.tt/"), ("pa", "https://www.registro-publico.gob.pa/"), ("mg", "https://www.edbm.mg/"), ("ao", "https://gue.gov.ao/"), ("cv", "https://portondinosilhas.gov.cv/")]
    def une(t):
        nom, u = t
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45) as r:
                b = r.read(1500000); return f"[{nom}] {r.headers.get('Content-Type')} {r.headers.get('Content-Length')} fin={r.geturl()[:90] if r.geturl() != u else ''} ; " + (repr(b[:260]) if "robots" in u or b[:2] == b"PK" or "/api/" in u else structure(b.decode("utf-8", "replace")))
        except urllib.error.HTTPError as e:
            return f"[{nom}] HTTP {e.code}"
        except Exception as e:
            return f"[{nom}] {type(e).__name__} {str(e)[:90]}"
    with ThreadPoolExecutor(10) as ex:
        for o in ex.map(une, S):
            print(o[:1700], flush=True)


def sondes20():   # 22.12 (6h) : registres à annonces publiques et petites recherches ; robots.txt lu d'abord, puis la page et ses scripts
    from concurrent.futures import ThreadPoolExecutor
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    S = [("tg", ["https://www.cfetogo.tg/annonces-legales/les-10-dernieres-annonces.html", "https://www.cfetogo.tg/annonces-legales/les-10-dernieres-annonces.html?page=2"]), ("bj", ["https://monentreprise.bj/page/annuaire", "https://archive.monentreprise.bj/page/annonces"]), ("gn", ["https://synergui.apipguinee.com/annonces-legales"]),
         ("ci", ["https://www.cepici.gouv.ci/"]), ("zm", ["https://search.pacra.org.zm/"]), ("kh", ["https://www.businessregistration.moc.gov.kh/en/business-search", "https://newapi-businessregistration.moc.gov.kh/"]), ("ws", ["https://www.businessregistries.gov.ws/samoa-master/viewInstance/search.html"]), ("ws2", ["https://www.businessregistries.gov.ws/companies/how-to-search/"]),
         ("sb", ["https://www.solomonbusinessregistry.gov.sb/business-names/how-to-search-business-names/"]), ("fo", ["https://www.skraseting.fo/", "https://www.skraseting.fo/skrasetingar"]), ("ao", ["https://gue.gov.ao/sigue2", "https://gue.gov.ao/sigue2/empresas-constituidas"]), ("vn", ["https://bocaodientu.dkkd.gov.vn/egazette/Forms/Egazette/DefaultAnnouncements.aspx"]),
         ("adgm", ["https://newreg.adgm.com/s/search-results"]), ("hkw", ["https://www.cr.gov.hk/en/statistics/newly-registered.htm", "https://www.cr.gov.hk/en/publications/weekly.htm", "https://www.cr.gov.hk/en/home/index.htm"]), ("hkd", ["https://data.gov.hk/en-data/api/3/action/package_search?q=newly+registered+companies&rows=20", "https://data.gov.hk/en-data/api/3/action/package_search?q=organization:hk-cr&rows=30"]), ("li", ["https://oera.li/", "https://www.llv.li/robots.txt"]),
         ("vt", ["https://bizfilings.vermont.gov/online"]), ("nd", ["https://firststop.sos.nd.gov/search/business"]), ("id", ["https://sosbiz.idaho.gov/search/business"]), ("mt", ["https://biz.sosmt.gov/search/business"]), ("ne", ["https://www.nebraska.gov/sos/corp/corpsearch.cgi"]), ("im", ["https://services.gov.im/ded/services/companiesregistry/companysearch.iom"]), ("gi", ["https://www.companieshouse.gi/", "https://find.companieshouse.gi/"]),
         ("bm", ["https://www.gov.bm/online-services/search-registrar-companies", "https://www.registrarofcompanies.gov.bm/"]), ("uy", ["https://catalogodatos.gub.uy/api/3/action/package_search?q=empresas&rows=30"]), ("kz", ["https://stat.gov.kz/ru/juridical/", "https://stat.gov.kz/robots.txt"]), ("kyr", ["https://www.stat.gov.kg/"]), ("sv", ["https://www.cnr.gob.sv/"]), ("hn", ["https://www.miempresaenlinea.org/"]), ("pw", ["https://www.palaugov.pw/"]),
         ("fm", ["https://roc.doj.gov.fm/"]), ("mr", ["https://creationentreprise.mr/"]), ("ne2", ["https://mde.ne/"]), ("td", ["https://anie.td/"]), ("ga", ["https://www.gni-anpigabon.com/"]), ("dj", ["https://guichet-unique.dj/"]), ("km", ["https://anpi-comores.km/"]), ("mz", ["https://www.portaldogoverno.gov.mz/"]), ("so", ["https://ebusiness.gov.so/"]), ("sl", ["https://cac.gov.sl/"]), ("lr", ["https://lbr.gov.lr/"]), ("gm", ["https://www.moj.gov.gm/"]), ("ls", ["https://www.companies.org.ls/"]), ("sz", ["https://www.gov.sz/"]),
         ("bb", ["https://caipo.gov.bb/"]), ("gy", ["https://dcra.gov.gy/"]), ("ag", ["https://abipco.gov.ag/"]), ("dm", ["https://www.cipo.gov.dm/"]), ("ky", ["https://online.ciregistry.gov.ky/"]), ("mk", ["https://www.crm.com.mk/mk/otvoreni-podatotsi"]), ("me", ["https://data.gov.me/api/3/action/package_search?q=privredna"]), ("bt", ["https://www.moice.gov.bt/"]), ("bn", ["https://www.ocp.mofe.gov.bn/"]), ("kw", ["https://e.gov.kw/robots.txt"]), ("tn", ["https://www.registre-entreprises.tn/rne-public/"]), ("tn2", ["https://data.gov.tn/api/3/action/package_search?q=entreprises&rows=20"])]
    def une(t):
        nom, us = t; out = []; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def lire(u, n=2500000):
            time.sleep(2)
            with op.open(urllib.request.Request(u, headers=UA), timeout=50) as r:
                return r.read(n), r.headers.get("Content-Type"), r.geturl()
        hote = urllib.parse.urljoin(us[0], "/robots.txt")
        try:
            b, ct, _ = lire(hote, 20000); x = b.decode("utf-8", "replace")
            out.append(f"[{nom}] robots : {re.sub(r'\s+', ' ', x)[:260]!r}" if "html" not in (ct or "") else f"[{nom}] robots : aucun")
        except urllib.error.HTTPError as e:
            out.append(f"[{nom}] robots : HTTP {e.code}")
        except Exception as e:
            out.append(f"[{nom}] {type(e).__name__} {str(e)[:110]}"); return out
        for u in us:
            try:
                b, ct, fin = lire(u)
            except urllib.error.HTTPError as e:
                out.append(f"[{nom}] {u} HTTP {e.code} vers {str(e.headers.get('Location'))[:100]}"); continue
            except Exception as e:
                out.append(f"[{nom}] {u} {type(e).__name__} {str(e)[:90]}"); continue
            x = b.decode("utf-8", "replace")
            if "/api/3/" in u:
                try:
                    j = json.loads(x)["result"]; out.append(f"[{nom}] {j['count']} jeux : " + " ; ".join(f"{r['title'][:60]} {[(q.get('format'), (q.get('url') or '')[:120]) for q in r['resources'][:2]]}" for r in j["results"][:14]))
                except Exception as e:
                    out.append(f"[{nom}] {u} {x[:200]!r}")
                continue
            lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)
            out.append(f"[{nom}] {fin[:100]} ; {structure(x)} ; en-têtes {[txt(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:12]} ; ligne masquée {masque(txt(lg[2]))[:160] if len(lg) > 2 else ''}")
            api = set()
            for sc in [q for q in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if not re.search(r"google|jquery|bootstrap|polyfill|wp-|cdn|fontawesome", q, re.I)][:6]:
                try:
                    y = lire(urllib.parse.urljoin(fin, sc), 5000000)[0].decode("utf-8", "replace")
                except Exception:
                    continue
                api |= set(q[:110] for q in re.findall(r'["\'`]((?:https?://[a-zA-Z0-9.-]+)?/?[a-zA-Z0-9_/-]*(?:api|search|annonce|entrepri|compan|business)[a-zA-Z0-9_/${}.?=&:-]*/[a-zA-Z0-9_/${}.?=&:-]*)["\'`]', y))
                if "captcha" in y.lower():
                    api.add("(captcha dans un script)")
            if api:
                out.append(f"[{nom}] scripts : {sorted(api)[:45]}")
        return out
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(une, S):
            for l in o:
                print(l[:2300], flush=True)


def sondes21():   # 22.12 (7h) : Zambie, Togo, Bénin, Guinée, Hong Kong (listes hebdomadaires), Idaho, Brunei, Barbade : forme des réponses, texte masqué
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    def forme(j, p=0):   # structure d'un JSON : clés et valeurs masquées
        if isinstance(j, dict):
            return {k: forme(v, p + 1) for k, v in list(j.items())[:40]}
        if isinstance(j, list):
            return [len(j)] + [forme(v, p + 1) for v in j[:1]]
        return masque(str(j))[:40] if isinstance(j, str) else (type(j).__name__ if j is not None else None)
    Z = "https://search.pacra.org.zm"
    b, h, d = voir("zm", Z + "/"); x = (b or b"").decode("utf-8", "replace")
    print(f"[zm] page {txt(x)[:500]!r}", flush=True)
    for m in re.findall(r"(?s)<script[^>]*>(.*?)</script>", x):
        print(f"[zm] js {re.sub(r'\s+', ' ', m)[:600]}", flush=True)
    for s in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x):
        b2, _, _ = voir("zm-js", urllib.parse.urljoin(Z, s))
        y = (b2 or b"").decode("utf-8", "replace")
        for i in [m.start() for m in re.finditer("registrysearch", y)][:2]:
            print(f"[zm] {s[-40:]} : {y[max(0, i - 700):i + 500]!r}", flush=True)
    for q in ("AB", "ZAMBEEF", "12012"):
        b, h, d = voir("zm-api", f"{Z}/api/v1/Search/registrysearch?Searchtext={q}", pause=4.0)
        if b:
            try:
                j = json.loads(b); print(f"[zm] « {q} » {d:.1f}s {len(b)} o ; {str(forme(j))[:900]}", flush=True)
            except Exception:
                print(f"[zm] {q} {b[:300]!r}", flush=True)
    for n in (16878, 9000, 5, 1):
        b, h, d = voir("tg", f"https://www.cfetogo.tg/annonces-legales/details-annonce-{n}.html")
        if b:
            x = b.decode("utf-8", "replace"); i = x.find("<h1"); t = txt(re.sub(r"(?s)<(script|style).*?</\1>", "", x[i:]))
            print(f"[tg] {n} {d:.1f}s : étiquettes {re.findall(r'([A-ZÉ][A-Za-zéèêàç’\' ().]{2,40}) ?:', t)[:25]} ; {masque(t)[:900]}", flush=True)
    b, h, d = voir("tg-p", "https://www.cfetogo.tg/annonces-legales/les-10-dernieres-annonces.html?page=1700")
    if b:
        x = b.decode("utf-8", "replace"); print(f"[tg] page 1700 : {sorted(set(re.findall(r'details-annonce-([0-9]+)', x)), key=int)[:3]}", flush=True)
    b, h, d = voir("tg-p1", "https://www.cfetogo.tg/annonces-legales/les-10-dernieres-annonces.html")
    x = (b or b"").decode("utf-8", "replace"); i = x.find("details-annonce-"); print(f"[tg] liste : {masque(re.sub(r'\s+', ' ', x[max(0, i - 900):i + 900]))}", flush=True)
    b, h, d = voir("bj-robots", "https://archive.monentreprise.bj/robots.txt"); print(f"[bj] robots {(b or b'')[:300]!r}", flush=True)
    for q in ("", "?Company_page=2000", "?startDate=2021-03-02&endDate=2021-03-02", "?startDate=02/03/2021&endDate=02/03/2021"):
        b, h, d = voir("bj", "https://archive.monentreprise.bj/page/annonces" + q)
        if b:
            x = b.decode("utf-8", "replace"); pg = [int(v) for v in re.findall(r"Company_page=(\d+)", x)]
            print(f"[bj] {q or '-'} {d:.1f}s {len(x)} car. ; pages max {max(pg or [0])} ; résumé {re.findall(r'(?i)(?:résultat|affich|total)[^<]{0,80}', x)[:3]} ; date {re.findall(r'<input[^>]*startDate[^>]*>', x)[:1]}", flush=True)
            if not q:
                i = x.find("Capital"); print(f"[bj] un bloc : {masque(re.sub(r'\s+', ' ', x[max(0, i - 2500):i + 1800]))}", flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); G = "https://synergui.apipguinee.com/annonces-legales"
    try:
        x = op.open(urllib.request.Request(G, headers=UA), timeout=60).read().decode("utf-8", "replace"); tk = re.search(r'recherche_annonce_legale\[_token\]"[^>]*value="([^"]*)"', x)
        lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); print(f"[gn] {len(lg)} lignes ; dates {[txt(c) for c in re.findall(r'(?s)<td[^>]*>(.*?)</td>', lg[1])][3:4]} ; formulaire {re.findall(r'<input[^>]*date[^>]*>', x)[:2]} ; formes {re.findall(r'<option[^>]*>([^<]*)', x)[:14]}", flush=True)
        for du, au in (("2023-03-01", "2023-03-31"), ("2016-01-01", "2016-12-31"), ("2012-01-01", "2026-12-31")):
            time.sleep(3); q = {f"recherche_annonce_legale[{k}]": v for k, v in dict(dateDebut=du, dateFin=au, numeroRCCM="", formeJuridique="", sigle="", denomination="", _token=tk.group(1) if tk else "").items()}
            y = op.open(urllib.request.Request(G, data=urllib.parse.urlencode(q).encode(), headers=UA), timeout=120).read().decode("utf-8", "replace")
            print(f"[gn] {du} {au} : {y.count('<tr') - 1} lignes ; pages {sorted(set(re.findall(r'page=(\d+)', y)))[:8]} ; {len(y)} car.", flush=True)
    except Exception as e:
        print(f"[gn] {type(e).__name__} {str(e)[:120]}", flush=True)
    b, h, d = voir("gn1", "https://synergui.apipguinee.com/visualiser-annonce-legale/28686")
    if b:
        print(f"[gn] fiche {h.get('Content-Type')} {len(b)} o", flush=True)
    for y in ("RNC063/RNC063L_20241230.csv", "RNC063/RNC063L_20261214.csv", "RNC063/RNC063L_20261221.csv", "RNC063/wk_new&changednamecoys_20170102.xls"):
        b, h, d = voir("hk", "https://www.cr.gov.hk/docs/wrpt/" + y)
        if b:
            t = b.decode("utf-8-sig" if b[:3] == b"\xef\xbb\xbf" else "utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "big5hkscs", "replace") if y.endswith("csv") else ""
            print(f"[hk] {y} {len(b)} o ; {t.count(chr(10))} lignes ; en-tête {t.splitlines()[:8] and [l[:160] if i < 4 else masque(l)[:120] for i, l in enumerate(t.splitlines()[:8])]}", flush=True)
    b, h, d = voir("id", "https://sosbiz.idaho.gov/api/Records/businesssearch", data=json.dumps({"SEARCH_VALUE": "AB", "STARTS_WITH_YN": True, "ACTIVE_ONLY_YN": False}).encode(), h={"Content-Type": "application/json", "Accept": "application/json"})
    if b:
        print(f"[id] {d:.1f}s {len(b)} o ; {str(forme(json.loads(b)))[:900]}", flush=True)
    for nom, base in (("bn", "https://www.ocp.mofe.gov.bn/"), ("bb", "https://www.businessbarbados.gov.bb/"), ("ky", "https://online.ciregistry.gov.ky/")):
        b, h, d = voir(nom, base); x = (b or b"").decode("utf-8", "replace")
        for s in [s for s in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if "google" not in s][:6]:
            b2, _, _ = voir(nom + "-js", urllib.parse.urljoin(base, s)); y = (b2 or b"").decode("utf-8", "replace")
            print(f"[{nom}] {s[-50:]} {len(y)} car. captcha={'captcha' in y.lower()} ; {[y[max(0, m.start() - 200):m.start() + 300] for m in re.finditer('entity_search|/search', y)][:2]}", flush=True)


def sondes22():   # 22.12 (7h) : Zambie (vraie adresse de l'API), Idaho (limite), Hong Kong (durée), Guinée (filtres), ADGM (plan du site), Brunei, Cambodge, Barbade
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    def forme(j):
        if isinstance(j, dict):
            return {k: forme(v) for k, v in list(j.items())[:40]}
        if isinstance(j, list):
            return [len(j)] + [forme(v) for v in j[:1]]
        return masque(str(j))[:40] if isinstance(j, str) else (type(j).__name__ if j is not None else None)
    b, _, _ = voir("zm-js", "https://search.pacra.org.zm/"); x = (b or b"").decode("utf-8", "replace")
    for s in [s for s in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if "_app-" in s]:
        y = (voir("zm-js", urllib.parse.urljoin("https://search.pacra.org.zm", s))[0] or b"").decode("utf-8", "replace")
        for m in list(re.finditer(r"[,;{ ]a=\{[^{}]{0,400}\}", y))[:4]:
            print(f"[zm] en-têtes du site : noms seulement {re.findall(r'[\"\']?([A-Za-z-]{3,30})[\"\']?:', m.group(0))}", flush=True)
    X = "https://xatu.pacra.org.zm:8344"
    b, h, d = voir("zm-robots", X + "/robots.txt"); print(f"[zm] robots api {(b or b'')[:200]!r}", flush=True)
    for q in ("ABAC", "TRADING", "1201"):
        b, h, d = voir("zm-api", f"{X}/api/v1/Search/registrysearch?Searchtext={q}&SortyBy=entity%20name&Direction=ASC", pause=5.0)
        if b:
            try:
                j = json.loads(b); print(f"[zm] « {q} » {d:.1f}s {len(b)} o ; {str(forme(j))[:900]}", flush=True)
            except Exception:
                print(f"[zm] {q} {b[:300]!r}", flush=True)
    for q in ("AB", "A", "LLC", "ZZ"):
        b, h, d = voir("id", "https://sosbiz.idaho.gov/api/Records/businesssearch", data=json.dumps({"SEARCH_VALUE": q, "STARTS_WITH_YN": True, "ACTIVE_ONLY_YN": False}).encode(), h={"Content-Type": "application/json", "Accept": "application/json"})
        if b:
            j = json.loads(b); r = j.get("rows") or {}; o = next(iter(r.values()), {})
            print(f"[id] « {q} » {d:.1f}s {len(b)} o ; {len(r)} lignes ; autres clés {[(k, str(v)[:80]) for k, v in j.items() if k not in ('rows', 'template')]} ; statuts {pd.Series([v.get('STATUS') for v in r.values()]).value_counts().head(8).to_dict()} ; titre masqué {[masque(t)[:80] for t in (o.get('TITLE') or [])]}", flush=True)
    B = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/json/{}/search?query%5B0%5D%5Bkey1%5D=Comp_name&query%5B0%5D%5Bkey2%5D=begins_with&query%5B0%5D%5Bkey3%5D={}"
    for t, k in (("local", "ABA"), ("local", "ABAC"), ("local", "HONG KONG AB"), ("local", "QXJ"), ("local", "a"), ("local", "SWISS "), ("local", "深圳"), ("foreign", "SWISS"), ("local", "CHINA NATIONAL"), ("local", "LUCKY")):
        b, h, d = voir("hk", B.format(t, urllib.parse.quote(k)), pause=1.0)
        if b is not None:
            try:
                l = json.loads(b); print(f"[hk] {t} « {k} » : {len(l)} lignes {d:.1f}s ; types {pd.Series([o.get('Company_Type') for o in l]).value_counts().head(4).to_dict()} ; sans nom anglais {sum(1 for o in l if not o.get('English_Company_Name'))} ; nom anglais commence par la recherche {sum(1 for o in l if str(o.get('English_Company_Name')).upper().startswith(k.upper()))} ; limites {({a: c for a, c in h.items() if 'limit' in a.lower()})}", flush=True)
            except Exception as e:
                print(f"[hk] {k} {type(e).__name__} {b[:150]!r}", flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); G = "https://synergui.apipguinee.com/annonces-legales"
    try:
        for f in ({"numeroRCCM": "GN.TCC.2023.B"}, {"numeroRCCM": "GN.TCC.2023.B.00001"}, {"denomination": "AB"}, {"dateDebut": "2023-01-01"}, {"dateDebut": "2023-03-01", "dateFin": "2026-12-31"}, {"dateFin": "2020-12-31"}):
            x = op.open(urllib.request.Request(G, headers=UA), timeout=60).read().decode("utf-8", "replace"); tk = re.search(r'recherche_annonce_legale\[_token\]"[^>]*value="([^"]*)"', x); time.sleep(3)
            q = dict(dateDebut="", dateFin="", numeroRCCM="", formeJuridique="", sigle="", denomination="", _token=tk.group(1) if tk else ""); q.update(f)
            y = op.open(urllib.request.Request(G, data=urllib.parse.urlencode({f"recherche_annonce_legale[{k}]": v for k, v in q.items()}).encode(), headers=UA), timeout=120).read().decode("utf-8", "replace"); time.sleep(3)
            lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); dts = [txt(c) for l in lg for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)[3:4]]; ids = [int(v) for v in re.findall(r"visualiser-annonce-legale/(\d+)", y)]
            print(f"[gn] {f} : {len(lg) - 1} lignes ; dates {dts[:1]} à {dts[-1:]} ; numéros {min(ids or [0])} à {max(ids or [0])}", flush=True)
    except Exception as e:
        print(f"[gn] {type(e).__name__} {str(e)[:120]}", flush=True)
    b, h, d = voir("adgm", "https://newreg.adgm.com/s/sitemap.xml")
    if b:
        l = re.findall(r"<loc>([^<]+)", b.decode()); print(f"[adgm] plan : {len(l)} adresses {l[:12]}", flush=True)
        for u in l[:3]:
            b, _, _ = voir("adgm2", u); m = re.findall(r"<loc>([^<]+)", (b or b"").decode("utf-8", "replace")); print(f"[adgm] {u[-60:]} : {len(m)} adresses, motif {sorted(set(re.sub(r'[^/]+$', '…', q) for q in m))[:5]}", flush=True)
    for q in ({"search_text": "ABC"}, {"entity_name": "ABC"}, {}):
        b, h, d = voir("bn", "https://www.ocp.mofe.gov.bn/public/api/entities/entity_search", data=json.dumps(q).encode(), h={"Content-Type": "application/json", "Accept": "application/json"})
        if b:
            print(f"[bn] {q} {d:.1f}s {b[:60]!r} {str(forme(json.loads(b)))[:500] if b[:1] in b'{[' else ''}", flush=True)
    b, h, d = voir("bn", "https://www.ocp.mofe.gov.bn/"); 
    for nom, u in (("kh", "https://www.businessregistration.moc.gov.kh/en"), ("bb", "https://www.businessbarbados.gov.bb/"), ("so", "https://ebusiness.gov.so/verify/search?q=trading")):
        b, h, d = voir(nom, u); x = (b or b"").decode("utf-8", "replace"); print(f"[{nom}] {txt(re.sub(r'(?s)<(script|style).*?</\1>', '', x))[:200] if nom != 'so' else masque(txt(re.sub(r'(?s)<(script|style).*?</\1>', '', x)))[:500]!r} ; liens {sorted(set(re.findall(r'href=\"([^\"#]{3,90})\"', x)))[:30]}", flush=True)
        api = set()
        for s in [s for s in re.findall(r'(?:src|href)=["\']?([^ >"\']+\.js[^ >"\']*)', x) if "google" not in s][:16]:
            y = (voir(nom + "-js", urllib.parse.urljoin(u, s), pause=1.0)[0] or b"").decode("utf-8", "replace")
            api |= set(re.findall(r'["\'`](https?://[^"\'`\s]{6,90})["\'`]', y)) | set(re.findall(r'["\'`](/[a-zA-Z0-9_/-]*(?:search|compan|entit)[a-zA-Z0-9_/?=${}.-]*)["\'`]', y))
        print(f"[{nom}] scripts {sorted(a for a in api if not re.search('w3.org|react|nextjs|mui', a))[:30]}", flush=True)


def sondes23():   # 22.12 (7h30) : Zambie (recherche par numéro), Guinée (fenêtres de dates), Somalie (pages), Hong Kong (listes hebdomadaires : adresses et volume)
    import http.cookiejar, datetime
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    X = "https://xatu.pacra.org.zm:8344/api/v1/Search/registrysearch?SortyBy=entity%20name&Direction={}&Searchtext={}"
    def zm(q, sens="ASC"):
        b, h, d = voir("zm", X.format(sens, urllib.parse.quote(q)), pause=3.0)
        return json.loads(b) if b else []
    n = {}
    for q in ("AGRO", "MINING", "FARMS", "HOLDINGS", "LUSAKA", "BANK"):
        for o in zm(q) + zm(q, "DESC"):
            n[o["entityNumber"] or ""] = o
    n.pop("", None); nums = sorted(n); print(f"[zm] {len(nums)} entités lues ; débuts de numéro (5 chiffres) {pd.Series([v[:5] for v in nums]).value_counts().sort_index().to_dict()} ; longueurs {pd.Series([len(v) for v in nums]).value_counts().to_dict()} ; statuts {pd.Series([o['entityStatus'] for o in n.values()]).value_counts().to_dict()} ; types {pd.Series([o['companyType'] for o in n.values()]).value_counts().head(12).to_dict()}", flush=True)
    a = [v for v in nums if n[v]["entityTypeId"] is not None and v[:3] == "120"][-1:] or nums[-1:]
    for v in a:
        for k in (len(v), len(v) - 1, len(v) - 2, len(v) - 3, 7, 5):
            l = zm(v[:k]); print(f"[zm] numéro de {len(v)} chiffres, début de {k} : {len(l)} réponses, dont {sum(1 for o in l if (o['entityNumber'] or '').startswith(v[:k]))} par numéro ; année {n[v]['registrationDate'][-4:]}, début {v[:5]}", flush=True)
    for q in ("AAA", "ABAC", "BACU", "A B C", "MINING LIMITED", "NING"):
        l = zm(q); print(f"[zm] « {q} » : {len(l)} ; commence par {sum(1 for o in l if (o['entityName'] or '').upper().startswith(q))}, contient {sum(1 for o in l if q in (o['entityName'] or '').upper())}", flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); G = "https://synergui.apipguinee.com/annonces-legales"
    try:
        x = op.open(urllib.request.Request(G, headers=UA), timeout=60).read().decode("utf-8", "replace"); tk = re.search(r'recherche_annonce_legale\[_token\]"[^>]*value="([^"]*)"', x)
        for du, au, f in (("2026-12-01", "2026-12-31", ""), ("2026-12-10", "2026-12-10", ""), ("2026-12-10", "2026-12-11", ""), ("2026-06-01", "2026-06-08", ""), ("2025-06-01", "2025-06-08", ""), ("2024-06-01", "2024-06-30", ""), ("2023-06-01", "2023-12-30", ""), ("2022-01-01", "2022-12-30", "")):
            time.sleep(3); q = dict(dateDebut=du, dateFin=au, numeroRCCM="", formeJuridique=f, sigle="", denomination="", _token=tk.group(1) if tk else "")
            y = op.open(urllib.request.Request(G, data=urllib.parse.urlencode({f"recherche_annonce_legale[{k}]": v for k, v in q.items()}).encode(), headers=UA), timeout=120).read().decode("utf-8", "replace")
            lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); dts = [txt(c) for l in lg for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)[3:4]]; ids = [int(v) for v in re.findall(r"visualiser-annonce-legale/(\d+)", y)]
            print(f"[gn] {du} {au} : {len(lg) - 1} lignes ; dates {dts[:1]} à {dts[-1:]} ; numéros {min(ids or [0])} à {max(ids or [0])}", flush=True)
        print(f"[gn] formes {re.findall(r'<option[^>]*value=.([^\"\' >]+)[^>]*>([^<]*)', x)}", flush=True)
    except Exception as e:
        print(f"[gn] {type(e).__name__} {str(e)[:120]}", flush=True)
    b, h, d = voir("so-robots", "https://ebusiness.gov.so/robots.txt"); print(f"[so] robots {(b or b'')[-700:]!r}", flush=True)
    for u in ("https://ebusiness.gov.so/verify/search?q=trading", "https://ebusiness.gov.so/verify/search?q=trading&page=2", "https://ebusiness.gov.so/verify/search?q=a", "https://ebusiness.gov.so/verify/search?q=", "https://ebusiness.gov.so/sitemap.xml"):
        b, h, d = voir("so", u, pause=4.0); x = (b or b"").decode("utf-8", "replace")
        if b:
            t = txt(re.sub(r"(?s)<(script|style).*?</\1>", "", x)); print(f"[so] {u[-25:]} {d:.1f}s {len(x)} car. ; {len(set(re.findall(r'/businesses/(\d+)', x)))} fiches ; pages {sorted(set(re.findall(r'page=(\d+)', x)), key=int)[-3:]} ; {re.findall(r'(?i)(?:showing|found|results?)[^.]{0,60}', t)[:2]}", flush=True)
    vus = {}
    for u in ("https://data.gov.hk/en-data/api/3/action/package_search?q=newly+incorporated&rows=30", "https://data.gov.hk/en-data/api/3/action/package_search?q=RNC063&rows=30", "https://data.gov.hk/en-data/api/3/action/package_search?q=list+of+newly+incorporated+registered+companies&rows=30"):
        b, h, d = voir("hkl", u)
        for r in (json.loads(b)["result"]["results"] if b else []):
            for q in r["resources"]:
                if "wrpt" in (q.get("url") or ""):
                    vus[q["url"]] = 1
    l = sorted(vus); ds = sorted(set(re.findall(r"_(\d{8})\.", " ".join(l)))); print(f"[hk] {len(l)} fichiers, {len(ds)} semaines de {ds[:1]} à {ds[-3:]} ; par format {pd.Series([u.rsplit('.', 1)[-1] for u in l]).value_counts().to_dict()} ; par année {pd.Series([v[:4] for v in ds]).value_counts().sort_index().to_dict()}", flush=True)


def sondes24():   # 22.12 : Zambie, conditions d'usage du site de recherche et règles de la recherche (comptes seulement)
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c))).strip()
    Z = "https://search.pacra.org.zm"; x = (voir("zm", Z + "/")[0] or b"").decode("utf-8", "replace"); l = set()
    print(f"[zm] liens de la page {re.findall(r'href=.([^ >\"]+)', x)[:30]}", flush=True)
    for s in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x):
        y = (voir("zm-js", urllib.parse.urljoin(Z, s), pause=1.0)[0] or b"").decode("utf-8", "replace")
        l |= set(re.findall(r'"(https?://[a-z.]*pacra[^"\s]{0,120})"', y)) | set(re.findall(r'href:"([^"]{2,120})"', y))
        for m in list(re.finditer(r"Terms and Conditions", y))[:2]:
            print(f"[zm] mention : {y[max(0, m.start() - 250):m.start() + 60]!r}", flush=True)
    print(f"[zm] adresses {sorted(l)}", flush=True)
    for u in [u for u in sorted(l) if re.search("term|condition", u, re.I)][:3]:
        b, h, d = voir("zm-cond", urllib.parse.urljoin(Z, u)); print(f"[zm] conditions {u} : {txt((b or b'').decode('utf-8', 'replace'))[:5000]}", flush=True)
    X = "https://xatu.pacra.org.zm:8344/api/v1/Search/registrysearch?SortyBy=entity%20name&Direction=ASC&Searchtext="
    for q in ("AB", "ZU", "Z", "MINING COPPER", "COPPER MINING", "MINING XQZW", "COPPER", "MULENGA TRADING"):
        b, h, d = voir("zm", X + urllib.parse.quote(q), pause=3.0); j = json.loads(b) if b else []
        m = q.split(); print(f"[zm] « {q} » : {len(j)} en {d:.1f}s ; tous les mots {sum(1 for o in j if all(re.search(r'\b' + w, (o['entityName'] or '').upper()) for w in m))} ; numéros distincts {len({o['entityID'] for o in j})}", flush=True)


def avec_gleif(cc, d):
    """Ajoute le LEI aux sociétés de même nom, puis les entités GLEIF du pays absentes de la récolte (aucune société du socle ne disparaît)."""
    r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet")
    g = g[g["Entity.LegalAddress.Country"].fillna("").str.lower().eq(cc)].copy()
    cle = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    g["cle"] = cle(g["Entity.LegalName"]); g = g[g["cle"].ne("")].drop_duplicates("cle"); k = cle(d["nom"]); d = d.copy()
    d["lei"] = k.map(g.set_index("cle")["LEI"]).where(~k.duplicated(keep=False)); n = g[~g["cle"].isin(set(k))]
    a = pd.DataFrame({"pays": cc, "id": cc + ":" + n["LEI"], "numero": n["LEI"], "nom": n["Entity.LegalName"], "lei": n["LEI"], "code_postal": n["Entity.LegalAddress.PostalCode"], "ville": n["Entity.LegalAddress.City"],
                      "numero_registre": n["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"], "statut": n["Entity.EntityStatus"].map({"ACTIVE": "actif", "INACTIVE": "radie"}).fillna("autre"), "source": "GLEIF, Golden Copy (identifiants LEI)", "licence": "CC0 1.0",
                      "forme_brute": n["Entity.LegalForm.EntityLegalFormCode"].where(~n["Entity.LegalForm.EntityLegalFormCode"].isin(["8888", "9999"]))})   # 23.12 : la forme (code ELF) était perdue
    print(f"[{cc}] GLEIF : {len(g)} entités, {int(d['lei'].notna().sum())} reliées par le nom, {len(a)} ajoutées", flush=True)
    return pd.concat([d, a], ignore_index=True)


def togo():   # 22.12 : CFE Togo, annonces légales de création (robots.txt : tout permis). Seulement la dénomination, la forme, le siège et la date : jamais les personnes.
    import html as H
    B = "https://www.cfetogo.tg/annonces-legales/"
    def page(u):
        for essai in range(4):
            L.attendre()
            try:
                return get(u, 60).decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                if e.code == 404:
                    return ""
                time.sleep(15 * (essai + 1))
            except Exception:
                time.sleep(15 * (essai + 1))
        return None
    L = Lente("tg", [], 1.1)
    der = max(int(v) for v in re.findall(r"details-annonce-(\d+)", page(B + "les-10-dernieres-annonces.html") or "0") or [0])
    if der < 15000:
        L.stop("liste des annonces illisible")
    if not L.e.get("fin"):
        L.e["fin"] = der; L.e["file"] = list(range(der, 0, -1)); L.e["ratees"] = 0
    plat = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).replace("’", "'").strip()
    while L.tour():
        n = L.e["file"][0]; x = page(f"{B}details-annonce-{n}.html")
        if x is None:
            L.e["ratees"] += 1
            if L.e["ratees"] > 200:
                L.stop("trop de pages illisibles")
        elif x:
            i = max(0, x.find("<h1")); t = plat(re.sub(r"(?s)<(script|style).*?</\1>", "", x[i:]))
            nom = re.search(r"(?i:d[ée]nomination(?: sociale)?)\s*:?\s*[«\"“]?\s*(.{2,140}?)\s*[»\"”]?\s*(?=\b(?:SIGLE|FORME|OBJET|CAPITAL|SI[ÈEè]GE|DUR[ÉEé]E|G[ÉEé]RAN|NOM COMMERCIAL|ENSEIGNE)\b|[»”]|\. )", t)
            nom = nom or re.search(r"[Ss]oci[ée]t[ée]\s*:\s*[«\"“]\s*(.{2,120}?)\s*[»\"”]", t)
            siege = re.search(r"(?i:si[èe]ge(?:\s+social)?)\s*:?\s*(?:(?i:si[èe]ge\s+social)\s*:?\s*)?([A-ZÉÈa-zéèêôï' -]{2,30}?)\s*(?:,|\(|\.|:|/| - |\d)", t)
            forme = re.search(r"\b(SARL ?U|SARLU|SARL|S\.A\.R\.L\.? ?U?|SASU|SAS|SA|GIE|SCI|SCP|SNC|SCS|Soci[ée]t[ée] [àa] [Rr]esponsabilit[ée] [Ll]imit[ée]e(?: [Uu]nipersonnelle)?|Soci[ée]t[ée] par [Aa]ctions [Ss]implifi[ée]e|Soci[ée]t[ée] [Aa]nonyme|[Gg]roupement d'[Ii]nt[ée]r[êe]t)\b", t)
            date = re.search(r"\b(\d\d)/(\d\d)/(20\d\d)\b", t); rc = re.search(r"\bTG-?[A-Z]{3}-?[A-Z0-9 -]{6,24}\d", t)
            L.e["vus"][str(n)] = [nom.group(1).strip(" .,;:-«»\"") if nom else None, forme.group(1) if forme else None, siege.group(1).strip() if siege else None, f"{date.group(3)}-{date.group(2)}-{date.group(1)}" if date else None, rc.group(0).strip() if rc else None]
        L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "forme_brute", "ville", "date_debut", "numero_registre"]); tot = len(d); d = d[d["nom"].notna()]
    print(f"[tg] {tot} annonces lues, {len(d)} avec une dénomination ; formes {d['forme_brute'].value_counts().head(12).to_dict()} ; sièges {d['ville'].value_counts().head(8).to_dict()} ; dates {int(d['date_debut'].notna().sum())} ; RCCM {int(d['numero_registre'].notna().sum())}", flush=True)
    cle = d["nom"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True); d = d[~cle.duplicated()]   # une société par dénomination (créations, modifications, transferts) : la plus récente d'abord
    if len(d) < 9000:
        L.stop(f"{len(d)} sociétés seulement, récolte jugée incomplète")
    d["ville"] = togo_ville(d)
    d["statut"] = "autre"; d["pays"] = "tg"; d["id"] = "tg:" + d["numero"]; d["source"] = "CFE Togo, annonces légales (cfetogo.tg)"; d["licence"] = "annonces légales publiques"
    ecrire("tg", avec_gleif("tg", d), {"note": "sociétés ayant publié une annonce légale au CFE ; statut actuel non fourni ; entreprises individuelles absentes", "derniere_annonce": L.e["fin"]}); L.fini()


def hong_kong():
    """22.12 : Companies Registry, données ouvertes (data.gov.hk : réutilisation permise, même commerciale, avec mention de la source).
    1) listes hebdomadaires des sociétés créées depuis 2017 (noms, dates) ; 2) API « sociétés locales en vie », 100 réponses par recherche, par début de nom.
    Avancement dans R2 (_state/europe/hk-avance/) ; la base est réécrite à chaque passage : société vue dans l'API = active, sinon statut inconnu."""
    import threading, collections, unicodedata
    from concurrent.futures import ThreadPoolExecutor, as_completed
    from botocore.exceptions import ClientError
    t0, S3, P = time.time(), r2(), "_state/europe/hk-avance/"
    def lire(nom):
        try:
            S3.download_file("openfirm-site", P + nom, "/tmp/" + nom); return pd.read_parquet("/tmp/" + nom)
        except ClientError as e:
            if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
                return None
            raise
    def poser(nom, d):
        d.to_parquet("/tmp/" + nom, index=False, compression="zstd"); S3.upload_file("/tmp/" + nom, "openfirm-site", P + nom)
    # 1. listes hebdomadaires
    lst = lire("listes2.parquet"); faites = set(lst["semaine"]) if lst is not None else set(); urls = {}
    for q in ("newly+incorporated", "RNC063", "list+of+newly+incorporated+registered+companies"):
        b, _, _ = voir("hk", f"https://data.gov.hk/en-data/api/3/action/package_search?q={q}&rows=30")
        for r in (json.loads(b)["result"]["results"] if b else []):
            for x in r["resources"]:
                m = re.search(r"wrpt/RNC063/(.*)_(20\d{6})\.(csv|xls)$", x.get("url") or "")   # RNC063L : sociétés locales ; RNC063F : sociétés étrangères inscrites
                k = m and m.group(2) + ("F" if m.group(1).endswith("F") else "")
                if m and (m.group(3) == "csv" or k not in urls):
                    urls[k] = x["url"]
    blocs, mal = [lst] if lst is not None else [], 0
    for s in sorted(set(urls) - faites):
        b, _, _ = voir("hk-liste", urls[s].replace("http://", "https://"), pause=1.5, taille=30000000)
        try:
            if urls[s].endswith("csv"):
                d = pd.read_csv(io.StringIO(b.decode("utf-16" if b[:2] in (b"\xff\xfe", b"\xfe\xff") else "utf-8-sig", "replace")), dtype=str, header=None, on_bad_lines="skip", names=range(9))
            else:
                d = pd.concat(pd.read_excel(io.BytesIO(b), dtype=str, header=None, sheet_name=None).values(), ignore_index=True)
            i = next(k for k in range(min(30, len(d))) if any(re.search(r"^seq|sequence", str(v).lower().strip()) for v in d.iloc[k])); e = [str(v).lower() for v in d.iloc[i]]; d = d.iloc[i + 1:]
            c = lambda *m: next((k for k, v in enumerate(e) if any(w in v for w in m)), None)
            g = lambda k: d.iloc[:, k].fillna("").str.strip() if k is not None else ""
            o = pd.DataFrame({"semaine": s, "en": g(c("english", "current corporate name")), "zh": g(c("chinese", "approved name")), "num": g(c("number")), "date": g(c("date of incorporation", "date of registration", "incorporation"))}, index=d.index)
            blocs.append(o[(o["en"] + o["zh"]).ne("")])
        except Exception as x:
            mal += 1; print(f"[hk] liste {s} : {type(x).__name__} {str(x)[:80]}", flush=True)
    lst = pd.concat(blocs, ignore_index=True)
    if len(set(urls) - faites) > mal:
        poser("listes2.parquet", lst)
    print(f"[hk] listes hebdomadaires : {lst['semaine'].nunique()} semaines ({mal} illisibles), {len(lst)} lignes ; numéros {lst['num'].str.len().value_counts().head(5).to_dict()} ; sans nom anglais {int(lst['en'].eq('').sum())}", flush=True)
    # 2. API par début de nom, les débuts les plus fréquents d'abord
    norme = lambda n: re.sub(r"\s+", " ", unicodedata.normalize("NFKC", n)).strip().upper()
    ref = sorted({norme(a or b) for a, b in zip(lst["en"], lst["zh"])} - {""})
    import bisect
    def compte(p):
        return bisect.bisect_left(ref, p + "\U0010ffff") - bisect.bisect_left(ref, p)
    base = "ABCDEFGHIJKLMNOPQRSTUVWXYZ0123456789"
    if not lire_etat(S3, P):
        rac = collections.Counter(n[0] for n in ref); file = [c for c, _ in rac.most_common()] + [c for c in base if c not in rac]
        etat = {"debut": time.strftime("%Y-%m-%d"), "file": file, "rares": [], "req": 0, "pleines": 0}
    else:
        etat = lire_etat(S3, P)
    v0 = lire("vus.parquet"); vus = {r[0]: r[1:] for r in v0.itertuples(index=False, name=None)} if v0 is not None else {}
    print(f"[hk] cycle du {etat['debut']} : {len(etat['file'])} recherches à faire, {len(etat['rares'])} rares, {len(vus)} sociétés en vie déjà lues, {len(ref)} noms de référence", flush=True)
    # estimation du nombre de recherches, avec les vrais noms
    if etat["req"] == 0:
        n, f = 0, list(etat["file"])
        while f:
            p = f.pop(); n += 1
            if compte(p) >= 100:
                f += enfants_hk(p, ref, bisect)
        print(f"[hk] estimation : {n} recherches utiles pour les seuls noms de référence", flush=True)
    U = "https://data.cr.gov.hk/cr/api/api/v1/api_builder/json/local/search?query%5B0%5D%5Bkey1%5D=Comp_name&query%5B0%5D%5Bkey2%5D=begins_with&query%5B0%5D%5Bkey3%5D="
    verrou, dernier, arret = threading.Lock(), [0.0], []
    def une(p):   # au plus une demande lancée toutes les 1,2 s, trois en cours à la fois
        for essai in range(4):
            if arret:
                return p, None, 0
            with verrou:
                time.sleep(max(0, 1.2 - (time.time() - dernier[0]))); dernier[0] = time.time()
            t = time.time()
            try:
                with urllib.request.urlopen(urllib.request.Request(U + urllib.parse.quote(p), headers=UA), timeout=120) as r:
                    return p, json.loads(r.read() or b"[]"), time.time() - t
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    arret.append(e.code); return p, None, 0
                if e.code == 400:   # caractère non accepté par l'API
                    return p, [], 0
            except Exception:
                pass
            time.sleep(20 * (essai + 1))
        return p, None, 0
    def garder():
        poser("vus.parquet", pd.DataFrame([(k, *v) for k, v in vus.items()], columns=["brn", "en", "zh", "adr", "type", "date"]))
        S3.put_object(Bucket="openfirm-site", Key=P + "etat.json", Body=json.dumps(etat, ensure_ascii=False).encode())
    sauve, duree, perdues = time.time(), [], 0
    with ThreadPoolExecutor(3) as ex:
        while (etat["file"] or etat["rares"]) and time.time() - t0 < 4.2 * 3600 and not arret and perdues < 60:
            nom = "file" if etat["file"] else "rares"; lot = etat[nom][:60]; etat[nom] = etat[nom][60:]
            for f in as_completed([ex.submit(une, p) for p in lot]):
                p, l, d = f.result()
                if l is None:
                    etat["rares"].append(p); perdues += 1; continue
                etat["req"] += 1; duree.append(d)
                for o in l:
                    vus[o["Brn"]] = (o.get("English_Company_Name"), o.get("Chinese_Company_Name"), o.get("Address_of_Registered_Office"), o.get("Company_Type"), o.get("Date_of_Incorporation"))
                if len(l) >= 100 and len(p) < 40:
                    etat["pleines"] += 1; sur = enfants_hk(p, ref, bisect); etat["file"] += sur
                    s = set(sur) | {n[:len(p) + 1] for n in (norme(o.get("English_Company_Name") or "") for o in l) if n.startswith(p) and len(n) > len(p)}
                    etat["file"] += [q for q in s - set(sur) if not q.endswith(" ")]
                    if len(p) <= 2 and ord(p[-1]) < 128:   # ce que la référence n'annonce pas : à la fin, pour être complet
                        etat["rares"] += [q for c in base for q in (p + c, p + " " + c) if q not in s]
            if time.time() - sauve > 900:
                garder(); sauve = time.time(); print(f"[hk] {etat['req']} recherches ({sum(duree[-200:]) / max(1, len(duree[-200:])):.1f}s en moyenne), {len(vus)} sociétés, reste {len(etat['file'])} + {len(etat['rares'])} rares", flush=True)
    garder(); fini = not etat["file"] and not etat["rares"]
    print(f"[hk] fin du passage : {etat['req']} recherches, {etat['pleines']} pleines, {len(vus)} sociétés en vie, reste {len(etat['file'])} + {len(etat['rares'])} rares ; perdues {perdues} ; arrêt du site {arret}", flush=True)
    # 3. base : sociétés de l'API (actives), puis celles des listes absentes de l'API (statut inconnu)
    d = pd.DataFrame([(k, *v) for k, v in vus.items()], columns=["numero", "en", "zh", "adr", "forme_brute", "date_debut"]); d["statut"] = "actif"
    adr = d["adr"].fillna("").str.upper().str.replace("'", "").str.replace(r"\bT\.?S\.?T\b\.?", "TSIM SHA TSUI", regex=True)
    region = adr.str.extract(r"\b(KOWLOON|KLN|NEW TERRITORIES|N\.?T\b|HONG KONG|H\.?K\b)(?!.*\b(?:KOWLOON|KLN|NEW TERRITORIES|N\.?T)\b)")[0].replace({"KLN": "KOWLOON", "NT": "NEW TERRITORIES", "N.T": "NEW TERRITORIES", "HK": "HONG KONG", "H.K": "HONG KONG"})
    Q = ("TSIM SHA TSUI EAST|TSIM SHA TSUI|MONG KOK|MONGKOK|YAU MA TEI|SHAM SHUI PO|CHEUNG SHA WAN|LAI CHI KOK|KWUN TONG|KOWLOON BAY|NGAU TAU KOK|HUNG HOM|SAN PO KONG|KOWLOON CITY|TO KWA WAN|HO MAN TIN|WONG TAI SIN|LAM TIN|YAU TONG|KWAI CHUNG|KWAI FONG|TSUEN WAN|TSING YI|"
         "SHA TIN|SHATIN|FO TAN|TAI PO|FANLING|SHEUNG SHUI|YUEN LONG|TIN SHUI WAI|TUEN MUN|SAI KUNG|TSEUNG KWAN O|MA ON SHAN|TUNG CHUNG|SHEUNG WAN|SAI YING PUN|KENNEDY TOWN|SAI WAN|ADMIRALTY|WAN ?CHAI|CAUSEWAY BAY|TIN HAU|NORTH POINT|QUARRY BAY|TAIKOO|SHAU KEI WAN|CHAI WAN|WONG CHUK HANG|ABERDEEN|AP LEI CHAU|HAPPY VALLEY|CENTRAL")
    d["ville"] = adr.str.extract(rf"\b({Q})\b(?!.*\b(?:{Q})\b)")[0].replace({"MONGKOK": "MONG KOK", "SHATIN": "SHA TIN", "WANCHAI": "WAN CHAI", "TSIM SHA TSUI EAST": "TSIM SHA TSUI"}).fillna(region)   # quartier, sinon région
    x = lst.sort_values("semaine").copy(); x["en"] = x["en"].replace("", None); x["zh"] = x["zh"].replace("", None)
    cle = lambda t: [norme(a or b or "") for a, b in zip(t["en"].fillna(""), t["zh"].fillna(""))]
    x["cle"] = cle(x); x = x.drop_duplicates("cle", keep="last"); x = x[~x["cle"].isin(set(cle(d))) & ~x["num"].isin(vus)]; x = x[x["num"].ne("")].drop_duplicates("num", keep="last")
    x = pd.DataFrame({"numero": x["num"], "en": x["en"], "zh": x["zh"], "date_debut": x["date"], "statut": "autre", "forme_brute": x["semaine"].str.endswith("F").map({True: "Registered Non-Hong Kong Company", False: None})})
    d = pd.concat([d, x], ignore_index=True); d["nom"] = d["en"].fillna("").where(d["en"].fillna("").ne(""), d["zh"])
    j = d["date_debut"].fillna("").astype(str).str.strip(); d["date_debut"] = pd.to_datetime(j, format="%d-%m-%Y", errors="coerce").fillna(pd.to_datetime(j.str[:10], format="%Y-%m-%d", errors="coerce")).fillna(pd.to_datetime(j, format="%d/%m/%Y", errors="coerce")).dt.strftime("%Y-%m-%d")
    d["pays"] = "hk"; d["id"] = "hk:" + d["numero"].astype(str); d["source"] = "Companies Registry, Hong Kong (data.gov.hk)"; d["licence"] = "DATA.GOV.HK, conditions d'utilisation (mention de la source)"
    print(f"[hk] base : {len(d)} dont {len(vus)} vues en vie ; villes {d['ville'].value_counts().head(5).to_dict()} ; dates lues {int(d['date_debut'].notna().sum())}", flush=True)
    if len(d) < 500000:
        raise RuntimeError(f"Hong Kong : {len(d)} sociétés seulement, rien n'est écrit")
    ecrire("hk", avec_gleif("hk", d), {"note": "actives = sociétés trouvées dans l'API des sociétés en vie ; les autres viennent des listes hebdomadaires de création, statut actuel inconnu", "parcours_complet": fini, "recherches_restantes": len(etat["file"]) + len(etat["rares"])})
    if fini:
        S3.delete_object(Bucket="openfirm-site", Key=P + "etat.json"); S3.delete_object(Bucket="openfirm-site", Key=P + "vus.parquet")


def lire_etat(S3, P):
    from botocore.exceptions import ClientError
    try:
        return json.loads(S3.get_object(Bucket="openfirm-site", Key=P + "etat.json")["Body"].read())
    except ClientError as e:
        if e.response["Error"]["Code"] in ("404", "NoSuchKey"):
            return None
        raise


def enfants_hk(p, ref, bisect):
    """Débuts de nom plus longs d'un caractère présents dans la référence (l'API ignore l'espace final : on saute au caractère suivant)."""
    i, fin, r = bisect.bisect_left(ref, p), bisect.bisect_left(ref, p + "\U0010ffff"), []
    while i < fin:
        n = ref[i]; k = len(p) + 1
        if len(n) < k:
            i += 1; continue
        if n[k - 1] == " " and len(n) > k:
            k += 1
        q = n[:k]; r.append(q); i = bisect.bisect_left(ref, q + "\U0010ffff", i)
    return r


def sondes25():   # 22.12 : Zambie, texte des conditions d'usage (dans le script de la page)
    Z = "https://search.pacra.org.zm"; x = (voir("zm", Z + "/")[0] or b"").decode("utf-8", "replace")
    for s in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x):
        y = (voir("zm-js", urllib.parse.urljoin(Z, s), pause=1.0)[0] or b"").decode("utf-8", "replace"); i = y.find('jt.Title,{children:"Terms and Conditions"')
        if i > 0:
            print(f"[zm] conditions : {' | '.join(re.findall(r'\"((?:[^\"\\\\]|\\\\.){12,})\"', y[i:i + 14000]))[:9000]}", flush=True)


def sondes26():   # 22.12 : portails de données ouvertes pas encore interrogés (Opendatasoft, CKAN, Socrata) ; titres et colonnes seulement
    from concurrent.futures import ThreadPoolExecutor
    def ods(nom, base, mots):
        o = []
        for m in mots:
            w = urllib.parse.quote(f'search("{m}")')
            try:
                j = json.loads(get(f"{base}/api/explore/v2.1/catalog/datasets?limit=15&where={w}", 45)); o.append(f"[{nom}] « {m} » : {j['total_count']} jeux")
                for r in j["results"]:
                    d = r["metas"]["default"]; o.append(f"[{nom}]   {r['dataset_id']} | {str(d.get('title'))[:90]} | {d.get('records_count')} lignes | {str(d.get('data_processed') or d.get('modified'))[:10]} | {str(d.get('license'))[:30]} | {str(d.get('publisher'))[:40]} | {[f['name'] for f in r.get('fields', [])][:12]}")
            except Exception as e:
                o.append(f"[{nom}] {m} {type(e).__name__} {str(e)[:80]}")
            time.sleep(2)
        return o
    def ckan(nom, base, mots):
        o = []
        for m in mots:
            try:
                j = json.loads(get(f"{base}/api/3/action/package_search?rows=10&q={urllib.parse.quote(m)}", 45))["result"]; o.append(f"[{nom}] « {m} » : {j['count']} jeux")
                for r in j["results"]:
                    o.append(f"[{nom}]   {(r.get('title') or r.get('name'))[:90]} | {str(r.get('license_id'))[:20]} | {(r.get('metadata_modified') or '')[:10]} | {[((x.get('format') or '?') + ' ' + (x.get('url') or ''))[:130] for x in r.get('resources', [])[:2]]}")
            except Exception as e:
                o.append(f"[{nom}] {m} {type(e).__name__} {str(e)[:80]}")
            time.sleep(2)
        return o
    T = [(ods, "bh", "https://www.data.gov.bh", ["commercial registration", "companies"]), (ods, "qa", "https://www.data.gov.qa", ["companies", "establishments"]), (ods, "ods", "https://data.opendatasoft.com", ["company register", "registre du commerce", "business registry", "registered companies", "registro mercantil"]), (ods, "nsw", "https://data.gov.ma", ["entreprises"]), (ods, "ci", "https://data.gouv.ci", ["entreprises"]), (ods, "ae-dubai", "https://data.dubai.gov.ae", ["license"]),
         (ckan, "pa", "https://www.datosabiertos.gob.pa", ["sociedades", "empresas"]), (ckan, "az", "https://opendata.az", ["commercial"]), (ckan, "pr", "https://datos.estadisticas.pr", ["corporaciones"]), (ckan, "gt", "https://datos.gob.gt", ["registro mercantil", "empresas"]), (ckan, "hn", "https://datos.gob.hn", ["empresas"]), (ckan, "bo", "https://datos.gob.bo", ["empresas", "fundempresa"]), (ckan, "sv", "https://datos.gob.sv", ["empresas"]),
         (ckan, "cr", "https://datosabiertos.gob.go.cr", ["empresas"]), (ckan, "rw", "https://data.gov.rw", ["companies"]), (ckan, "sg", "https://data.gov.jm", ["companies"]), (ckan, "jo", "https://opendata.gov.jo", ["الشركات"]), (ckan, "sn", "https://data.gouv.sn", ["entreprises"]), (ckan, "tg", "https://opendata.gouv.tg", ["entreprises"]), (ckan, "bj", "https://donneespubliques.gouv.bj", ["entreprises"]), (ckan, "me", "https://data.gov.me", ["privrednih"]),
         (ckan, "bg", "https://testdata.egov.bg", ["търговски регистър"]), (ckan, "gu", "https://data.guam.gov", ["business"]), (ckan, "bn", "https://data.gov.bn", ["companies"]), (ckan, "bt", "https://opendata.gov.bt", ["business"]), (ckan, "dc", "https://opendata.dc.gov", ["corporations"]), (ckan, "mo", "https://data.gov.mo", ["company"]), (ckan, "pcf", "https://pacificdata.org/data", ["company registry", "registered companies", "business register"]), (ckan, "tl", "https://tl.opendataforafrica.org", ["company"]),
         (ckan, "gr2", "https://repository.data.gov.gr", ["ΓΕΜΗ"]), (ckan, "ge", "https://data.gov.ge", ["კომპანიები"]), (ckan, "ab", "https://open.alberta.ca", ["corporate registry", "non-profit listing"]), (ckan, "on", "https://data.ontario.ca", ["business registry", "corporations"]), (ckan, "nb", "https://open.canada.ca/data", ["corporate registry", "registre des entreprises"]), (ckan, "wa", "https://data.world", ["x"][:0])]
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(lambda t: t[0](*t[1:]), T):
            for l in o:
                print(l[:620], flush=True)


def sondes27():   # 22.12 : Hongrie, Afrique du Sud, Somalie, Portugal, Gibraltar, Liechtenstein : règles d'usage et forme de la recherche
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c))).strip()
    def lire(nom, u, **k):
        b, h, d = voir(nom, u, **k); return (b or b"").decode("utf-8", "replace")
    H = "https://www.e-cegjegyzek.hu"
    x = lire("hu", H + "/js/occsz/occsz.js"); print(f"[hu] occsz.js {len(x)} car. ; adresses {sorted(set(re.findall(r'[\"\'](/?[A-Za-z0-9_/.?=&-]{5,90})[\"\']', x)))[:40]} ; captcha={'captcha' in x.lower()}", flush=True)
    for u in ("/?cegkereses", "/index.html", "/IMOnline/", "/?felhasznalasifeltetelek"):
        x = lire("hu", H + u); print(f"[hu] {u} : {txt(x)[:500]!r} ; cadres {re.findall(r'<i?frame[^>]*src=.([^ >\"]+)', x)[:4]} ; liens {re.findall(r'href=.([^ >\"\']+)', x)[:14]}", flush=True)
    for u in ("https://www.bizportal.gov.za/", "https://www.bizportal.gov.za/robots.txt", "https://www.bizportal.gov.za/bizprofile.aspx", "https://www.bizportal.gov.za/disclaimer.aspx"):
        x = lire("za", u); print(f"[za] {u[-22:]} : {structure(x)[:900]} ; mentions {[txt(x)[max(0, m.start() - 120):m.start() + 200] for m in re.finditer(r'(?i)terms|disclaimer|log ?in to', txt(x))][:3]}", flush=True)
    x = txt(lire("so", "https://ebusiness.gov.so/terms-of-service"))
    print(f"[so] conditions {[x[max(0, m.start() - 250):m.start() + 300] for m in re.finditer(r'(?i)scrap|automat|bulk|harvest|commercial|robot', x)][:6]} ; début {x[:300]!r}", flush=True)
    x = lire("so", "https://ebusiness.gov.so/robots.txt"); print(f"[so] règles robots {re.findall(r'(?im)^(?:user-agent|disallow|allow|content-signal|crawl-delay):.*$', x)}", flush=True)
    for nom, u in (("pt", "https://publicacoes.mj.pt/"), ("pt2", "https://publicacoes.mj.pt/Pesquisa.aspx"), ("pt3", "https://justica.gov.pt/Servicos/Pesquisar-publicacoes-de-atos-societarios-e-de-outras-entidades"), ("gi", "https://www.companieshouse.gi/registry"), ("li", "https://handelsregister.li/"), ("li2", "https://www.gerichte.li/"), ("li3", "https://www.llv.li/de/landesverwaltung/amt-fuer-justiz/handelsregister"),
                   ("uy", "https://www.gub.uy/ministerio-educacion-cultura/dgr"), ("gu", "https://www.guamtax.com/"), ("bo", "https://miempresa.seprec.gob.bo/"), ("ad", "https://www.e-tramits.ad/"), ("mc", "https://www.rci.gouv.mc/"), ("mc2", "https://journaldemonaco.gouv.mc/robots.txt"), ("mc3", "https://journaldemonaco.gouv.mc/")):
        x = lire(nom, u)
        if x:
            print(f"[{nom}] {structure(x)[:1100] if 'robots' not in u else x[:300]!r}", flush=True)


def sondes28():   # 22.12 : Liechtenstein (handelsregister.li) et Monaco (rci.gouv.mc) : règles d'usage d'abord, puis forme de la recherche (textes masqués)
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c))).strip()
    def lire(nom, u, **k):
        b, h, d = voir(nom, u, **k); return (b or b"").decode("utf-8", "replace")
    print(f"[li] robots {lire('li', 'https://handelsregister.li/robots.txt')[:400]!r}", flush=True)
    x = lire("li", "https://handelsregister.li/"); t = txt(x)
    print(f"[li] page {t[:1800]!r}", flush=True)
    print(f"[li] liens {sorted(set(re.findall(r'href=.([^ >\"\']+)', x)))[:40]} ; boutons {re.findall(r'<button[^>]*(?:id|name)=\"([^\"]+)\"', x)[:20]}", flush=True)
    for m in re.findall(r'(?s)<select[^>]*(?:id|name)="([^"]*)"[^>]*>(.*?)</select>', x):
        print(f"[li] liste {m[0]} : {re.findall(r'<option[^>]*value=.([^\"]*).[^>]*>([^<]*)', m[1])[:60]}", flush=True)
    for u in sorted(set(q for q in re.findall(r'href="([^"]+)"', x) if re.search(r"(?i)nutzung|impress|disclaimer|recht|hilfe|agb|datenschutz", q)))[:5]:
        print(f"[li] {u} : {txt(lire('li', urllib.parse.urljoin('https://handelsregister.li/', u)))[:3500]!r}", flush=True)
    for w in ("Nutzung", "Massen", "automatis", "gewerb", "kommerz"):
        for m in list(re.finditer(w, t))[:2]:
            print(f"[li] « {w} » : {t[max(0, m.start() - 200):m.start() + 300]!r}", flush=True)
    M = "https://www.rci.gouv.mc"
    print(f"[mc] robots {lire('mc', M + '/robots.txt')[:300]!r}", flush=True)
    x = lire("mc", M + "/"); print(f"[mc] page {txt(x)[:1200]!r} ; liens {sorted(set(re.findall(r'href=.([^ >\"\']+)', x)))[:40]}", flush=True)
    for u in ("https://documents.gouv.mc/Consulter-ou-acheter-des-informations-du-RCI/informations-legales.html", "https://documents.gouv.mc/robots.txt", "https://documents.gouv.mc/Consulter-ou-acheter-des-informations-du-RCI/", "https://monentreprise.gouv.mc/en/inactive-companies"):
        x = lire("mc", u); print(f"[mc] {u[-40:]} : {structure(x)[:900]} ; {txt(x)[:3000]!r}", flush=True)


def sondes29():   # 22.12 : Monaco (clauses d'usage) ; Liechtenstein : une recherche, forme du résultat (textes masqués)
    import http.cookiejar, html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c)))).strip()
    x = "" and txt((voir("mc", "https://documents.gouv.mc/Consulter-ou-acheter-des-informations-du-RCI/informations-legales.html")[0] or b"").decode("utf-8", "replace"))
    vus = -1
    for m in re.finditer(r"(?i)extraction|r[ée]utilis|robot|automati|interdi|base de donn|commercia|aspir", x):
        if m.start() > vus:
            print(f"[mc] {x[max(0, m.start() - 250):m.start() + 450]!r}", flush=True); vus = m.start() + 450
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://handelsregister.li/cr-portal/suche/suche.xhtml"
    B0 = [B]
    def appel(d=None, ajax=False):
        time.sleep(3); h = dict(UA, **{"Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8", "Accept-Language": "de,en;q=0.7", "Referer": B, "Origin": "https://handelsregister.li"}, **({"Faces-Request": "partial/ajax", "X-Requested-With": "XMLHttpRequest"} if ajax else {}))
        with op.open(urllib.request.Request(B0[0], data=urllib.parse.urlencode(d).encode() if d else None, headers=h), timeout=90) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    x, u = appel(); f = x[x.find('id="idSucheForm"'):]; f = f[:f.find("</form>")]
    champs = [(re.search(r'name="([^"]+)"', c).group(1), H.unescape((re.search(r'value="([^"]*)"', c) or [0, ""])[1]), (re.search(r'type="([^"]*)"', c) or [0, ""])[1]) for c in re.findall(r"<input[^>]*>", f) if 'name="' in c]
    print(f"[li] champs {[(a, t) for a, v, t in champs]} ; boutons {[re.sub(r'\s+', ' ', b)[:260] for b in re.findall(r'<button[^>]*>', f)]}", flush=True)
    act = re.search(r'<form id="idSucheForm"[^>]*action="([^"]+)"', x); B0[0] = urllib.parse.urljoin(u, H.unescape(act.group(1))); print(f"[li] ViewState {len(dict((a, v) for a, v, t in champs)['javax.faces.ViewState'])} car. ; options {[(a, v) for a, v, t in champs if t in ('checkbox',) or 'active' in a]} ; scripts des boutons {[re.sub(r'[ ]+', ' ', q)[:300] for q in re.findall(r'PrimeFaces[.]cw[(].(?:CommandButton|DefaultCommand|SelectOneMenu)[^;]*;', x)][:5]}", flush=True)
    print(f"[li] formulaire {re.findall(r'<form id=.idSucheForm.[^>]*>', x)} ; cases {[txt(q)[:120] for q in re.findall(r'(?s)j_idt13[2-5]_input.{0,400}', f)][:4]} ; selects {re.findall(r'<select[^>]*>', f)}", flush=True)
    vs = dict((a, v) for a, v, t in champs)["javax.faces.ViewState"]; bouton = re.findall(r'<button[^>]*name="([^"]+)"', f)
    for firma, forme in (("Anstalt", ""), ("Bank", "11111111-1111-1111-1111-111111111103")):
        d = {a: v for a, v, t in champs if t not in ("checkbox", "radio", "submit") and not a.endswith(("_filter", "_focus"))}; d.update({"idSucheForm": "idSucheForm", "idSucheForm:idFirma": firma, "idSucheForm:panel:idRechtsform_input": forme, "javax.faces.ViewState": vs, bouton[0]: ""})
        try:
            y, u = appel(d)
        except urllib.error.HTTPError as e:
            print(f"[li] HTTP {e.code} {txt(e.read().decode('utf-8', 'replace'))[:900]!r}", flush=True); continue
        i = y.find("<tbody"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y[i:]) if i > 0 else []
        print(f"[li] « {firma} » {forme[-3:]} : {len(y)} car. {u[-50:]} ; en-têtes {[txt(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', y)][:12]} ; {len(lg)} lignes ; ligne {masque(txt(lg[0]))[:250] if lg else ''} ; messages {[txt(q)[:200] for q in re.findall(r'(?s)<(?:span|div|li)[^>]*class=\"[^\"]*(?:message|alert|growl|treffer)[^\"]*\"[^>]*>(.*?)</(?:span|div|li)>', y)][:5]} ; nombre {re.findall(r'(?i)[^<>]{0,60}(?:treffer|resultat|gefunden|eintr[äa]ge)[^<>]{0,80}', y)[:5]} ; pagination {re.findall(r'(?:rowCount|rows|paginator)[^,}]{0,40}', y)[:6]}", flush=True)
        if lg:
            print(f"[li] ligne brute masquée {masque(re.sub(r'\s+', ' ', lg[0]))[:900]} ; liens {re.findall(r'href=.([^ >\"]+)', lg[0])[:4]}", flush=True)
        m = re.search(r'name="javax\.faces\.ViewState"[^>]*value="([^"]*)"', y); vs = m.group(1) if m else vs


def sondes30():   # 22.12 : Liechtenstein, la même recherche dans un vrai navigateur (Chrome du serveur GitHub) : que envoie la page ? (textes masqués)
    import subprocess, html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", c)))).strip()
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); pg = b.new_page(user_agent=UA["User-Agent"], locale="de-CH")
        def note(r):
            if r.method == "POST":
                print(f"[li] POST {r.url[:110]} ; en-têtes {sorted(r.headers)} ; corps {re.sub(r'ViewState=[^&]*', 'ViewState=…', r.post_data or '')[:900]}", flush=True)
        pg.on("request", note); pg.on("response", lambda r: r.request.method == "POST" and print(f"[li] réponse {r.status} {r.headers.get('content-type')}", flush=True))
        pg.goto("https://handelsregister.li/", wait_until="networkidle"); time.sleep(3)
        for f in ("Anstalt", "Bank"):
            try:
                pg.fill('[id="idSucheForm:idFirma"]', f); time.sleep(1); pg.click('[id="idSucheForm:j_idt140"]'); pg.wait_for_load_state("networkidle"); time.sleep(4)
                y = pg.content(); i = y.find("<tbody"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y[i:]) if i > 0 else []
                print(f"[li] « {f} » : {pg.url[-70:]} {len(y)} car. ; en-têtes {[txt(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', y)][:12]} ; {len(lg)} lignes ; ligne {masque(txt(lg[0]))[:250] if lg else ''} ; textes {[q.strip()[:120] for q in re.findall(r'>([^<>]*(?:Treffer|Resultat|gefunden|Einträge|maximal)[^<>]*)<', y)][:6]} ; pagination {re.findall(r'(?:rowCount|rows|page):[^,}]{0,20}', y)[:6]}", flush=True)
                if lg:
                    print(f"[li] ligne brute {masque(re.sub(r'\s+', ' ', lg[0]))[:1200]}", flush=True)
                    print(f"[li] champs cachés {re.findall(r'<input[^>]*type=.hidden.[^>]*name=.([^ >\"]+)', y)[:12]} ; choix de lignes par page {re.findall(r'(?s)<select[^>]*rpp[^>]*>(.*?)</select>', y)[:1]}", flush=True)
            except Exception as e:
                print(f"[li] {type(e).__name__} {str(e)[:300]}", flush=True)
        b.close()


def _chrome():
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    p = sync_playwright().start(); b = p.chromium.launch(channel="chrome")
    return p, b, b.new_page(user_agent=UA["User-Agent"], locale="de-CH")


def sondes31():   # 22.12 : Liechtenstein, règles de la recherche (comptes seulement)
    import html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    p, b, pg = _chrome(); pg.goto("https://handelsregister.li/", wait_until="load", timeout=120000); time.sleep(2)
    F = '[id="idSucheForm:idFirma"]'
    def cherche(f):
        pg.fill(F, f); time.sleep(1); pg.click('[id="idSucheForm:j_idt140"]'); pg.wait_for_load_state("networkidle"); time.sleep(2.5); y = pg.content()
        i = y.find("<tbody"); lg = [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y[i:])] if i > 0 else []
        m = re.search(r"gefundene Firmen:\s*(\d+)", y); ms = [q.strip()[:140] for q in re.findall(r">([^<>]*(?:mehr als|mindestens|verfeinern|Bitte)[^<>]*)<", y)][:3]
        n = [l[1].upper() for l in lg if len(l) > 3]; w = f.strip("*%").upper()
        print(f"[li] « {f} » : {m.group(1) if m else None} ; {len(n)} lignes ; commence {sum(x.startswith(w) for x in n)}, mot {sum(bool(re.search(r'\b' + re.escape(w), x)) for x in n)}, contient {sum(w in x for x in n)} ; triées {n == sorted(n)} ; {ms}", flush=True); return y
    for f in ("Ban", "Bank", "ank", "Bank*", "*bank*", "Xa", "X", "Xa*", "Zu", "Ab c", ""):
        try:
            y = cherche(f)
        except Exception as e:
            print(f"[li] « {f} » {type(e).__name__} {str(e)[:200]}", flush=True); pg.goto("https://handelsregister.li/", wait_until="load", timeout=120000); time.sleep(3)
    try:
        y = cherche("Zu"); print(f"[li] pages : {re.findall(r'<(?:a|span|select)[^>]*paginator[^>]*>', y)[:10]}", flush=True)
        t = time.time(); pg.click(".ui-paginator-next"); pg.wait_for_load_state("networkidle"); time.sleep(1.5); y = pg.content(); print(f"[li] page 2 : {time.time() - t:.1f}s ; {len(re.findall(r'<tr', y))} lignes ; {re.findall(r'ui-state-active[^>]*>([^<]{1,6})<', y)[:5]}", flush=True)
        pg.click('a[href="#idSucheForm:panel:tab"], .ui-accordion-header'); time.sleep(1.5); pg.fill('[id="idSucheForm:panel:idSitz_input"]', "V"); time.sleep(2.5); y = pg.content()
        print(f"[li] sièges proposés {re.findall(r'data-item-label=.([^\"]+)', y)[:60]}", flush=True)
    except Exception as e:
        print(f"[li] {type(e).__name__} {str(e)[:400]}", flush=True)
    b.close(); p.stop()


def liechtenstein():
    """22.12 : Handelsregister du Liechtenstein, « Firmenindex » (handelsregister.li), consultation publique et gratuite, sans captcha.
    Recherche par morceau du nom ; 500 réponses au plus, 20 par page. Le site limite le nombre de recherches (« Suchlimit erreicht », lu le 22.12) :
    on reste en dessous, sans changer d'adresse pour y échapper. Les morceaux sont choisis pour couvrir le plus de noms avec le moins de recherches (modèle : noms GLEIF).
    Le site annonce le nombre de réponses : quand il égale le nombre de sociétés déjà lues qui correspondent, on ne relit pas les pages."""
    import html as H, http.cookiejar, collections
    B = "https://handelsregister.li/"; txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    stat = collections.Counter(); L = Lente("li", [], 75.0); S = {}
    def appel(u, d=None):
        L.attendre()
        h = dict(UA, **({"Faces-Request": "partial/ajax", "X-Requested-With": "XMLHttpRequest", "Accept": "application/xml, text/xml, */*; q=0.01", "Referer": S.get("url", B), "Accept-Language": "de-CH"} if d else {"Accept": "text/html", "Accept-Language": "de-CH"}))
        with S["op"].open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=h), timeout=120) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    # 23.12 : texte lu sur le site : 30 demandes au plus (les pages comptent), puis 30 minutes d'arrêt. Une demande toutes les 75 s : 24 par demi-heure, sous la limite.
    if time.time() - L.e.get("limite", 0) < 3600:
        L.stop("limite du site atteinte il y a moins d'une heure, on attend")
    def limite(x):
        print(f"[li] message du site : {txt(re.sub(r'(?s)<(script|style)[ >].*?</(script|style)>', '', x))[:900]!r} ; après {stat['recherches']} recherches et {stat['pages']} pages", flush=True)
        L.e["limite"] = time.time(); L.stop("limite de recherches du site atteinte")
    def ouvrir():
        S["op"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        x, u = appel(B)
        if '<form id="idSucheForm"' not in x:   # page d'attente ou de refus : on lit ce qu'elle dit et on s'arrête
            limite(x)
        f = x[x.find('<form id="idSucheForm"'):]; f = f[:f.find("</form>")]
        S["url"] = urllib.parse.urljoin(u, H.unescape(re.search(r'action="([^"]+)"', f).group(1))); S["bouton"] = re.search(r'<button[^>]*name="([^"]+)"', f).group(1)
        S["vs"] = H.unescape(re.search(r'name="javax\.faces\.ViewState"[^>]*value="([^"]*)"', x).group(1)); n = re.search(r"csp\.init\(['\"]([^'\"]+)", x) or re.search(r'nonce="([^"]+)"', x); S["nonce"] = n.group(1) if n else ""
        s = f[f.find('name="idSucheForm:panel:idRechtsform_input"'):]; S["formes"] = [(v, txt(t)) for v, t in re.findall(r'<option value="([^"]+)"[^>]*>([^<]*)', s[:s.find("</select>")]) if t.strip()]
    def envoyer(source, plus, nom, forme):
        I = "idSucheForm"; P = I + ":panel:"
        d = {"javax.faces.partial.ajax": "true", "javax.faces.source": source, **plus, I: I, I + ":idFirma": nom, P + "idRechtsform_focus": "", P + "idRechtsform_input": forme, P + "idSitz_input": "", P + "idSitz_hinput": "", P + "idShabDatum_input": "", P + "idShabNummer": "", I + ":panel_active": "-1",
             I + ":resultTable_selection": "", "javax.faces.ViewState": S["vs"], "primefaces.nonce": S["nonce"]}
        x, _ = appel(S["url"], d); m = re.search(r'ViewState[^>]*><!\[CDATA\[(.*?)\]\]>', x); S["vs"] = m.group(1) if m else S["vs"]; return x
    def lignes(x):
        r = []
        for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x):
            c = [txt(v) for v in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]
            if len(c) >= 4 and re.match(r"FL-?\d", c[0]):
                r.append(c[:4])
        return r
    T = "idSucheForm:resultTable"
    def cherche(nom, forme, libelle):
        """Rend le nombre annoncé ; ajoute les sociétés lues (toutes les pages, sauf si elles sont déjà toutes connues)."""
        for essai in range(4):
            try:
                if "vs" not in S:
                    ouvrir()
                x = envoyer(S["bouton"], {"javax.faces.partial.execute": "@all", "javax.faces.partial.render": "idSucheForm", S["bouton"]: S["bouton"]}, nom, forme)
                stat["recherches"] += 1
                if "Suchlimit" in x:
                    limite(x)
                m = re.search(r"gefundene Firmen:\s*(\d+)", x); n = int(m.group(1)) if m else 0
                if not m and "reichen nicht aus" in x:
                    return 500
                if not m and nom and stat["vides"] < 6:
                    stat["vides"] += 1; print(f"[li] sans nombre annoncé ({len(nom)} lettres) : {[q.strip()[:100] for q in re.findall(r'>([^<>]{12,})<', x) if re.search('irmen|Suche|Treffer|Fehler', q)][:5]}", flush=True)
                if not m and "Keine" not in x and "resultTable" not in x:
                    print(f"[li] réponse ({len(x)} car.) : {txt(x)[:300]!r}", flush=True)
                    raise ValueError("réponse illisible")
                l = lignes(x); lu = 0
                for c in l:
                    stat["neuf"] += c[0] not in L.e["vus"]; L.e["vus"][c[0]] = [c[1], c[2], c[3]]; lu += 1
                bas = nom.lower(); connus = sum(1 for v in L.e["vus"].values() if bas in v[0].lower())
                if connus >= n:
                    return n
                while lu < n:
                    x = envoyer(T, {"javax.faces.partial.execute": T, "javax.faces.partial.render": T, T: T, T + "_pagination": "true", T + "_first": str(lu), T + "_rows": "20", T + "_encodeFeature": "true"}, nom, forme); l = lignes(x)
                    if not l:
                        raise ValueError(f"page vide à {lu} sur {n}")
                    for c in l:
                        stat["neuf"] += c[0] not in L.e["vus"]; L.e["vus"][c[0]] = [c[1], c[2], c[3]]
                    lu += len(l); stat["pages"] += 1
                return n
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except RuntimeError:
                raise
            except Exception as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            stat["erreurs"] += 1
            if stat["erreurs"] <= 12:
                print(f"[li] {libelle} ({len(nom)} lettres) : {err}", flush=True)
            S.clear(); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    ouvrir(); print(f"[li] {len(S['formes'])} formes ; nonce {'oui' if S['nonce'] else 'non'}", flush=True)
    if L.e.get("plan") != 3:   # couverture gloutonne des noms du Liechtenstein connus de GLEIF, morceaux de 2 à 6 signes attendus sous 400 réponses
        r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet", columns=["Entity.LegalName", "Entity.LegalAddress.Country"])
        noms = sorted({re.sub(r"\s+", " ", n).strip().lower() for n in g[g["Entity.LegalAddress.Country"] == "LI"]["Entity.LegalName"].dropna()}); ech = 25000 / max(1, len(noms)); idx = collections.defaultdict(set)
        for i, n in enumerate(noms):
            for k in range(2, 7):
                for p in range(len(n) - k + 1):
                    q = n[p:p + k]
                    if q.isalnum():
                        idx[q].add(i)
        idx = {q: v for q, v in idx.items() if len(v) * ech <= 400}; reste, plan = set(range(len(noms))), []
        while reste and len(plan) < 1500:
            q = max(idx, key=lambda q: (len(idx[q] & reste), -len(q)))
            if not idx[q] & reste:
                break
            plan.append(q); reste -= idx[q]
        L.e.update(plan=3, file=plan, comptes={}); print(f"[li] {len(noms)} noms GLEIF ; {len(plan)} recherches prévues ; {len(reste)} noms non couverts", flush=True)
    neufs = []
    while L.tour():
        q = L.e["file"][0]; av = len(L.e["vus"]); n = cherche(q, "", ""); L.e["file"].pop(0); neufs.append((n, len(L.e["vus"]) - av))
        if n >= 500 and len(q) < 8:   # trop de réponses : on précise avec les suites et les débuts possibles
            L.e["file"] += [q + a for a in "aeiounrstlmcdghkbfpvwz"] if len(q) < 4 else []
        if stat["recherches"] % 25 == 0:
            print(f"[li] reste {len(L.e['file'])} ; {len(L.e['vus'])} sociétés ; {dict(stat)} ; 25 dernières : {sum(a for a, _ in neufs[-25:])} réponses, {sum(b for _, b in neufs[-25:])} nouvelles", flush=True)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "ville", "forme_brute"])
    print(f"[li] {len(d)} sociétés ; formes {d['forme_brute'].value_counts().head(12).to_dict()} ; sièges {d['ville'].value_counts().head(12).to_dict()} ; {dict(stat)}", flush=True)
    if len(d) < 8000:
        L.stop(f"{len(d)} sociétés seulement, récolte jugée incomplète")
    d["statut"] = "actif"; d["pays"] = "li"; d["id"] = "li:" + d["numero"]; d["numero_registre"] = d["numero"]; d["individuelle"] = d["forme_brute"].eq("Einzelfirma")
    d["source"] = "Handelsregister des Fürstentums Liechtenstein, Firmenindex (handelsregister.li)"; d["licence"] = "consultation publique gratuite"
    ecrire("li", d, {"note": "sociétés inscrites non radiées ; date d'inscription non fournie par la liste"}); L.fini()


def sondes32():   # 22.12 : Albanie, noms des variables et des champs de la réponse (jamais une valeur : le journal est public)
    import collections
    U = "https://format.qkb.gov.al/kerko-per-subjekt/"
    CH = ("orderColumn", "orderDir", "nipt", "emriISubjektit", "emriTregtar", "statusiIBiznesit", "formeLigjore", "pronesia", "dataNga", "dataNe", "numriId", "administrator", "aksionerOrtak", "sektoriIVeprimtarise", "qarku", "qyteti", "adresa")
    for du, au in (("02/03/2021", "02/03/2021"), ("01/03/2021", "31/03/2021"), ("01/01/2021", "31/12/2021")):
        q = dict.fromkeys(CH, ""); q.update(orderColumn="0", orderDir="asc", dataNga=du, dataNe=au)
        b, h, d = voir("al", U, data=urllib.parse.urlencode(q).encode(), pause=4.0, taille=80000000); x = (b or b"").decode("utf-8", "replace")
        z = x[23000:x.find("let currentRec")]; aff = [(m.start(), re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", z[m.end():m.end() + 14]))) for m in re.finditer(r"response\s*=\s*", z)]
        cles = collections.Counter(k for k in re.findall(r'[\\]*["\']([A-Za-z_]{2,30})[\\]*["\']\s*:', z))
        print(f"[al] {du} {au} : zone {len(z)} car. ; affectations masquées {aff[:6]} ; champs {cles.most_common(40)} ; accolades {z.count('{')}", flush=True)


def sondes33():   # 22.12 (10h) : Chili (SII, toutes les personnes morales), Republika Srpska (bizreg.esrpska.com), Kazakhstan, Somalie, Panama : règles d'usage et forme (textes masqués)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    for n in ("PUB_NOMBRES_PJ", "PUB_NOM_DIRECCIONES", "PUB_NOM_ACTECOS", "PUB_EMPRESAS_PJ_2025"):
        z = f"/tmp/{n}.zip"
        try:
            t = telecharger(f"https://www.sii.cl/estadisticas/nominas/{n}.zip", z)
            with zipfile.ZipFile(z) as q:
                for i in q.infolist():
                    with q.open(i) as g:
                        l = [g.readline() for _ in range(3)]
                    print(f"[cl] {n} {t} o ; {i.filename} {i.file_size} o ; {l[0][:600]!r} ; {masque(l[1].decode('latin-1'))[:300]!r}", flush=True)
            os.remove(z)
        except Exception as e:
            print(f"[cl] {n} {type(e).__name__} {str(e)[:120]}", flush=True)
        time.sleep(3)
    def page(nom, u, **k):
        b, h, d = voir(nom, u, pause=3.0, **k); x = (b or b"").decode("utf-8", "replace")
        if b:
            print(f"[{nom}] {u[-60:]} {d:.1f}s {len(x)} car. captcha={'captcha' in x.lower()} titre={re.findall(r'(?s)<title>(.*?)</title>', x)[:1]} formulaires {re.findall(r'<form[^>]*>', x)[:3]} champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+?).[ >]', x)[:30]} scripts {[q for q in re.findall(r'<script[^>]+src=.([^ >]+?).[ >]', x) if 'google' not in q][:10]} liens {sorted(set(re.findall(r'href=.([^ >]+?).[ >]', x)))[:30]}", flush=True)
        return x
    for nom, B in (("ba-rs", "https://bizreg.esrpska.com"), ("kz", "https://data.egov.kz"), ("so", "https://ebusiness.gov.so"), ("pa", "https://dgi.mef.gob.pa")):
        b, _, _ = voir(nom, B + "/robots.txt"); r = (b or b"").decode("utf-8", "replace")
        print(f"[{nom}] robots {[l for l in r.splitlines() if l.strip() and not l.startswith('#')][:25]}", flush=True)
    x = page("ba-rs", "https://bizreg.esrpska.com/"); print(f"[ba-rs] texte {txt(x)[:700]!r}", flush=True)
    x = page("kz", "https://data.egov.kz/datasets/view?index=gbd_ul"); print(f"[kz] texte {txt(x)[:1500]!r} ; appels {re.findall(r'(?:url|href)[^;]{0,20}/datasets/[a-z]+[^;]{0,120}', x)[:8]}", flush=True)
    x = page("so", "https://ebusiness.gov.so/terms"); i = x.lower().find("scrap"); t = txt(x)
    print(f"[so] conditions {len(t)} car. ; {[t[max(0, m.start() - 200):m.start() + 250] for m in re.finditer(r'(?i)scrap|automat|robot|bulk|commercial', t)][:6]}", flush=True)
    b, _, _ = voir("so", "https://ebusiness.gov.so/sitemap.xml"); x = (b or b"").decode("utf-8", "replace"); print(f"[so] plan du site : {len(re.findall('<loc>', x))} adresses, {len(set(re.findall(r'/businesses/([0-9]+)', x)))} fiches, sous-plans {re.findall(r'<loc>([^<]*sitemap[^<]*)', x)[:5]}", flush=True)
    for u in ("https://dgi.mef.gob.pa/New/news.php?n=289", "https://dgi.mef.gob.pa/Listado/LTL.php"):
        x = page("pa", u); print(f"[pa] fichiers {sorted(set(re.findall(r'href=.([^>]+?[.](?:pdf|xlsx?|csv|txt|zip))', x)))[:15]} ; {txt(x)[:400]!r}", flush=True)
    try:
        import openpyxl
        w = openpyxl.load_workbook(io.BytesIO(get("https://stat.gov.kz/api/iblock/element/358492/file/ru/", 120)), read_only=True)
        for f in w.worksheets[:8]:
            print(f"[kz-xlsx] {f.title} {f.max_row}x{f.max_column} : {[[(str(c) if i < 4 else masque(str(c)))[:40] for c in l if c] for i, l in enumerate(f.iter_rows(min_row=1, max_row=6, values_only=True))]}", flush=True)
    except Exception as e:
        print(f"[kz-xlsx] {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes34():   # 22.12 (10h30) : Pakistan (FBR, liste officielle des contribuables actifs, téléchargeable), Cameroun (fichier des contribuables) : règles et forme seulement, textes masqués
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    for B in ("https://www.fbr.gov.pk", "https://teledeclaration-dgi.cm", "https://www.impots.cm", "https://harmony2.cm"):
        b, h, d = voir("robots", B + "/robots.txt"); r = (b or b"").decode("utf-8", "replace"); print(f"[robots] {B} : {[l for l in r.splitlines() if l.strip() and not l.startswith('#')][:20] if '<html' not in r.lower() else 'page HTML'}", flush=True)
    b, h, d = voir("pk", "https://www.fbr.gov.pk/categ/active-taxpayer-list-income-tax/51147/30859/71169"); x = (b or b"").decode("utf-8", "replace")
    print(f"[pk] téléchargements {sorted(set(re.findall(r'(?i)[^\"\\\']*(?:downloads?/[^\"\\\']+|[.](?:zip|xlsx?|rar))', x)))[:20]}", flush=True)
    try:
        t = telecharger("https://www.fbr.gov.pk/Downloads/?id=3901&Type=Docs", "/tmp/pk.bin"); e = open("/tmp/pk.bin", "rb").read(200000)
        print(f"[pk] {t} o ; début {e[:8]!r} ; {txt(e.decode('utf-8', 'replace'))[:300] if e[:1] == b'<' else ''}", flush=True)
        if e[:2] == b"PK":
            with zipfile.ZipFile("/tmp/pk.bin") as q:
                for i in q.infolist()[:15]:
                    print(f"[pk] {i.filename} {i.file_size} o", flush=True)
                n = next((i.filename for i in q.infolist() if re.search(r"(?i)[.](xlsx|csv|txt|xlsb)$", i.filename)), None)
                if n and n.lower().endswith("xlsx"):
                    import openpyxl; w = openpyxl.load_workbook(io.BytesIO(q.read(n)), read_only=True)
                    for f in w.worksheets[:6]:
                        print(f"[pk] feuille {f.title} {f.max_row}x{f.max_column} : {[[(str(c) if i < 2 else masque(str(c)))[:40] for c in l if c is not None] for i, l in enumerate(f.iter_rows(min_row=1, max_row=6, values_only=True))]}", flush=True)
                elif n:
                    with q.open(n) as f:
                        print(f"[pk] {[(l if i < 1 else masque(l))[:200] for i, l in enumerate(f.readline().decode('latin-1') for _ in range(4))]}", flush=True)
                elif "xl/workbook.xml" in q.namelist():
                    import openpyxl; w = openpyxl.load_workbook("/tmp/pk.bin", read_only=True)
                    for f in w.worksheets[:6]:
                        print(f"[pk] feuille {f.title} {f.max_row}x{f.max_column} : {[[(str(c) if i < 2 else masque(str(c)))[:40] for c in l if c is not None] for i, l in enumerate(f.iter_rows(min_row=1, max_row=6, values_only=True))]}", flush=True)
    except Exception as e:
        print(f"[pk] {type(e).__name__} {str(e)[:160]}", flush=True)
    for u in ("https://teledeclaration-dgi.cm/modules/immatriculation/Consultation/listecontribuable.aspx", "https://www.impots.cm/fr"):
        b, h, d = voir("cm", u, pause=4.0); x = (b or b"").decode("utf-8", "replace")
        if b:
            print(f"[cm] {u[-40:]} {d:.1f}s {len(x)} car. captcha={'captcha' in x.lower()} champs {re.findall(r'<(?:input|select|textarea)[^>]*name=.([^ >]+?).[ >]', x)[:40]} ; texte {txt(x)[:900]!r}", flush=True)


def _aspx(x):
    """Champs d'un formulaire ASP.NET (valeurs par défaut), sans les boutons."""
    import html as H
    q = {}
    for t in re.findall(r"<input[^>]*>", x):
        n, ty = re.search(r'name="([^"]*)"', t), (re.search(r'type="([^"]*)"', t) or [0, "text"])[1].lower()
        if n and ty not in ("submit", "button", "image", "checkbox", "radio"):
            v = re.search(r'value="([^"]*)"', t); q[H.unescape(n.group(1))] = H.unescape(v.group(1)) if v else ""
    for n, c in re.findall(r'(?s)<select[^>]*name="([^"]*)"[^>]*>(.*?)</select>', x):
        v = re.search(r'<option[^>]*selected[^>]*value="([^"]*)"', c) or re.search(r'<option[^>]*value="([^"]*)"', c); q[H.unescape(n)] = H.unescape(v.group(1)) if v else ""
    return q


def sondes35():   # 22.12 (11h) : Cameroun (DGI, « Fichier national des contribuables », consultation publique avec bouton d'export) ; Pakistan : fichier ATL_IT.xlsx. Textes masqués
    import http.cookiejar, html as H, ssl, subprocess
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    U = "https://teledeclaration-dgi.cm/modules/immatriculation/Consultation/listecontribuable.aspx"; P = "TabContainer3$TabPanelList$"
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def ouvre(d=None):
        time.sleep(4); t = time.time()
        with op.open(urllib.request.Request(U, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=U)), timeout=240) as r:
            return r.read(), dict(r.headers), time.time() - t
    try:
        b, h, _ = ouvre(); x = b.decode("utf-8", "replace"); q = _aspx(x)
        print(f"[cm] état des onglets {q.get('TabContainer3_ClientState')!r} ; onglets {[txt(v) for v in re.findall(r'(?s)<span[^>]*id=.__tab_[^>]*>(.*?)</span>', x)]}", flush=True)
        c = re.search(r'(?s)<select[^>]*ddlCENTRE_DE_RATTACHEMENT00.*?</select>', x).group(0); centres = re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', c); print(f"[cm] valeurs {[v for v, _ in centres[:4]]}", flush=True)
        i = x.find('id="TabContainer3_TabPanelList"'); z = x[i:i + 60000]; j = z.find('class="ajax__tab_panel"', 200); z = z[:j if j > 0 else None]
        print(f"[cm] onglet liste, textes {txt(re.sub(r'(?s)<select.*?</select>', '', z))[:900]!r} ; boutons {re.findall(r'<input[^>]*type=.submit[^>]*>', z)[:4]}", flush=True)
        ong = [k for k, v in enumerate(re.findall(r'id="(TabContainer3_TabPanel\w*?)" ', x))]
        for nom, niu, rs, ce, prefixe in (("raison sociale", "", "BANK", "", "List"), ("NIU M05", "M05", "", "", "List"), ("un centre", "", "", centres[4][0], "List"), ("fiche, raison sociale", "", "BANK", "", "Card")):
            s0, P = ("00", "TabContainer3$TabPanelList$") if prefixe == "List" else ("", "TabContainer3$TabPanelCard$")
            d = dict(q); d[P + "txtNIU" + s0] = niu; d[P + "txtRAISON_SOCIALE" + s0] = rs; d[P + "btnAfficher" + (s0 or "2")] = "Afficher"
            if ce:
                d[P + "ddlCENTRE_DE_RATTACHEMENT" + s0] = ce
            b, h, t = ouvre(d); y = b.decode("utf-8", "replace"); i = y.find('id="TabContainer3_TabPanel' + prefixe + '"'); z = re.sub(r"(?s)<select.*?</select>", "", y[i:]); j = z.find('class="ajax__tab_panel"', 200); z = z[:j if j > 0 else None]
            cel = [[txt(v) for v in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", z)]
            print(f"[cm] {nom} : {t:.1f}s {len(y)} car. ; onglet {len(z)} car. ; messages {[txt(v) for v in re.findall(r'(?s)<span[^>]*(?:Err|errorMessage|Nb|Count)[^>]*>(.*?)</span>', y) if txt(v)][:5]} ; {len(cel)} lignes ; {[masque(str(v))[:200] for v in cel if len(v) >= 4][:4]} ; texte {masque(txt(z))[:300]!r}", flush=True)
    except Exception as e:
        print(f"[cm] {type(e).__name__} {str(e)[:160]}", flush=True)
    r = subprocess.run(["curl", "-sSIL", "-m", "60", "-A", UA["User-Agent"], "https://download.fbr.gov.pk/IT/ATL_IT.xlsx"], capture_output=True, text=True); print(f"[pk] curl {r.returncode} {re.findall(r'(?i)^(?:HTTP.*|content-length.*|last-modified.*|content-type.*)', r.stdout, re.M)} {r.stderr[:200]!r}", flush=True)
    c = ssl.create_default_context(); c.set_ciphers("DEFAULT@SECLEVEL=1"); c.options |= 0x4   # certificat toujours vérifié
    try:
        with urllib.request.urlopen(urllib.request.Request("https://download.fbr.gov.pk/IT/ATL_IT.xlsx", headers=UA, method="HEAD"), timeout=60, context=c) as r:
            print(f"[pk] python {r.status} {dict(r.headers)}", flush=True)
    except Exception as e:
        print(f"[pk] python {type(e).__name__} {str(e)[:160]}", flush=True)


def sondes36():   # 22.12 (11h) : Cameroun, recherche par début de numéro (M + mois + année = personne morale) : volume et colonnes ; Pakistan : version de chiffrement du serveur
    import http.cookiejar, subprocess
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).replace("&nbsp;", "").strip()
    U = "https://teledeclaration-dgi.cm/modules/immatriculation/Consultation/listecontribuable.aspx"; P = "TabContainer3$TabPanelCard$"
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def ouvre(d=None):
        time.sleep(5); t = time.time()
        with op.open(urllib.request.Request(U, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=U)), timeout=280) as r:
            return r.read().decode("utf-8", "replace"), time.time() - t
    try:
        q = _aspx(ouvre()[0])
        for niu in ("M0120", "M0124", "M0625", "M0905", "M0195", "M1226", "M01202"):
            y, t = ouvre({**q, P + "txtNIU": niu, P + "btnAfficher2": "Afficher"}); i = y.find('id="TabContainer3_TabPanelCard"'); z = re.sub(r"(?s)<select.*?</select>", "", y[i:]); j = z.find('class="ajax__tab_panel"', 200); z = z[:j if j > 0 else None]
            cel = [[txt(v) for v in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", z)]; cel = [v for v in cel if len(v) >= 8]; r = [v for v in cel if re.match(r"\d+$", v[0])]
            print(f"[cm] {niu} : {t:.1f}s {len(y)} car. ; {[txt(v) for v in re.findall(r'(?s)<span[^>]*(?:Err|errorMessage|Nb|Count)[^>]*>(.*?)</span>', y) if txt(v)][:3]} ; {len(r)} lignes ; en-tête {[v for v in cel if v not in r][:1]} ; longueurs {set(len(v) for v in r)} ; bon début {sum(1 for v in r if v[3].startswith(niu))} ; régimes {pd.Series([v[5] for v in r]).value_counts().head(6).to_dict() if r else ''} ; col. 7 {pd.Series([masque(v[7]) for v in r]).value_counts().head(3).to_dict() if r else ''} ; col. 8 {pd.Series([masque(v[8]) for v in r]).value_counts().head(3).to_dict() if r else ''} ; vides {[sum(1 for v in r if not v[k]) for k in range(8)]}", flush=True)
    except Exception as e:
        print(f"[cm] {type(e).__name__} {str(e)[:160]}", flush=True)
    for v in (["--tls-max", "1.2"], ["--tls-max", "1.2", "--ciphers", "DEFAULT@SECLEVEL=0", "--tlsv1.0"]):
        r = subprocess.run(["curl", "-sSI", "-m", "60", *v, "-A", UA["User-Agent"], "https://download.fbr.gov.pk/IT/ATL_IT.xlsx"], capture_output=True, text=True); print(f"[pk] curl {v} : {r.returncode} {r.stdout[:300]!r} {r.stderr[:150]!r}", flush=True); time.sleep(3)


def cameroun():
    """22.12 : Direction générale des impôts, « Fichier national des contribuables », consultation publique et gratuite, sans captcha ni compte (robots.txt absent).
    Recherche par début de numéro : M + mois + année d'immatriculation = personnes morales. Les personnes physiques (P…) ne sont ni demandées ni gardées.
    Le site annonce le nombre de réponses : une page dont le compte ne correspond pas est relue."""
    import http.cookiejar, html as H
    U = "https://teledeclaration-dgi.cm/modules/immatriculation/Consultation/listecontribuable.aspx"; P = "TabContainer3$TabPanelCard$"; S = {}
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c)).replace("\xa0", " ")).strip()
    L = Lente("cm", [f"M{m:02d}{a:02d}" for a in [*range(int(time.strftime("%y")), -1, -1), *range(99, 59, -1)] for m in range(12, 0, -1)] + [f"M01{a:02d}" for a in range(59, 26, -1)] + ["M00"], 4.0)
    def ouvre(d=None):
        L.attendre()
        with S["op"].open(urllib.request.Request(U, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=U)), timeout=280) as r:
            return r.read().decode("utf-8", "replace")
    def lire(niu):
        for essai in range(4):
            try:
                if "q" not in S:
                    S["op"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); x = ouvre(); S["q"] = _aspx(x)
                    c = re.search(r"(?s)<select[^>]*ddlCENTRE_DE_RATTACHEMENT00.*?</select>", x).group(0)
                    L.e["centres"] = {txt(n).split(" : ", 1)[1].upper(): txt(n).split(" : ", 1)[0].title() for n in re.findall(r"<option[^>]*>([^<]*)", c) if " : " in n}
                y = ouvre({**S["q"], P + "txtNIU": niu, P + "btnAfficher2": "Afficher"}); i = y.index('id="TabContainer3_TabPanelCard"'); z = y[i:]; j = z.find('class="ajax__tab_panel"', 200); z = z[:j if j > 0 else None]
                n = int(re.sub(r"\D", "", re.search(r">\s*([\d\s\u00a0\u202f.,]+)contribuables?\b", H.unescape(z)).group(1))); r = []
                for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", z):
                    c = [txt(v) for v in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]
                    if len(c) == 10 and c[0].isdigit():
                        r.append(c)
                if len(r) != n:
                    raise ValueError(f"{len(r)} lignes lues sur {n}")
                return r
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except Exception as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[cm] {niu} : {err}", flush=True); S.pop("q", None); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus correctement")
    while L.tour():
        q = L.e["file"][0]; r = lire(q)
        for c in r:
            if c[3].startswith("M"):   # jamais une personne physique ; ni quartier ni lieu-dit
                L.e["vus"][c[3]] = [c[1], c[4], c[5], c[6], c[7]]
        L.e["file"].pop(0)
        if r and q[1:3] == "01" and 27 <= int(q[3:] or 0) <= 59:   # année ancienne : les autres mois seulement si janvier existe
            L.e["file"] += [f"M{m:02d}{q[3:]}" for m in range(2, 13)]
        L.e.setdefault("par_an", {}); L.e["par_an"][q[3:]] = L.e["par_an"].get(q[3:], 0) + len(r)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "activite_brute", "regime", "centre", "v"])
    if len(d) < 80000:
        L.stop(f"{len(d)} personnes morales seulement, récolte jugée incomplète")
    a = d["numero"].str[3:5].astype(int); d["date_debut"] = [f"{(2000 if y <= 26 else 1900) + y}-{m}-01" if "01" <= m <= "12" else None for y, m in zip(a, d["numero"].str[1:3])]
    d["ville"] = d["v"].str.title().where(d["v"].ne(""), d["centre"].str.upper().map(L.e["centres"])); F = r"(?i)\b(S\.?A\.?R\.?L\.?U?|S\.?A\.?S\.?U?|S\.?A\.?U?|SCI|SCP|SNC|SCS|GIE|GIC|COOP(?:ERATIVE)?|SCOOPS|COOP-?CA|ASSOCIATION|FONDATION|ONG|SYNDICAT|MUTUELLE|EGLISE|LYCEE|ECOLE|COMMUNE|PROJET)\b\.?"
    f = d["nom"].str.findall(F).str[-1].str.upper().str.replace(r"[.\s-]", "", regex=True); d["forme_brute"] = f.where(f.notna(), d["regime"].str.upper().where(d["regime"].str.contains("LUCRATIF", case=False)))
    print(f"[cm] {len(d)} personnes morales ; par année {dict(sorted(L.e['par_an'].items()))} ; régimes {d['regime'].str.upper().value_counts().head(6).to_dict()} ; formes {d['forme_brute'].value_counts(dropna=False).head(16).to_dict()} ; villes {d['ville'].value_counts().head(8).to_dict()} ; sans ville {int(d['ville'].isna().sum())} ; centres inconnus {d.loc[d['ville'].isna(), 'centre'].value_counts().head(8).to_dict()}", flush=True)
    d["statut"] = "actif"; d["pays"] = "cm"; d["id"] = "cm:" + d["numero"]; d["individuelle"] = False; d["source"] = "Direction générale des impôts du Cameroun, Fichier national des contribuables"; d["licence"] = "consultation publique gratuite"
    try:   # 22.12 : liste officielle des inactifs
        d = cm_ajout(d, cm_inactifs())
    except Exception as e:   # liste retirée du site : on reprend les inactives déjà connues
        print(f"[cm] liste des inactifs non lue ({type(e).__name__} {str(e)[:80]}), ancienne liste gardée", flush=True); r2().download_file("openfirm-site", "_state/europe/cm/entreprises.parquet", "/tmp/cm.parquet"); v = pd.read_parquet("/tmp/cm.parquet")
        v = v[v["statut"].eq("autre") & v["numero"].str.startswith("M")]; d = cm_ajout(d, dict(zip(v["numero"], v["nom"])))
    ecrire("cm", avec_gleif("cm", d), {"note": CM_NOTE}); L.fini()


def contexte_chaine(hote, port=443):
    """22.12 : certains serveurs oublient d'envoyer leur certificat intermédiaire. On le prend à l'adresse écrite dans leur certificat, comme un navigateur ;
    la vérification reste entière (racine reconnue, nom, dates)."""
    import ssl, subprocess
    pem = subprocess.run(["openssl", "s_client", "-connect", f"{hote}:{port}", "-servername", hote], input=b"", capture_output=True, timeout=60).stdout.decode("latin-1"); m = re.search(r"-----BEGIN CERTIFICATE-----.*?-----END CERTIFICATE-----", pem, re.S)
    c = ssl.create_default_context(); cert = m.group(0) if m else None
    for _ in range(3):
        if not cert:
            break
        t = subprocess.run(["openssl", "x509", "-noout", "-text"], input=cert.encode(), capture_output=True).stdout.decode(); u = re.search(r"CA Issuers - URI:(http\S+)", t)
        if not u:
            break
        b = get(u.group(1), 60); q = subprocess.run(["openssl", "x509", "-inform", "PEM" if b.startswith(b"-----") else "DER"], input=b, capture_output=True).stdout.decode()
        if not q:
            q = subprocess.run(["openssl", "pkcs7", "-inform", "DER", "-print_certs"], input=b, capture_output=True).stdout.decode()
        if not q or "Issuer" in t and re.search(r"Issuer: (.*)", t).group(1) == re.search(r"Subject: (.*)", t).group(1):
            break
        c.load_verify_locations(cadata=q); c.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN; cert = q   # la chaîne doit toujours finir sur une racine du système
    return c


def sondes37():   # 22.12 (11h30) : Brunei (forme de la demande), Timor oriental (listes publiées), serveurs à chaîne de certificats incomplète (Arménie, Rwanda, Éthiopie, Malawi, Trinité, Gambie)
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    B = "https://www.ocp.mofe.gov.bn"; dec = lambda b: (b or b"").decode("utf-8", "replace")
    x = dec(voir("bn", B + "/")[0]); js = {s: dec(voir("bn", urllib.parse.urljoin(B, s))[0]) for s in sorted(set(re.findall(r'(/_nuxt/[0-9a-z]+[.]js)', x)))}
    for s, y in js.items():
        for m in list(re.finditer(r"baseURL|browserBaseURL", y))[:3]:
            print(f"[bn] {s} : {y[max(0, m.start() - 120):m.start() + 160]!r}", flush=True)
        m = re.search(r'\{[^{}]*\b38:"([0-9a-f]+)"[^{}]*\}', y)
        if m:
            z = dec(voir("bn", f"{B}/_nuxt/{m.group(1)}.js")[0]); print(f"[bn] page de recherche {len(z)} car. captcha={'captcha' in z.lower()} ; {[z[max(0, k.start() - 700):k.start() + 500] for k in re.finditer('dispatch', z)][:3]}", flush=True)
    x = dec(voir("tl", "https://serve.gov.tl/listcompaniesregistered")[0]); print(f"[tl] {[[txt(v)[:90] for v in re.findall(r'(?s)<t[dh][^>]*>(.*?)</t[dh]>', l)] for l in re.findall(r'(?s)<tr[^>]*>(.*?)</tr>', x)][:12]} ; fichiers {sorted(set(re.findall(r'href=.([^ >]+?[.](?:pdf|xlsx?|csv|docx?))', x)))[:30]}", flush=True)
    for nom, h, ch in (("am", "www.e-register.am", "/en/search"), ("am2", "data.gov.am", "/"), ("rw", "org.rdb.rw", "/busregonline"), ("et", "etrade.gov.et", "/"), ("mw", "www.registrargeneral.gov.mw", "/"), ("tt", "rgd.legalaffairs.gov.tt", "/"), ("gm", "www.moj.gov.gm", "/"), ("tn", "data.gov.tn", "/api/3/action/package_search?q=registre+entreprises&rows=20")):
        try:
            c = contexte_chaine(h)
            for u in ("/robots.txt", ch):
                time.sleep(3)
                try:
                    with urllib.request.urlopen(urllib.request.Request(f"https://{h}{u}", headers=UA), timeout=60, context=c) as r:
                        y = r.read(3000000).decode("utf-8", "replace")
                    print(f"[{nom}] {u} {len(y)} car. captcha={'captcha' in y.lower()} ; {txt(y)[:350]!r} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+?).[ >]', y)[:15]} ; scripts {[q for q in re.findall(r'<script[^>]+src=.([^ >]+?).[ >]', y) if 'google' not in q][:6]}", flush=True)
                except urllib.error.HTTPError as e:
                    print(f"[{nom}] {u} HTTP {e.code}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:200]}", flush=True)


def sondes38():   # 22.12 (11h40) : Brunei (adresse de base et champs de la demande), Éthiopie (etrade.gov.et : quelles recherches publiques ?)
    dec = lambda b: (b or b"").decode("utf-8", "replace"); B = "https://www.ocp.mofe.gov.bn"
    x = dec(voir("bn", B + "/")[0]); print(f"[bn] réglages {[x[max(0, m.start() - 200):m.start() + 300] for m in re.finditer('browserBaseURL', x)][:1]}", flush=True)
    for s in sorted(set(re.findall(r'(/_nuxt/[0-9a-z]+[.]js)', x))):
        y = dec(voir("bn", urllib.parse.urljoin(B, s))[0])
        for k in ("entity_search", "getSearch", "SearchResult", "search_text", "searchText", "searchInput"):
            for m in list(re.finditer(k, y))[:3]:
                print(f"[bn] {s} {k} : {y[max(0, m.start() - 260):m.start() + 420]!r}", flush=True)
        m = re.search(r'\{[^{}]*\b38:"([0-9a-f]+)"[^{}]*\}', y)
        if m:
            print(f"[bn] page {dec(voir('bn', f'{B}/_nuxt/{m.group(1)}.js')[0])[:4300]!r}", flush=True)
    b, _, _ = voir("et", "https://etrade.gov.et/robots.txt"); x = ""
    try:
        c = contexte_chaine("etrade.gov.et"); g = lambda u: urllib.request.urlopen(urllib.request.Request("https://etrade.gov.et/" + u, headers=UA), timeout=90, context=c).read().decode("utf-8", "replace")
        m = re.search(r"main[.][0-9a-f]+[.]js", g("")); time.sleep(2); y = g(m.group(0))
        print(f"[et] {len(y)} car. captcha={'captcha' in y.lower()} ; adresses {sorted(set(re.findall(r'[\"\'`/]((?:api|Api)/[A-Za-z0-9_/.-]+)', y)))[:120]}", flush=True)
        for k in ("ByName", "TradeName", "ByTin"):
            for q in list(re.finditer(k, y))[:3]:
                print(f"[et] {k} : {y[max(0, q.start() - 200):q.start() + 200]!r}", flush=True)
    except Exception as e:
        print(f"[et] {type(e).__name__} {str(e)[:200]}", flush=True)


def sondes39():   # 22.12 (11h45) : Brunei, vraie page de recherche (eservices.ocp.mofe.gov.bn/public/search) : règles, captcha, forme de la demande
    dec = lambda b: (b or b"").decode("utf-8", "replace"); E = "https://eservices.ocp.mofe.gov.bn"
    for h in (E, "https://gw.ocp.mofe.gov.bn", "https://ocp.mofe.gov.bn"):
        print(f"[bn] robots {h} {dec(voir('bn', h + '/robots.txt')[0])[:300]!r}", flush=True)
    x = dec(voir("bn", E + "/public/search")[0]); js = re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x); print(f"[bn] {len(x)} car. ; scripts {js[:15]} ; {x[-900:]!r}", flush=True)
    for s in js[:10]:
        if "google" in s:
            continue
        y = dec(voir("bn", urllib.parse.urljoin(E + "/public/search", s))[0]); print(f"[bn] {s[-50:]} {len(y)} car. captcha={'captcha' in y.lower()} ; adresses {sorted(set(re.findall(r'[\"\'`]((?:https?://[a-z.]*bn)?/?[a-z0-9_/-]*(?:search|entit)[a-zA-Z0-9_/?=-]*)[\"\'`]', y)))[:40]}", flush=True)
        for m in list(re.finditer(r"(?i)entity_search|public/search|recaptcha|searchEntit", y))[:6]:
            print(f"[bn]   {y[max(0, m.start() - 250):m.start() + 350]!r}", flush=True)


def sondes40():   # 22.12 (12h) : Brunei, champs de la demande publique (sans compte)
    dec = lambda b: (b or b"").decode("utf-8", "replace"); E = "https://eservices.ocp.mofe.gov.bn"
    x = dec(voir("bn", E + "/public/search")[0]); js = re.findall(r'<script[^>]+src=["\']?(/_nuxt/[^ >"\']+)', x)
    for s in js:
        y = dec(voir("bn", E + s)[0])
        for m in re.finditer(r'\b(6|93):"([0-9a-f]{6,})"', y):
            z = dec(voir("bn", f"{E}/_nuxt/{m.group(2)}.js")[0]); print(f"[bn] morceau {m.group(1)} {len(z)} car. captcha={'captcha' in z.lower()} : {[z[max(0, k.start() - 500):k.start() + 700] for k in re.finditer('entitySearch|payload|pageSize|PageSize', z)][:4]}", flush=True)
        for m in list(re.finditer(r"/public/api/entitySearch", y))[:2]:
            print(f"[bn] {s} : {y[max(0, m.start() - 900):m.start() + 900]!r}", flush=True)


def sondes41():   # 22.12 (12h) : Brunei, essai de la recherche publique (comptes et noms de champs seulement) et conditions d'usage
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); G = "https://gw.ocp.mofe.gov.bn/public/api/entitySearch"
    base = {"searchType": 1, "basicSearchValue": "", "searchOperator": 2, "registerType": 0, "entityTypeId": 0, "entityStatus": 0, "dateSelectionOption": 0, "startDate": None, "endDate": None, "businessActivityId": 0, "pagination": {"page": 1, "pageSize": 50}, "isPageLoad": False}
    H = {"Content-Type": "application/json", "Accept": "application/json", "Origin": "https://eservices.ocp.mofe.gov.bn", "Referer": "https://eservices.ocp.mofe.gov.bn/public/search"}
    def forme(j, p=0):
        if isinstance(j, dict):
            return {k: forme(v, p + 1) for k, v in j.items()}
        if isinstance(j, list):
            return [len(j)] + [forme(v, p + 1) for v in j[:1]]
        return masque(j)[:30] if isinstance(j, str) else j
    for nom, q in (("rien", {}), ("mot", {"basicSearchValue": "trading"}), ("avancé, sociétés", {"searchType": 2, "registerType": 2}), ("noms commerciaux", {"searchType": 2, "registerType": 1}), ("dates", {"searchType": 2, "dateSelectionOption": 4, "startDate": "2021-03-01T00:00:00.000Z", "endDate": "2021-03-31T00:00:00.000Z"}), ("sociétés, page 3 de 200", {"searchType": 2, "registerType": 2, "pagination": {"page": 3, "pageSize": 200}})):
        b, h, d = voir("bn", G, data=json.dumps({**base, **q}).encode(), h=H, pause=4.0)
        if b:
            try:
                j = json.loads(b); print(f"[bn] {nom} : {d:.1f}s {len(b)} o ; {str(forme(j))[:1300]}", flush=True)
            except Exception:
                print(f"[bn] {nom} : {b[:200]!r}", flush=True)
    x = dec(voir("bn", "https://ocp.mofe.gov.bn/")[0]); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c))
    print(f"[bn] liens {[l for l in sorted(set(re.findall(r'href=.([^ >]+?).[ >]', x))) if re.search('(?i)term|polic|discl|cond', l)]}", flush=True)
    for s in sorted(set(re.findall(r'(/_nuxt/[0-9a-z]+[.]js)', x))):
        y = dec(voir("bn", "https://ocp.mofe.gov.bn" + s)[0])
        for m in list(re.finditer(r"(?i)scrap|automated|data mining|commercial purpose|reproduc|terms of use", y))[:6]:
            print(f"[bn] conditions {s} : {txt(y[max(0, m.start() - 200):m.start() + 300])!r}", flush=True)


def sondes42():   # 22.12 (12h) : Guinée (colonnes, tri, volume par jour) ; Somalie (réserves du robots.txt, conditions, forme d'une fiche) ; textes masqués
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); G = "https://synergui.apipguinee.com/annonces-legales"
    try:
        x = op.open(urllib.request.Request(G, headers=UA), timeout=60).read().decode("utf-8", "replace"); tk = re.search(r'recherche_annonce_legale\[_token\]"[^>]*value="([^"]*)"', x)
        lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); print(f"[gn] en-tête {[txt(v) for v in re.findall(r'(?s)<th[^>]*>(.*?)</th>', lg[0])]} ; ligne {[masque(txt(v))[:60] for v in re.findall(r'(?s)<td[^>]*>(.*?)</td>', lg[1])]}", flush=True)
        for du, au, f in (("2025-12-01", "2025-12-31", ""), ("2026-01-01", "2026-01-31", ""), ("2026-02-02", "2026-02-02", ""), ("2026-04-14", "2026-04-14", ""), ("2026-10-13", "2026-10-13", ""), ("2026-10-13", "2026-10-14", ""), ("2026-10-13", "2026-10-14", "1"), ("2026-10-13", "2026-10-14", "3"), ("2026-10-13", "2026-10-14", "4"), ("2026-10-01", "2026-10-31", "6")):
            time.sleep(3); q = dict(dateDebut=du, dateFin=au, numeroRCCM="", formeJuridique=f, sigle="", denomination="", _token=tk.group(1) if tk else "")
            y = op.open(urllib.request.Request(G, data=urllib.parse.urlencode({f"recherche_annonce_legale[{k}]": v for k, v in q.items()}).encode(), headers=UA), timeout=120).read().decode("utf-8", "replace")
            lg = [[txt(v) for v in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)]; lg = [v for v in lg if len(v) >= 4]
            print(f"[gn] {du} {au} forme {f or '-'} : {len(lg)} lignes ; dates {pd.Series([v[3] for v in lg]).value_counts().head(3).to_dict() if lg else ''}", flush=True)
    except Exception as e:
        print(f"[gn] {type(e).__name__} {str(e)[:120]}", flush=True)
    b, _, _ = voir("so", "https://ebusiness.gov.so/robots.txt"); r = (b or b"").decode("utf-8", "replace"); print(f"[so] robots {[l for l in r.splitlines() if l.strip() and not l.startswith('#')][:15]}", flush=True)
    b, _, _ = voir("so", "https://ebusiness.gov.so/sitemap.xml"); x = (b or b"").decode("utf-8", "replace"); l = [u for u in re.findall(r"<loc>([^<]*)", x) if "/businesses/" not in u]; print(f"[so] autres pages {l[:25]}", flush=True)
    for u in [u for u in l if re.search("term|privacy|polic", u)][:2]:
        t = txt((voir("so", u)[0] or b"").decode("utf-8", "replace")); print(f"[so] {u} : {[t[max(0, m.start() - 200):m.start() + 250] for m in re.finditer(r'(?i)scrap|automat|bulk|commercial|crawl', t)][:6]}", flush=True)


def sondes43():   # 22.12 (12h) : Somalie, forme de la recherche et d'une fiche (textes masqués, étiquettes seulement)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " | ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c))).strip()
    b, _, _ = voir("so", "https://ebusiness.gov.so/sitemap.xml"); x = (b or b"").decode("utf-8", "replace"); l = [u for u in re.findall(r"<loc>([^<]*)", x) if "/businesses/" in u]; n = sorted(int(re.search(r"/businesses/(\d+)", u).group(1)) for u in l); print(f"[so] fiches du plan : {len(l)}, numéros {n[:3]} à {n[-3:]} ; forme {masque(l[0])}", flush=True)
    for u in l[:2]:
        x = (voir("so", u, pause=4.0)[0] or b"").decode("utf-8", "replace"); i = x.find("<main"); t = txt(x[max(0, i):]); print(f"[so] fiche : étiquettes {[e.strip() for e in re.findall(r'[|]\s*([A-Z][A-Za-z /]{2,28}):?\s*[|]', t)][:40]} ; {masque(t)[:700]}", flush=True)
    vus = set()
    for q in ("company", "general", "trading", "group", "limited", "construction"):
        for p in range(1, 4):
            x = (voir("so", f"https://ebusiness.gov.so/verify/search?q={q}&page={p}", pause=4.0)[0] or b"").decode("utf-8", "replace"); k = set(re.findall(r"/businesses/(\d+)", x)); vus |= k
            print(f"[so] {q} page {p} : {len(k)} fiches, dont {len(k & set(map(str, n)))} dans le plan ; cumul {len(vus)}", flush=True)
            if len(k) < 20:
                break
    print(f"[so] numéros vus {sorted(map(int, vus))[:3]} à {sorted(map(int, vus))[-3:]}", flush=True)


def guinee():
    """22.12 : APIP Guinée (guichet unique), annonces légales des nouvelles immatriculations (synergui.apipguinee.com, sans captcha, robots.txt absent).
    30 lignes au plus par réponse : un jour à la fois, puis par forme juridique si le jour est plus chargé. Partiel : les annonces ne remontent qu'à fin 2025."""
    import http.cookiejar, datetime, html as H
    G = "https://synergui.apipguinee.com/annonces-legales"; D, J = datetime.date, datetime.timedelta; S = {}; L = Lente("gn", [], 2.5)
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    MOIS = {m: i + 1 for i, m in enumerate("janvier février mars avril mai juin juillet août septembre octobre novembre décembre".split())}
    if not L.e.get("jour"):
        L.e.update(jour=str(D.today()), vides=0, coupes=[], file=["jours"])
    def lire(jour, forme=""):
        for essai in range(4):
            try:
                if "op" not in S:
                    S["op"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); L.attendre()
                    x = S["op"].open(urllib.request.Request(G, headers=UA), timeout=60).read().decode("utf-8", "replace"); S["tk"] = re.search(r'recherche_annonce_legale\[_token\]"[^>]*value="([^"]*)"', x).group(1)
                    s = re.search(r'(?s)<select[^>]*formeJuridique.*?</select>', x).group(0); S["formes"] = {v: txt(n) for v, n in re.findall(r'<option[^>]*value="(\d+)"[^>]*>([^<]*)', s)}
                q = dict(dateDebut=str(jour), dateFin=str(jour + J(1)), numeroRCCM="", formeJuridique=forme, sigle="", denomination="", _token=S["tk"]); L.attendre()
                y = S["op"].open(urllib.request.Request(G, data=urllib.parse.urlencode({f"recherche_annonce_legale[{k}]": v for k, v in q.items()}).encode(), headers=UA), timeout=120).read().decode("utf-8", "replace")
                if "recherche_annonce_legale" not in y:
                    raise ValueError("page sans formulaire")
                r = [[txt(v) for v in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)]; return [v for v in r if len(v) >= 4]
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except Exception as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[gn] {jour} : {err}", flush=True); S.clear(); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    def garder(r):
        for c in r:
            if c[2]:
                m = re.match(r"(\d+)\S* (\w+) (\d{4})", c[3].lower()); L.e["vus"][c[2]] = [c[0], c[1], f"{m.group(3)}-{MOIS[m.group(2)]:02d}-{int(m.group(1)):02d}" if m and m.group(2) in MOIS else None]
    while L.tour():
        j = D.fromisoformat(L.e["jour"]); r = lire(j); garder(r)
        if len(r) >= 30:
            for f in S["formes"]:
                k = lire(j, f); garder(k)
                if len(k) >= 30:
                    L.e["coupes"].append(f"{j} forme {f}")
        L.e["vides"] = 0 if r else L.e["vides"] + 1; L.e["jour"] = str(j - J(1))
        if L.e["vides"] >= 60:
            L.e["file"] = []
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "forme_brute", "date_debut"])
    print(f"[gn] {len(d)} immatriculations ; listes incomplètes {len(L.e['coupes'])} {L.e['coupes'][:5]} ; par mois {d['date_debut'].str[:7].value_counts().sort_index().to_dict()} ; formes {d['forme_brute'].value_counts().to_dict()}", flush=True)
    if len(d) < 5000:
        L.stop(f"{len(d)} immatriculations seulement, récolte jugée incomplète")
    d["statut"] = "autre"; d["individuelle"] = d["forme_brute"].str.contains("Individuelle|Entreprenant", case=False, na=False)
    d["pays"] = "gn"; d["id"] = "gn:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "APIP Guinée, annonces légales (synergui.apipguinee.com)"; d["licence"] = "annonces légales publiques"
    ecrire("gn", avec_gleif("gn", d), {"note": "seulement les immatriculations annoncées depuis juin 2025 ; statut actuel non fourni", "listes_incompletes": len(L.e["coupes"])}); L.fini()


def somalie():
    """22.12 : eBusiness Somalia (registre fédéral), fiches publiques données par le plan du site (sitemap.xml) ; ni compte ni captcha, aucune réserve dans le robots.txt."""
    import html as H
    x = get("https://ebusiness.gov.so/sitemap.xml").decode("utf-8", "replace"); l = sorted(set(u for u in re.findall(r"<loc>([^<]*)", x) if "/businesses/" in u)); print(f"[so] {len(l)} fiches dans le plan du site", flush=True)
    if len(l) < 300:
        raise RuntimeError(f"Somalie : {len(l)} fiches seulement dans le plan, rien n'est lu")
    r, mal = [], 0
    for u in l:
        time.sleep(3)
        try:
            y = get(u, 60).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise RuntimeError(f"Somalie : le site répond {e.code}, arrêt, rien n'est écrit")
            mal += 1; continue
        except Exception:
            mal += 1; continue
        t = [H.unescape(v).strip() for v in re.sub(r"<[^>]+>", "\x00", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", y[max(0, y.find("<main")):])).split("\x00")]; t = [re.sub(r"\s+", " ", v) for v in t if v.strip()]
        n = u.rstrip("/").rsplit("/", 1)[1]; ap = lambda e: t[t.index(e) + 1] if e in t and t.index(e) + 1 < len(t) else None
        if n not in t:
            mal += 1; continue
        i = t.index(n); r.append((n, t[i - 1], t[i + 1], ap("Business type"), ap("Incorporated"), ap("Registered address"), ap("Activities")))
    d = pd.DataFrame(r, columns=["numero", "nom", "etat", "forme_brute", "date_debut", "adr", "activite_brute"]); print(f"[so] {len(d)} lues, {mal} illisibles ; statuts {d['etat'].value_counts().head(6).to_dict()} ; formes {d['forme_brute'].value_counts().head(8).to_dict()} ; dates {d['date_debut'].fillna('').str.replace(r'[0-9]', '9', regex=True).value_counts().head(3).to_dict()} ; parties d'adresse {d['adr'].fillna('').str.count(',').value_counts().to_dict()} ; avant-dernière {d['adr'].fillna('').str.split(',').str[-2].str.strip().value_counts().head(6).to_dict()}", flush=True)
    if len(d) < 0.9 * len(l):
        raise RuntimeError(f"Somalie : {mal} fiches illisibles, rien n'est écrit")
    d["statut"] = d["etat"].str.lower().map({"active": "actif"}).fillna("autre"); d["ville"] = d["adr"].fillna("").str.split(",").str[-2].str.strip()
    d["date_debut"] = pd.to_datetime(d["date_debut"], errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d"); d["pays"] = "so"; d["id"] = "so:" + d["numero"]; d["individuelle"] = d["forme_brute"].fillna("").str.contains("Sole", case=False); d["source"] = "eBusiness Somalia (ebusiness.gov.so), registre fédéral"; d["licence"] = "consultation publique"
    ecrire("so", avec_gleif("so", d), {"note": "registre fédéral en ligne, encore peu rempli : toutes les fiches publiques"})


def sondes44():   # 22.12 (12h30) : Hong Kong, pourquoi les listes CSV ne se lisent pas (en-têtes) et forme des adresses (morceaux fréquents seulement)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    for y in ("RNC063L_20241230.csv", "RNC063L_20261207.csv", "RNC063L_20220103.csv"):
        b, h, d = voir("hk", "https://www.cr.gov.hk/docs/wrpt/RNC063/" + y, taille=30000000)
        if b:
            print(f"[hk] {y} {len(b)} o ; début {b[:12]!r}", flush=True)
            for enc in ("utf-8-sig", "utf-16", "big5hkscs"):
                try:
                    l = b.decode(enc).splitlines(); print(f"[hk] {enc} : {len(l)} lignes ; {[(v if i < 5 else masque(v))[:260] for i, v in enumerate(l[:8])]}", flush=True); break
                except Exception as e:
                    print(f"[hk] {enc} : {type(e).__name__}", flush=True)
    b, _, _ = voir("hk", "https://www.cr.gov.hk/docs/wrpt/RNC063/wk_new&changednamecoys_20190107.xls", taille=30000000)
    if b:
        for n, d in pd.read_excel(io.BytesIO(b), dtype=str, header=None, sheet_name=None).items():
            print(f"[hk] xls feuille {n} {d.shape} : {[[(str(v) if i < 6 else masque(str(v)))[:50] for v in r] for i, r in enumerate(d.head(9).fillna('').values.tolist())]}", flush=True)
    r2().download_file("openfirm-site", "_state/europe/hk-avance/vus.parquet", "/tmp/v.parquet"); v = pd.read_parquet("/tmp/v.parquet"); a = v["adr"].fillna("").str.upper()
    import collections
    c = collections.Counter(); c1 = collections.Counter()
    for t in a.sample(20000, random_state=1):
        w = [q.strip() for q in re.split(r"[,\n]", t) if q.strip()]; c.update(w[-3:-1]); c1.update(w[-1:])
    print(f"[hk] {len(v)} adresses ; fins {c1.most_common(25)} ; avant {c.most_common(60)} ; longueur moyenne {a.str.len().mean():.0f} ; vides {int(a.eq('').sum())}", flush=True)


def sondes45():   # 22.12 (12h30) : Hong Kong, adresses des listes et lignes d'en-tête des anciens fichiers
    import collections
    u = collections.Counter(); ex = {}
    for q in ("newly+incorporated", "RNC063", "list+of+newly+incorporated+registered+companies"):
        b, _, _ = voir("hk", f"https://data.gov.hk/en-data/api/3/action/package_search?q={q}&rows=30")
        for r in (json.loads(b)["result"]["results"] if b else []):
            for x in r["resources"]:
                m = re.search(r"wrpt/(.*)_(20\d{6})\.(csv|xls)$", x.get("url") or "")
                if m:
                    u[(m.group(1), m.group(3), m.group(2)[:4])] += 1; ex.setdefault((m.group(1), m.group(3)), x["url"])
    print(f"[hk] {sorted(u.items())}", flush=True)
    for w in list(ex.values())[:8]:
        b, _, _ = voir("hk", w.replace("http://", "https://"), taille=30000000)
        if b and w.endswith("xls"):
            for n, d in list(pd.read_excel(io.BytesIO(b), dtype=str, header=None, sheet_name=None).items())[:3]:
                print(f"[hk] {w[-50:]} feuille {n} {d.shape} : {[[re.sub(r'[0-9]', '9', str(v))[:60] for v in r] for r in d.fillna('').values.tolist()[:14] if any(re.search('(?i)name|number|date|編號|名稱', str(v)) for v in r)][:4]}", flush=True)
        elif b:
            print(f"[hk] {w[-50:]} : {b.decode('utf-8-sig', 'replace').splitlines()[:1]}", flush=True)


def sondes46():   # 22.12 (13h) : Arménie (nouveau portail e-register.moj.am) : règles, captcha, forme de la recherche
    dec = lambda b: (b or b"").decode("utf-8", "replace"); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    B = "https://e-register.moj.am"
    print(f"[am] robots {dec(voir('am', B + '/robots.txt')[0])[:600]!r}", flush=True)
    x = dec(voir("am", B + "/en/search")[0]); js = [q for q in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if "google" not in q]
    print(f"[am] {len(x)} car. captcha={'captcha' in x.lower()} ; {txt(x)[:600]!r} ; formulaires {re.findall(r'<form[^>]*>', x)[:4]} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+?).[ >]', x)[:20]} ; scripts {js[:12]} ; conditions {[l for l in re.findall(r'href=.([^ >]+?).[ >]', x) if re.search('(?i)term|polic|cond', l)][:5]}", flush=True)
    for s in js[:14]:
        y = dec(voir("am", urllib.parse.urljoin(B, s))[0]); a = sorted(set(re.findall(r'[\"\'`]([^\"\'` ]*(?:api/|/search)[^\"\'` ]*)[\"\'`]', y)))
        if a or "captcha" in y.lower():
            print(f"[am] {s[-45:]} {len(y)} car. captcha={'captcha' in y.lower()} ; {a[:30]}", flush=True)
    for q in ("/en/search?name=bank", "/en/search?search=bank", "/en/search?q=bank"):
        x = dec(voir("am", B + q, pause=4.0)[0]); print(f"[am] {q} : {len(x)} car. ; fiches {len(set(re.findall(r'/companies?/([0-9a-z-]+)', x)))} ; pages {sorted(set(re.findall(r'page=([0-9]+)', x)), key=int)[-2:]} ; {re.findall(r'(?i)(?:found|results?|total)[^<]{0,60}', txt(x))[:3]}", flush=True)


def sondes47():   # 22.12 (13h) : Arménie, page « Company search » : adresse, champs, forme du résultat (textes masqués)
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c))).strip()
    B = "https://e-register.moj.am"
    x = dec(voir("am", B + "/en")[0]) or dec(voir("am", B + "/")[0]); l = sorted(set(re.findall(r'href="([^"]+)"', x))); print(f"[am] liens {[u for u in l if not re.search('css|png|ico|svg', u)][:50]}", flush=True)
    c = [u for u in l if re.search("(?i)compan", u)]; print(f"[am] page des sociétés {c}", flush=True)
    for u in c[:2]:
        y = dec(voir("am", urllib.parse.urljoin(B, u), pause=4.0)[0]); f = re.findall(r"(?s)<form.*?</form>", y)
        print(f"[am] {u} : {len(y)} car. captcha={'captcha' in y.lower()} ; formulaires {[re.sub(chr(92) + 's+', ' ', v)[:1500] for v in f[:3]]} ; htmx {re.findall(r'(?:hx|data)-[a-z-]+=.[^ >]{3,90}', y)[:15]}", flush=True)
        n = re.findall(r'<input[^>]*name="([^"]+)"', " ".join(f)); print(f"[am] champs {n}", flush=True)
        for k in [v for v in n if "csrf" not in v][:3]:
            z = dec(voir("am", urllib.parse.urljoin(B, u) + "?" + urllib.parse.urlencode({k: "բանկ"}), pause=4.0)[0]); print(f"[am] {k} : {len(z)} car. ; liens de fiche {[masque(v) for v in sorted(set(re.findall(r'href=.([^ >]*compan[^ >]*)', z)))[:6]]} ; pages {sorted(set(re.findall(r'page=([0-9]+)', z)), key=int)[-3:]} ; {masque(txt(z))[250:900]!r}", flush=True)


def sondes48():   # 22.12 (13h) : Arménie, recherche de sociétés : volume, pages, colonnes (textes masqués) ; règles sur les données personnelles
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c))).strip()
    B = "https://e-register.moj.am"
    print(f"[am] données personnelles {txt(dec(voir('am', B + '/en/personal-data-processing')[0]))[300:2300]!r}", flush=True)
    for q in ("բանկ", "ԲԱՆԿ", "ա", "01", "0100", "286", "286.110", "", "bank", "ՍՊԸ"):
        z = dec(voir("am", B + "/en/search/companies?" + urllib.parse.urlencode({"query": q}), pause=5.0)[0]); m = z[z.find("<main"):] if "<main" in z else z; li = [v for v in re.findall(r'href=.([^ >"\']+)', m) if re.search("compan", v)]
        print(f"[am] « {q} » : {len(z)} car. ; liens {len(li)} {[masque(v) for v in li[:2]]} ; pages {sorted(set(re.findall(r'page=([0-9]+)', z)), key=int)[-3:]} ; {re.findall(r'(?i)[^<>]{0,40}(?:found|results?|total)[^<>]{0,60}', m)[:4]} ; texte {masque(txt(m))[:350]!r}", flush=True)
        if q == "բանկ":
            i = z.find("/companies/"); print(f"[am] un bloc : {masque(re.sub(chr(92) + 's+', ' ', z[max(0, i - 900):i + 1500]))}", flush=True)


def sondes49():   # 22.12 (13h15) : Arménie, plafond de réponses et étiquettes d'une fiche (textes masqués)
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c, j=" ": re.sub(r"\s+", " ", re.sub(r"<[^>]+>", j, re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c))).strip()
    B = "https://e-register.moj.am"; ids = []; n = []
    for q in ("շին", "տրա", "ինվ", "գրո", "ան ", "ում", "gro", "trade", "յան", "ներ", "123", "ա ա"):
        t = time.time(); z = dec(voir("am", B + "/en/search/companies?" + urllib.parse.urlencode({"query": q}), pause=4.0)[0]); l = re.findall(r'href="/en/companies/(\d+)"[^>]*>(.*?)</a>', z, re.S); n += [txt(v) for _, v in l]; ids += [i for i, _ in l]
        print(f"[am] « {q} » : {re.findall(r'Search results [(][^)]*[)]', z)} ; {len(l)} liens ; {time.time() - t - 4:.1f}s ; message {masque(txt(z[z.find('<main'):]))[:120] if not l else ''}", flush=True)
    print(f"[am] {len(set(ids))} fiches ; longueurs de numéro {pd.Series([len(i) for i in set(ids)]).value_counts().to_dict()} ; début {pd.Series([i[:2] for i in set(ids)]).value_counts().head(12).to_dict()} ; fins de nom {pd.Series([v.split()[-1][:20] for v in n if v]).value_counts().head(14).to_dict()} ; avec quillemets {sum('«' in v or '&' in v for v in n)}", flush=True)
    for i in ids[:1] + ids[len(ids) // 2:len(ids) // 2 + 1] + ids[-1:]:
        z = dec(voir("am", f"{B}/en/companies/{i}", pause=4.0)[0]); m = z[z.find("<main"):]; t = txt(m, " | ")
        print(f"[am] fiche {len(z)} car. ; étiquettes {[e.strip() for e in re.findall(r'[|]\s*([A-Z][A-Za-z /()-]{3,45}):?\s*(?=[|])', t)][:45]} ; dl {re.findall(r'<(?:dt|th|label)[^>]*>([^<]{2,50})', m)[:20]} ; {masque(t)[:900]}", flush=True)


def armenie():
    """22.12 : registre d'État des personnes morales, ministère de la Justice (e-register.moj.am), recherche publique et gratuite, ni compte ni captcha, robots.txt « Allow: / ».
    1) liste : 200 réponses au plus par recherche, par morceau du nom ; on cherche les morceaux les plus fréquents des noms de sociétés déjà lus, plus longs quand la réponse est pleine,
    jusqu'à ce que les recherches n'apportent presque plus rien. Les entrepreneurs individuels ne sont pas gardés. 2) fiches : statut, numéro, date, adresse, une par une, en plusieurs passages. La base est réécrite à chaque passage."""
    import html as H, collections
    B = "https://e-register.moj.am"; txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip(); L = Lente("am", [], 1.2); E = L.e
    AR, LA, CY, DI = "աբգդեզէըթժիլխծկհձղճմյնշոչպջռսվտրցւփքօֆև", "abcdefghijklmnopqrstuvwxyz", "абвгдежзиклмнопрстуфхцчшщэюя", "0123456789"
    def page(u):
        for essai in range(7):
            L.attendre()
            try:
                return get(B + u, 90).decode("utf-8", "replace")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    base(); L.stop(f"le site répond {e.code}, arrêt")
                if e.code == 404:   # 22.12 : le site entier a répondu 404 pendant deux heures et le code l'avait pris pour des réponses vides
                    try:
                        L.attendre(); get(B + "/", 60); return ""   # l'accueil répond : cette page-là n'existe vraiment pas
                    except Exception:
                        pass
                err = f"HTTP {e.code}"
            except Exception as e:
                err = type(e).__name__
            E["erreurs"] = E.get("erreurs", 0) + 1; time.sleep(30 * (essai + 1))   # 22.12 : une coupure de cinq minutes avait arrêté le 1er passage
        L.stop(f"le site ne répond plus ({err})")
    def cherche(q):
        x = page("/hy/search/companies?" + urllib.parse.urlencode({"query": q}))
        return [(i, txt(n)) for i, n in re.findall(r'(?s)href="/hy/companies/(\d+)"[^>]*>(.*?)</a>', x)]
    def base():
        """Écrit la base avec ce qui est connu (jamais avant la fin de la liste)."""
        if E["phase"] != 2:
            return
        d = pd.DataFrame([(k, *v) for k, v in E["vus"].items()], columns=["numero", "nom", "etat", "reg", "date_debut", "adr"]); lus = d["etat"].notna()
        print(f"[am] {len(d)} personnes morales, {int(lus.sum())} fiches lues ; statuts {d['etat'].fillna('(pas lue)').str.replace(r'[0-9]', '9', regex=True).str[:150].value_counts().head(8).to_dict()}", flush=True)
        n = d["nom"].str.replace(r"[«»\"“”„]", " ", regex=True).str.strip(); d["forme_brute"] = n.str.split().str[-1].str.upper().where(d["nom"].str.contains(r"[»\"”]\s*\S", regex=True)); FO = d["forme_brute"].value_counts(); d.loc[d["forme_brute"].map(FO).fillna(0) < 20, "forme_brute"] = None
        print(f"[am] formes {FO.head(24).to_dict()}", flush=True); e = d["etat"].fillna("").str.lower()
        d["statut"] = ["autre" if not x else ("actif" if "no information" in x else ("radie" if re.search("liquidat|terminat|dissol|remov|deregist", x) and not re.search("process", x) else "autre")) for x in e]
        p = d["adr"].fillna("").str.split(","); mor = [[w.strip() for w in v if w.strip() and w.strip().upper() not in ("AM", "ARMENIA")] for v in p]; d["code_postal"] = [next((w for w in v if re.match(r"\d{4}$", w)), None) for v in mor]; mor = [[w for w in v if not re.match(r"\d{4}$", w)] for v in mor]
        d["ville"] = [(v[-2] if len(v) > 1 and not re.search(r"\d", v[-2]) else v[-1]) if v and not re.search(r"\d", v[-1]) else None for v in mor]; d["date_debut"] = pd.to_datetime(d["date_debut"], errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d")
        print(f"[am] villes {d['ville'].value_counts().head(8).to_dict()} ; dates {int(d['date_debut'].notna().sum())}", flush=True)
        d["numero_registre"] = d["reg"]; d["individuelle"] = False; d["pays"] = "am"; d["id"] = "am:" + d["numero"]; d["source"] = "Registre d'État des personnes morales, ministère de la Justice d'Arménie (e-register.moj.am)"; d["licence"] = "consultation publique gratuite"
        ecrire("am", avec_gleif("am", d.reset_index(drop=True)), {"note": "personnes morales ; entrepreneurs individuels non repris ; statut « autre » = fiche pas encore lue", "fiches_lues": int(lus.sum())})
    if "phase" not in E:
        E.update(phase=1, faites={}, file=[a + b for S in (AR, LA) for a in S for b in S], recents=[])
    if E["phase"] == 2 and "reprise_404" not in E:   # 22.12 : recherches vides à cause de la panne, à refaire (ces morceaux viennent de noms réels) ; les fiches non lues aussi
        n0 = len(E["faites"]); E["faites"] = {q: v for q, v in E["faites"].items() if v or len(q) < 3}; E.update(reprise_404=n0 - len(E["faites"]), phase=1, file=[])
        print(f"[am] reprise : {E['reprise_404']} recherches vides à refaire", flush=True)
    if E["phase"] == 1:   # la recherche porte sur n'importe quel morceau du nom, et les entrepreneurs individuels saturent les réponses
        def poser(q):     # deux lettres sont acceptées si l'on ajoute un guillemet (le site l'ignore)
            av = len(E["vus"]); l = cherche(q if len(q) > 2 else "«" + q); E["faites"][q] = len(l)
            for i, n in l:
                if i not in E["vus"] and not re.search(r"\bԱՁ$|\bSP$", n):   # jamais un entrepreneur individuel
                    E["vus"][i] = [n, None, None, None, None]
            return len(E["vus"]) - av
        while True:
            neufs = 0; k = 0
            while E["file"] and L.tour():
                neufs += poser(E["file"][0]); E["file"].pop(0); k += 1
            print(f"[am] {len(E['faites'])} recherches, {len(E['vus'])} personnes morales, dont {neufs} nouvelles sur les {k} dernières ; pleines {sum(1 for v in E['faites'].values() if v >= 200)}", flush=True)
            if k >= 250 and neufs < 0.05 * k or len(E["faites"]) > 60000:
                break
            F = E["faites"]; plein = lambda q: F.get(q, 0) >= 200   # prochains morceaux : les plus fréquents dans les noms déjà lus, dont les parties plus courtes débordent
            for _ in range(12):   # 22.12 : un morceau déjà vu dans 200 noms déborderait à coup sûr : on passe aux morceaux plus longs sans le demander au site
                c = collections.Counter()
                for v in E["vus"].values():
                    n = re.sub(r"[«»\"“”„]", " ", v[0].lower()); n = re.sub(r"\s+", " ", n).strip().rsplit(" ", 1)[0]; vu = set()
                    for i in range(len(n) - 2):
                        for t in range(3, 13):
                            q = n[i:i + t]
                            if len(q) < t or q[0] == " " or q[-1] == " ":
                                continue
                            if q not in F:
                                if t == 3 or plein(q[:-1]) or plein(q[1:]):
                                    vu.add(q)
                                break
                            if not plein(q):
                                break
                    c.update(vu)
                gros = [q for q, z in c.items() if z >= 200]
                if not gros:
                    break
                F.update({q: 200 for q in gros})
            E["file"] = [q for q, _ in c.most_common(300)]
            if not E["file"]:
                break
        print(f"[am] liste finie : {len(E['vus'])} personnes morales, {len(E['faites'])} recherches", flush=True)
        if len(E["vus"]) < 40000:
            L.stop(f"{len(E['vus'])} personnes morales seulement, liste jugée incomplète")
        E["phase"] = 2; E["file"] = sorted(E["vus"], reverse=True); L.garder()
    try:
        while L.tour():
            i = E["file"][0]; x = page(f"/en/companies/{i}"); m = x[x.find("<main"):] if "<main" in x else x; t = [H.unescape(v).strip() for v in re.sub(r"<[^>]+>", "\x00", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", m)).split("\x00")]; t = [re.sub(r"\s+", " ", v) for v in t if v.strip()]
            ap = lambda e: next((t[k + 1] for k, v in enumerate(t[:-1]) if v.rstrip(":") == e), None)
            if x and "Registration number" in m:
                c = ap("Company Status"); c = t[t.index("Search legal person data") + 1] if "Search legal person data" in t and c in (None, "Common information") else c
                E["vus"][i] = [E["vus"][i][0], c, ap("Registration number"), ap("Registration date"), ap("Address")]
            E["file"].pop(0)
    except RuntimeError as e:
        if "temps du passage" in str(e):
            base(); print(f"[am] passage fini, {len(E['file'])} fiches restantes", flush=True); return
        raise
    base(); L.fini()


def sondes50():   # 22.12 (13h45) : Ouzbékistan (portail de données ouvertes), Samoa et Salomon (conditions et recherche publique) ; textes masqués
    dec = lambda b: (b or b"").decode("utf-8", "replace"); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c))).strip()
    for h in ("https://data.egov.uz", "https://data.gov.uz", "https://stat.uz"):
        print(f"[uz] robots {h} {dec(voir('uz', h + '/robots.txt')[0])[:200]!r}", flush=True)
        x = dec(voir("uz", h + "/")[0]); print(f"[uz] {h} {len(x)} car. captcha={'captcha' in x.lower()} ; {txt(x)[:250]!r} ; api {sorted(set(re.findall(r'[\"\'`](/?api/[^\"\'` ]+)', x)))[:12]} ; scripts {re.findall(r'<script[^>]+src=.([^ >]+?).[ >]', x)[:6]}", flush=True)
    for nom, h in (("ws", "https://businessregistries.gov.ws"), ("ws", "https://www.businessregistries.gov.ws"), ("sb", "https://www.solomonbusinessregistry.gov.sb")):
        x = dec(voir(nom, h + "/")[0]); l = sorted(set(re.findall(r'href=["\']([^"\' ]+)', x))); print(f"[{nom}] {h} {len(x)} car. ; {[u for u in l if re.search('(?i)search|term|disclaim|condition|privacy|viewInstance|relay', u)][:20]}", flush=True)
        for u in [u for u in l if re.search("(?i)terms|disclaim|conditions", u)][:2]:
            t = txt(dec(voir(nom, urllib.parse.urljoin(h, u))[0])); print(f"[{nom}] conditions {u} : {[t[max(0, m.start() - 250):m.start() + 300] for m in re.finditer(r'(?i)scrap|automat|bulk|commercial purpose|robot|reproduc|harvest|data mining', t)][:6]}", flush=True)


def sondes51():   # 22.12 (14h) : Samoa, Salomon, Niue (même logiciel) : recherche publique de sociétés ; Ouzbékistan : jeux sur les personnes morales ; textes masqués
    import http.cookiejar, html as H
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c)))).strip()
    for nom, h in (("ws", "https://www.businessregistries.gov.ws"), ("sb", "https://www.solomonbusinessregistry.gov.sb"), ("nu", "https://www.companies.gov.nu")):
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def ouvre(u, d=None):
            time.sleep(4)
            with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=UA), timeout=90) as r:
                return r.read(6000000).decode("utf-8", "replace"), r.geturl()
        try:
            x, _ = ouvre(h + ("/companies/how-to-search-companies/searching-for-a-company/" if nom == "sb" else "/companies/how-to-search/searching-for-a-company/" if nom == "ws" else "/"))
            l = [H.unescape(u) for u in sorted(set(re.findall(r'href=["\']([^"\' ]+)', x))) if re.search("master|relay|viewInstance", u)]; print(f"[{nom}] liens du registre {l[:12]}", flush=True)
            c = [u for u in l if re.search("(?i)search|compan", u) and "secure" not in u] or [u for u in l if "secure" not in u]
            for u in c[:2]:
                y, g = ouvre(urllib.parse.urljoin(h, u)); print(f"[{nom}] {u} -> {g[-90:]} ; {len(y)} car. captcha={'captcha' in y.lower()} ; {txt(y)[:300]!r} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+?).[ >]', y)[:25]} ; conditions {[v for v in re.findall(r'href=.([^ >]+)', y) if re.search('(?i)terms|condit', v)][:3]}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:150]}", flush=True)
    x = dec(voir("uz", "https://data.egov.uz/sitemap.xml")[0]); u = re.findall(r"<loc>([^<]*)", x); print(f"[uz] plan : {len(u)} adresses {u[:4]}", flush=True)
    x = dec(voir("uz", "https://data.egov.uz/")[0])
    for s in re.findall(r'<script[^>]+src=.(/_nuxt/[^ >]+?[.]js)', x):
        y = dec(voir("uz", "https://data.egov.uz" + s)[0]); a = sorted(set(re.findall(r'[\"\'`]([^\"\'` ]*(?:apiclient|apiPartner|/api)[^\"\'` ]*)[\"\'`]', y)))
        if a:
            print(f"[uz] {s} : {a[:40]}", flush=True)


def sondes52():   # 22.12 (14h) : Samoa et Salomon, lien public « Company Search », formulaire et un essai ; Ouzbékistan, adresses de l'API publique ; textes masqués
    import http.cookiejar, html as H, collections
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", c)))).strip()
    for nom, u0 in (("ws", "https://www.businessregistries.gov.ws/samoa-master/auth/logon.html"), ("sb", "https://www.solomonbusinessregistry.gov.sb/sb-master/auth/logon.html")):
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def ouvre(u, d=None):
            time.sleep(4)
            with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=UA), timeout=90) as r:
                return r.read(6000000).decode("utf-8", "replace"), r.geturl()
        try:
            x, g = ouvre(u0); l = [(H.unescape(a), txt(t)) for a, t in re.findall(r'(?s)<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', x)]; c = [a for a, t in l if re.search(r"(?i)^(company search|search for company)$", t)]; print(f"[{nom}] liens de recherche {c[:3]}", flush=True)
            y, g = ouvre(urllib.parse.urljoin(g, c[0])); i = y.find("<form"); f = y[i:]; print(f"[{nom}] {g[-80:]} {len(y)} car. captcha={'captcha' in y.lower()} ; formulaire {re.findall(r'<form[^>]*>', y)[:2]} ; champs {re.findall(r'<(?:input|select|button)[^>]*>', f)[:30]}", flush=True)
            print(f"[{nom}] texte {txt(f)[:700]!r} ; envoi {re.findall(r'(?:onclick|data-[a-z-]+)=.[^>]{0,160}earch[^>]{0,80}', f)[:4]}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:150]}", flush=True)
    x = dec(voir("uz", "https://data.egov.uz/")[0]); vus = set()
    for s in re.findall(r'<script[^>]+src=.(/_nuxt/[^ >]+?[.]js)', x):
        y = dec(voir("uz", "https://data.egov.uz" + s)[0]); vus |= set(re.findall(r"api[A-Z][a-zA-Z]*/[A-Za-z/]+(?:[?][A-Za-z=&]+)?", y)); m = re.search(r'\{(?:\d+:"[0-9a-f]{5,9}",?){5,}\}', y)
        if m:
            print(f"[uz] morceaux {len(re.findall(':', m.group(0)))}", flush=True)
            for h in re.findall(r'"([0-9a-f]{5,9})"', m.group(0))[:45]:
                z = dec(voir("uz", f"https://data.egov.uz/_nuxt/{h}.js", pause=1.2)[0]); vus |= set(re.findall(r"api[A-Z][a-zA-Z]*/[A-Za-z/]+(?:[?][A-Za-z=&]+)?", z))
    print(f"[uz] adresses {sorted(vus)}", flush=True)


def sondes53():   # 22.12 (14h30) : Samoa et Salomon dans un vrai navigateur : volume, pages, forme d'une ligne (textes masqués)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, b, _ = _chrome()
    for nom, u, lib in (("ws", "https://www.businessregistries.gov.ws/samoa-master/auth/logon.html", "Company Search"), ("sb", "https://www.solomonbusinessregistry.gov.sb/sb-master/auth/logon.html", "Search for Company")):
        try:
            pg = b.new_page(user_agent=UA["User-Agent"]); pg.goto(u, wait_until="networkidle", timeout=90000); h = pg.evaluate("(t)=>[...document.querySelectorAll('a')].filter(a=>a.textContent.trim()==t).map(a=>a.href)[0]", lib); time.sleep(3)
            pg.goto(h, wait_until="networkidle", timeout=90000)
            for q in ("a", "company", "", "201"):
                time.sleep(4); pg.fill("#QueryString", q); pg.click("button.appSearchButton"); pg.wait_for_load_state("networkidle"); time.sleep(3)
                r = pg.evaluate("""()=>{const t=document.querySelector('#viewInstanceForm')||document.body; const g=c=>[...document.querySelectorAll(c)]; return {rec:g('[class*=ecord],[class*=aging],[class*=esultCount]').slice(0,12).map(e=>e.className+' = '+e.innerText.slice(0,90)), sel:g('select').map(e=>e.name+':'+[...e.options].slice(0,9).map(o=>o.text).join('|')), lignes:g('[class*=registerItemSearch-results-page-line],[class*=esultItem],[class*=appRepeaterRowContent]').length, un:(g('[class*=appRepeaterRowContent],[class*=registerItemSearch-results-page-line]')[0]||{}).outerHTML, suiv:g('a[class*=ext],button[class*=ext]').map(e=>e.className).slice(0,4), txt:t.innerText.slice(-900)}}""")
                print(f"[{nom}] « {q} » : lignes {r['lignes']} ; {r['rec'][:8]} ; choix {r['sel'][:4]} ; suivant {r['suiv']} ; {masque(re.sub(chr(92) + 's+', ' ', r['txt']))[:300] if not r['lignes'] else ''}", flush=True)
                if r["un"] and q == "a":
                    print(f"[{nom}] une ligne : {re.sub(r'>([^<]+)<', lambda m: '>' + masque(m.group(1)) + '<', re.sub(chr(92) + 's+', ' ', r['un']))[:2500]}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:300]}", flush=True)
    b.close(); p.stop()


def catalyst(cc, u, lien, registres, source, mini, cherches=(*"aeiouy", *"0123456789", "limited", "ltd"), actifs="regist"):
    """22.12 : registres tenus avec le logiciel Catalyst (Samoa, Îles Salomon) : recherche publique, sans compte ni captcha, robots.txt absent, aucune interdiction trouvée dans les pages d'aide.
    Recherche par lettre et par chiffre, 200 lignes par page, 3 s entre deux pages, dans un vrai navigateur (la page l'exige)."""
    p, b, _ = _chrome(); pg = b.new_page(user_agent=UA["User-Agent"]); vus = {}; t0 = time.time(); montre = [True]; manques = []
    LIRE = """()=>[...document.querySelectorAll('.registerItemSearch-results-page-line')].map(e=>{const t=c=>{const x=e.querySelector(c);return x?x.textContent.trim():null}; const o={badge:(e.querySelector('abbr')||{}).title||null, nom:t('.viewMenu a'), adr:t('.ItemAddress .appAttrValue')};
      e.querySelectorAll('.appMinimalAttr').forEach(a=>{const l=a.querySelector('.appMinimalLabel'),v=a.querySelector('.appMinimalValue'); if(l&&v&&l.textContent.trim()) o['@'+l.textContent.trim()]=v.textContent.trim()}); return o})"""
    def pause():
        pg.wait_for_load_state("networkidle", timeout=90000); time.sleep(3)
    def attendre(avant):
        for _ in range(40):   # la page se remplace sans se recharger : on attend que la 1re ligne change
            time.sleep(0.5); l = pg.evaluate(LIRE)
            if l and l[0]["nom"] != avant:
                time.sleep(2.5); return pg.evaluate(LIRE)
        return pg.evaluate(LIRE)
    pg.goto(u, wait_until="networkidle", timeout=90000); h = pg.evaluate("(t)=>[...document.querySelectorAll('a')].filter(a=>a.textContent.trim()==t).map(a=>a.href)[0]", lien); time.sleep(3)
    for q in cherches:
        if h:
            pg.goto(h, wait_until="networkidle", timeout=90000)
        else:   # Lesotho : un bouton de la page d'accueil, pas un lien
            pg.goto(u, wait_until="networkidle", timeout=90000); time.sleep(3); pg.get_by_role("button", name=lien, exact=True).first.click(); pause()
        pg.wait_for_selector("#QueryString", timeout=60000); time.sleep(3); pg.fill("#QueryString", q); pg.click("button.appSearchButton"); pause(); l = pg.evaluate(LIRE)
        if not l:
            continue
        s = pg.evaluate("()=>{const x=[...document.querySelectorAll('select')].filter(e=>[...e.options].some(o=>o.text=='200'))[0]; if(!x) return null; x.setAttribute('data-taille','1'); return [...x.options].filter(o=>o.text=='200')[0].value}")
        if s is not None:
            pg.select_option("select[data-taille]", s); pause(); l = pg.evaluate(LIRE)
        tot = pg.evaluate("()=>{const m=document.body.innerText.match(/([0-9][0-9,]*) Results?/i); return m?+m[1].replace(/,/g,''):null}")
        taille = 200
        if s is None:   # 24.12 (Lesotho) : pas de page de 200, on prend la plus grande proposée
            o = pg.evaluate("()=>{const x=[...document.querySelectorAll('select')].map(e=>[e,[...e.options].filter(o=>/^[0-9]+$/.test(o.text.trim()))]).filter(v=>v[1].length>1&&v[1].length==v[0].options.length)[0]; if(!x) return null; x[0].setAttribute('data-taille','1'); const m=x[1].sort((a,b)=>b.text-a.text)[0]; return [m.value,+m.text]}"); taille = len(l)
            if o:
                pg.select_option("select[data-taille]", o[0]); pause(); time.sleep(5); l = pg.evaluate(LIRE); taille = max(len(l), taille)
            if montre:
                print(f"[{cc}] taille de page {taille}, choix {o}", flush=True)
        for _ in range(60):   # 22.12 (Îles Vierges) : la page de 200 lignes met plusieurs secondes à remplacer celle de 10
            if tot is None or len(l) >= min(tot, 200) or s is None:
                break
            time.sleep(1); l = pg.evaluate(LIRE)
        info = pg.evaluate("()=>[...document.querySelectorAll('[class*=agerBanner],[class*=appPager]')].map(e=>e.className+' = '+e.innerText.replace(/\\s+/g,' ').slice(0,120)).slice(0,4)"); av, n, pages = len(vus), 0, 0
        while True:
            pages += 1; n += len(l)
            for o in l:
                m = re.match(r"(?s)(.*?)\s*\(([^()]+)\)\s*$", o["nom"] or "")
                if m:
                    vus[m.group(2).strip()] = [re.sub(r"\s+", " ", m.group(1)), o["badge"], o["adr"] or next((v for k, v in o.items() if k[0] == "@" and "Principal Office" in k), None)] + [next((v for k, v in o.items() if k[0] == "@" and re.search(c, k, re.I)), None) for c in ("status", "date", "type|sub")]
            if montre and l:
                print(f"[{cc}] champs {sorted(k for k in l[0])} ; pages {info}", flush=True); montre.clear()
            if len(l) < taille or (tot and n >= tot) or time.time() - t0 > 4 * 3600:
                break
            c = pg.evaluate("()=>{const x=[...document.querySelectorAll('a,button')].filter(e=>(/next/i.test(e.textContent)||/next/i.test(e.className+' '+(e.parentElement||{}).className))&&!/assistive|disabled/i.test(e.className+' '+(e.parentElement||{}).className)&&e.offsetParent); if(!x.length) return null; x[0].setAttribute('data-suite','1'); return x[0].className}")
            if c is None:
                break
            pg.click("[data-suite]"); prem = l[0]["nom"]; l = attendre(prem)
            if not l or l[0]["nom"] == prem:
                print(f"[{cc}] page suivante sans effet après {pages} pages ({c[:60]})", flush=True); break
        print(f"[{cc}] « {q} » : {n} lignes sur {tot} en {pages} pages, {len(vus) - av} nouvelles, total {len(vus)}", flush=True)
        if tot and n < 0.98 * tot:
            manques.append(f"{q} {n}/{tot}")
    b.close(); p.stop()
    d = pd.DataFrame([(k, *v) for k, v in vus.items()], columns=["numero", "nom", "registre", "adr", "etat", "date_debut", "type"])
    print(f"[{cc}] registres {d['registre'].value_counts().to_dict()} ; statuts {d['etat'].value_counts().head(8).to_dict()} ; types {d['type'].value_counts().head(8).to_dict()}", flush=True)
    d = d[d["registre"].isin(registres)].copy(); print(f"[{cc}] listes incomplètes {manques}", flush=True)
    if len(manques) > 2:
        raise RuntimeError(f"{cc} : {len(manques)} listes incomplètes, rien n'est écrit")
    if len(d) < mini:
        raise RuntimeError(f"{cc} : {len(d)} entités seulement, rien n'est écrit")
    d["statut"] = d["etat"].fillna("").str.lower().map(lambda x: "actif" if re.match(actifs, x) else ("radie" if re.search("remov|ceased|dereg|struck|cancel|expired|dissol|revoked|withdrawn|terminat|merged|convert", x) else "autre")); d["forme_brute"] = d["type"].fillna(d["registre"])
    d["date_debut"] = pd.to_datetime(d["date_debut"], errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d"); d["individuelle"] = d["registre"].eq("Business Names"); d["pays"] = cc; d["id"] = cc + ":" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = source; d["licence"] = "consultation publique gratuite"
    m = d["adr"].fillna("").str.split(",").map(lambda v: [w.strip() for w in v if w.strip() and w.strip() not in ("Samoa", "Solomon Islands")]); d["ville"] = m.map(lambda v: (v[-2] if len(v) > 1 else v[0]) if v else None)
    return d


def samoa():
    d = catalyst("ws", "https://www.businessregistries.gov.ws/samoa-master/auth/logon.html", "Company Search", ["Companies"], "Samoa, Business Registries (businessregistries.gov.ws)", 2200)
    print(f"[ws] villes {d['ville'].value_counts().head(8).to_dict()}", flush=True); ecrire("ws", avec_gleif("ws", d), {"note": "sociétés du registre, recherche publique"})


def iles_vierges_us():
    """22.12 : Îles Vierges américaines, Division of Corporations and Trademarks (registre public « Corporation Search », « without creating a user account ») ; ni captcha ni interdiction trouvée.
    Recherche « commence par », une lettre ou un chiffre à la fois, 200 lignes par page. L'agent et l'adresse complète ne sont pas gardés."""
    if not permis("https://www.corporationsandtrademarks.vi.gov/usvi-master/"):
        raise RuntimeError("vi : interdit par robots.txt")
    d = catalyst("vi", "https://www.corporationsandtrademarks.vi.gov/usvi-master/", "Search for an Entity", ["Corporations Register", "Business Names Register"], "US Virgin Islands, Office of the Lieutenant Governor, Division of Corporations and Trademarks", 15000,
                 cherches=[*"abcdefghijklmnopqrstuvwxyz0123456789"], actifs="regist|active|in good|in exist|exist|current")
    pre = d["nom"].str.extract(r"^([^:]{4,60}: )", expand=False); f = pre.value_counts(normalize=True); f = list(f[f > 0.02].index); print(f"[vi] débuts communs retirés {f}", flush=True)
    for x in f:
        d["nom"] = d["nom"].str.replace(f"^{re.escape(x)}", "", regex=True)
    d["code_postal"] = d["adr"].fillna("").str.extract(r"\b(008[0-9]{2})\b", expand=False)
    d["ville"] = d["code_postal"].map(lambda z: None if not isinstance(z, str) else "Charlotte Amalie" if z[:4] == "0080" else "Christiansted" if z[:4] == "0082" else "Cruz Bay" if z[:4] == "0083" else "Frederiksted" if z[:4] == "0084" else "Kingshill" if z[:4] == "0085" else None)
    d["individuelle"] = d["forme_brute"].fillna("").str.contains("(?i)sole prop"); print(f"[vi] villes {d['ville'].value_counts().to_dict()} ; statuts {d['etat'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(40).to_dict()} ; {d['statut'].value_counts().to_dict()}", flush=True)
    if d["statut"].eq("actif").sum() < 2000:
        raise RuntimeError("vi : statuts non reconnus, rien n'est écrit")
    ecrire("vi", avec_gleif("vi", d), {"note": "registre complet (sociétés et noms commerciaux) ; ville déduite du code postal"})


def salomon():
    d = catalyst("sb", "https://www.solomonbusinessregistry.gov.sb/sb-master/auth/logon.html", "Search for Company", ["Companies", "Business Names"], "Solomon Islands Business Registry", 5000)
    print(f"[sb] villes {d['ville'].value_counts().head(8).to_dict()}", flush=True); ecrire("sb", avec_gleif("sb", d), {"note": "sociétés du registre, recherche publique ; noms commerciaux non repris"})


def sondes54():   # 22.12 (14h45) : Ouzbékistan, titres des jeux de données ouverts sur les entreprises (titres et tailles seulement)
    dec = lambda b: (b or b"").decode("utf-8", "replace"); A = "https://data.egov.uz/"; J = {"Accept": "application/json"}
    for u in ("apiClient/Main/GetSphereList", "apiClient/Ref/GetCategory", "apiClient/main/gettable", "apiClient/main/gettable?Page=1&Limit=10&search=yuridik", "apiClient/Main/GetStructStatistics"):
        b, h, d = voir("uz", A + u, h=J); print(f"[uz] {u} : {h.get('Content-Type')} {len(b or b'')} o ; {dec(b)[:500]!r}", flush=True)
    x = dec(voir("uz", A)[0])
    for s in re.findall(r'<script[^>]+src=.(/_nuxt/[^ >]+?[.]js)', x):
        y = dec(voir("uz", A[:-1] + s)[0]); m = re.search(r'\{(?:\d+:"[0-9a-f]{5,9}",?){5,}\}', y)
        for h in re.findall(r'"([0-9a-f]{5,9})"', m.group(0))[:130] if m else []:
            z = dec(voir("uz", f"{A}_nuxt/{h}.js", pause=1.1)[0])
            for k in list(re.finditer(r"main/gettable|GetMainData|GetByFile[?]", z))[:2]:
                print(f"[uz] {h} : {z[max(0, k.start() - 350):k.start() + 350]!r}", flush=True)


def sondes55():   # 22.12 (15h) : Ouzbékistan, titres des jeux de données ouverts sur les entreprises
    dec = lambda b: (b or b"").decode("utf-8", "replace"); vus = {}
    for t in ("юридических лиц", "субъектов предпринимательства", "реестр предприятий", "перечень предприятий", "yuridik shaxslar", "tadbirkorlik subyektlari", "корхоналар рўйхати", "korxonalar ro‘yxati", "СТИР", "НДС", "ИНН"):
        b, h, d = voir("uz", "https://data.egov.uz/apiClient/main/gettable?" + urllib.parse.urlencode({"limit": 60, "offset": 0, "sortType": 2, "text": t}), h={"Accept": "application/json"})
        try:
            r = json.loads(b)["result"]
        except Exception:
            continue
        n = 0
        for o in r["data"]:
            if o["structId"] not in vus:
                vus[o["structId"]] = o; n += 1
        print(f"[uz] « {t} » : {r['count']} jeux, {n} nouveaux ; clés {list(r['data'][0])[:30] if r['data'] else ''}", flush=True)
    for k, o in vus.items():
        n = o["dataName"].get("rusText") or o["dataName"].get("uzbText") or ""
        if re.search(r"(?i)реестр|перечень|список|субъект|юридическ|предприят|зарегистр", n):
            print(f"[uz] {k} {n[:130]} | {(o.get('orgName') or {}).get('rusText', '')[:50]} | {[f'{a}={str(v)[:12]}' for a, v in o.items() if re.search('(?i)count|date|size', a)][:6]}", flush=True)


def sondes56():   # 22.12 (15h) : Ouzbékistan, « Реестр юридических лиц » et « Реестр плательщиков НДС » (administration fiscale) : taille réelle, colonnes, conditions
    dec = lambda b: (b or b"").decode("utf-8", "replace"); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); A = "https://data.egov.uz/"; J = {"Accept": "application/json", "Content-Type": "application/json"}
    for i in ("610a74471a64fdd0373a8e20", "610a7a901a64fdd0373a8e3a"):
        b, h, d = voir("uz", A + f"apiClient/Main/GetMainData?GuidId={i}", data=json.dumps({"guidId": i, "fields": {}, "limit": 3, "offset": 0}).encode(), h=J)
        try:
            r = json.loads(b)["result"]; print(f"[uz] {i} : nombre {r.get('count')} ; clés {list(r)[:20]} ; ligne {masque(str(r['data'][0]))[:500]}", flush=True)
        except Exception as e:
            print(f"[uz] {i} {type(e).__name__} {masque(dec(b)[:200])}", flush=True)
        b, h, d = voir("uz", A + f"apiData/MainData/GetFileVersions?id={i}", h=J); print(f"[uz] versions {dec(b)[:700]!r}", flush=True)
        try:
            t = telecharger(A + f"apiData/MainData/GetByFile?id={i}&fileType=4&tableType=2", "/tmp/uz.bin"); e = open("/tmp/uz.bin", "rb").read(4000); n = sum(1 for _ in open("/tmp/uz.bin", "rb")); x = dec(e).splitlines()
            print(f"[uz] fichier {t} o, {n} lignes ; en-tête {x[:1]} ; {[masque(v)[:260] for v in x[1:4]]}", flush=True)
        except Exception as e:
            print(f"[uz] fichier {type(e).__name__} {str(e)[:150]}", flush=True)
    for q in ("Реестр юридических лиц", "ЮРИДИК ШАХСЛАР РЕЕСТРИ", "Yuridik shaxslar reyestri", "Реестр плательщиков"):
        b, _, _ = voir("uz", A + "apiClient/main/gettable?" + urllib.parse.urlencode({"limit": 40, "offset": 0, "sortType": 2, "text": q}), h=J); r = json.loads(b)["result"]
        print(f"[uz] « {q} » {r['count']} : {[(o['structId'], (o['dataName'].get('rusText') or '')[:60], o['fullCount'], str(o['lastUpdate'])[:10]) for o in r['data'] if o['fullCount'] > 3000][:12]}", flush=True)


def ouzbekistan():
    """22.12 : Comité fiscal d'Ouzbékistan, portail national de données ouvertes (data.egov.uz) : « Reestr yuridicheskikh lits » et « Reestr platelchtchikov NDS ».
    PARTIEL : le portail coupe chaque fichier à 65 535 lignes (limite d'Excel). Personnes morales seulement (numéro fiscal qui commence par 2 ou 3)."""
    U = "https://data.egov.uz/apiData/MainData/GetByFile?id={}&fileType=4&tableType=2"; T = []
    for i in ("610a74471a64fdd0373a8e20", "610a7a901a64fdd0373a8e3a"):
        z = "/tmp/uz.csv"; telecharger(U.format(i), z); d = pd.read_csv(z, dtype=str, encoding="utf-8-sig", on_bad_lines="skip"); d.columns = [c.strip().lower() for c in d.columns]; T.append(d); time.sleep(3)
        print(f"[uz] {len(d)} lignes ; colonnes {list(d.columns)}", flush=True)
    a, b = T; reg = next(c for c in b.columns if c in ("hudud", "viloyat")); eta = next((c for c in b.columns if "holat" in c), None); prop = lambda c: c.fillna("").str.replace(r"\s+", " ", regex=True).str.strip()
    A = pd.DataFrame({"numero": prop(a["stir"]), "nom": prop(a["korxona nomi"]), "region": prop(a["viloyat"]), "ville": prop(a["tuman"]), "etat": None})
    N = pd.DataFrame({"numero": prop(b["stir"]), "nom": prop(b["korxona nomi"]), "region": prop(b[reg]), "ville": None, "etat": prop(b[eta]) if eta else None})
    print(f"[uz] régions (personnes morales) {A['region'].value_counts().to_dict()} ; régions (TVA) {N['region'].value_counts().head(16).to_dict()} ; états TVA {N['etat'].value_counts().head(6).to_dict()} ; débuts de numéro {A['numero'].str[:1].value_counts().to_dict()} {N['numero'].str[:1].value_counts().to_dict()}", flush=True)
    A["etat"] = A["numero"].map(N.drop_duplicates("numero").set_index("numero")["etat"]); d = pd.concat([A, N], ignore_index=True); d = d[d["numero"].str.match(r"^[23]\d{8}$") & d["nom"].ne("")].drop_duplicates("numero")
    n = d["nom"].str.upper().str.replace(r"[‘’ʻʼ`´]", "'", regex=True); F = r"(MAS'?ULIYATI CHEKLANGAN JAMIYAT|MCHJ|MChJ|OILAVIY KORXONA|XUSUSIY KORXONA|FERMER XO'?JALIGI|AKSIYADORLIK JAMIYATI|QO'?SHMA KORXONA|UNITAR KORXONA|DEHQON XO'?JALIGI|KOOPERATIV|DAVLAT|FILIAL|JAMOAT FONDI|OOO|ООО|МЧЖ|ХУСУСИЙ КОРХОНА|ОИЛАВИЙ КОРХОНА|ФЕРМЕР ХУЖАЛИГИ|ФЕРМЕР ХЎЖАЛИГИ|МАСЪУЛИЯТИ ЧЕКЛАНГАН ЖАМИЯТ|АКЦИЯДОРЛИК ЖАМИЯТИ)"
    d["forme_brute"] = n.str.extract(F, expand=False).replace({"MASULIYATI CHEKLANGAN JAMIYAT": "MCHJ", "MAS'ULIYATI CHEKLANGAN JAMIYAT": "MCHJ", "МЧЖ": "MCHJ", "МАСЪУЛИЯТИ ЧЕКЛАНГАН ЖАМИЯТ": "MCHJ", "OOO": "MCHJ", "ООО": "MCHJ"}); d["ville"] = d["ville"].fillna(d["region"])
    print(f"[uz] {len(d)} personnes morales ; formes {d['forme_brute'].value_counts(dropna=False).head(16).to_dict()}", flush=True)
    if len(d) < 60000:
        raise RuntimeError(f"Ouzbékistan : {len(d)} personnes morales seulement, rien n'est écrit")
    d["statut"] = d["etat"].fillna("").eq("Active").map({True: "actif", False: "autre"}); d["pays"] = "uz"; d["id"] = "uz:" + d["numero"]; d["individuelle"] = False; d["source"] = "Comité fiscal d'Ouzbékistan (data.egov.uz)"; d["licence"] = "données ouvertes data.egov.uz"
    ecrire("uz", avec_gleif("uz", d.reset_index(drop=True)), {"note": "PARTIEL : fichiers officiels coupés à 65 535 lignes ; active = assujettie à la TVA en cours, sinon statut inconnu"})


def togo_ville(d):
    """Siège propre : les mots qui ne sont pas des lieux sont écartés ; à défaut, le greffe du numéro RCCM (LOM, LFW = Lomé, KAR = Kara)."""
    v = d["ville"].fillna("").str.replace(r"(?i)[- ]*togo$", "", regex=True).str.strip(" -.").str.title().replace({"Lome": "Lomé"}); v = v.where(~v.str.contains(r"(?i)social|si[èe]ge|\b(?:rue|tel|quartier|bp|immeuble|boulevard|avenue|face|sis|villa|carrefour|route|bd|von|maison|cit[ée]|au|de|du|la|le|les|l)\b", regex=True) & (v.str.len() > 2))
    g = d["numero_registre"].fillna("").str.extract(r"TG-?([A-Z]{3})", expand=False).map({"LOM": "Lomé", "LFW": "Lomé", "KAR": "Kara", "KRA": "Kara"}); return v.fillna(g)


def togo_corrige():   # 22.12 (12h) : sièges mal lus au premier parcours, corrigés dans la base sans relire le site
    r2().download_file("openfirm-site", "_state/europe/tg/entreprises.parquet", "/tmp/tg.parquet"); d = pd.read_parquet("/tmp/tg.parquet"); m = d["source"].fillna("").str.startswith("CFE")
    print(f"[tg] greffes {d['numero_registre'].fillna('').str.extract(r'TG-?([A-Z]{3})', expand=False).value_counts().head(8).to_dict()} ; années {d['numero_registre'].fillna('').str.extract(r'-(20[0-2][0-9])-', expand=False).value_counts().sort_index().to_dict()}", flush=True)
    d.loc[m, "ville"] = togo_ville(d[m]); print(f"[tg] sièges {d['ville'].value_counts().head(12).to_dict()} ; sans {int(d['ville'].isna().sum())}", flush=True)
    s = r2_json("tg/stats.json", {}); ecrire("tg", d, {k: s[k] for k in ("note", "derniere_annonce") if k in s})


def sondes57():   # 22.12 (14h) : Nouvelle-Calédonie (RIDET) et Polynésie française (RTE), données ouvertes ; petits registres pas encore vus. Textes masqués
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    for ds in ():   # robots.txt de data.gouv.nc interdit /api/ et les téléchargements (lu le 22.12, après la première demande) : décision de Louis, ne plus appeler
        b, h, d = voir("nc", f"https://data.gouv.nc/api/explore/v2.1/catalog/datasets/{ds}")
        if b:
            j = json.loads(b); m = j["metas"]["default"]
            print(f"[nc] {ds} : {m.get('records_count')} lignes ; maj {m.get('data_processed') or m.get('modified')} ; licence {m.get('license')} ; éditeur {m.get('publisher')} ; {re.sub(r'<[^>]+>', ' ', str(m.get('description')))[:900]!r}", flush=True)
            print(f"[nc] champs {[(f['name'], f['label'][:40], f['type']) for f in j['fields']]}", flush=True)
        b, h, d = voir("nc", f"https://data.gouv.nc/api/explore/v2.1/catalog/datasets/{ds}/records?limit=3")
        if b:
            for r in json.loads(b)["results"]:
                print(f"[nc] {({k: masque(str(v))[:40] for k, v in r.items()})}", flush=True)
    b, h, d = voir("nc", "https://data.gouv.nc/robots.txt"); print(f"[nc] robots {(b or b'')[:400]!r}", flush=True)
    b, h, d = voir("pf", "https://www.data.gouv.fr/api/1/datasets/repertoire-des-entreprises/")
    if b:
        j = json.loads(b); print(f"[pf] licence {j.get('license')} ; maj {j.get('last_modified')} ; fréquence {j.get('frequency')} ; {str(j.get('description'))[:1200]!r}", flush=True)
        for r in j["resources"]:
            print(f"[pf] {r['title'][:80]} | {r['format']} | {r.get('filesize')} | {r.get('last_modified')} | {r['url'][:200]}", flush=True)
    from concurrent.futures import ThreadPoolExecutor
    S = [("xk", "https://opendata.rks-gov.net/api/3/action/package_search?q=biznes&rows=20"), ("xk2", "https://arbk.rks-gov.net/robots.txt"), ("mg", "https://www.rcsmada.mg/"), ("mg2", "https://www.rcsmada.mg/robots.txt"), ("bf", "https://www.efn-rccm.bf/"), ("lb", "http://cr.justice.gov.lb/search/res_list.aspx"), ("lb2", "http://cr.justice.gov.lb/robots.txt"),
         ("cw", "https://www.curacao-chamber.cw/services/registry/search-company"), ("cw2", "https://www.curacao-chamber.cw/robots.txt"), ("aw", "https://my.arubachamber.com/register/zoeken"), ("aw2", "https://my.arubachamber.com/robots.txt"), ("sx", "https://chamberofcommerce.sx/"), ("sr", "https://surinamechamber.com/"), ("jm", "https://www.orcjamaica.com/CompanySearch.aspx"), ("ky", "https://online.ciregistry.gov.ky/"),
         ("np", "https://ocr.gov.np/"), ("np2", "https://application.ocr.gov.np/faces/CompanyDetails.jsp"), ("az", "https://opendata.az/api/3/action/package_search?q=vergi&rows=20"), ("hn", "https://www.sar.gob.hn/"), ("gg", "https://portal.guernseyregistry.com/robots.txt"), ("bb", "https://www.businessbarbados.gov.bb/robots.txt"), ("ml", "https://apimali.gov.ml/robots.txt"), ("ne", "https://mde.ne/annonces"),
         ("na", "https://ipsearch.bipa.na/"), ("mz", "https://www.dnrn.gov.mz/"), ("bi", "https://www.investburundi.bi/"), ("cd", "https://eguce.net/robots.txt"), ("cg", "https://www.acpce.cg/"), ("ga", "https://www.anpigabon.com/"), ("sn", "https://www.servicepublic.gouv.sn/"), ("st", "https://gue.gov.st/"), ("gq", "https://ventanillaunica.gob.gq/"), ("bz", "https://bccar.gov.bz/"), ("ag", "https://abipco.gov.ag/companies-compliance/"),
         ("sm", "https://www.registroimprese.sm/"), ("sm2", "https://www.camcom.sm/"), ("mo", "https://www.io.gov.mo/"), ("jo", "https://portal.ccd.gov.jo/"), ("ye", "https://www.moit.gov.ye/"), ("af", "https://afghanistan.revenuedev.org/owner"), ("ir", "https://rrk.ir/robots.txt"), ("dc", "https://opendata.dc.gov/api/search/v1/collections/dataset/items?q=business%20license&limit=10"), ("nauru", "https://naurugov.nr/"), ("pg", "https://www.ipa.gov.pg/")]
    def une(t):
        nom, u = t
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45) as r:
                b = r.read(1500000); x = b.decode("utf-8", "replace"); o = f"[{nom}] {r.headers.get('Content-Type')} fin={r.geturl()[:90] if r.geturl() != u else ''} ; "
                if "/api/3/" in u and x[:1] == "{":
                    j = json.loads(x)["result"]; return o + f"{j['count']} jeux " + " ; ".join(f"{q['title'][:60]} {[(z.get('format'), (z.get('url') or '')[:120], (z.get('last_modified') or '')[:10]) for z in q['resources'][:3]]}" for q in j["results"][:20])
                return o + (repr(b[:300]) if "robots" in u or "/api/" in u else structure(x))
        except urllib.error.HTTPError as e:
            return f"[{nom}] HTTP {e.code}"
        except Exception as e:
            return f"[{nom}] {type(e).__name__} {str(e)[:90]}"
    with ThreadPoolExecutor(10) as ex:   # une requête par site et par adresse
        for o in ex.map(une, S):
            print(o[:2500], flush=True)


def sondes58():   # 22.12 (14h30) : Polynésie française (colonnes du RTE) ; Congo, Madagascar, Liban, Niger, Burundi, Aruba, Suriname, Sint Maarten, Caïmans, Jamaïque : robots.txt d'abord, puis la page. Textes masqués
    from concurrent.futures import ThreadPoolExecutor
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    j = json.loads(get("https://www.data.gouv.fr/api/1/datasets/repertoire-des-entreprises/", 60)); r = next(q for q in j["resources"] if "export journalier" in q["title"].lower())
    b = get(r["url"]); print(f"[pf] {len(b)} o ; en-tête {b[:900].splitlines()[0]!r} ; ligne masquée {[masque(l.decode('utf-8', 'replace'))[:500] for l in b[:5000].splitlines()[1:3]]}", flush=True)
    for q in j["resources"]:
        if re.search("(?i)notice|descri|dictionn", q["title"]):
            print(f"[pf] {q['title']} {q['url']}", flush=True)
    d = lire_csv(io.BytesIO(b)) if False else pd.read_csv(io.BytesIO(b), sep=None, engine="python", dtype=str, encoding="utf-8", encoding_errors="replace")
    print(f"[pf] {len(d)} lignes, {len(d.columns)} colonnes", flush=True)
    for c in d.columns:
        v = d[c].dropna(); n = v.nunique()
        print(f"[pf] {c} : {len(v)} remplies, {n} valeurs ; {v.value_counts().head(25).to_dict() if n <= 90 else [masque(q)[:30] for q in v.head(3)]}", flush=True)
    S = [("cg", ["https://acpce.cg/fichier-des-entreprises/", "https://acpce.cg/liste-des-entreprises/"]), ("mg", ["https://www.rcsmada.mg/index.php?pgdown=recherche&pgmenu=Services%20Propos%C3%A9s"]), ("lb", ["http://cr.justice.gov.lb/search/res_list.aspx", "http://cr.justice.gov.lb/"]), ("ne", ["https://www.mde.ne/annonces-lgales"]), ("bi", ["https://investburundi.bi/annonces/"]),
         ("aw", ["https://my.arubachamber.com/register/zoeken"]), ("sr", ["https://surinamechamber.com/"]), ("sx", ["https://www.chamberofcommerce.sx/services/business-registry/"]), ("ky", ["https://online.ciregistry.gov.ky/"]), ("jm", ["https://www.orcjamaica.com/"]), ("cw", ["https://www.kvk.cw/"]), ("sm", ["https://www.camcom.sm/registri-e-servizi-della-camera-di-commercio/"]), ("ao", ["https://gue.gov.ao/robots.txt"]), ("bb", ["https://www.businessbarbados.gov.bb/"]), ("mo", ["https://www.dsaj.gov.mo/robots.txt"]), ("iq", ["https://tasjeel.mot.gov.iq/"])]
    def une(t):
        nom, us = t; out = []; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def lire(u, n=3000000):
            time.sleep(2)
            with op.open(urllib.request.Request(u, headers=UA), timeout=50) as r:
                return r.read(n).decode("utf-8", "replace"), r.headers.get("Content-Type"), r.geturl()
        try:
            x, ct, _ = lire(urllib.parse.urljoin(us[0], "/robots.txt"), 20000); out.append(f"[{nom}] robots : {re.sub(chr(10), ' | ', x)[:1500] if 'html' not in (ct or '') else 'aucun'}")
        except Exception as e:
            out.append(f"[{nom}] robots : {type(e).__name__} {str(e)[:80]}")
        for u in us:
            if "robots" in u:
                continue
            try:
                x, ct, fin = lire(u)
            except Exception as e:
                out.append(f"[{nom}] {u} {type(e).__name__} {str(e)[:90]}"); continue
            lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)
            out.append(f"[{nom}] {fin[:100]} ; {structure(x)} ; en-têtes {[txt(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:14]} ; ligne {masque(txt(lg[2]))[:200] if len(lg) > 2 else ''} ; iframes {re.findall(r'<iframe[^>]+src=.([^ >\"]+)', x)[:3]} ; fichiers {sorted(set(re.findall(r'(?i)href=.([^ >\"]+[.](?:pdf|xlsx?|csv|zip))', x)))[:15]}")
            api = set()
            for sc in [q for q in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if not re.search(r"google|jquery|bootstrap|polyfill|wp-|cdn|fontawesome", q, re.I)][:6]:
                try:
                    y = lire(urllib.parse.urljoin(fin, sc), 6000000)[0]
                except Exception:
                    continue
                api |= set(q[:110] for q in re.findall(r'["\'`]((?:https?://[a-zA-Z0-9.-]+)?/?[a-zA-Z0-9_/-]*(?:api|search|zoek|regist|compan|business|entit)[a-zA-Z0-9_/${}.?=&:-]*/[a-zA-Z0-9_/${}.?=&:-]*)["\'`]', y))
                if "captcha" in y.lower():
                    api.add("(captcha dans un script)")
            if api:
                out.append(f"[{nom}] scripts : {sorted(api)[:45]}")
        return out
    with ThreadPoolExecutor(10) as ex:
        for o in ex.map(une, S):
            for l in o:
                print(l[:2600], flush=True)


CJ_INSEE = {"10": "Entrepreneur individuel", "19": "Entrepreneur individuel", "21": "Indivision", "22": "Société créée de fait", "23": "Société en participation", "31": "Personne morale de droit étranger", "32": "Personne morale de droit étranger",
            "41": "Établissement public industriel ou commercial", "51": "Société coopérative commerciale", "52": "Société en nom collectif", "53": "Société en commandite", "54": "Société à responsabilité limitée", "55": "Société anonyme", "56": "Société anonyme à directoire",
            "57": "Société par actions simplifiée", "61": "Caisse d'épargne", "62": "Groupement d'intérêt économique", "63": "Société coopérative agricole", "64": "Société d'assurance mutuelle", "65": "Société civile", "71": "Administration de l'État",
            "72": "Collectivité territoriale", "73": "Établissement public administratif", "74": "Autre personne morale de droit public", "81": "Organisme de protection sociale", "82": "Organisme mutualiste", "83": "Comité d'entreprise", "84": "Organisme professionnel",
            "85": "Organisme de retraite", "91": "Syndicat de copropriétaires", "92": "Association", "93": "Fondation", "99": "Autre personne morale de droit privé"}   # INSEE, catégories juridiques, niveau II


def polynesie():
    """22.12 : Répertoire territorial des entreprises (RTE, ISPF), export journalier complet sur data.gouv.fr, ODbL. Entreprises actives et radiées.
    Une ligne par établissement ; active = pas de date de radiation, ou réinscrite après."""
    j = json.loads(get("https://www.data.gouv.fr/api/1/datasets/repertoire-des-entreprises/", 60)); r = next(q for q in j["resources"] if "export journalier" in q["title"].lower())
    telecharger(r["url"], "/tmp/rte.csv"); garder = ["Numtah", "Nom_ENT", "code_Fjur", "NAF2008_ENT", "Code_Postal_ENT", "NumETA", "Com_ETAB_libelle", "Insc_ENT", "Rad_ENT", "Reins_ENT", "Rad_ETAB", "Reins_ETAB"]
    d = pd.read_csv("/tmp/rte.csv", sep=";", dtype=str, encoding="utf-8", encoding_errors="replace", usecols=garder)
    dt = lambda c: pd.to_datetime(d[c], format="%d/%m/%Y", errors="coerce")
    ferme = lambda rad, re_: dt(rad).notna() & ~(dt(re_) > dt(rad))
    d["radie"] = ferme("Rad_ENT", "Reins_ENT"); d["eferme"] = ferme("Rad_ETAB", "Reins_ETAB"); d["i"] = dt("Insc_ENT").dt.strftime("%Y-%m-%d"); d["f"] = dt("Rad_ENT").dt.strftime("%Y-%m-%d")
    d = d[d["Nom_ENT"].notna()].sort_values(["Numtah", "eferme", "NumETA"]).drop_duplicates("Numtah")   # siège : premier établissement encore ouvert
    c = d["code_Fjur"].fillna("").str[:2]; print(f"[pf] codes de forme sans libellé : {d.loc[~c.isin(CJ_INSEE), 'code_Fjur'].value_counts().to_dict()} ; villes {d['Com_ETAB_libelle'].value_counts().head(8).to_dict()}", flush=True)
    o = pd.DataFrame({"pays": "pf", "id": "pf:" + d["Numtah"].str.strip(), "numero": d["Numtah"].str.strip(), "nom": d["Nom_ENT"].str.replace(r"\s+", " ", regex=True).str.strip(), "forme_brute": c.map(CJ_INSEE).fillna(d["code_Fjur"]), "statut": d["radie"].map({True: "radie", False: "actif"}),
                      "date_debut": d["i"], "date_fin": d["f"].where(d["radie"]), "code_postal": d["Code_Postal_ENT"].str.extract(r"^(98\d{3})", expand=False), "ville": d["Com_ETAB_libelle"].str.strip().str.title(), "activite_brute": d["NAF2008_ENT"],
                      "source": "ISPF, Répertoire territorial des entreprises (data.gouv.fr)", "licence": "ODbL 1.0", "individuelle": c.isin(["10", "19"])})
    if len(o) < 150000:
        raise RuntimeError(f"pf : {len(o)} entreprises seulement, fichier jugé incomplet")
    o = avec_gleif("pf", o); ecrire("pf", o, {"individuelles": int(o["individuelle"].fillna(False).sum()), "fichier_du": r.get("last_modified", "")[:10]})


def sondes59():   # 22.12 (15h) : Niger (table des annonces légales), Congo (fichiers par département et liste), Liban (formulaire), Aruba, Caïmans, Barbade, Macao (navigateur). Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    b, h, d = voir("ne", "https://www.mde.ne/annonces-lgales", taille=40000000); x = (b or b"").decode("utf-8", "replace"); l = [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", q)] for q in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
    print(f"[ne] {len(x)} car., {len(l)} lignes, cellules par ligne {pd.Series([len(q) for q in l]).value_counts().to_dict()} ; {[[masque(c)[:40] for c in q] for q in l[1:6]]}", flush=True)
    m = pd.DataFrame([q for q in l if len(q) == max(len(z) for z in l)])
    for c in m.columns:
        v = m[c].value_counts(); print(f"[ne] colonne {c} : {len(v)} valeurs, vides {int(m[c].eq('').sum())} ; formes {masque_top(m[c])}", flush=True)
        an = m[c].str.extract(r"\b(20\d\d)\b", expand=False).value_counts().sort_index(); print(f"[ne] colonne {c} : années {an.to_dict()}", flush=True)
        if len(v) < 60:
            print(f"[ne] colonne {c} : {v.head(30).to_dict()}", flush=True)
    b, h, d = voir("cg", "https://acpce.cg/fichier-des-entreprises/"); x = (b or b"").decode("utf-8", "replace"); print(f"[cg] texte {txt(re.sub(r'(?s)<(script|style)[ >].*?</\\1>', '', x))[2000:3200]!r}", flush=True)
    for u in sorted(set(re.findall(r"https://acpce.cg/wp-content/uploads/[^ \"']+[.]xlsx", x))):
        b, h, d = voir("cg", u, taille=60000000)
        if b:
            for f, t in pd.read_excel(io.BytesIO(b), sheet_name=None, dtype=str, header=None).items():
                e = next((i for i in range(min(len(t), 15)) if t.iloc[i].notna().sum() >= 4), 0); k = [str(c)[:28] for c in t.iloc[e]]
                an = {k[i]: t[c].str.extract(r"\b((?:19|20)\d\d)\b", expand=False).value_counts().sort_index().tail(6).to_dict() for i, c in enumerate(t.columns) if re.search("(?i)date", k[i])}
                print(f"[cg] {u.split('/')[-1]} {h.get('Last-Modified')} feuille {f} : {len(t)} lignes ; {k} ; dates {an} ; {[masque(c)[:24] for c in t.iloc[min(e + 2, len(t) - 1)]]}", flush=True)
    b, h, d = voir("cg", "https://acpce.cg/liste-des-entreprises/"); x = (b or b"").decode("utf-8", "replace"); l = [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", q)] for q in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; l = [q for q in l if len(q) > 8]
    print(f"[cg] liste : {len(l)} lignes ; années de création {pd.Series([q[-1][-4:] for q in l]).value_counts().sort_index().to_dict()} ; formes {pd.Series([q[1] for q in l]).value_counts().head(12).to_dict()}", flush=True)
    b, h, d = voir("lb", "http://cr.justice.gov.lb/"); x = (b or b"").decode("utf-8", "replace"); print(f"[lb] {masque_html(x)[:4500]}", flush=True)
    p, n, g = _chrome()
    for nom, u in (("aw", "https://my.arubachamber.com/register/zoeken"), ("ky", "https://online.ciregistry.gov.ky/"), ("bb", "https://www.businessbarbados.gov.bb/"), ("mo", "https://www.dsaj.gov.mo/")):
        vu = []; g.on("request", lambda r, vu=vu: r.resource_type in ("xhr", "fetch") and vu.append(f"{r.method} {r.url[:130]}"))
        try:
            g.goto(u, wait_until="networkidle", timeout=60000)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__}", flush=True)
        c = g.content(); print(f"[{nom}] {g.url[:100]} ; captcha={'captcha' in c.lower()} ; champs {re.findall(r'<(?:input|select)[^>]*?(?:name|placeholder|formcontrolname)=.([^>\"]+)', c)[:15]} ; boutons {[txt(q)[:30] for q in re.findall(r'(?s)<button[^>]*>(.*?)</button>', c)][:15]} ; appels {vu[:14]} ; texte {txt(re.sub(r'(?s)<(script|style)[ >].*?</\\1>', '', c))[:700]!r}", flush=True)
        time.sleep(3)
    n.close(); p.stop()


def masque_top(s):
    return s.str.replace(r"\d", "9", regex=True).str.replace(r"[^\W\d_]", "x", regex=True).str.replace(r"x+", "x", regex=True).value_counts().head(5).to_dict()


def masque_html(x):
    """Balises de formulaire et scripts en ligne seulement (aucune donnée)."""
    return " ".join(re.sub(r"\s+", " ", q)[:220] for q in re.findall(r"(?s)<(?:form|input|select|option|button|a)\b[^>]*>", x) if "__VIEWSTATE" not in q and "__EVENTVALIDATION" not in q)


def niger():
    """22.12 : Maison de l'entreprise du Niger, table complète des annonces légales de création (page publique, aucun robots.txt). Dénomination, forme, RCCM, date : rien sur les personnes.
    PARTIEL : sociétés annoncées depuis fin 2015 ; statut actuel non fourni."""
    import html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    x = get("https://www.mde.ne/annonces-lgales", 300).decode("utf-8", "replace")
    l = [q for q in ([txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)) if len(q) == 5]
    d = pd.DataFrame(l, columns=["nom", "forme_brute", "rccm", "date", "doc"])
    if len(d) < 8000:
        raise RuntimeError(f"ne : {len(d)} annonces seulement, page jugée incomplète")
    d["nom"] = d["nom"].str.replace("_", " ").str.replace(r"\s+", " ", regex=True).str.strip(" .,-"); an = d["date"]
    t = pd.to_datetime(an, format="%Y-%m-%d", errors="coerce").fillna(pd.to_datetime(an, format="%d/%m/%Y", errors="coerce")); d["date_debut"] = t.dt.strftime("%Y-%m-%d"); d["t"] = t
    d["numero_registre"] = d["rccm"].where(d["rccm"].str.contains(r"\d{3}")); d = d[d["nom"].ne("")].sort_values("t", ascending=False)
    cle = d["nom"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True); r = d["numero_registre"].fillna("").str.upper().str.replace(r"[^A-Z0-9]", "", regex=True)
    n0 = len(d); double = cle.duplicated() | (r.ne("") & r.str.len().ge(12) & r.duplicated()); d = d[~double]; r = r[d.index]; cle = cle[d.index]
    d["numero"] = r.where(r.str.len().ge(12), "NOM-" + cle.str[:60]); d = d.drop_duplicates("numero")
    print(f"[ne] {n0} annonces, {len(d)} sociétés ; sans date {int(d['date_debut'].isna().sum())} ; numéro RCCM complet {int((~d['numero'].str.startswith('NOM-')).sum())} ; dernière annonce {d['date_debut'].max()}", flush=True)
    d["statut"] = "autre"; d["pays"] = "ne"; d["id"] = "ne:" + d["numero"]; d["individuelle"] = False; d["source"] = "Maison de l'entreprise du Niger, annonces légales (mde.ne)"; d["licence"] = "annonces légales publiques"
    ecrire("ne", avec_gleif("ne", d), {"note": "sociétés dont la création a été annoncée depuis fin 2015 ; statut actuel non fourni ; ville non fournie ; entreprises individuelles absentes", "derniere_annonce": str(d["date_debut"].max())})


def sondes60():   # 22.12 (15h15) : Aruba (API publique de la Chambre de commerce), Liban (forme de la recherche), Congo (date de la liste), Barbade (lien de recherche). Textes masqués
    import html as H, http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    for u in ("https://api.arubachamber.com/robots.txt", "https://www.arubachamber.com/robots.txt", "https://my.arubachamber.com/robots.txt"):
        b, h, d = voir("aw robots", u); print(f"[aw] {u} {h.get('Content-Type')} {(b or b'')[:300]!r}", flush=True)
    A = "https://api.arubachamber.com/api/v1/public/"
    b, h, d = voir("aw", A + "bedrijf/bedrijfstypen"); print(f"[aw] types {(b or b'')[:1500]!r}", flush=True)
    for q in ("take=10&skip=0", "take=100&skip=0", "take=500&skip=0", "take=100&skip=20000", "take=100&skip=100000"):
        b, h, d = voir("aw", A + f"bedrijf/search?searchTerm=&{q}&includeActief=true&includeInactief=true")
        if b:
            j = json.loads(b); k = {c: (v if isinstance(v, (int, bool)) else f"{type(v).__name__} {len(v) if hasattr(v, '__len__') else ''}") for c, v in j.items()} if isinstance(j, dict) else len(j)
            l = next((v for v in j.values() if isinstance(v, list)), []) if isinstance(j, dict) else j
            print(f"[aw] {q} : {d:.1f}s {len(b)} o {k} ; {len(l)} lignes ; forme {masque(json.dumps(l[0], ensure_ascii=False))[:900] if l and q == 'take=10&skip=0' else ''} ; clés {list(l[0]) if l else ''}", flush=True)
    b, h, d = voir("aw", "https://my.arubachamber.com/assets/i18n/nl.json"); x = (b or b"").decode("utf-8", "replace"); print(f"[aw] règles {[q[:400] for q in re.findall(r'\"[^\"]*(?:voorwaarden|disclaimer|auteursrecht|toestemming|geautomatiseerd|scrap)[^\"]*\"', x, re.I)][:12]}", flush=True)
    for u in ("https://www.arubachamber.com/disclaimer", "https://www.arubachamber.com/terms-and-conditions", "https://www.arubachamber.com/"):
        b, h, d = voir("aw", u); x = (b or b"").decode("utf-8", "replace"); t = txt(re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)); print(f"[aw] {u} {len(x)} ; liens {sorted(set(re.findall(r'(?i)href=.([^ >\"]*(?:disclaimer|terms|voorwaard|privacy|condition|register)[^ >\"]*)', x)))[:12]} ; {t[:1500] if 'disclaimer' in u or 'terms' in u else ''}", flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); L = "http://cr.justice.gov.lb/"
    try:
        x = op.open(urllib.request.Request(L, headers=UA), timeout=60).read().decode("utf-8", "replace"); c = {n: H.unescape(v) for n, v in re.findall(r'<input type="hidden" name="([^"]+)"[^>]*value="([^"]*)"', x)}
        for mot in ("بنك", "ا"):
            time.sleep(4); r = op.open(urllib.request.Request(L + "search/res_list.aspx", data=urllib.parse.urlencode({**c, "FindBox": mot, "b_find": "بحث"}).encode(), headers=dict(UA, Referer=L)), timeout=90); y = r.read().decode("utf-8", "replace")
            lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); print(f"[lb] « {mot} » : {len(y)} car., {len(lg)} lignes ; captcha={'captcha' in y.lower()} ; {[masque(txt(q))[:200] for q in lg[:4]]} ; {masque_html(y)[:1500]} ; texte {masque(txt(y))[:500]}", flush=True)
    except Exception as e:
        print(f"[lb] {type(e).__name__} {str(e)[:150]}", flush=True)
    b, h, d = voir("cg", "https://acpce.cg/liste-des-entreprises/"); x = (b or b"").decode("utf-8", "replace"); l = [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", q)] for q in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; l = [q for q in l if len(q) > 8]
    print(f"[cg] page modifiée {re.findall(r'dateModified.{3}([^\"]+)', x)[:2]} ; en-têtes {[txt(q)[:40] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:20]} ; cellules {pd.Series([len(q) for q in l]).value_counts().to_dict()}", flush=True)
    for i in range(min(len(q) for q in l)):
        an = pd.Series([q[i] for q in l]).str.extract(r"\b(20\d\d|19\d\d)\b", expand=False).value_counts().sort_index().to_dict(); print(f"[cg] colonne {i} : vides {sum(not q[i] for q in l)} ; années {dict(list(an.items())[-8:])}", flush=True)
    b, h, d = voir("bb", "https://www.businessbarbados.gov.bb/"); x = (b or b"").decode("utf-8", "replace"); print(f"[bb] liens {sorted(set(re.findall(r'href=\"([^\"]+)', x)))[:60]}", flush=True)


def sondes61():   # 22.12 (15h30) : Aruba, texte du disclaimer (site et portail) et ordre stable des pages
    import html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    b, h, d = voir("aw", "https://www.arubachamber.com/disclaimer"); t = txt(re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", (b or b"").decode("utf-8", "replace"))); i = t.find("The conditions of this disclaimer"); print(f"[aw] {t[i:i + 5000]}", flush=True)
    b, h, d = voir("aw", "https://my.arubachamber.com/assets/i18n/nl.json"); x = json.loads(b)
    def cherche(o, k=""):
        if isinstance(o, dict):
            for a, v in o.items():
                cherche(v, k + "." + a)
        elif re.search(r"disclaimer|voorwaard|rechten|aansprak", k + str(o), re.I):
            print(f"[aw] {k} : {txt(str(o))[:900]}", flush=True)
    cherche(x)
    A = "https://api.arubachamber.com/api/v1/public/bedrijf/search?searchTerm=&includeActief=true&includeInactief=true&"; v = []
    for q in ("take=100&skip=0", "take=100&skip=100", "take=100&skip=0"):
        b, h, d = voir("aw", A + q); v.append([r["dossiernummerString"] for r in json.loads(b)["resultSet"]])
    print(f"[aw] recouvrement pages 1 et 2 : {len(set(v[0]) & set(v[1]))} ; page 1 relue identique : {v[0] == v[2]}", flush=True)
    j = json.loads(b)["resultSet"]
    for c in ("bedrijfstype", "rechtsvorm", "isActief", "vestigingsadresOnbekend"):
        print(f"[aw] {c} {pd.Series([json.dumps(r[c], ensure_ascii=False) for r in j]).value_counts().head(12).to_dict()}", flush=True)
    print(f"[aw] clés adresse {[list(r['vestigingAdres']) for r in j if r['vestigingAdres']][:1]} {[list(r['vestigingAdres'][k]) for r in j if r['vestigingAdres'] for k in r['vestigingAdres'] if isinstance(r['vestigingAdres'][k], dict)][:2]} ; hoofdbranch {[list(r['hoofdbranch']) for r in j if isinstance(r['hoofdbranch'], dict)][:1]}", flush=True)


def sondes62():   # 22.12 (16h) : Burkina Faso (fichier national RCCM) et noms voisins OHADA, Washington (extrait complet), Azerbaïdjan, Grèce, Malawi, Gambie : robots.txt, puis forme de la page. Textes masqués
    from concurrent.futures import ThreadPoolExecutor
    import http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    S = [("bf", ["https://www.fichiernationalrccm.bf/"])] + [(c, [f"https://www.fichiernationalrccm.{c}/"]) for c in ("ci", "sn", "ml", "ga", "td", "cg", "cf", "bj", "gn", "km")]
    S += [("us-wa", ["https://apps.sos.wa.gov/corps/AllData.aspx"]), ("az", ["https://www.taxes.gov.az/en/page/ictimai-aciq-melumat-bazasi", "https://www.taxes.gov.az/en/redirect/83", "https://www.taxes.gov.az/en/redirect/82"]), ("gr", ["https://publicity.businessportal.gr/"]), ("mw", ["https://registrargeneral.gov.mw/"]), ("us-pr", ["https://rcp.estado.pr.gov/en"]), ("gm", ["https://www.registrar.gm/"]), ("sl", ["https://oarg.gov.sl/"]),
          ("sc", ["https://www.registrargeneral.gov.sc/"]), ("cu", ["https://www.mep.gob.cu/es/mipymes", "https://www.onei.gob.cu/"]), ("bs", ["https://www.bahamas.gov.bs/"]), ("us-pr2", ["https://www.csi.pr.gov/registry-of-legal-entities"]), ("us-wv", ["https://apps.wv.gov/SOS/BulkData/"]), ("us-mt", ["https://sosmt.gov/business-services/"]), ("us-vt", ["https://data.vermont.gov/browse?q=business"]), ("us-dc", ["https://opendata.dc.gov/api/search/v1/collections/all/items?q=corporation%20registration&limit=15"]), ("us-de", ["https://icis.corp.delaware.gov/robots.txt"])]
    def une(t):
        nom, us = t; out = []; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def lire(u, n=3000000):
            time.sleep(2)
            with op.open(urllib.request.Request(u, headers=UA), timeout=50) as r:
                return r.read(n).decode("utf-8", "replace"), r.headers.get("Content-Type"), r.geturl()
        try:
            x, ct, _ = lire(urllib.parse.urljoin(us[0], "/robots.txt"), 20000); out.append(f"[{nom}] robots : {re.sub(chr(10), ' | ', x)[:700] if 'html' not in (ct or '') else 'aucun'}")
        except urllib.error.HTTPError as e:
            out.append(f"[{nom}] robots : HTTP {e.code}")
        except Exception as e:
            out.append(f"[{nom}] robots : {type(e).__name__} {str(e)[:80]}"); return out
        for u in us:
            if "robots" in u:
                continue
            try:
                x, ct, fin = lire(u)
            except Exception as e:
                out.append(f"[{nom}] {u} {type(e).__name__} {str(e)[:90]}"); continue
            if "/api/search" in u:
                out.append(f"[{nom}] {[(q['properties'].get('title'), q['properties'].get('type'), str(q['properties'].get('modified'))[:10]) for q in json.loads(x)['features']]}"); continue
            out.append(f"[{nom}] {fin[:110]} ; {structure(x)} ; iframes {re.findall(r'<iframe[^>]+src=.([^ >\"]+)', x)[:3]} ; fichiers {sorted(set(re.findall(r'(?i)(?:href|src)=.([^ >\"]+[.](?:pdf|xlsx?|csv|zip|txt|xml|json))', x)))[:25]} ; texte {txt(re.sub(r'(?s)<(script|style)[ >].*?</\1>', '', x))[:500]!r}")
            api = set()
            for sc in [q for q in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if not re.search(r"google|jquery|bootstrap|polyfill|wp-|cdn|fontawesome", q, re.I)][:6]:
                try:
                    y = lire(urllib.parse.urljoin(fin, sc), 6000000)[0]
                except Exception:
                    continue
                api |= set(q[:110] for q in re.findall(r'["\'`]((?:https?://[a-zA-Z0-9.-]+)?/?[a-zA-Z0-9_/-]*(?:api|search|recherch|regist|compan|business|entrepri|entit)[a-zA-Z0-9_/${}.?=&:-]*/[a-zA-Z0-9_/${}.?=&:-]*)["\'`]', y))
                if "captcha" in y.lower():
                    api.add("(captcha dans un script)")
            if api:
                out.append(f"[{nom}] scripts : {sorted(api)[:45]}")
        return out
    with ThreadPoolExecutor(10) as ex:
        for o in ex.map(une, S):
            for l in o:
                print(l[:2600], flush=True)


def sondes63():   # 22.12 (16h15) : District de Columbia (couche « Corporate Registration »), Burkina Faso (conditions, recherche), Cuba (Directorio de entidades). Textes masqués
    import html as H, http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    b, h, d = voir("dc", "https://opendata.dc.gov/api/search/v1/collections/all/items?q=corporation%20registration&limit=15")
    for q in (json.loads(b)["features"] if b else []):
        r = q["properties"]; u = r.get("url"); print(f"[dc] {r.get('title')} | {u} | licence {r.get('license')} {txt(str(r.get('licenseInfo')))[:200]} | {txt(str(r.get('description')))[:500]}", flush=True)
        if u and "orporate" in r.get("title", ""):
            b2, h, d = voir("dc", u + "?f=json"); j = json.loads(b2 or b"{}"); print(f"[dc] {j.get('name')} max {j.get('maxRecordCount')} ; formats {j.get('supportedQueryFormats')} ; champs {[(f['name'], f['alias'][:30], f['type'][13:]) for f in j.get('fields', [])]}", flush=True)
            b2, h, d = voir("dc", u + "/query?where=1%3D1&returnCountOnly=true&f=json"); print(f"[dc] {b2}", flush=True)
            b2, h, d = voir("dc", u + "/query?where=1%3D1&outFields=*&resultRecordCount=2&returnGeometry=false&f=json"); print(f"[dc] {[{k: masque(v)[:40] for k, v in f['attributes'].items()} for f in json.loads(b2 or b'{}').get('features', [])]}", flush=True)
            for f in [f["name"] for f in j.get("fields", []) if re.search("(?i)status|type|model|state$", f["name"])]:
                b2, h, d = voir("dc", u + "/query?" + urllib.parse.urlencode({"where": "1=1", "groupByFieldsForStatistics": f, "outStatistics": json.dumps([{"statisticType": "count", "onStatisticField": "OBJECTID", "outStatisticFieldName": "n"}]), "orderByFields": "n DESC", "f": "json"})); print(f"[dc] {f} {[tuple(q['attributes'].values()) for q in json.loads(b2 or b'{}').get('features', [])][:25]}", flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://www.fichiernationalrccm.bf"
    def lire(u, d=None):
        time.sleep(4)
        with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=B + "/")), timeout=90) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    try:
        x, _ = lire(B + "/"); ln = sorted(set(re.findall(r'href=\"(/[^\"#]{3,90})', x))); print(f"[bf] liens {ln[:60]}", flush=True)
        for l in [q for q in ln if re.search(r"(?i)condition|cgu|tarif|propos|presentation|plateforme|qui-sommes|mention", q)][:5]:
            y, f = lire(B + l); t = txt(y); print(f"[bf] {l} : {t[600:6500]}", flush=True)
        c = {n: H.unescape(v) for n, v in re.findall(r'<input[^>]*type=\"hidden\"[^>]*name=\"([^\"]+)\"[^>]*value=\"([^\"]*)\"', x)}; f0 = re.search(r'(?s)<form id=\"searchRegistres\".*?</form>', x); print(f"[bf] formulaire {masque_html(f0.group(0))[:1500] if f0 else ''} ; cachés {list(c)}", flush=True)
        for mot in ("SARL", "BATIMENT"):
            y, f = lire(B + "/registres/search/reset/1", {**c, "searchQ": mot}); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); t = txt(y)
            print(f"[bf] « {mot} » {f} : {len(y)} car., {len(lg)} lignes ; captcha={'captcha' in y.lower()} ; comptes {re.findall(r'(?i)[^.]{0,60}\d[\d ]* (?:r[ée]sultats?|entreprises?|registres?|enregistrements?)[^.]{0,40}', t)[:5]} ; pages {sorted(set(re.findall(r'href=\"([^\"]*(?:page|search|show|detail)[^\"]*)', y)))[:15]} ; {[masque(txt(q))[:250] for q in lg[:4]]} ; texte {masque(t)[900:2200]}", flush=True)
    except Exception as e:
        print(f"[bf] {type(e).__name__} {str(e)[:150]}", flush=True)
    b, h, d = voir("cu", "https://www.onei.gob.cu/robots.txt"); print(f"[cu] robots {(b or b'')[:300]!r}", flush=True)
    b, h, d = voir("cu", "https://www.onei.gob.cu/"); x = (b or b"").decode("utf-8", "replace"); l = sorted(set(re.findall(r'href=\"([^\"]*(?:director|entidad|tablero|empresa)[^\"]*)', x, re.I))); print(f"[cu] {l[:30]}", flush=True)
    for u in [q for q in l if "buscar" not in q][:5] + ["/buscar/?q=Directorio%20de%20entidades"]:
        b, h, d = voir("cu", urllib.parse.urljoin("https://www.onei.gob.cu/", u)); y = (b or b"").decode("utf-8", "replace"); print(f"[cu] {u} : {structure(y)[:900]} ; iframes {re.findall(r'<iframe[^>]+src=.([^ >\"]+)', y)[:4]} ; fichiers {sorted(set(re.findall(r'(?i)href=.([^ >\"]+[.](?:pdf|xlsx?|csv|zip|rar))', y)))[:20]} ; texte {txt(y)[1200:2200]!r}", flush=True)


def us_dc():
    """22.12 : District de Columbia, Department of Licensing and Consumer Protection, couche ouverte « Corporate Registration » (CC BY 4.0). Ni agent (RA_*) ni courriel demandés."""
    U = "https://maps2.dcgis.dc.gov/dcgis/rest/services/DCGIS_DATA/Business_Licensing_and_Grants_WebMercator/FeatureServer/0/query?"
    ch = ["OBJECTID", "FILE_NUMBER", "ENTITY_STATUS", "MODELTYPE", "BUSINESS_NAME", "SUFFIX", "BUSINESS_CITY", "BUSINESS_COUNTRY", "ZIPCODE", "EFFECTIVE_DATE", "DCS_LAST_MOD_DTTM"]
    def lire(**k):
        for essai in range(5):
            time.sleep(1.5 + 15 * essai)
            try:
                j = json.loads(get(U + urllib.parse.urlencode({"where": "1=1", "f": "json", **k}), 120))
                if "error" not in j:
                    return j
                e = str(j["error"])[:120]
            except urllib.error.HTTPError as x:
                if x.code in (403, 429):
                    raise RuntimeError(f"us-dc : le serveur répond {x.code}, arrêt")
                e = f"HTTP {x.code}"
            except Exception as x:
                e = type(x).__name__
            print(f"[us-dc] {e}, nouvel essai", flush=True)
        raise RuntimeError("us-dc : le serveur ne répond pas")
    n = lire(returnCountOnly="true")["count"]; l, der = [], -1
    while True:   # par numéro de ligne croissant : aucune page ne se recouvre
        f = lire(where=f"OBJECTID>{der}", outFields=",".join(ch), orderByFields="OBJECTID", resultRecordCount=2000, returnGeometry="false")["features"]
        if not f:
            break
        l += [q["attributes"] for q in f]; der = f[-1]["attributes"]["OBJECTID"]
    d = pd.DataFrame(l); print(f"[us-dc] {len(d)} lignes lues sur {n} annoncées ; numéros distincts {d['FILE_NUMBER'].nunique()} ; dernière modification {pd.to_datetime(d['DCS_LAST_MOD_DTTM'], unit='ms').max()}", flush=True)
    if len(d) < 0.99 * n:
        raise RuntimeError("us-dc : lecture incomplète")
    d = d[d["BUSINESS_NAME"].notna()].sort_values("DCS_LAST_MOD_DTTM", ascending=False).drop_duplicates("FILE_NUMBER")
    sfx = d["SUFFIX"].fillna("").str.strip().replace("NotSet", ""); nom = d["BUSINESS_NAME"].str.strip(); fin = [bool(b) and not a.upper().rstrip(".").endswith(b.upper().rstrip(".")) for a, b in zip(nom, sfx)]
    t = pd.to_datetime(d["EFFECTIVE_DATE"], unit="ms", errors="coerce"); st = d["ENTITY_STATUS"].fillna("")
    print(f"[us-dc] suffixes {sfx.value_counts().head(8).to_dict()} ; à ajouter au nom {sum(fin)} ; pays {d['BUSINESS_COUNTRY'].value_counts().head(5).to_dict()} ; sans ville {int(d['BUSINESS_CITY'].isna().sum())}", flush=True)
    o = pd.DataFrame({"pays": "us-dc", "id": "us-dc:" + d["FILE_NUMBER"], "numero": d["FILE_NUMBER"], "nom": nom.where(~pd.Series(fin, index=d.index), nom + " " + sfx), "forme_brute": d["MODELTYPE"], "statut": ["actif" if q.startswith("Active") else "radie" if q else "autre" for q in st],
                      "date_debut": t.dt.strftime("%Y-%m-%d").where(t.dt.year.between(1790, 2030)), "code_postal": d["ZIPCODE"].str.extract(r"^(\d{5})", expand=False), "ville": d["BUSINESS_CITY"].str.strip().str.title(), "source": "District of Columbia, DLCP, Corporate Registration (Open Data DC)", "licence": "CC BY 4.0", "individuelle": False})
    ecrire("us-dc", o)


def sondes64():   # 22.12 (16h30) : Cuba, colonnes du DUINE ; Burkina Faso, fin des conditions, recherche avancée et forme d'un résultat. Textes masqués
    import html as H, http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    b, h, d = voir("cu", "https://www.onei.gob.cu/directorio_entidades/"); x = (b or b"").decode("utf-8", "replace"); u = re.search(r'/static/files/DUINE[^ "]+[.]xlsx', x).group(0)
    for v in (u, *re.findall(r'(?i)href="([^"]*bolet[^"]*)', x)[:1]):
        b, h, d = voir("cu", urllib.parse.urljoin("https://www.onei.gob.cu/", v), taille=60000000); print(f"[cu] {v} {len(b or b'')} o {h.get('Last-Modified')} {h.get('Content-Type')}", flush=True)
        if (b or b"")[:2] == b"PK":
            for f, t in pd.read_excel(io.BytesIO(b), sheet_name=None, dtype=str, header=None).items():
                e = next((i for i in range(min(len(t), 25)) if t.iloc[i].notna().sum() >= 4), 0); print(f"[cu] feuille {f} : {t.shape} ; en-tête ligne {e} {[str(c)[:30] for c in t.iloc[e]]} ; {[[masque(c)[:30] for c in t.iloc[min(e + k, len(t) - 1)]] for k in (1, 2)]}", flush=True)
                for c in t.columns:
                    w = t[c].iloc[e + 1:].dropna()
                    if 0 < w.nunique() <= 40:
                        print(f"[cu]   {t.iloc[e][c]} : {w.value_counts().head(40).to_dict()}", flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://www.fichiernationalrccm.bf"
    def lire(u, d=None):
        time.sleep(4)
        with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=B + "/")), timeout=90) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    t = txt(lire(B + "/cgu")[0]); i = t.find("ARTICLE 4"); print(f"[bf] cgu {t[i + 400:i + 9000]}", flush=True)
    x, _ = lire(B + "/"); c = {n: H.unescape(v) for n, v in re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', x)}
    y, f = lire(B + "/registres/search/reset/1", {**c, "searchQ": "BATIMENT"}); i = y.find("trouv"); z = re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", y[i:i + 9000])); print(f"[bf] résultat {re.sub(r'>([^<]+)<', lambda m: '>' + masque(m.group(1)) + '<', z)[:3500]}", flush=True)
    for m in re.findall(r"(?s)<script(?![^>]+src)[^>]*>(.*?)</script>", y):
        if re.search("registres|page|scroll", m):
            print(f"[bf] script {re.sub(chr(10), ' ', re.sub(r' +', ' ', m))[:1800]}", flush=True)
    y, f = lire(B + "/registres/search/advanced/1"); g = re.findall(r"(?s)<form.*?</form>", y); print(f"[bf] avancée {[masque_html(q)[:3000] for q in g if 'earch' in q][:2]}", flush=True)


def cuba():
    """22.12 : ONEI, Directorio de Unidades Institucionales y Establecimientos (DUINE), fichier Excel complet publié chaque mois sur le site officiel. Entités en activité : entreprises d'État, mipymes, coopératives, organismes.
    La commune n'est donnée que par un code (DPA) : on prend le nom de commune (GeoNames) le plus souvent écrit dans les adresses portant ce code."""
    import unicodedata
    norme = lambda t: re.sub(r"[^a-z0-9]+", " ", unicodedata.normalize("NFKD", str(t)).encode("ascii", "ignore").decode().lower()).strip()
    def prendre(u):   # le site cubain est lent : quatre essais espacés, pas plus
        for essai in range(4):
            try:
                return get(u, 180)
            except urllib.error.HTTPError:
                raise
            except Exception as e:
                print(f"[cu] {type(e).__name__}, nouvel essai dans {40 * (essai + 1)} s", flush=True); time.sleep(40 * (essai + 1))
        raise RuntimeError("cu : le site ne répond pas")
    x = prendre("https://www.onei.gob.cu/directorio_entidades/").decode("utf-8", "replace"); u = re.search(r'/static/files/DUINE[^ "]+[.]xlsx', x).group(0)
    d = pd.read_excel(io.BytesIO(prendre("https://www.onei.gob.cu" + u)), dtype=str); d.columns = [str(c).strip().upper() for c in d.columns]
    if len(d) < 15000 or not {"CODIGO", "DESC", "DIREC", "DPA", "DESFO"} <= set(d.columns):
        raise RuntimeError(f"cu : {len(d)} lignes, colonnes {list(d.columns)}, fichier inattendu")
    d = d[d["DESC"].notna() & d["CODIGO"].notna()].drop_duplicates("CODIGO")
    a = [l.split("\t") for l in get("https://download.geonames.org/export/dump/admin2Codes.txt", 120).decode().splitlines() if l.startswith("CU.")]
    brut = lambda t: re.sub(r"(?i)^municipio (de |del )?", "", t)
    noms = {}   # province GeoNames -> {nom normalisé: nom}
    for q in a:
        noms.setdefault(q[0].split(".")[1], {})[norme(brut(q[1]))] = brut(q[1])
    adr = " " + d["DIREC"].map(norme) + " "; dpa = d["DPA"].str.strip(); ville, parts, province = {}, [], {}
    compte = {c: {k: int(g.str.contains(f" {k} ", regex=False).sum()) for k in {k for v in noms.values() for k in v} if k} for c, g in adr.groupby(dpa)}
    for p in sorted(set(c[:2] for c in compte)):   # la province GeoNames dont les communes couvrent le mieux les codes de cette province (« Martí » ou « Playa » sont aussi des noms de rue)
        province[p] = max(noms, key=lambda v: sum(max(compte[c].get(k, 0) for k in noms[v]) for c in compte if c[:2] == p))
    for c, n in compte.items():
        if c.startswith("23"):   # les 15 communes de la province 23 forment la ville de La Havane
            ville[c] = "La Habana"; continue
        if c.startswith("40"):   # commune spéciale Isla de la Juventud, chef-lieu Nueva Gerona
            ville[c] = "Nueva Gerona"; continue
        l = sorted(((n.get(k, 0), k) for k in noms[province[c[:2]]]), reverse=True)[:2]
        if l[0][0] >= 3 and (len(l) < 2 or l[0][0] >= 1.5 * l[1][0]):
            ville[c] = noms[province[c[:2]]][l[0][1]]; parts.append(l[0][0] / int((dpa == c).sum()))
    double = [v for v, k in pd.Series([(c[:2], v) for c, v in ville.items() if c[:2] != "23"]).value_counts().items() if k > 1]
    for p, v in double:   # deux codes d'une même province ne peuvent pas être la même commune : on garde le plus cité
        cs = sorted((c for c in ville if c[:2] == p and ville[c] == v), key=lambda c: -compte[c][norme(v)] / int((dpa == c).sum()))
        for c in cs[1:]:
            ville.pop(c)
    print(f"[cu] fichier {u.split('/')[-1]} ; {len(d)} entités ; {len(a)} communes GeoNames ; provinces {province} ; doublons {double} ; {d['DPA'].nunique()} codes, {len(ville)} reliés à un nom {dict(sorted(ville.items()))} ; part médiane d'adresses qui citent la commune {pd.Series(parts).median():.2f}", flush=True)
    o = pd.DataFrame({"pays": "cu", "id": "cu:" + d["CODIGO"].str.strip(), "numero": d["CODIGO"].str.strip(), "nom": d["DESC"].str.replace(r"\s+", " ", regex=True).str.strip(), "forme_brute": d["DESFO"].str.strip(), "statut": "actif", "ville": d["DPA"].str.strip().map(ville), "activite_brute": d.get("DESCRIPCION NAE"),
                      "source": "ONEI (Cuba), DUINE, " + re.sub(r"[_]+", " ", u.split("/")[-1])[6:-5].strip(" 1").lower(), "licence": "publication officielle, licence non précisée", "individuelle": False})
    print(f"[cu] sans ville {int(o['ville'].isna().sum())}", flush=True)
    ecrire("cu", avec_gleif("cu", o), {"fichier": u.split("/")[-1], "note": "entités en activité selon l'ONEI ; date de création non fournie ; commune déduite des adresses"})


def sondes65():   # 22.12 (17h) : catalogue ArcGIS Hub (registres d'États), titres et services seulement
    vu = set()
    for q in ("corporate registration", "business entities", "registered businesses", "business registry", "corporations secretary of state", "registre des entreprises", "company register", "registro de empresas", "directorio de empresas", "establecimientos empresas"):
        b, h, d = voir("hub", "https://hub.arcgis.com/api/search/v1/collections/dataset/items?limit=50&q=" + urllib.parse.quote(q))
        for f in (json.loads(b)["features"] if b else []):
            r = f["properties"]
            if r.get("id") in vu or not re.search(r"(?i)corporat|business|entit|compan|entrepris|empresa|establec|regist", str(r.get("title"))):
                continue
            vu.add(r.get("id")); print(f"[hub] {str(r.get('title'))[:80]} | {str(r.get('source') or r.get('owner'))[:50]} | {r.get('type')} | {time.strftime('%Y-%m-%d', time.gmtime((r.get('modified') or 0) / 1000))} | {str(r.get('url'))[:130]}", flush=True)


def sondes66():   # 22.12 (17h30) : Corée du Sud (fichiers ouverts de data.go.kr, sans compte), Jordanie, provinces du Canada, Guernesey, Mali : robots.txt et forme seulement
    from concurrent.futures import ThreadPoolExecutor
    import http.cookiejar, html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    S = [("kr", ["https://www.data.go.kr/data/15083277/fileData.do", "https://www.data.go.kr/tcs/dss/selectDataSetList.do?dType=FILE&keyword=%EA%B5%AD%EB%AF%BC%EC%97%B0%EA%B8%88+%EA%B0%80%EC%9E%85+%EC%82%AC%EC%97%85%EC%9E%A5", "https://www.data.go.kr/tcs/dss/selectDataSetList.do?dType=FILE&keyword=%EB%B2%95%EC%9D%B8+%EC%82%AC%EC%97%85%EC%9E%90%EB%93%B1%EB%A1%9D%EB%B2%88%ED%98%B8&perPage=40"]),
         ("jo", ["https://opendata.gov.jo/en/"]), ("ca-nl", ["https://cado.eservices.gov.nl.ca/CADOInternet/Main.aspx", "https://cado.eservices.gov.nl.ca/CADOInternet/Company/CompanyMain.aspx"]), ("ca-pe", ["https://www.princeedwardisland.ca/en/feature/pei-business-corporate-registry-original"]), ("ca-yt", ["https://ycor-reey.gov.yk.ca/search"]), ("ca-nt", ["https://www.justice.gov.nt.ca/app/cros-rsel/search"]),
         ("ca-nb", ["https://www.pxw2.snb.ca/card_online/Search/search.aspx"]), ("ca-ns", ["https://rjsc.novascotia.ca/"]), ("ca-mb", ["https://companiesoffice.gov.mb.ca/"]), ("gg", ["https://portal.guernseyregistry.com/e-commerce/companySearch"]), ("ml", ["https://apimali.gov.ml/"]), ("td", ["https://anie.td/"]), ("gl", ["https://data.stat.gl/robots.txt"]), ("im", ["https://www.gov.im/categories/business-and-industries/companies-registry/"]), ("je", ["https://opendata.gov.je/api/3/action/package_search?q=companies&rows=20"]),
         ("bm", ["https://www.registrarofcompanies.gov.bm/"]), ("vg", ["https://www.bvifsc.vg/regulated-entities"]), ("ai", ["https://www.anguillafsc.com/"]), ("tc", ["https://tcifsc.tc/"]), ("vc", ["https://www.cipo.gov.vc/"]), ("gd", ["https://www.caipo.gov.gd/"]), ("kn", ["https://www.fsrc.kn/"]), ("ht", ["https://www.mci.gouv.ht/"]), ("ly", ["https://www.economy.gov.ly/"]), ("mr", ["https://www.apim.gov.mr/"]), ("er", ["https://shabait.com/robots.txt"])]
    def une(t):
        nom, us = t; out = []; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def lire(u, n=3000000):
            time.sleep(2)
            with op.open(urllib.request.Request(u, headers=UA), timeout=50) as r:
                return r.read(n).decode("utf-8", "replace"), r.headers.get("Content-Type"), r.geturl()
        try:
            x, ct, _ = lire(urllib.parse.urljoin(us[0], "/robots.txt"), 20000); out.append(f"[{nom}] robots : {re.sub(chr(10), ' | ', x)[:600] if 'html' not in (ct or '') else 'aucun'}")
        except urllib.error.HTTPError as e:
            out.append(f"[{nom}] robots : HTTP {e.code}")
        except Exception as e:
            out.append(f"[{nom}] robots : {type(e).__name__} {str(e)[:80]}"); return out
        for u in us:
            if "robots" in u:
                continue
            try:
                x, ct, fin = lire(u)
            except Exception as e:
                out.append(f"[{nom}] {u} {type(e).__name__} {str(e)[:90]}"); continue
            if "/api/3/" in u:
                j = json.loads(x)["result"]; out.append(f"[{nom}] {j['count']} jeux {[(q['title'][:70], [z.get('url', '')[:100] for z in q['resources'][:2]]) for q in j['results']]}"); continue
            out.append(f"[{nom}] {fin[:110]} ; {structure(x)[:1100]} ; liens {sorted(set(q for q in re.findall(r'href=.([^ >\"\']+)', x) if re.search(r'(?i)annonce|liste|search|regist|download|fileData', q)))[:18]} ; texte {txt(x)[:3500 if nom == 'kr' else 500]!r}")
            if nom == "kr":
                out.append(f"[kr] téléchargement {sorted(set(re.findall(r'(?i)(?:fn_fileDataDown|fileDownload|atchFileId|contentUrl)[^;<]{0,160}', x)))[:12]}")
        return out
    with ThreadPoolExecutor(10) as ex:
        for o in ex.map(une, S):
            for l in o:
                print(l[:6000], flush=True)
    for q in ("corporate registry", "business registry", "registre des entreprises", "registered corporations"):
        b, h, d = voir("ca", "https://open.canada.ca/data/api/3/action/package_search?rows=30&q=" + urllib.parse.quote(q))
        for r in (json.loads(b)["result"]["results"] if b else []):
            print(f"[ca] {q} | {str(r.get('title'))[:90]} | {str((r.get('organization') or {}).get('title'))[:50]} | {str(r.get('metadata_modified'))[:10]} | {[(z.get('format'), (z.get('url') or '')[:90]) for z in r['resources'][:2]]}", flush=True)


def coree():
    """22.12 : Corée du Sud, PARTIEL. Caisse nationale de pension (NPS), établissements affiliés, fichier mensuel de data.go.kr (la page dit : téléchargeable sans compte).
    Sociétés d'au moins 3 affiliés et établissements individuels d'au moins 10. Numéro d'entreprise coupé à 6 chiffres par la source. Aucun effectif ni montant gardé."""
    import hashlib, html as H
    K = "https://www.data.go.kr"
    def page(u, h=None):
        for essai in range(5):   # le site coréen ne répond pas à tous les serveurs GitHub : quelques essais espacés
            try:
                with urllib.request.urlopen(urllib.request.Request(K + u, headers=dict(UA, **(h or {}))), timeout=90) as r:
                    return r.read().decode("utf-8", "replace")
            except urllib.error.HTTPError:
                raise
            except Exception as e:
                print(f"[kr] {type(e).__name__}, essai {essai + 1}", flush=True); time.sleep(20 * (essai + 1))
        raise RuntimeError("kr : le site ne répond pas à ce serveur")
    x = page("/data/15083277/fileData.do"); j = {"license": "공공데이터포털, 이용허락범위 : " + (re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", (re.search(r"이용허락범위.{0,400}", x, re.S) or [""])[0]))[6:].strip()[:60])}
    m = re.search(r"fn_fileDataDown\('15083277',\s*'(uddi:[^']+)'", x); time.sleep(2); y = page("/tcs/dss/selectFileDataDownload.do?" + urllib.parse.urlencode({"publicDataPk": "15083277", "publicDataDetailPk": m.group(1)}), {"Referer": K + "/data/15083277/fileData.do", "X-Requested-With": "XMLHttpRequest"})
    print(f"[kr] {j} ; réponse du bouton {y[:600]!r}", flush=True)
    q = json.loads(y); f = next((v for v in [q.get("atchFileId"), (q.get("fileDataRegistVO") or {}).get("atchFileId")] if v), None); n = q.get("fileDetailSn") or (q.get("fileDataRegistVO") or {}).get("fileDetailSn") or "1"
    if not f:
        raise RuntimeError("kr : le site ne donne pas le fichier (limite ou captcha ?), arrêt")
    u = f"{K}/cmm/cmm/fileDownload.do?atchFileId={f}&fileDetailSn={n}&insertDataPrcus=N"
    for essai in range(4):
        time.sleep(3 + 30 * essai)
        try:
            t = telecharger(u, "/tmp/kr.bin"); break
        except urllib.error.HTTPError:
            raise
        except Exception as e:
            print(f"[kr] téléchargement : {type(e).__name__}, essai {essai + 1}", flush=True)
    else:
        raise RuntimeError("kr : téléchargement impossible depuis ce serveur")
    e = open("/tmp/kr.bin", "rb").read(300)
    if t < 20000000 or e[:1] == b"<":
        raise RuntimeError(f"kr : {t} o reçus, pas le fichier attendu (début {e[:60]!r})")
    if e[:2] == b"PK":
        z = zipfile.ZipFile("/tmp/kr.bin"); f = z.open(max(z.namelist(), key=lambda n: z.getinfo(n).file_size))
    else:
        f = open("/tmp/kr.bin", "rb")
    b = f.read(); enc = "utf-8-sig" if b[:3] == b"\xef\xbb\xbf" else "cp949"
    d = pd.read_csv(io.BytesIO(b), dtype=str, encoding=enc, encoding_errors="replace"); d.columns = [re.sub(r"\s+", "", c) for c in d.columns]; print(f"[kr] {t} o, {len(d)} lignes ; colonnes {list(d.columns)}", flush=True)
    c = lambda *m: next(q for q in d.columns if all(w in q for w in m))
    mois, nom, brn, etat, cp, adr, forme, act, deb = c("자료생성"), c("사업장명"), c("사업자등록번호"), c("가입상태"), c("우편번호"), c("도로명"), c("형태구분"), c("업종코드명"), c("적용일자")
    fin = next((q for q in d.columns if "탈퇴일자" in q), None)
    print(f"[kr] mois {d[mois].value_counts().to_dict()} ; état {d[etat].value_counts().to_dict()} ; forme {d[forme].value_counts().to_dict()} ; sans nom {int(d[nom].isna().sum())}", flush=True)
    if len(d) < 300000:
        raise RuntimeError(f"kr : {len(d)} lignes seulement, fichier jugé incomplet")
    d = d[d[nom].notna()].copy(); d["i"] = d[deb].fillna("").str.replace(r"\D", "", regex=True); d = d.sort_values([etat, "i"]).drop_duplicates([brn, nom]); dt = lambda s: s.where(s.str.fullmatch(r"(?:19|20)\d{6}")).str.replace(r"(\d{4})(\d\d)(\d\d)", r"\1-\2-\3", regex=True)
    m = d[adr].fillna("").str.split(); v = m.map(lambda q: q[1] if len(q) > 1 and q[0].endswith("도") and re.search("[시군]$", q[1]) else (q[0] if q else None))
    n = d[brn].fillna("").str.replace(r"\D", "", regex=True).str[:6]; h = [hashlib.sha1(f"{a}|{x}".encode()).hexdigest()[:10] for a, x in zip(n, d[nom])]
    fj = d[nom].str.extract(r"(주식회사|유한책임회사|유한회사|합자회사|합명회사|사단법인|재단법인|사회적협동조합|협동조합|학교법인|의료법인|사회복지법인|종교법인|농업회사법인|영농조합법인)", expand=False).fillna(d[nom].str.extract(r"[(（](주|유|합|사|재)[)）]|(㈜)", expand=True).bfill(axis=1)[0].map({"주": "주식회사", "㈜": "주식회사", "유": "유한회사", "합": "합자회사", "사": "사단법인", "재": "재단법인"}))
    fj = fj.where(d[forme].ne("2"), "개인").fillna("법인"); print(f"[kr] formes lues dans le nom {fj.value_counts().to_dict()}", flush=True)
    o = pd.DataFrame({"pays": "kr", "numero": n + "-" + pd.Series(h, index=d.index), "nom": d[nom].str.strip(), "forme_brute": fj, "statut": d[etat].map({"1": "actif", "2": "radie"}).fillna("autre"), "date_debut": dt(d["i"]), "date_fin": dt(d[fin].fillna("").str.replace(r"\D", "", regex=True)) if fin else None,
                      "code_postal": d[cp].str.strip().str.zfill(5), "ville": v, "activite_brute": d[act], "source": "국민연금공단 (NPS), établissements affiliés (data.go.kr)", "licence": "이용허락범위 제한 없음 (data.go.kr)" if "제한 없음" in j["license"] else "data.go.kr, à vérifier", "individuelle": d[forme].eq("2")})
    o["id"] = "kr:" + o["numero"]; o = o.drop_duplicates("id"); print(f"[kr] {len(o)} entreprises ; villes {o['ville'].value_counts().head(10).to_dict()} ; sans ville {int(o['ville'].isna().sum())}", flush=True)
    ecrire("kr", avec_gleif("kr", o), {"note": "partiel : établissements affiliés à la caisse de pension (sociétés de 3 affiliés et plus, individuels de 10 et plus) ; date = affiliation ; numéro coupé par la source", "mois": str(d[mois].max())})


def sondes67():   # 22.12 (18h) : Haïti (recherche publique du guichet du MCI), Alberta (Business Incorporations), Anguilla, Barbade (recherche) : règles et forme. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for u in ("https://guichet.mci.ht/robots.txt", "https://guichet.mci.ht/recherche"):
        b, h, d = voir("ht", u); x = (b or b"").decode("utf-8", "replace"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)
        print(f"[ht] {u} {h.get('Content-Type')} ; {x[:400]!r}" if "robots" in u else f"[ht] {structure(x)} ; {masque_html(x)[:2500]} ; en-têtes {[txt(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:14]} ; {[masque(txt(q))[:200] for q in lg[1:4]]} ; texte {txt(x)[:1500]!r}", flush=True)
    b, h, d = voir("ab", "https://open.canada.ca/data/api/3/action/package_search?rows=5&q=%22Business+Incorporations%22+alberta")
    for r in (json.loads(b)["result"]["results"] if b else []):
        if "ncorporation" in str(r.get("title")):
            print(f"[ab] {r['title']} ; {txt(str(r.get('notes')))[:400]} ; {[(z.get('format'), z.get('url')) for z in r['resources']]}", flush=True)
            for z in r["resources"][:1]:
                b, h, d = voir("ab", z["url"]); print(f"[ab] {len(b or b'')} o {(b or b'')[:300]!r}", flush=True)
    p, n, g = _chrome()
    for nom, u in (("bb", "https://www.businessbarbados.gov.bb/search"), ("gg", "https://portal.guernseyregistry.com/e-commerce/companySearch"), ("ht", "https://guichet.mci.ht/recherche")):
        vu = []; g.on("request", lambda r, vu=vu: r.resource_type in ("xhr", "fetch") and vu.append(f"{r.method} {r.url[:150]}"))
        try:
            g.goto(u, wait_until="networkidle", timeout=60000)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__}", flush=True)
        c = g.content(); print(f"[{nom}] {g.url[:100]} ; captcha={'captcha' in c.lower()} ; {masque_html(c)[:1800]} ; appels {vu[:14]} ; texte {txt(c)[:900]!r}", flush=True); time.sleep(3)
    n.close(); p.stop()


def sondes68():   # 22.12 (18h15) : Corée du Sud, comment la page publique télécharge un fichier (fonction du bouton, règle de la limite)
    b, h, d = voir("kr", "https://www.data.go.kr/catalog/15083277/fileData.json"); print(f"[kr] {(b or b'').decode('utf-8', 'replace')[:3500]}", flush=True)
    b, h, d = voir("kr", "https://www.data.go.kr/data/15083277/fileData.do"); x = (b or b"").decode("utf-8", "replace")
    for sc in sorted(set(re.findall(r'<script[^>]+src=["\']([^"\']+)', x))) + [None]:
        if sc and re.search("(?i)google|jquery|bootstrap|swiper", sc):
            continue
        y = (voir("kr", urllib.parse.urljoin("https://www.data.go.kr/", sc))[0] or b"").decode("utf-8", "replace") if sc else x
        for m in re.finditer(r"function fn_fileDataDown|selectFileDataDownload|limitAtchFileId|[lL]imitDown|captcha", y):
            print(f"[kr] {sc or 'page'} : {re.sub(chr(92) + 's+', ' ', y[max(0, m.start() - 200):m.start() + 900])}", flush=True); 
            if sc is None and m.group(0) == "captcha":
                break


def sondes69():   # 22.12 (18h45) : Hongrie, bases publiques de l'administration fiscale (NAV) ; Cameroun, liste officielle des contribuables inactifs ; Corée du Sud, page de téléchargement (nouvel essai)
    import html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    b, h, d = voir("hu", "https://nav.gov.hu/robots.txt"); print(f"[hu] robots {(b or b'')[:600]!r}", flush=True); vus = set()
    for u in ("https://nav.gov.hu/adatbazisok", "https://nav.gov.hu/adatbazisok/koztartozasmentes", "https://nav.gov.hu/adatbazisok/adatbleker"):
        b, h, d = voir("hu", u); x = (b or b"").decode("utf-8", "replace")
        l = sorted(set((H.unescape(a), txt(t)[:70]) for a, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(r"adatb|letolt|lista|[.](zip|csv|xlsx?|txt)", a, re.I)) - vus); vus |= set(l); print(f"[hu] {u} {len(x)} car. captcha={'captcha' in x.lower()} ; {l[:70]}", flush=True)
    for u in ("https://www.impots.cm/fr", "https://www.impots.cm/fr/recherche?q=inactifs"):
        b, h, d = voir("cm", u); x = (b or b"").decode("utf-8", "replace"); print(f"[cm] {u} {len(x)} ; {sorted(set((H.unescape(a), txt(t)[:80]) for a, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(r'inactif|fichier|contribuable|liste', a + t, re.I)))[:30]}", flush=True)
    b, h, d = voir("kr", "https://www.data.go.kr/catalog/15083277/fileData.json"); print(f"[kr] {(b or b'').decode('utf-8', 'replace')[:2500]}", flush=True)
    b, h, d = voir("kr", "https://www.data.go.kr/data/15083277/fileData.do", pause=20); x = (b or b"").decode("utf-8", "replace")
    print(f"[kr] scripts {sorted(set(re.findall(r'<script[^>]+src=[^ >]+', x)))}", flush=True)
    for sc in sorted(set(re.findall(r'<script[^>]+src=["\']([^"\']+)', x))):
        if re.search("(?i)google|jquery|bootstrap|swiper|chart", sc):
            continue
        y = (voir("kr", urllib.parse.urljoin("https://www.data.go.kr/", sc))[0] or b"").decode("utf-8", "replace")
        for m in list(re.finditer(r"function fn_fileDataDown|selectFileDataDownload", y))[:2]:
            print(f"[kr] {sc} : {re.sub(chr(92) + 's+', ' ', y[max(0, m.start() - 300):m.start() + 1800])}", flush=True)
    for m in list(re.finditer(r"function fn_fileDataDown|limitAtchFileId|captcha", x))[:6]:
        print(f"[kr] page : {re.sub(chr(92) + 's+', ' ', x[max(0, m.start() - 200):m.start() + 900])}", flush=True)


def cm_inactifs():
    """22.12 : liste officielle « INACTIFS A PUBLIER » de la DGI du Cameroun (PDF, impots.cm, été 2026) : numéros (NIU) déclarés inactifs. Seuls les numéros M (personnes morales) sont lus."""
    import subprocess
    r = (voir("cm", "https://www.impots.cm/robots.txt")[0] or b"").decode("utf-8", "replace"); print(f"[cm] robots {[l for l in r.splitlines() if re.match('(?i)(user-agent|disallow: /(sites|$))', l)][:8]}", flush=True)
    t = telecharger("https://www.impots.cm/sites/default/files/documents/INACTIFS%20A%20PUBLIER%20_FINAL.pdf", "/tmp/inactifs.pdf")
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    x = subprocess.run(["pdftotext", "-layout", "/tmp/inactifs.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    n = {}
    for a, z in re.findall(r"(?m)^\s*\d+\s+(M\d{11,12}[A-Z])\s+(\S.*)$", x):   # premières pages : N°, NIU, raison sociale, sigle
        n.setdefault(a, re.split(r"\s{2,}", z.strip())[0])
    tous = set(re.findall(r"\b[MP]\d{11,12}[A-Z]\b", x)); print(f"[cm] liste des inactifs : {t} o, {len(tous)} numéros, dont {len(n)} de personnes morales avec un nom ; longueur médiane du nom {pd.Series(list(n.values())).str.len().median()}", flush=True)
    if len(tous) < 40000 or len(n) < 30000:
        raise RuntimeError("cm : liste des inactifs mal lue")
    return n


def cm_ajout(d, n):
    """Personnes morales déclarées inactives : statut « autre » si elles sont au fichier, sinon ajoutées avec ce statut (le fichier national ne montre presque que les actives)."""
    d = d.copy(); d.loc[d["numero"].isin(n), "statut"] = "autre"; deja = set(d["numero"]); m = {k: v for k, v in n.items() if k not in deja}; k = pd.Series(list(m)); an = k.str[3:5].astype(int)
    a = pd.DataFrame({"pays": "cm", "id": "cm:" + k, "numero": k, "nom": list(m.values()), "statut": "autre", "individuelle": False, "source": "Direction générale des impôts du Cameroun, liste des contribuables inactifs (2026)", "licence": "publication officielle",
                      "date_debut": [f"{(2000 if y <= 26 else 1900) + y}-{q}-01" if "01" <= q <= "12" else None for y, q in zip(an, k.str[1:3])], "forme_brute": pd.Series(list(m.values())).str.extract(r"(?i)\b(SARLU?|SASU?|SAU?|SCI|SCP|SNC|GIE|GIC|ONG|SCOOPS)\.?$", expand=False).str.upper()})
    print(f"[cm] {len(d)} entités au fichier, {int(d['numero'].isin(n).sum())} déclarées inactives, {len(a)} inactives ajoutées", flush=True)
    return pd.concat([d, a], ignore_index=True)


def cm_statuts():   # 22.12 : applique la liste des inactifs à la base déjà récoltée, sans relire le fichier des contribuables
    r2().download_file("openfirm-site", "_state/europe/cm/entreprises.parquet", "/tmp/cm.parquet"); d = pd.read_parquet("/tmp/cm.parquet")
    d = cm_ajout(d[~d["source"].fillna("").str.contains("inactifs")], cm_inactifs()); ecrire("cm", d, {"note": CM_NOTE})


CM_NOTE = "personnes morales du fichier national des contribuables (actif) et de la liste officielle des contribuables inactifs de 2026 (autre) ; ville = centre des impôts ; date = mois d'immatriculation fiscale"


def sondes70():   # 22.12 (19h30) : Belgique, données ouvertes flamandes de la banque-carrefour enrichie (VKBO) et services voisins ; Italie, listes ouvertes (tiers secteur, start-ups) ; formes seulement
    for u in ("https://geo.api.vlaanderen.be/robots.txt", "https://geo.api.vlaanderen.be/VKBO/wfs?service=WFS&request=GetCapabilities", "https://geo.api.vlaanderen.be/VKBO/ogc/features/v1/collections?f=json"):
        b, h, d = voir("be", u); x = (b or b"").decode("utf-8", "replace"); print(f"[be] {u} {len(x)} ; {re.findall(r'<(?:wfs:)?Name>([^<]+)', x)[:40]} ; {re.findall(r'<(?:wfs:)?Title>([^<]+)', x)[:40]} ; {re.findall(r'<ows:(?:Fees|AccessConstraints)>([^<]+)', x)[:4]} ; {x[:600] if 'ogc' in u or 'robots' in u else ''!r}", flush=True)
        if "GetCapabilities" in u:
            for n in [q for q in re.findall(r"<(?:wfs:)?Name>([^<]+)", x) if ":" in q][:4]:
                b, h, d = voir("be", f"https://geo.api.vlaanderen.be/VKBO/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames={n}&resultType=hits"); print(f"[be] {n} : {re.findall(r'numberMatched=.([0-9]+)', (b or b'').decode('utf-8', 'replace'))}", flush=True)
                b, h, d = voir("be", f"https://geo.api.vlaanderen.be/VKBO/wfs?service=WFS&version=2.0.0&request=DescribeFeatureType&typeNames={n}"); print(f"[be] {n} : champs {re.findall(r'element[^>]+name=.([^ >]+?).[ >]', (b or b'').decode('utf-8', 'replace'))[:60]}", flush=True)
    for nom, u in (("be-meta", "https://metadata.vlaanderen.be/srv/api/search/records/_search"),):
        b, h, d = voir(nom, u, data=json.dumps({"size": 15, "query": {"query_string": {"query": "KBO ondernemingen"}}, "_source": ["resourceTitleObject.default", "link", "uuid"]}).encode(), h={"Content-Type": "application/json", "Accept": "application/json"})
        for q in (json.loads(b)["hits"]["hits"] if b else []):
            s0 = q["_source"]; print(f"[be] {(s0.get('resourceTitleObject') or {}).get('default')} | {[(l.get('protocol'), str((l.get('urlObject') or {}).get('default'))[:120]) for l in (s0.get('link') or [])[:8]]}", flush=True)
    for nom, u in (("it-runts", "https://servizi.lavoro.gov.it/runts/it-it/Lista-enti"), ("it-start", "https://startup.registroimprese.it/isin/home"), ("it-start2", "https://startup.registroimprese.it/isin/static/startup/index.html"), ("be-kbo", "https://kbopub.economie.fgov.be/robots.txt"), ("be-od", "https://opendata.brussels.be/robots.txt")):
        b, h, d = voir(nom, u); x = (b or b"").decode("utf-8", "replace"); print(f"[{nom}] {structure(x)[:900] if 'robots' not in u else repr(x[:300])} ; fichiers {sorted(set(re.findall(r'(?i)href=.([^ >]+[.](?:csv|xlsx?|zip))', x)))[:10]}", flush=True)


def sondes71():   # 22.12 (20h) : VKBO (Flandre) : droit d'usage, fichier complet à télécharger, valeurs, pages possibles
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for u in ("https://www.vlaanderen.be/digitaal-vlaanderen/onze-oplossingen/geografische-webdiensten/gebruiksrecht-en-privacyverklaring-geografische-webdiensten", "https://download.vlaanderen.be/robots.txt", "https://download.vlaanderen.be/Producten/Detail?id=10933&title=VKBO_ondernemingen_en_vestigingseenheden_V3", "https://download.vlaanderen.be/product/10933"):
        b, h, d = voir("be", u); x = (b or b"").decode("utf-8", "replace"); print(f"[be] {u[:90]} {len(x)} ; {txt(x)[:3500]!r} ; liens {sorted(set(re.findall(r'(?:href|src)=.([^ >]*(?:ownload|zip|api|bestel|licent|main)[^ >]*)', x)))[:20]}", flush=True)
    b, h, d = voir("be", "https://metadata.vlaanderen.be/srv/api/search/records/_search", data=json.dumps({"size": 6, "query": {"query_string": {"query": "\"VKBO ondernemingen en vestigingseenheden\""}}, "_source": ["resourceTitleObject.default", "MD_LegalConstraintsOtherConstraintsObject", "MD_LegalConstraintsUseLimitationObject", "resourceAbstractObject.default", "cl_maintenanceAndUpdateFrequency", "resourceDate", "licenseObject"]}).encode(), h={"Content-Type": "application/json", "Accept": "application/json"})
    for q in (json.loads(b)["hits"]["hits"] if b else []):
        print(f"[be] méta {json.dumps(q['_source'], ensure_ascii=False)[:3000]}", flush=True)
    W = "https://geo.api.vlaanderen.be/VKBO/wfs?service=WFS&version=2.0.0&request=GetFeature&typeNames=VKBO:Vkbo&outputFormat=application/json&"; F = "https://geo.api.vlaanderen.be/VKBO/ogc/features/v1/collections/Vkbo/items?f=application%2Fjson&"
    b, h, d = voir("be", F.split("/items")[0] + "?f=application%2Fjson"); print(f"[be] collection {(b or b'')[:1500]!r}", flush=True)
    b, h, d = voir("be", F.split("/items")[0] + "/queryables?f=application%2Fjson"); print(f"[be] filtres {(b or b'')[:300]!r}", flush=True)
    for q in ("count=2", "count=1000&startIndex=0", "count=1000&startIndex=9500", "count=1000&startIndex=20000", "count=1000&sortBy=OIDN&cql_filter=OIDN%3E1000000"):
        b, h, d = voir("be", W + q)
        if b:
            try:
                j = json.loads(b); l = j["features"]; p = [r["properties"] for r in l]; print(f"[be] {q} : {d:.1f}s {len(b)} o ; {len(l)} entrées ; total {j.get('numberMatched')} {j.get('totalFeatures')} ; {({k: masque(v)[:40] for k, v in p[0].items()} if q == 'count=2' else '')}", flush=True)
                if len(p) > 500 and "startIndex=0" in q:
                    t = pd.DataFrame(p)
                    for c in t.columns:
                        if t[c].nunique() <= 40:
                            print(f"[be]   {c} : {t[c].value_counts(dropna=False).head(25).to_dict()}", flush=True)
                    for c in ("UIDN", "OIDN", "Datum_inschrijving", "KBO_NISCODE"):
                        print(f"[be]   {c} de {t[c].dropna().min()} à {t[c].dropna().max()}", flush=True)
            except Exception as e:
                print(f"[be] {q} {type(e).__name__} {b[:400]!r}", flush=True)


def belgique():
    """22.12 : Belgique, PARTIEL (Flandre). VKBO, copie de la Banque-Carrefour des Entreprises tenue par Digitaal Vlaanderen, service ouvert mis à jour chaque jour, licence « Modellicentie voor gratis hergebruik ».
    Personnes morales actives ayant leur siège en Flandre. Ni téléphone, ni courriel, ni indépendants. Bruxelles et la Wallonie : sociétés avec LEI seulement (GLEIF)."""
    W = "https://geo.api.vlaanderen.be/VKBO/wfs?"; ch = ["OIDN", "Ondernemingsnr", "Maatschappelijke_naam", "Commerciele_naam", "Startdatum", "Type_onderneming", "Rechtsvorm", "Rechtstoestand", "Einddat_ambtsh_doorhaling", "KBO_Postcode", "KBO_Gemeente", "Omschrijving_hoofdact_BTW"]
    def lire(der):
        q = {"service": "WFS", "version": "2.0.0", "request": "GetFeature", "typeNames": "VKBO:Vkbo", "outputFormat": "application/json", "count": 5000, "sortBy": "OIDN", "propertyName": ",".join(ch), "cql_filter": f"Type_onderneming='Rechtspersoon' AND OIDN>{der}"}
        for essai in range(5):
            time.sleep(2 + 20 * essai)
            try:
                return [r["properties"] for r in json.loads(get(W + urllib.parse.urlencode(q), 180))["features"]]
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    raise RuntimeError(f"be : le service répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except Exception as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[be] {err}, nouvel essai", flush=True)
        raise RuntimeError("be : le service ne répond plus")
    l, der, t0 = [], 0, time.time()
    while True:
        r = lire(der)
        if not r:
            break
        ids = [int(q["OIDN"]) for q in r]
        if min(ids) <= der or ids != sorted(ids) or any(q["Type_onderneming"] != "Rechtspersoon" for q in r):
            raise RuntimeError("be : le service ignore le tri ou le filtre, rien n'est écrit")
        l += [{k: q.get(k) for k in ch} for q in r]; der = ids[-1]
        if len(l) % 100000 < 5000:
            print(f"[be] {len(l)} personnes morales, {int(time.time() - t0)} s", flush=True)
        if time.time() - t0 > 4 * 3600:
            raise RuntimeError("be : trop long, rien n'est écrit")
    d = pd.DataFrame(l); d["n"] = d["Ondernemingsnr"].astype(str).str.replace(r"\D", "", regex=True).str.zfill(10); tot = len(d); d = d.drop_duplicates("n"); v = lambda c: d[c].astype(str).str.strip().replace({"": None, "None": None, "nan": None})
    print(f"[be] {tot} lignes, {len(d)} numéros ; situation {v('Rechtstoestand').value_counts().head(12).to_dict()} ; formes {v('Rechtsvorm').value_counts().head(12).to_dict()} ; communes {v('KBO_Gemeente').value_counts().head(6).to_dict()}", flush=True)
    if len(d) < 300000:
        raise RuntimeError(f"be : {len(d)} personnes morales seulement, récolte jugée incomplète")
    normal = v("Rechtstoestand").eq("Normale toestand") & ~v("Einddat_ambtsh_doorhaling").fillna("").str.startswith("9999"); deb = v("Startdatum").str[:10]
    o = pd.DataFrame({"pays": "be", "id": "be:" + d["n"], "numero": d["n"], "nom": v("Maatschappelijke_naam").fillna(v("Commerciele_naam")), "forme_brute": v("Rechtsvorm"), "statut": normal.map({True: "actif", False: "autre"}), "date_debut": deb.where(deb.ne("1900-01-01")), "code_postal": v("KBO_Postcode"), "ville": v("KBO_Gemeente"),
                      "activite_brute": v("Omschrijving_hoofdact_BTW"), "source": "Banque-Carrefour des Entreprises, données publiques, enrichies par la Flandre (VKBO, Digitaal Vlaanderen)", "licence": "Modellicentie voor gratis hergebruik", "individuelle": False, "numero_registre": d["n"]})
    r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet"); g = g[g["Entity.LegalAddress.Country"].eq("BE")].copy()
    g["n"] = g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"].fillna("").str.replace(r"\D", "", regex=True).str.zfill(10); m = g[g["n"].str.match(r"[01]\d{9}")].drop_duplicates("n").set_index("n"); o["lei"] = o["numero"].map(m["LEI"]); a = g[~g["n"].isin(set(o["numero"]))]
    a = pd.DataFrame({"pays": "be", "id": "be:" + a["n"].where(a["n"].str.match(r"[01]\d{9}"), a["LEI"]), "numero": a["n"].where(a["n"].str.match(r"[01]\d{9}"), a["LEI"]), "nom": a["Entity.LegalName"], "lei": a["LEI"], "code_postal": a["Entity.LegalAddress.PostalCode"], "ville": a["Entity.LegalAddress.City"], "forme_brute": a["Entity.LegalForm.EntityLegalFormCode"],
                      "statut": a["Entity.EntityStatus"].map({"ACTIVE": "actif", "INACTIVE": "radie"}).fillna("autre"), "source": "GLEIF, Golden Copy (identifiants LEI)", "licence": "CC0 1.0", "numero_registre": a["n"]})
    print(f"[be] LEI : {len(g)} entités belges, {int(o['lei'].notna().sum())} reliées par le numéro, {len(a)} ajoutées (surtout Bruxelles et Wallonie)", flush=True)
    ecrire("be", pd.concat([o, a], ignore_index=True).drop_duplicates("id"), {"note": "partiel : personnes morales actives ayant leur siège en Flandre (VKBO) ; Bruxelles et Wallonie : sociétés avec LEI seulement ; indépendants absents", "vkbo": int(len(o))})


def sondes72():   # 22.12 (20h45) : Géorgie, registre statistique des entreprises (Geostat) ; règles, liens de fichiers, formulaire. Textes masqués
    import html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for u in ("https://www.geostat.ge/robots.txt", "https://www.geostat.ge/en/modules/categories/69", "https://www.geostat.ge/en/modules/categories/530", "https://www.geostat.ge/en/modules/categories/558", "https://www.geostat.ge/en/single-news/3818", "http://br.geostat.ge/", "https://br.geostat.ge/robots.txt", "http://br.geostat.ge/register_geo/index.php", "https://www.geostat.ge/en/page/terms-of-use"):
        b, h, d = voir("ge", u); x = (b or b"").decode("utf-8", "replace")
        print(f"[ge] {u} {h.get('Content-Type')} {len(x)} ; {repr(x[:300]) if 'robots' in u else structure(x)[:700]} ; liens {sorted(set((H.unescape(a), txt(t)[:60]) for a, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(r'(?i)[.](xlsx?|zip|csv|rar)|br[.]geostat|regist', a + t)))[:25]} ; {txt(x)[-2500:-900] if 'categories/69' in u or '3818' in u or 'br.' in u else ''!r}", flush=True)
    for nom, u in (("kg", "https://www.stat.gov.kg/ru/"), ("kg", "https://www.stat.gov.kg/robots.txt"), ("mk", "https://www.stat.gov.mk/"), ("al", "https://www.instat.gov.al/"), ("me", "https://monstat.org/robots.txt")):
        b, h, d = voir(nom, u); x = (b or b"").decode("utf-8", "replace"); print(f"[{nom}] {u} {len(x)} ; {sorted(set((H.unescape(a)[:110], txt(t)[:60]) for a, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(r'(?i)регистр|егр|regist', a + t)))[:20]}", flush=True)


def sondes73():   # 22.12 (21h) : Géorgie, registre des entreprises de Geostat (br.geostat.ge) : adresses appelées par la page, champs, volume, règles. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    b, h, d = voir("ge", "https://br.geostat.ge/"); x = (b or b"").decode("utf-8", "replace"); print(f"[ge] {len(x)} ; {x[:1200]!r}", flush=True)
    for sc in re.findall(r'src="([^"]+[.]js)"', x)[:4]:
        y = (voir("ge", urllib.parse.urljoin("https://br.geostat.ge/", sc))[0] or b"").decode("utf-8", "replace")
        print(f"[ge] {sc} {len(y)} ; adresses {sorted(set(re.findall(r'[\"\'`](/?(?:https?://[a-z0-9.:/-]+)?[a-zA-Z0-9_/-]*api/?[a-zA-Z0-9_/${}.?=&-]*)[\"\'`]', y)))[:60]} ; captcha={'captcha' in y.lower()} ; {[y[max(0, m.start() - 200):m.start() + 500] for m in list(re.finditer(r'xlsx|exportTo|/documents|baseURL', y))[:5]]}", flush=True)
    p, n, g = _chrome(); vu = []
    def note(r):
        if r.request.resource_type in ("xhr", "fetch"):
            try:
                c = r.body(); vu.append(f"{r.request.method} {r.url[:200]} {r.status} {len(c)} o corps={str(r.request.post_data)[:300]} ; {masque(c[:900].decode('utf-8', 'replace')) if 'json' in (r.headers.get('content-type') or '') else ''} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:20000].decode('utf-8', 'replace'))))[:50]}")
            except Exception as e:
                vu.append(f"{r.request.method} {r.url[:200]} {type(e).__name__}")
    g.on("response", note)
    try:
        g.goto("https://br.geostat.ge/", wait_until="networkidle", timeout=90000)
    except Exception as e:
        print(f"[ge] {type(e).__name__}", flush=True)
    c = g.content(); print(f"[ge] {g.url} ; {masque_html(c)[:3500]} ; texte {txt(c)[:2000]!r}", flush=True)
    for l in vu[:25]:
        print(f"[ge] appel {l}", flush=True)
    vu.clear()
    try:   # bouton de recherche sans critère, puis avec un morceau de nom
        bt = g.locator("button:visible"); print(f"[ge] boutons {[bt.nth(i).inner_text()[:30] for i in range(min(bt.count(), 25))]}", flush=True)
        ip = g.locator("input[type=text]:visible"); print(f"[ge] champs visibles {ip.count()} {[ip.nth(i).get_attribute('placeholder') or ip.nth(i).get_attribute('name') for i in range(min(ip.count(), 12))]}", flush=True)
        g.locator("button[type=submit]:visible").first.click(timeout=10000); g.wait_for_timeout(8000)
    except Exception as e:
        print(f"[ge] recherche : {type(e).__name__} {str(e)[:200]}", flush=True)
    c = g.content(); print(f"[ge] après : {g.url[:200]} ; lignes {c.count('<tr')} ; {re.findall(r'(?i)[^<>]{0,40}(?:total|found|სულ|ნაპოვნი)[^<>]{0,60}', c)[:6]} ; captcha={'captcha' in c.lower()}", flush=True)
    for l in vu[:12]:
        print(f"[ge] appel {l}", flush=True)
    n.close(); p.stop()


def sondes74():   # 22.12 (21h15) : Géorgie, API publique de Geostat : règles, volume, taille des pages, ordre (comptes seulement)
    import html as H
    A = "https://br-api.geostat.ge/"; h0 = {"Origin": "https://br.geostat.ge", "Referer": "https://br.geostat.ge/", "Accept": "application/json"}
    for u in (A + "robots.txt", A):
        b, h, d = voir("ge", u); print(f"[ge] {u} {h.get('Content-Type')} {(b or b'')[:600]!r}", flush=True)
    x = (voir("ge", "https://br.geostat.ge/")[0] or b"").decode("utf-8", "replace"); y = (voir("ge", "https://br.geostat.ge" + re.search(r'src="(/assets/index[^"]+)"', x).group(1))[0] or b"").decode("utf-8", "replace")
    for m in list(re.finditer(r"(?i)copyright|terms of|license|personal data|პერსონალ|საავტორო|გამოყენებ|წყაროს მითით", y))[:12]:
        print(f"[ge] texte {y[max(0, m.start() - 250):m.start() + 450]!r}", flush=True)
    for sc in sorted(set(re.findall(r"assets/api-[A-Za-z0-9_-]+[.]js", y))):
        z = (voir("ge", "https://br.geostat.ge/" + sc)[0] or b"").decode("utf-8", "replace"); print(f"[ge] {sc} {len(z)} : {z[:6000]!r}", flush=True)
    b, h, d = voir("ge", "https://www.geostat.ge/en"); w = (b or b"").decode("utf-8", "replace"); print(f"[ge] liens {[(H.unescape(a), re.sub(r'<[^>]+>', '', t).strip()[:50]) for a, t in re.findall(r'(?s)<a[^>]+href=.([^ >]+?).[ >](.*?)</a>', w) if re.search(r'(?i)terms|polic|copyright|licen|dissemin|conditions', a + t)][:12]}", flush=True)
    ids = {}
    for q in ("page=1&limit=50", "page=1&limit=1000", "page=1&limit=5000", "page=2&limit=1000", "page=1&limit=1000&", "page=1000&limit=1000", "page=1&limit=100&legalForm=1", "page=1&limit=100&isActive=1"):
        b, h, d = voir("ge", A + "api/documents?lang=en&" + q, h=h0)
        if not b:
            continue
        j = json.loads(b); l = j.get("data") or []; ids[q] = [r["Stat_ID"] for r in l]
        print(f"[ge] {q} : {d:.1f}s {len(b)} o ; {len(l)} fiches ; reste {({k: v for k, v in j.items() if k != 'data'})} ; Stat_ID {ids[q][:1]} à {ids[q][-1:]} croissant={ids[q] == sorted(ids[q])} ; en-têtes {({k: v for k, v in h.items() if re.search('(?i)limit|retry|cache', k)})}", flush=True)
        if l and q.startswith("page=1&limit=1000"):
            t = pd.DataFrame(l)
            for c in ("Legal_Form", "Abbreviation", "ISActive", "Region_name", "City_name", "Change", "Zoma"):
                print(f"[ge]   {c} {t[c].value_counts(dropna=False).head(16).to_dict()}", flush=True)
            for c in ("Legal_Code", "Personal_no", "Init_Reg_date", "Reg_Date"):
                print(f"[ge]   {c} formes {t[c].astype(str).str.replace(r'[0-9]', '9', regex=True).str.replace(r'[A-Za-z]', 'x', regex=True).value_counts().head(6).to_dict()}", flush=True)
    k = list(ids); print(f"[ge] page 1 relue identique {ids.get(k[1]) == ids.get(k[4]) if len(k) > 4 else None} ; recouvrement pages 1 et 2 : {len(set(ids.get(k[1], [])) & set(ids.get(k[3], []))) if len(k) > 3 else None}", flush=True)


def sondes75():   # 22.12 (21h45) : Géorgie, conditions d'usage des données de Geostat
    import html as H
    b, h, d = voir("ge", "https://www.geostat.ge/en/page/monacemta-gamoyenebis-pirobebi"); t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", (b or b"").decode("utf-8", "replace"))))); i = t.rfind("Terms of Use"); i = max(0, t.find("Go back"), i - 200 if i > 0 else 0)
    print(f"[ge] {len(t)} : {t}", flush=True)


def georgie():
    """22.12 : Géorgie, registre statistique des entreprises de Geostat (br.geostat.ge), complet et à jour chaque mois. Conditions lues le 22.12 : réutilisation libre, commerciale comprise, source à citer.
    Jamais gardés : numéro personnel, dirigeant, associés, courriel, téléphone, adresse exacte."""
    A = "https://br-api.geostat.ge/api/documents?lang=en&"; N = 2500; h0 = {"Referer": "https://br.geostat.ge/", "Accept": "application/json"}; L, t0 = {}, time.time()
    def lire(p):
        for essai in range(7):
            time.sleep(3 + 25 * essai)
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{A}page={p}&limit={N}", headers=dict(UA, **h0)), timeout=240) as r:
                    if int(r.headers.get("X-RateLimit-Remaining") or 99) < 20:   # le site compte les demandes : on attend
                        time.sleep(60)
                    return json.loads(r.read())
            except urllib.error.HTTPError as e:
                if e.code == 403:
                    raise RuntimeError("ge : le site répond 403, arrêt")
                if e.code == 429:
                    time.sleep(120)
                err = f"HTTP {e.code}"
            except Exception as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[ge] page {p} : {err}", flush=True)
        raise RuntimeError("ge : le site ne répond plus, rien n'est écrit")
    p, tot = 1, None
    while True:
        j = lire(p); tot = j["pagination"]["total"]
        for r in j["data"]:
            c = re.sub(r"\D", "", str(r.get("Legal_Code") or "")); L[r["Stat_ID"]] = (c if 0 < len(c) <= 9 else "", r.get("Full_Name"), r.get("Legal_Form"), r.get("ISActive"), str(r.get("Init_Reg_date") or r.get("Reg_Date") or "")[:10], r.get("Region_name"), r.get("City_name"), r.get("Activity_Name"))
        if p % 40 == 1:
            print(f"[ge] page {p}/{j['pagination']['totalPages']}, {len(L)} fiches sur {tot}, {int(time.time() - t0)} s", flush=True)
        if not j["data"] or p >= j["pagination"]["totalPages"]:
            break
        p += 1
        if time.time() - t0 > 4.6 * 3600:
            raise RuntimeError("ge : trop long, rien n'est écrit")
    d = pd.DataFrame([(k, *v) for k, v in L.items()], columns=["sid", "code", "nom", "forme_brute", "act", "date", "region", "commune", "activite_brute"])
    print(f"[ge] {len(d)} fiches distinctes sur {tot} ; sans nom {int(d['nom'].isna().sum())} ; actives {int(d['act'].eq(1).sum())} ; formes {d['forme_brute'].value_counts().head(20).to_dict()} ; régions {d['region'].value_counts().head(14).to_dict()}", flush=True)
    if len(d) < 0.98 * tot or tot < 1000000:
        raise RuntimeError("ge : lecture incomplète, rien n'est écrit")
    d = d[d["nom"].fillna("").str.strip().ne("")].copy(); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip(); double = d["code"].duplicated(keep=False) | d["code"].eq("")
    d["numero"] = d["code"].where(~double, "S" + d["sid"].astype(str)); d["numero_registre"] = d["code"].where(d["code"].ne("")); d["statut"] = d["act"].eq(1).map({True: "actif", False: "autre"}); d["date_debut"] = d["date"].where(d["date"].str.match(r"(?:19|20)\d\d-\d\d-\d\d"))
    v = d["commune"].fillna("").str.replace(r"(?i)^(the )?city of |\s+municipality$", "", regex=True).str.strip(); d["ville"] = v.where(~d["region"].fillna("").str.contains("Tbilisi"), "Tbilisi").where(d["region"].fillna("Unknown").ne("Unknown")); d.loc[d["ville"].isin(["", "Unknown"]), "ville"] = None
    d["individuelle"] = d["forme_brute"].fillna("").str.contains("(?i)individual"); d["pays"] = "ge"; d["id"] = "ge:" + d["numero"]; d["source"] = "Geostat, Business Register (br.geostat.ge)"; d["licence"] = "réutilisation libre, commerciale comprise, source à citer (Geostat, Terms of Use)"
    print(f"[ge] numéros en double ou absents {int(double.sum())} ; villes {d['ville'].value_counts().head(10).to_dict()} ; sans ville {int(d['ville'].isna().sum())}", flush=True)
    ecrire("ge", avec_gleif("ge", d.reset_index(drop=True)), {"individuelles": int(d["individuelle"].sum()), "note": "actif = en activité selon Geostat ; autre = inscrite, sans activité constatée"})


def sondes76():   # 22.12 (16h) : Wallonie et Bruxelles (services géographiques), Ouzbékistan (registr.stat.uz), Bolivie, Azerbaïdjan, Curaçao, Bhoutan, Palestine, Tchad, Costa Rica : robots.txt puis forme. Textes masqués
    from concurrent.futures import ThreadPoolExecutor
    import http.cookiejar, html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    S = [("be-wal", ["https://geoservices.wallonie.be/arcgis/rest/services/ECONOMIE?f=json", "https://geoservices.wallonie.be/arcgis/rest/services?f=json"]), ("be-odwb", ["https://www.odwb.be/robots.txt"]), ("be-stat", ["https://statbel.fgov.be/robots.txt"]),
         ("uz", ["https://registr.stat.uz/", "https://registr.stat.uz/ru"]), ("bo", ["https://miempresa.seprec.gob.bo/", "https://www.seprec.gob.bo/"]), ("az", ["https://new.e-taxes.gov.az/"]), ("cw", ["https://curacao-chamber.cw/"]), ("sx", ["https://www.chamberofcommerce.sx/business-registry/"]), ("bt", ["https://www.citizenservices.gov.bt/"]), ("ps", ["https://www.mne.gov.ps/robots.txt"]),
         ("cr", ["https://api.hacienda.go.cr/fe/ae?identificacion=3101005744", "https://datosabiertos.gob.go.cr/robots.txt"]), ("py", ["https://datos.gov.py/robots.txt"]), ("ni", ["https://www.registropublico.gob.ni/"]), ("jm", ["https://data.gov.jm/robots.txt"]), ("tt", ["https://rgd.legalaffairs.gov.tt/ttNameSearch/"]), ("sc", ["https://eservice.egov.sc/BizRegistration/WebSearchBusiness.aspx"]), ("mu", ["https://onlinesearch.mns.mu/robots.txt"]), ("bw", ["https://www.cipa.co.bw/"]), ("sz", ["https://www.online.gov.sz/"]), ("mz", ["https://www.dnrn.gov.mz/"]), ("rw", ["https://org.rdb.rw/"]),
         ("la", ["https://www.moic.gov.la/"]), ("fj", ["https://www.digital.gov.fj/"]), ("vu", ["https://www.vfsc.vu/"]), ("to", ["https://www.businessregistries.gov.to/"]), ("nr", ["https://www.naurugov.nr/"]), ("ck", ["https://registry.justice.gov.ck/robots.txt"]), ("mh", ["https://www.register-iri.com/robots.txt"]), ("gp", ["https://www.guernseyregistry.com/article/155212/Terms-and-Conditions"])]
    def une(t):
        nom, us = t; out = []; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        def lire(u, n=3000000):
            time.sleep(2)
            with op.open(urllib.request.Request(u, headers=UA), timeout=50) as r:
                return r.read(n).decode("utf-8", "replace"), r.headers.get("Content-Type"), r.geturl()
        try:
            x, ct, _ = lire(urllib.parse.urljoin(us[0], "/robots.txt"), 20000); out.append(f"[{nom}] robots : {re.sub(chr(10), ' | ', x)[:500] if 'html' not in (ct or '') else 'aucun'}")
        except urllib.error.HTTPError as e:
            out.append(f"[{nom}] robots : HTTP {e.code}")
        except Exception as e:
            out.append(f"[{nom}] robots : {type(e).__name__} {str(e)[:80]}"); return out
        for u in us:
            if "robots" in u:
                continue
            try:
                x, ct, fin = lire(u)
            except Exception as e:
                out.append(f"[{nom}] {u} {type(e).__name__} {str(e)[:90]}"); continue
            if x[:1] == "{":
                out.append(f"[{nom}] {u} : {x[:1800] if nom != 'cr' else sorted(json.loads(x))}"); continue
            out.append(f"[{nom}] {fin[:110]} ; {structure(x)[:900]} ; liens {sorted(set(q for q in re.findall(r'href=.([^ >\"\']+)', x) if re.search(r'(?i)search|regist|busc|empres|poisk|download|open', q)))[:18]} ; texte {txt(x)[:400]!r}")
            api = set()
            for sc in [q for q in re.findall(r'<script[^>]+src=["\']?([^ >"\']+)', x) if not re.search(r"google|jquery|bootstrap|polyfill|wp-|cdn|fontawesome", q, re.I)][:5]:
                try:
                    y = lire(urllib.parse.urljoin(fin, sc), 8000000)[0]
                except Exception:
                    continue
                api |= set(q[:110] for q in re.findall(r'["\'`]((?:https?://[a-zA-Z0-9.-]+)?/?[a-zA-Z0-9_/-]*(?:api|search|busc|regist|compan|empresa|entit)[a-zA-Z0-9_/${}.?=&:-]*/[a-zA-Z0-9_/${}.?=&:-]*)["\'`]', y))
                if "captcha" in y.lower():
                    api.add("(captcha dans un script)")
            if api:
                out.append(f"[{nom}] scripts : {sorted(api)[:30]}")
        return out
    with ThreadPoolExecutor(10) as ex:
        for o in ex.map(une, S):
            for l in o:
                print(l[:2200], flush=True)


def sondes77():   # 22.12 (16h15) : Seychelles (recherche publique), Botswana (CIPA, logiciel Catalyst), Bolivie (SEPREC) : règles, volume, forme. Textes masqués
    import html as H, http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    U = "https://eservice.egov.sc/BizRegistration/WebSearchBusiness.aspx"; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); P = "ctl00$ContentPlaceHolder1$"
    try:
        x = op.open(urllib.request.Request(U, headers=UA), timeout=60).read().decode("utf-8", "replace"); q = _aspx(x)
        for mot in ("a", "ltd", "island"):
            time.sleep(4); y = op.open(urllib.request.Request(U, data=urllib.parse.urlencode({**q, P + "txtSearch": mot, P + "btnSearch": "Search"}).encode(), headers=dict(UA, Referer=U)), timeout=120).read().decode("utf-8", "replace"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)
            print(f"[sc] « {mot} » : {len(y)} car., {len(lg)} lignes ; captcha={'captcha' in y.lower()} ; en-têtes {[txt(v) for v in re.findall(r'(?s)<th[^>]*>(.*?)</th>', y)][:12]} ; pages {sorted(set(re.findall(r'Page[$](?:[0-9]+|Last|Next)', y)))[:14]} ; comptes {re.findall(r'(?i)[^<>]{0,40}(?:records?|results?|found)[^<>]{0,40}', y)[:4]} ; {[masque(txt(v))[:160] for v in lg[10:16]]} ; liens {[masque(v)[:80] for v in re.findall(r'href=.([^ >]+)', y) if 'doPostBack' in v or 'aspx?' in v][:4]}", flush=True)
    except Exception as e:
        print(f"[sc] {type(e).__name__} {str(e)[:150]}", flush=True)
    p, n, g = _chrome()
    for nom, u in (("bw", "https://www.cipa.co.bw/master/ui/start/CIPARegisterSearch"), ("bo", "https://miempresa.seprec.gob.bo/")):
        vu = []; g.on("request", lambda r, vu=vu: r.resource_type in ("xhr", "fetch") and vu.append(f"{r.method} {r.url[:150]}"))
        try:
            r = g.goto(u, wait_until="networkidle", timeout=60000); print(f"[{nom}] réponse {r.status if r else None}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__}", flush=True)
        c = g.content(); print(f"[{nom}] {g.url[:140]} ; captcha={'captcha' in c.lower()} ; {masque_html(c)[:1800]} ; appels {vu[:14]} ; texte {txt(c)[:900]!r}", flush=True); time.sleep(3)
        if nom == "bw":
            for q in ("a", "company"):
                try:
                    f = "#QueryString" if g.locator("#QueryString").count() else "input[type=text]:visible"; g.locator(f).first.fill(q, timeout=8000); g.locator("button.appSearchButton, button:has-text('Search'):visible").first.click(timeout=8000); g.wait_for_load_state("networkidle", timeout=60000); time.sleep(4); c = g.content()
                    print(f"[bw] « {q} » : lignes {c.count('registerItemSearch-results-page-line')} ; {re.findall(r'(?i)[^<>]{0,60}(?:showing| of |results)[^<>]{0,60}', c)[:6]} ; {masque(txt(c))[:900]}", flush=True)
                except Exception as e:
                    print(f"[bw] « {q} » {type(e).__name__} {str(e)[:200]}", flush=True)
        if nom == "bo":
            for t in ("Buscar", "Buscador", "Consulta", "Empresas"):
                try:
                    l = g.get_by_text(re.compile(t, re.I)); print(f"[bo] {t} : {l.count()} {[l.nth(i).inner_text()[:50] for i in range(min(4, l.count()))]}", flush=True)
                except Exception as e:
                    print(f"[bo] {type(e).__name__}", flush=True)
            for sc in re.findall(r'src="?([^" >]+[.]js)', c)[:3]:
                y = (voir("bo", urllib.parse.urljoin(g.url, sc))[0] or b"").decode("utf-8", "replace"); print(f"[bo] {sc} {len(y)} ; {sorted(set(re.findall(r'[a-zA-Z0-9_/-]*(?:buscador|busqueda|consulta|publico|publica|empresas)[a-zA-Z0-9_/?=&{}$.-]*', y)))[:50]}", flush=True)
    n.close(); p.stop()


def sondes78():   # 22.12 (16h30) : Bolivie, SEPREC : consulta de empresas et directorio (pages publiques) : appels, champs, volume, règles. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    b, h, d = voir("bo", "https://servicios.seprec.gob.bo/robots.txt"); print(f"[bo] robots {(b or b'')[:300]!r}", flush=True)
    p, n, g = _chrome(); vu = []
    def note(r):
        if r.request.resource_type in ("xhr", "fetch"):
            try:
                c = r.body().decode("utf-8", "replace"); vu.append(f"{r.request.method} {r.url[:220]} {r.status} {len(c)} ; corps {str(r.request.post_data)[:200]} ; en-têtes {[k for k in r.request.headers if k in ('authorization', 'x-api-key', 'recaptcha', 'token')]} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:30000])))[:45]} ; {re.findall(r'\"(?:total|count|cantidad|filas)[A-Za-z]*\":[0-9]+', c)[:4]} ; {masque(c[:500])}")
            except Exception as e:
                vu.append(f"{r.request.method} {r.url[:200]} {type(e).__name__}")
    g.on("response", note)
    for u in ("https://miempresa.seprec.gob.bo/#/consulta-empresas", "https://miempresa.seprec.gob.bo/#/consulta-empresas-geo", "https://miempresa.seprec.gob.bo/#/login"):
        vu.clear()
        try:
            g.goto(u, wait_until="networkidle", timeout=60000); g.wait_for_timeout(3000)
        except Exception as e:
            print(f"[bo] {type(e).__name__}", flush=True)
        if u.endswith("login"):
            try:
                g.get_by_text("Directorio Unidades Económicas").first.click(timeout=8000); g.wait_for_timeout(6000)
            except Exception as e:
                print(f"[bo] directorio {type(e).__name__}", flush=True)
        try:
            i = g.locator("input[type=text]:visible"); print(f"[bo] {g.url} : champs {[i.nth(k).get_attribute('placeholder') or i.nth(k).get_attribute('aria-label') or i.nth(k).get_attribute('id') for k in range(min(8, i.count()))]}", flush=True)
            if i.count():
                i.first.fill("comercial"); i.first.press("Enter"); g.wait_for_timeout(5000)
                k = g.locator("button:visible", has_text=re.compile("buscar", re.I))
                if k.count():
                    k.first.click(timeout=6000); g.wait_for_timeout(6000)
        except Exception as e:
            print(f"[bo] recherche {type(e).__name__} {str(e)[:150]}", flush=True)
        c = g.content(); print(f"[bo] {g.url} ; captcha={'captcha' in c.lower()} ; {masque_html(c)[:900]} ; texte {masque(txt(c))[:600]} ; mots {re.findall(r'(?i)(?:mostrando|total|resultados)[^<>]{0,60}', c)[:5]}", flush=True)
        for l in vu[:10]:
            print(f"[bo] appel {l}", flush=True)
        time.sleep(3)
    n.close(); p.stop()


def sondes79():   # 22.12 (16h45) : Bolivie, recherche publique « Unidad Económica » : appel, volume, conditions. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    p, n, g = _chrome(); vu = []
    def note(r):
        if "seprec.gob.bo/api" in r.url:
            try:
                c = r.body().decode("utf-8", "replace"); vu.append(f"{r.request.method} {r.url[:260]} {r.status} {len(c)} ; corps {str(r.request.post_data)[:300]} ; en-têtes {sorted(r.request.headers)} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:60]} ; {re.findall(r'\"(?:total|count|cantidad)[A-Za-z]*\":[0-9]+', c)[:4]} ; {masque(c[:900])}")
            except Exception as e:
                vu.append(f"{r.request.method} {r.url[:200]} {type(e).__name__}")
    g.on("response", note)
    g.goto("https://miempresa.seprec.gob.bo/#/portal", wait_until="networkidle", timeout=60000); g.wait_for_timeout(3000)
    for i in range(3):
        f = g.get_by_placeholder("Escribe el nombre o actividad de la Unidad Económica").first
        if f.count():
            break
        g.goto("https://miempresa.seprec.gob.bo/#/portal", timeout=60000); g.wait_for_timeout(6000)
    print(f"[bo] {g.url} ; liens {sorted(set(re.findall(r'href=\"([^\"]+)', g.content())))[:40]}", flush=True); vu.clear()
    f.fill("comercial"); g.wait_for_timeout(1500); f.press("Enter"); g.wait_for_timeout(5000)
    if not vu:
        b = f.locator("xpath=ancestor::form[1]//button"); print(f"[bo] boutons {b.count()}", flush=True)
        if b.count():
            b.last.click(timeout=8000); g.wait_for_timeout(7000)
    c = g.content(); print(f"[bo] {g.url} ; captcha={'captcha' in c.lower()} ; mots {re.findall(r'(?i)[^<>]{0,40}(?:mostrando|total|resultado|encontra)[^<>]{0,60}', c)[:6]} ; texte {masque(txt(c))[-1500:]}", flush=True)
    for l in vu[:8]:
        print(f"[bo] appel {l}", flush=True)
    t = txt(c); print(f"[bo] règles {re.findall(r'(?i)[^.]{0,200}(?:t[ée]rminos|condiciones|prohib|uso de la inform)[^.]{0,250}', t)[:5]}", flush=True)
    for sc in sorted(set(re.findall(r'src="?([^" >]+chunk[^" >]+[.]js)', c)))[:12]:
        y = (voir("bo", urllib.parse.urljoin("https://miempresa.seprec.gob.bo/", sc))[0] or b"").decode("utf-8", "replace")
        for m in list(re.finditer(r"(?i)t[ée]rminos y condiciones|prohibid|consulta-empresas|busquedas?/", y))[:4]:
            print(f"[bo] {sc} : {y[max(0, m.start() - 250):m.start() + 350]!r}", flush=True)
    n.close(); p.stop()


def sondes80():   # 22.12 (17h) : Bolivie, adresses de l'API publique lues dans les scripts de la page
    x = (voir("bo", "https://miempresa.seprec.gob.bo/")[0] or b"").decode("utf-8", "replace"); js = sorted(set(re.findall(r"/?js/[a-zA-Z0-9.-]+[.]js", x))); print(f"[bo] {len(js)} scripts", flush=True)
    for sc in js:
        if "vendors" in sc:
            continue
        y = (voir("bo", "https://miempresa.seprec.gob.bo/" + sc.lstrip("/"), pause=1.5)[0] or b"").decode("utf-8", "replace")
        a = sorted(set(re.findall(r"""(?:concat[(]|url:|get[(]|post[(])[^;]{0,120}""", y)))
        for m in [q for q in a if re.search(r"(?i)empresa|unidad|consult|busca|directorio|gaceta|publicac", q)][:14]:
            print(f"[bo] {sc} : {m[:220]!r}", flush=True)
        for m in list(re.finditer(r"(?i)nombre o actividad|recaptcha|t[ée]rminos y cond|condiciones de uso", y))[:4]:
            print(f"[bo] {sc} >> {y[max(0, m.start() - 700):m.start() + 900]!r}", flush=True)


def sondes81():   # 22.12 (17h15) : Bolivie, la page « Directorio de Unidades Económicas » avec un mot : quel appel, combien de réponses ?
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    p, n, g = _chrome(); vu = []
    def note(r):
        if "seprec.gob.bo" in r.url and r.request.resource_type in ("xhr", "fetch") and "cdn-cgi" not in r.url:
            try:
                c = r.body().decode("utf-8", "replace"); vu.append((r.url, f"{r.request.method} {r.url[:260]} {r.status} {len(c)} ; en-têtes {sorted(k for k in r.request.headers if not k.startswith('sec-'))} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:60]} ; {re.findall(r'\"(?:total|count|cantidad)[A-Za-z]*\":[0-9]+', c)[:4]} ; {masque(c[:1100])}"))
            except Exception as e:
                vu.append((r.url, type(e).__name__))
    g.on("response", note)
    g.goto("https://miempresa.seprec.gob.bo/", wait_until="networkidle", timeout=60000); vu.clear()
    for u in ("https://miempresa.seprec.gob.bo/#/consulta-empresas-geo?q=comercial",):
        g.goto(u, timeout=60000); g.wait_for_timeout(9000); c = g.content(); print(f"[bo] {g.url} ; captcha={'captcha' in c.lower()} ; texte {txt(c)[-600:] if 'xx' in c else masque(txt(c))[-900:]}", flush=True)
        for _, l in vu[:8]:
            print(f"[bo] appel {l}", flush=True)
    a = next((u for u, l in vu if "omercial" in u), None); n.close(); p.stop()
    B = "https://servicios.seprec.gob.bo/api/"
    for u in ([a] if a else []) + [B + "empresas/buscarEmpresas?filtro=comercial&limite=10&pagina=1", B + "empresas/buscarEmpresas?filtro=&limite=100&pagina=1", B + "empresas/buscarEmpresas?filtro=sa&limite=500&pagina=2"]:
        b, h, d = voir("bo", u, h={"Referer": "https://miempresa.seprec.gob.bo/", "Accept": "application/json"}); c = (b or b"").decode("utf-8", "replace"); print(f"[bo] direct {u} : {d:.1f}s {len(c)} ; {re.findall(r'\"(?:total|count|cantidad)[A-Za-z]*\":[0-9]+', c)[:4]} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:60]} ; {masque(c[:700])}", flush=True)


def permis(u, regles={}):
    """22.12 : lit robots.txt avant toute demande et l'applique (la sonde 82 a interrogé /api/ de deux portails, Panama et Tây Ninh, malgré leur robots.txt : rien n'a été gardé).
    Fichier absent (4xx) = permis ; fichier illisible = refus."""
    import urllib.robotparser
    q = urllib.parse.urlsplit(u); b = f"{q.scheme}://{q.netloc}"
    if b not in regles:
        r = urllib.robotparser.RobotFileParser()
        try:
            time.sleep(1)
            with urllib.request.urlopen(urllib.request.Request(b + "/robots.txt", headers=UA), timeout=60) as x:
                r.parse([] if "html" in (x.headers.get("Content-Type") or "") else x.read(200000).decode("utf-8", "replace").splitlines())
        except urllib.error.HTTPError as e:
            r.parse([]) if 400 <= e.code < 500 else setattr(r, "disallow_all", True)
        except Exception:
            r.disallow_all = True
        r.modified(); regles[b] = r
    return regles[b].can_fetch(UA["User-Agent"], u)


def grouper(S, n=10):   # sonde groupée : robots.txt d'abord, puis la page ; formes seulement (liens de fichiers, champs, texte général de la page)
    from concurrent.futures import ThreadPoolExecutor
    import http.cookiejar, html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    def une(t):
        nom, us = t; out = []; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); vus = set()
        def lire(u, m=4000000):
            time.sleep(2)
            with op.open(urllib.request.Request(u, headers=UA), timeout=60) as r:
                return r.read(m), r.headers.get("Content-Type") or "", r.geturl(), r.headers
        for u in us:
            b = urllib.parse.urlsplit(u).netloc
            if b not in vus:
                vus.add(b)
                try:
                    x, ct, _, _ = lire(urllib.parse.urljoin(u, "/robots.txt"), 20000); out.append(f"[{nom}] robots {b} : {re.sub(chr(10), ' | ', x.decode('utf-8', 'replace'))[:600] if 'html' not in ct else 'aucun'}")
                except urllib.error.HTTPError as e:
                    out.append(f"[{nom}] robots {b} : HTTP {e.code}")
                except Exception as e:
                    out.append(f"[{nom}] robots {b} : {type(e).__name__} {str(e)[:80]}"); break
            if not permis(u):
                out.append(f"[{nom}] {u[:120]} : interdit par robots.txt, non demandé"); continue
            try:
                x, ct, fin, h = lire(u)
            except Exception as e:
                out.append(f"[{nom}] {u[:120]} {type(e).__name__} {str(e)[:90]}"); continue
            if "package_search" in u:
                try:
                    j = json.loads(x)["result"]; out.append(f"[{nom}] {j['count']} jeux : " + " || ".join(f"{q.get('title')} [{q.get('license_title')}] {str(q.get('metadata_modified'))[:10]} " + ", ".join(f"{(r.get('name') or '')[:50]} {r.get('format')} {r.get('size')} {r.get('url')}" for r in q.get("resources", [])[:3]) for q in j["results"][:12]))
                except Exception as e:
                    out.append(f"[{nom}] {type(e).__name__} {x[:200]!r}")
                continue
            if "html" not in ct:
                out.append(f"[{nom}] {u[:140]} : {ct} {h.get('Content-Length')} {h.get('Last-Modified')} ; début {x[:12]!r}"); continue
            x = x.decode("utf-8", "replace"); L = [(txt(n)[:70], urllib.parse.urljoin(fin, l)[:200]) for l, n in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x)]
            f = [q for q in L if re.search(r"(?i)[.](pdf|xlsx?|csv|zip|xml|json|rar|7z)\b|download|open-?data|/file/", q[1])]
            out.append(f"[{nom}] {fin[:140]} ; captcha={'captcha' in x.lower()} ; {masque_html(' '.join(re.findall(r'(?s)<(?:form|input|select)[^>]*>', x)))[:700]} ; fichiers {f[:30]} ; texte {txt(x)[:900]!r}")
        return out
    with ThreadPoolExecutor(n) as ex:
        for o in ex.map(une, S):
            for l in o:
                print(l[:4500], flush=True)


def sondes82():   # 22.12 (18h) : instituts de statistique, listes fiscales, aides d'État (Italie, Panama, Uruguay, Kazakhstan, Macédoine du Nord, Maurice, Bélarus, Kirghizistan…)
    c = lambda b, q: f"{b}/api/3/action/package_search?rows=12&q={urllib.parse.quote(q)}"
    grouper([("it-rna", ["https://www.rna.gov.it/open-data/aiuti", "https://www.rna.gov.it/open-data"]), ("it-anac", [c("https://dati.anticorruzione.gov.it/opendata", "aggiudicatari")]),
             ("pa", [c("https://www.datosabiertos.gob.pa", "sociedades"), c("https://www.datosabiertos.gob.pa", "aviso de operación"), c("https://www.datosabiertos.gob.pa", "empresas")]), ("pa-inec", ["https://www.inec.gob.pa/publicaciones/Default2.aspx?ID_CATEGORIA=4&ID_SUBCATEGORIA=12"]),
             ("uy", ["https://www4.ine.gub.uy/anda/index.php/catalog/782", "https://www4.ine.gub.uy/anda5/index.php/catalog/782"]), ("kz-kgd", ["https://kgd.gov.kz/ru/section/spiski-platelshchikov", "https://kgd.gov.kz/ru/content/spisok-nalogoplatelshchikov-1"]),
             ("mk", ["https://ujp.gov.mk/en/vodic/category/944"]), ("mu", ["https://www.mra.mu/download/LstofVATRegPersons-Ju26.pdf"]), ("by", ["https://www.nalog.gov.by/", "https://egr.gov.by/"]), ("kg", ["https://sti.gov.kg/", "https://www.sti.gov.kg/"]), ("kg-zak", ["https://zakupki.okmot.kg/"]),
             ("vn-tn", [c("https://data.tayninh.gov.vn", "doanh nghiệp")]), ("vn-dn", [c("https://congdulieu.danang.gov.vn", "doanh nghiệp")]), ("vn-hcm", [c("https://opendata.hochiminhcity.gov.vn", "doanh nghiệp")]), ("vn-ld", [c("https://opendata.lamdong.gov.vn", "doanh nghiệp")]), ("vn", [c("https://data.gov.vn", "doanh nghiệp")]),
             ("me", [c("https://data.gov.me", "PDV"), c("https://data.gov.me", "privredni")]), ("ca-odbus", ["https://www.statcan.gc.ca/en/lode/databases/odb"]), ("az-stat", ["https://www.stat.gov.az/"]), ("rw-rra", ["https://www.rra.gov.rw/en/home"]), ("ao-agt", ["https://agt.minfin.gov.ao/"]), ("bs-vat", ["https://inlandrevenue.finance.gov.bs/"]), ("fj-frcs", ["https://www.frcs.org.fj/"]),
             ("us-pr", ["https://rcp.estado.pr.gov/en", "https://rceweb.estado.pr.gov/en/search"])], 14)


def sondes83():   # 22.12 (18h30) : Macédoine du Nord (recherche publique du fisc), Bahamas et Maurice (listes d'assujettis), Porto Rico (navigateur), Uruguay (dictionnaire). Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for q in ("dooel", "ДООЕЛ", "Битола"):
        u = "https://ujp.gov.mk/en/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice=" + urllib.parse.quote(q)
        if permis(u):
            b, h, d = voir("mk", u, pause=4); x = (b or b"").decode("utf-8", "replace"); i = x.find("pravno_lice"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)
            print(f"[mk] « {q} » : {d:.1f}s {len(x)} car. ; {len(lg)} lignes {[masque(txt(v))[:150] for v in lg[:6]]} ; pages {sorted(set(re.findall(r'page=([0-9]+)', x)), key=int)[-4:]} ; liens {sorted(set(masque(v) for v in re.findall(r'href=.([^ >\"]*pravn[^ >\"]*)', x)))[:8]} ; captcha={'captcha' in x.lower()} ; mots {re.findall(r'(?i)[^<>]{0,40}(?:found|results|total|вкупно|резултат)[^<>]{0,40}', x)[:5]} ; {masque(txt(x))[-900:]}", flush=True)
    for nom, u in (("bs", "https://inlandrevenue.finance.gov.bs/"), ("mu", "https://www.mra.mu/index.php/eservices1/vat-eservices"), ("uy", "https://www4.ine.gub.uy/anda/index.php/catalog/782/data-dictionary"), ("rw", "https://www.rra.gov.rw/en/publications")):
        if not permis(u):
            print(f"[{nom}] interdit par robots.txt", flush=True); continue
        b, h, d = voir(nom, u, pause=4); x = (b or b"").decode("utf-8", "replace"); L = [(txt(n)[:70], urllib.parse.urljoin(u, l)) for l, n in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x)]
        print(f"[{nom}] {len(x)} ; {[q for q in L if re.search(r'(?i)list|registr|vat|tin|data-dictionary|fichero|download', q[0] + q[1])][:40]}", flush=True)
        if nom == "bs":
            for n, l in [q for q in L if re.search(r"(?i)registrant|tin only|licensee", q[0])][:4]:
                if permis(l):
                    b, h, d = voir(nom, l, pause=4); y = (b or b"").decode("utf-8", "replace"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); print(f"[bs] {n} {l} : {h.get('Content-Type')} {len(y)} ; {len(lg)} lignes {[masque(txt(v))[:160] for v in lg[:5]]} ; fichiers {sorted(set(re.findall(r'(?i)(?:href|src)=.([^ >\"]+[.](?:pdf|xlsx?|csv|json))', y)))[:15]} ; texte {txt(y)[1200:2200]!r}", flush=True)
    u = "https://www.mra.mu/download/LstofVATRegPersons-Ju26.pdf"
    if permis(u):
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"], check=True)
        from pypdf import PdfReader
        b, h, d = voir("mu", u, pause=4); r = PdfReader(io.BytesIO(b)); t = [p.extract_text() or "" for p in r.pages]; l = [v for p in t for v in p.splitlines()]
        print(f"[mu] {len(t)} pages, {len(l)} lignes ; {[masque(v)[:140] for v in l[:3] + l[60:70]]} ; en-tête {l[:2]!r}", flush=True)
    p, n, g = _chrome(); vu = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch") and vu.append(f"{r.method} {r.url[:200]} {str(r.post_data)[:200]}"))
    for u in ("https://rcp.estado.pr.gov/en", "https://rcp.estado.pr.gov/en/search"):
        try:
            r = g.goto(u, wait_until="networkidle", timeout=60000); g.wait_for_timeout(3000); c = g.content(); print(f"[us-pr] {r.status if r else None} {g.url} ; captcha={'captcha' in c.lower()} ; {masque_html(c)[:900]} ; texte {txt(c)[:900]!r} ; appels {vu[-12:]}", flush=True)
        except Exception as e:
            print(f"[us-pr] {type(e).__name__} {str(e)[:120]}", flush=True)
    n.close(); p.stop()


def sondes84():   # 22.12 (19h) : Porto Rico (recherche publique : appel, champs, limite, conditions), Macédoine du Nord (seuil de réponses), Bahamas (listes de 2026), Uruguay (variables). Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    p, n, g = _chrome(); vu = []
    def note(r):
        if "rceapi" in r.url and r.request.resource_type in ("xhr", "fetch") and not re.search("settings|filingyear|extension", r.url):
            try:
                c = r.body().decode("utf-8", "replace"); vu.append(f"{r.request.method} {r.url[:260]} {r.status} {len(c)} ; corps {str(r.request.post_data)[:500]} ; en-têtes {sorted(k for k in r.request.headers if not k.startswith('sec-'))} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:60]} ; {re.findall(r'\"(?:total|count)[A-Za-z]*\":[0-9]+', c)[:4]} ; {masque(c[:900])}")
            except Exception as e:
                vu.append(f"{r.url[:200]} {type(e).__name__}")
    g.on("response", note); print(f"[us-pr] robots API : {permis('https://rceapi.estado.pr.gov/api/corporation/search')} ; site : {permis('https://rcp.estado.pr.gov/en/search')}", flush=True)
    g.goto("https://rcp.estado.pr.gov/en/search", wait_until="networkidle", timeout=60000); g.wait_for_timeout(2000); i = g.locator("input:visible, select:visible")
    print(f"[us-pr] champs {[(i.nth(k).get_attribute('id'), i.nth(k).get_attribute('type'), i.nth(k).get_attribute('placeholder')) for k in range(min(30, i.count()))]} ; texte {txt(g.content())[1000:3500]!r}", flush=True)
    for q in ("123456",):
        try:
            f = g.locator("input[type=text]:visible, input[type=number]:visible"); f.first.fill(q); b = g.locator("button:visible", has_text=re.compile("^\\s*search\\s*$", re.I)); b.last.click(timeout=8000); g.wait_for_timeout(7000); print(f"[us-pr] {g.url} ; captcha={'captcha' in g.content().lower()} ; {masque(txt(g.content()))[-700:]}", flush=True)
        except Exception as e:
            print(f"[us-pr] {type(e).__name__} {str(e)[:200]}", flush=True)
    for v in vu[:8]:
        print(f"[us-pr] appel {v}", flush=True)
    n.close(); p.stop()
    for q in ("БИТОЛА КОМЕРЦ", "КОМЕРЦ", "АЛФА", "403", "4030", "40309", "403099"):
        u = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice=" + urllib.parse.quote(q); b, h, d = voir("mk", u, pause=4); x = (b or b"").decode("utf-8", "replace"); lg = [masque(txt(v))[:200] for v in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; a = sorted(set(re.findall(r'href=.([^ >\"]*pravni_lica[^ >\"]*)', x)))
        print(f"[mk] « {q} » {d:.1f}s {len(x)} car. ; {len(lg)} lignes ; {[v for v in lg if '99999' in v][:3]} ; liens {len(a)} {[masque(v)[:90] for v in a[:4]]} ; titre {[t for t in ('премногу резултати', 'нема резултати', 'no results') if t in x]}", flush=True)
    for u in ("https://inlandrevenue.finance.gov.bs/value-added-tax/registrants-list/", "https://inlandrevenue.finance.gov.bs/value-added-tax/vat-tin-list/"):
        b, h, d = voir("bs", u, pause=4); x = (b or b"").decode("utf-8", "replace"); L = re.findall(r'href=["\']([^"\']+[.](?:pdf|xlsx?|csv))["\'][^>]*>(.*?)</a>', x); print(f"[bs] {len(L)} fichiers ; {[(l, txt(n)) for l, n in L if '/2026/' in l or '/2025/1' in l][:12]}", flush=True)
        import subprocess
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"], check=True)
        from pypdf import PdfReader
        if L:
            b, h, d = voir("bs", L[0][0], pause=4)
            if b:
                r = PdfReader(io.BytesIO(b)); t = [q.extract_text() or "" for q in r.pages]; l = [v for q in t for v in q.splitlines()]; print(f"[bs] {L[0][0]} : {len(b)} octets, {len(t)} pages, {len(l)} lignes ; {l[:4]!r} ; {[masque(v)[:160] for v in l[4:9] + l[300:306]]}", flush=True)
    b, h, d = voir("uy", "https://www4.ine.gub.uy/anda/index.php/catalog/782/data-dictionary/F2?file_name=Mpymes_2025", pause=4); print(f"[uy] {txt((b or b'').decode('utf-8', 'replace'))[600:2200]!r}", flush=True)


def sondes85():   # 22.12 (19h15) : Porto Rico (recherche « numéro supérieur à » : 250 réponses à la fois), Macédoine du Nord (forme d'une réponse, conditions), Bahamas (colonnes de la liste d'octobre). Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    b, h, d = voir("bs", "https://inlandrevenue.finance.gov.bs/wp-content/uploads/2026/11/VAT-List-as-at-OCT-31st.xlsx")
    if b:
        for nom, q in pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print(f"[bs] feuille {nom} {q.shape} ; début {q.head(4).values.tolist() if len(q) else ''!r} ; {[[masque(v)[:40] for v in l] for l in q.iloc[4:12].values.tolist()]} ; remplies {q.notna().sum().tolist()}", flush=True)
    b, h, d = voir("bs", "https://inlandrevenue.finance.gov.bs/value-added-tax/vat-tin-list/", pause=4); x = (b or b"").decode("utf-8", "replace"); print(f"[bs] TIN : {[(l, txt(n)) for l, n in re.findall(r'(?s)<a[^>]+href=[^ >]*?(https?[^ >]+uploads/202[56][^ >]+)[^>]*>(.*?)</a>', x)][:8]}", flush=True)
    for q in ("БИТОЛА КОМЕРЦ", "4030995", "40309950", "403099501", "4030995010"):
        b, h, d = voir("mk", "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice=" + urllib.parse.quote(q), pause=4); x = (b or b"").decode("utf-8", "replace"); i = x.find("Пребарување на даночни"); z = x[i:] if i > 0 else x
        print(f"[mk] « {q} » {d:.1f}s {len(x)} ; {[t for t in ('премногу резултати', 'нема резултати') if t in x]} ; {masque(re.sub(r'\s+', ' ', z))[:1500] if 'премногу' not in x else ''} ; étiquettes {re.findall(r'<(?:th|b|strong|h[1-5]|dt)[^>]*>([^<]{2,40})<', z)[:20]}", flush=True)
    b, h, d = voir("mk", "https://ujp.gov.mk/mk", pause=4); x = (b or b"").decode("utf-8", "replace"); print(f"[mk] liens {[(txt(n)[:60], l) for l, n in re.findall(r'(?s)<a[^>]+href=.([^ >\"]+)[^>]*>(.*?)</a>', x) if re.search(r'(?i)услов|правн|корист|приватн|регист|отворен|податоц', txt(n))][:20]}", flush=True)
    p, n, g = _chrome(); vu = []
    def note(r):
        if "rceapi" in r.url and r.request.resource_type in ("xhr", "fetch") and not re.search("settings|filingyear|extension", r.url):
            try:
                c = r.body().decode("utf-8", "replace"); vu.append((r.request.method, r.url, r.request.post_data, f"{r.status} {len(c)} ; en-têtes {sorted(k for k in r.request.headers if not k.startswith('sec-'))} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:60]} ; {masque(c[:900])}"))
            except Exception as e:
                vu.append((r.request.method, r.url, r.request.post_data, type(e).__name__))
    g.on("response", note); g.goto("https://rcp.estado.pr.gov/en/search", wait_until="networkidle", timeout=60000); g.wait_for_timeout(2000)
    m = g.locator("main, #__nuxt").first.inner_html(); i = m.find("registry_number_txt"); print(f"[us-pr] formulaire {re.sub(r'data-v-[a-z0-9]+=..', '', m[max(0, i - 2500):i + 5000])!r}"[:4800], flush=True)
    g.locator("#registry_number_txt").fill("500000"); g.locator("#registry_number_txt").press("Enter"); g.wait_for_timeout(6000)
    for l in ("Search Active Entities Only", "Search All Entities", "Search"):
        if vu:
            break
        try:
            q = g.get_by_text(l, exact=True); print(f"[us-pr] {l} : {q.count()} {[q.nth(k).evaluate('e=>e.tagName') for k in range(q.count())]}", flush=True); q.last.click(timeout=6000, force=True); g.wait_for_timeout(6000)
        except Exception as e:
            print(f"[us-pr] {l} {type(e).__name__}", flush=True)
    for v in vu[:6]:
        print(f"[us-pr] appel {v}", flush=True)
    n.close(); p.stop()


def sondes86():   # 22.12 (19h45) : Porto Rico, « numéro supérieur à » par le formulaire public (ordre des réponses, total, plus grand numéro) ; Macédoine du Nord, forme d'une réponse. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for q in ("АЛКАЛОИД", "МАКПЕТРОЛ", "ПЕЛИСТЕР", "МЗТ ПУМПИ", "4030947", "403094710"):
        b, h, d = voir("mk", "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice=" + urllib.parse.quote(q), pause=4); x = (b or b"").decode("utf-8", "replace"); i = x.find("Напомена"); z = x[max(0, i - 600):i + 3500] if i > 0 else ""
        print(f"[mk] « {q} » {len(x)} ; {[t for t in ('премногу резултати', 'нема резултати') if t in x]} ; note {txt(z)[:200] if i > 0 else ''!r} ; suite {masque(txt(z))[:700]} ; classes {sorted(set(re.findall(r'class=.([a-z_ -]+)', z)))[:30]}", flush=True)
    b, h, d = voir("mk", "https://ujp.gov.mk/mk/pravni_lica", pause=4); x = (b or b"").decode("utf-8", "replace"); print(f"[mk] page « pravni lica » {txt(x)[600:1800]!r}", flush=True)
    p, n, g = _chrome(); R = []
    def note(r):
        if r.url.endswith("/api/corporation/search"):
            try:
                R.append((r.status, r.json()))
            except Exception as e:
                R.append((r.status, None))
    g.on("response", note); g.goto("https://rcp.estado.pr.gov/en/search", wait_until="networkidle", timeout=60000)
    for k, N in enumerate((500000, 500100, 0, 900000, 600000)):
        R.clear(); t = time.time()
        try:
            if k:
                g.go_back(); g.wait_for_selector("#registry_number_txt", timeout=15000)
            g.locator("select").first.select_option("2"); g.locator("#registry_number_txt").fill(str(N)); time.sleep(3); g.locator("button[type=submit].search-btn-2").click(timeout=8000)
            for _ in range(60):
                if R:
                    break
                g.wait_for_timeout(500)
            s, j = R[0]; q = ((j or {}).get("response") or {}); L = q.get("records") or []; a = [v.get("registrationNumber") for v in L]
            print(f"[us-pr] > {N} : {s} {time.time() - t:.1f}s ; total {q.get('totalRecords')} ; {len(L)} lignes ; numéros {a[:6]} … {a[-3:]} ; triés {a == sorted(a)} ; plus petit {min(a, default=None)} plus grand {max(a, default=None)} ; statuts {pd.Series([v.get('statusEn') for v in L], dtype=object).value_counts().to_dict()} ; formes {pd.Series([v.get('classEn') for v in L], dtype=object).value_counts().to_dict()} ; index {[masque(v.get('registrationIndex')) for v in L[:3]]} {len(set(v.get('registrationIndex') for v in L))} distincts ; page {g.url}", flush=True)
        except Exception as e:
            print(f"[us-pr] > {N} : {type(e).__name__} {str(e)[:200]} ; {g.url} ; captcha={'captcha' in g.content().lower()}", flush=True)
    n.close(); p.stop()


FORME_BS = r"(?i)\b(?:ltd|limited|inc|incorporated|llc|llp|lp|l[.]?p|corp|corporation|company|co|plc|gmbh|s[.]?a|partnership|bank|trust|association|foundation|fund|church|ministries|society|club|union|cooperative)\b[.]?"


def bahamas():
    """22.12 : Bahamas, Department of Inland Revenue : liste publique des assujettis à la TVA (« opened to the public ») et liste « TIN only ». robots.txt : tout permis.
    La liste « TIN only » peut nommer des particuliers : on n'y garde que les noms de société. Le numéro fiscal n'est gardé que pour une société."""
    import hashlib, html as H
    B = "https://inlandrevenue.finance.gov.bs/value-added-tax/"; P, infos = [], {}
    for sorte, u in (("TVA", B + "registrants-list/"), ("TIN", B + "vat-tin-list/")):
        if not permis(u):
            raise RuntimeError("bs : interdit par robots.txt")
        time.sleep(4); x = get(u).decode("utf-8", "replace")
        L = [H.unescape(l) for l in re.findall(r'href=["\']([^"\']+uploads/20[0-9]{2}/[0-9]{2}/[^"\']+[.]xlsx)["\']', x)]   # le plus récent est en tête de page
        if not L:
            raise RuntimeError(f"bs : aucune liste Excel sur la page {sorte}, rien n'est écrit")
        l = max(L, key=lambda v: re.search(r"uploads/(20[0-9]{2}/[0-9]{2})", v).group(1)); time.sleep(4)
        d = pd.read_excel(io.BytesIO(get(l)), dtype=str); d.columns = [str(c).strip().lower() for c in d.columns]; infos[sorte] = l.rsplit("/uploads/", 1)[1]
        ct, cn, ci = (trouve(d, q) for q in ("tin", "name", "island")); print(f"[bs] {sorte} {l.rsplit('/', 1)[1]} : {d.shape} colonnes {list(d.columns)} -> {ct}, {cn}, {ci}", flush=True)
        if not (ct and cn):
            raise RuntimeError("bs : colonnes non reconnues")
        P.append(pd.DataFrame({"tin": d[ct].fillna("").str.strip(), "nom": d[cn].fillna("").str.replace(r"\s+", " ", regex=True).str.strip(), "ville": d[ci].str.strip() if ci else None, "sorte": sorte}))
    d = pd.concat(P, ignore_index=True); d = d[d["nom"].ne("")].copy(); soc = d["nom"].str.contains(FORME_BS, regex=True); print(f"[bs] lignes {d['sorte'].value_counts().to_dict()} ; noms de société {soc.groupby(d['sorte']).sum().to_dict()} ; îles {d['ville'].value_counts().head(25).to_dict()}", flush=True)
    d = d[soc | d["sorte"].eq("TVA")].copy(); d["soc"] = soc.reindex(d.index); d = d.drop_duplicates("tin").reset_index(drop=True)
    emp = (d["nom"].str.upper() + "|" + d["ville"].fillna("")).map(lambda v: "N" + hashlib.sha1(v.encode()).hexdigest()[:12]); d["numero"] = d["tin"].where(d["soc"] & d["tin"].ne(""), emp); d = d.drop_duplicates("numero").reset_index(drop=True)
    d["numero_registre"] = None; d["statut"] = "actif"; d["pays"] = "bs"; d["id"] = "bs:" + d["numero"]; d["source"] = "Department of Inland Revenue (Bahamas), VAT Registration List"; d["licence"] = "liste publique, aucune licence écrite"
    m = d["nom"].str.lower().str.replace(r"[.,]", "", regex=True); d["forme_brute"] = None
    for r, f in ((r"\b(?:ltd|limited)$", "Limited"), (r"\b(?:inc|incorporated)$", "Inc."), (r"\bllc$", "LLC"), (r"\b(?:corp|corporation)$", "Corporation"), (r"\b(?:co|company)$", "Company"), (r"\b(?:llp|lp|partnership)$", "Partnership")):
        d.loc[d["forme_brute"].isna() & m.str.contains(r, regex=True), "forme_brute"] = f
    if len(d) < 8000:
        raise RuntimeError(f"bs : {len(d)} lignes seulement, rien n'est écrit")
    ecrire("bs", avec_gleif("bs", d), {"note": "PARTIEL : assujettis à la TVA et sociétés de la liste « TIN only » ; ville = île", "fichiers": infos})


def porto_rico():
    """22.12 : Porto Rico, Department of State, Registry of Corporations and Other Legal Entities : recherche publique, sans compte ni captcha, aucun robots.txt (404).
    La page propose « Register Number, Greater Than » : 250 réponses triées par numéro. On remplit le formulaire public dans un navigateur, du plus petit au plus grand numéro."""
    import math
    U = "https://rcp.estado.pr.gov/en/search"; L = Lente("pr", ["numéros"], 120.0)   # 24.12 : 429 après une douzaine d'heures à 90 s
    S, R = {}, []
    # 22.12 : le site compte les recherches (429 après une vingtaine, à 5 s d'intervalle). On ne contourne pas cette limite : 90 s entre deux recherches, arrêt au premier 429, rien avant 24 h.
    if time.time() - L.e.get("limite", 1797964800) < 24 * 3600:
        L.stop("limite du site atteinte il y a moins de 24 h")
    if not (permis(U) and permis("https://rceapi.estado.pr.gov/api/corporation/search")):
        L.stop("interdit par robots.txt")
    L.e.setdefault("n", 0)
    def ouvrir():
        if S:
            S["b"].close(); S["p"].stop()
        S["p"], S["b"], g = _chrome(); S["g"], S["k"] = g, 0
        def note(r):   # la réponse n'est prise que si elle répond bien au numéro demandé
            if r.url.endswith("/api/corporation/search") and r.request.method == "POST":
                try:
                    R.append((json.loads(r.request.post_data or "{}").get("registryNumber"), r))
                except Exception:
                    pass
        g.on("request", lambda r: "rceapi" in r.url and V.append(f"{time.time() - t0:.0f}s {r.method} {r.url[28:80]}")); g.on("requestfailed", lambda r: "estado.pr.gov" in r.url and V.append(f"{time.time() - t0:.0f}s ÉCHEC {r.url[8:80]} {r.failure}")); g.on("response", lambda r: "rceapi" in r.url and V.append(f"{time.time() - t0:.0f}s rép. {r.status} {r.url[28:80]}"))
        g.on("response", note); g.goto(U, wait_until="domcontentloaded", timeout=90000); g.wait_for_selector("#registry_number_txt", timeout=60000); g.wait_for_timeout(5000)
    V, t0 = [], time.time()
    def lire(N):
        for essai in range(3):
            try:
                if not S or S["k"] >= 300 or essai:
                    ouvrir()
                g = S["g"]
                if S["k"]:   # retour au formulaire (navigation interne du site ; page rechargée si elle ne répond pas)
                    try:
                        g.evaluate("window.$nuxt.$router.push('/en/search')"); g.wait_for_selector("#registry_number_txt", timeout=8000)
                    except Exception:
                        L.e["rechargees"] = L.e.get("rechargees", 0) + 1; g.goto(U, wait_until="domcontentloaded", timeout=90000); g.wait_for_selector("#registry_number_txt", timeout=30000); g.wait_for_timeout(1500)
                R.clear(); V.clear(); L.attendre()
                for _ in range(5):   # 22.12 : la page se redessine parfois et vide le champ : on vérifie avant de cliquer
                    g.locator("select").first.select_option("2"); c = g.locator("#registry_number_txt"); c.fill(""); c.press_sequentially(str(N), delay=40); g.wait_for_timeout(1200)
                    if c.input_value() == str(N):
                        break
                else:
                    raise ValueError("champ vide")
                g.locator("button[type=submit].search-btn-2").click(timeout=10000)
                r = None
                for _ in range(240):
                    r = next((v for n, v in R if n is not None and int(n) == N), None)
                    if r:
                        break
                    g.wait_for_timeout(250)
                if not r:
                    raise ValueError(f"pas de réponse ({[n for n, _ in R][:4]})")
                if r.status in (401, 403, 429):
                    L.e["limite"] = time.time(); L.stop(f"le site répond {r.status}, arrêt")
                q = r.json()["response"]; S["k"] += 1; return q.get("records") or [], q.get("totalRecords")
            except RuntimeError:
                raise
            except Exception as e:
                if S and "msg=429" in S["g"].url:
                    L.e["limite"] = time.time(); L.stop("limite de recherches du site (429), arrêt")
                try:   # 22.12 : pourquoi la page ne répond pas ? (appels, états et messages seulement)
                    t = re.sub(r"\s+", " ", S["g"].locator("body").inner_text()); m = re.findall(r"(?i)[^.]{0,60}(?:error|unavailable|required|invalid|must|too many|blocked)[^.]{0,60}", t)[:3]; f = S["g"].locator("#registry_number_txt"); m = [S["g"].url[-25:], f.input_value() if f.count() else None] + m
                except Exception:
                    m = []
                print(f"[pr] > {N} : {type(e).__name__} {str(e)[:100]} ; {V[-8:]} ; {m}", flush=True); time.sleep(60 * (essai + 1))
        L.stop("le site ne répond plus")
    while L.tour():
        r, tot = lire(L.e["n"]); a = [v["registrationNumber"] for v in r]
        if a and min(a) <= L.e["n"]:
            L.stop("réponse inattendue (numéros hors de la demande)")
        for v in r:
            L.e["vus"][v["registrationIndex"]] = [v.get("corpName"), v.get("classEn"), v.get("profitTypeEn"), v.get("statusEn")]
        if len(r) < 250:
            L.e["file"] = []   # fin du registre
        elif max(a) - 1 <= L.e["n"]:
            L.stop(f"plus de 250 entités pour le numéro {max(a)}")
        else:
            L.e["n"] = max(a) - 1   # le dernier numéro peut être coupé : on le redemande
        if L.e["req"] % 20 == 0:
            print(f"[pr] numéro {L.e['n']}, {len(L.e['vus'])} entités, {L.e['req']} requêtes, {L.e.get('rechargees', 0)} pages rechargées", flush=True)
    S and (S["b"].close(), S["p"].stop())
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "forme_brute", "but", "st"])
    print(f"[pr] {len(d)} entités ; dernier numéro {L.e['n']} ; statuts {d['st'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().to_dict()} ; buts {d['but'].value_counts().to_dict()} ; sans nom {int(d['nom'].fillna('').str.strip().eq('').sum())}", flush=True)
    if len(d) < 300000:
        L.stop("moins de 300 000 entités, récolte jugée incomplète")
    d = d[d["nom"].fillna("").str.strip().ne("")].copy(); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip()
    np = d["but"].fillna("").str.contains("(?i)non") & d["forme_brute"].fillna("").eq("Corporation"); d.loc[np, "forme_brute"] = "Non-Profit Corporation"
    d["statut"] = d["st"].fillna("").str.upper().map(lambda v: "actif" if v == "ACTIVE" else ("radie" if v in ("DISSOLVED", "CANCELLED", "WITHDRAWN", "EXPIRED", "MERGED", "CONSOLIDATED", "CONVERTED", "REVOKED") else "autre"))
    d["pays"] = "pr"; d["id"] = "pr:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Puerto Rico Department of State, Registry of Corporations"; d["licence"] = "registre public, aucune licence écrite"
    ecrire("pr", avec_gleif("pr", d.reset_index(drop=True)), {"note": "registre complet lu par numéro ; adresse et date non fournies par la recherche"}); L.fini()


def sondes87():   # 22.12 (20h) : Macédoine du Nord, texte de la page (règles d'usage) sur une recherche sans résultat ; forme et nombre maximal de réponses (textes masqués)
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); U = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice="
    for q in ("403094710", "МЗТ ПУМПИ", "ПЕЛИСТЕР", "4030947", "4030996", "40309965", "4030005", "40300055"):
        b, h, d = voir("mk", U + urllib.parse.quote(q), pause=4); x = (b or b"").decode("utf-8", "replace"); i = x.find("овозможува увид"); z = x[max(0, i - 200):]
        if q == "403094710":
            print(f"[mk] règles {txt(z)[:1600]!r}", flush=True); continue
        j = z.find('class="box_body"'); y = z[j - 200:] if j > 0 else ""
        print(f"[mk] « {q} » {len(x)} ; {[t for t in ('премногу резултати', 'нема резултати', 'Нема') if t in x]} ; blocs {z.count('box_body') - 1} ; lignes numérotées {len(re.findall(r'(?m)^\s*[0-9]+[.]', re.sub(r'<[^>]+>', chr(10), y)))} ; html {masque(re.sub(r'\s+', ' ', re.sub(r'(?:style|title|onclick)=.[^>]*?(?=>)', '', y)))[:1500]}", flush=True)
    b, h, d = voir("mk", "https://ujp.gov.mk/mk", pause=4); x = (b or b"").decode("utf-8", "replace"); print(f"[mk] pied de page {txt(x)[-500:]!r} ; liens {sorted(set(re.findall(r'href=.(/mk/[a-z_]+/?[a-z_]*)', x)))[:60]}", flush=True)


def sondes88():   # 22.12 (20h30) : Macédoine du Nord, forme exacte d'une réponse (balises gardées, texte masqué) et nombre maximal de réponses
    m = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); n = []; U = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice="
    for q in ["МЗТ ПУМПИ", "ПЕЛИСТЕР"] + [f"403000{k}5{j}" for k in (5, 8) for j in range(6)] + ["АЛФА КОМЕРЦ", "БЕТА", "ВАРДАР"]:
        b, h, d = voir("mk", U + urllib.parse.quote(q), pause=3); x = (b or b"").decode("utf-8", "replace"); i = x.find("Централниот регистар на РСМ"); j = x.find("tab_wrapper_down") if "tab_wrapper_down" in x[i:] else x.find("print_link"); z = x[i:]
        k = z.find("Испрати"); z = z[:k if k > 0 else 9000]; n.append((q if q.isdigit() else len(q), len(x), len(set(re.findall(r"[^0-9]([0-9]{13})[^0-9]", z))), len(re.findall(r"[^0-9][0-9]{7}[^0-9]", z)), "премногу" in x))
        if q in ("МЗТ ПУМПИ", "ПЕЛИСТЕР"):
            print(f"[mk] {len(z)} ; {re.sub(r'>[^<]+<', lambda v: m(v.group(0)), re.sub(r'\s+', ' ', z))[:2600]}", flush=True)
            print(f"[mk] étiquettes {pd.Series(re.findall(r'>\s*([^<>0-9]{2,30}:)\s*<', z), dtype=object).value_counts().head(12).to_dict()}", flush=True)
    print(f"[mk] (demande, longueur, numéros à 13 chiffres, à 7 chiffres, trop de réponses) {n}", flush=True)


def macedoine_formes(d):
    """24.12 : ville et forme lues dans le nom. Le fichier fiscal ajoute à la fin du nom la qualité (« Земјоделец » = agriculteur, « Дејност » = activité indépendante, souvent coupée) ou la situation (« Ликвидација », « Стечај ») : on l'ôte avant de chercher la ville."""
    d = d.copy(); q = d["nom"].fillna("").str.upper().str.replace(r"[.\"„“,]", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip(); BRUIT = r"(?:[\s-]+(?:И|ВО|СО|С|ЗЕМ|ЗЕМЈ\S*|САМОСТ\S*|ДОП\S*|ДЕЈ\S*|ОСНОВНА|ИНД|ИНДИВИД\S*|АДВОКАТ|ТЕЗГА|СВЕШТЕНИК|МУАЛИМ|МУЕЗИН|ОЏА|ЛИКВИД\S*|СТЕЧАЈ\S*))+$"
    paysan = q.str.contains(r"\bЗЕМ(?:ЈОД\S*|Ј)?\b", regex=True); cinq = d["numero"].str.startswith("5"); print(f"[mk] numéros en 4 : {int((~cinq).sum())}, en 5 (personnes physiques avec une activité) : {int(cinq.sum())}, dont agriculteurs {int((cinq & paysan).sum())} ; agriculteurs en 4 : {int((~cinq & paysan).sum())}", flush=True); libre = cinq & ~paysan
    fin = q.str.replace(BRUIT, "", regex=True).str.extract(r"(\S+)$", expand=False).fillna("").str.strip("-").str.title(); vc = fin.value_counts(); lieux = set(vc[vc >= 40].index) - {"", "Доо", "Дооел", "Ад", "Тп", "Увоз", "Извоз", "Експорт", "Импорт", "Др"}
    COMP = {"Паланка": "Крива Паланка", "Брод": "Македонски Брод", "Николе": "Свети Николе", "Хисар": "Демир Хисар", "Капија": "Демир Капија", "Каменица": "Македонска Каменица"}
    d["ville"] = fin.where(fin.isin(lieux)).replace(COMP); m = " " + d["nom"].fillna("").str.upper().str.replace(r"[.\"„“]", "", regex=True) + " "; d["forme_brute"] = None
    for r, f in ((r"\bДООЕЛ\b", "ДООЕЛ"), (r"\bДОО\b", "ДОО"), (r"\bАД\b", "АД"), (r"\bТП\b", "ТП"), (r"\bЈТД\b", "ЈТД"), (r"\bКД\b", "КД"), (r"\bПОДРУЖНИЦА\b", "Подружница"), (r"\b(?:ЈП|ЈАВНО ПРЕТПРИЈАТИЕ)\b", "ЈП"), (r"\bЗДРУЖЕНИЕ\b", "Здружение"), (r"\bФОНДАЦИЈА\b", "Фондација"), (r"\bЗАДРУГА\b", "Задруга"), (r"\b(?:ПЗУ|ЈЗУ)\b", "Здравствена установа")):
        d.loc[d["forme_brute"].isna() & m.str.contains(r, regex=True), "forme_brute"] = f
    d.loc[d["forme_brute"].isna() & paysan, "forme_brute"] = "Земјоделец"; d.loc[d["forme_brute"].isna() & libre, "forme_brute"] = "Самостојна дејност"
    d["individuelle"] = d["forme_brute"].isin(["ТП", "Земјоделец", "Самостојна дејност"])
    print(f"[mk] formes lues dans le nom {d['forme_brute'].fillna('(aucune)').value_counts().to_dict()} ; lieux {d['ville'].value_counts().head(45).to_dict()} ; sans lieu {int(d['ville'].isna().sum())} ; en liquidation ou faillite {int(q.str.contains('ЛИКВИД|СТЕЧАЈ').sum())} ; mots de fin des noms sans forme {fin.where(d['ville'].isna() & d['forme_brute'].isna()).value_counts().loc[lambda x: x >= 25].head(15).to_dict()}", flush=True)
    return d


def macedoine_corrige():   # 24.12 : ville et forme refaites sur la base écrite, sans relire le site
    r2().download_file("openfirm-site", "_state/europe/mk/entreprises.parquet", "/tmp/mk.parquet"); d = pd.read_parquet("/tmp/mk.parquet"); a = d["source"].fillna("").str.contains("GLEIF"); st = r2_json("mk/stats.json") or {}
    ecrire("mk", pd.concat([macedoine_formes(d[~a]), d[a]], ignore_index=True), {"note": st.get("note")})


def macedoine():
    """22.12 : Macédoine du Nord, Управа за јавни приходи (administration fiscale), recherche publique des personnes morales (ujp.gov.mk), sans compte ni captcha ; robots.txt sans interdiction.
    Le site refuse les réponses trop longues (« премногу резултати ») : on parcourt les numéros fiscaux (4 + bureau + année + rang + clé) par début de numéro. Aucune fiche ouverte.
    24.12 : le site montre 10 réponses par page et annonce le total : toutes les pages sont lues (avant, seule la première l'était).
    Seuls les numéros en 4 (personnes morales) sont lus et gardés ; ceux en 5 sont surtout des agriculteurs et des indépendants, absents du registre du commerce."""
    import http.client, html as H
    U = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice="; T = (0, 10, 20); AN = [a for a in list(range(990, 1000)) + list(range(0, 27)) if a not in T]
    L = Lente("mk", [f"{p}{b:03d}{a:03d}" for p in "4" for b in range(99, 0, -1) for a in T], 3.0)
    if not permis(U + "a"):
        L.stop("interdit par robots.txt")
    L.e.setdefault("bureaux", []); L.e.setdefault("ecarts", 0)
    def une_page(q, n):
        for essai in range(6):
            try:
                L.attendre()
                with urllib.request.urlopen(urllib.request.Request(U.replace("?", f"?page={n}&") + q if n > 1 else U + q, headers=UA), timeout=60) as r:
                    x = r.read().decode("utf-8", "replace")
                if "премногу резултати" in x:
                    return None, 0
                t = re.search(r"вкупно\s*(\d+)", re.sub(r"<[^>]+>", " ", H.unescape(x))); v = {n: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip() for n, t in re.findall(r'(?s)prikazi[?]edb=((?:MK)?[0-9]+)["\'][^>]*>(.*?)</a>', x)}
                if v and (t or len(v) < 10):   # le total manque sur certaines réponses courtes
                    if not t:
                        L.e["sans_total"] = L.e.get("sans_total", 0) + 1; print(f"[mk] réponse sans total : {len(v)} lues", flush=True) if L.e["sans_total"] < 20 else None
                    return v, int(t.group(1)) if t else len(v)
                if "Не е пронајден" in x:
                    return {}, 0
                z = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))); k = z.find("Резултати")
                raise ValueError(f"page inattendue ({len(x)} car., {len(v)} liens, total {bool(t)}) {re.sub(r'[0-9]', '9', z[max(0, k - 200):k + 40]) if k > 0 else 'aucun « Резултати »'!r}")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except (OSError, ValueError, http.client.HTTPException) as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[mk] {q} : {err}", flush=True); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    def lire(q):
        v, t = une_page(q, 1)
        for n in range(2, (t + 9) // 10 + 1):
            v.update(une_page(q, n)[0] or {})
        if v and len(v) < t:
            L.e["incomplets"] = L.e.get("incomplets", 0) + t - len(v); print(f"[mk] une recherche annonce {t} réponses, {len(v)} lues", flush=True)
        return v
    while L.tour():
        q = L.e["file"][-1]; v = lire(q); L.e["file"].pop()
        if v is None:
            if len(q) >= 13:
                L.e["ecarts"] += 1
            else:
                L.e["file"] += [q + c for c in "9876543210"]
        for n, t in (v or {}).items():
            k = n.replace("MK", "")
            if re.fullmatch(r"4[0-9]{12}", k):
                L.e["vus"][k] = [t, n.startswith("MK")]
        if q[:4] not in L.e["bureaux"] and (v is None or any(n.replace("MK", "").startswith(q[:4]) for n in v)):   # bureau existant : toutes ses années
            L.e["bureaux"].append(q[:4]); L.e["file"] = [f"{q[:4]}{a:03d}" for a in AN] + L.e["file"]
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "tva"]); d = d[d["nom"].str.len().gt(1)].copy()
    d = macedoine_formes(d); print(f"[mk] {len(d)} personnes morales, {int(d['tva'].sum())} assujetties à la TVA ; {len(L.e['bureaux'])} bureaux ; écarts {L.e['ecarts']} ; annoncées mais non lues {L.e.get('incomplets', 0)}", flush=True)
    if len(d) < 60000:
        L.stop(f"{len(d)} personnes morales seulement, récolte jugée incomplète")
    d["statut"] = d["tva"].map({True: "actif", False: "autre"}); d["pays"] = "mk"; d["id"] = "mk:" + d["numero"]; d["numero_registre"] = d["numero"]
    d["source"] = "Управа за јавни приходи (ujp.gov.mk), registre public des personnes morales"; d["licence"] = "consultation publique, aucune licence écrite"
    ecrire("mk", avec_gleif("mk", d.reset_index(drop=True)), {"note": "inscrits au fichier fiscal, toutes les pages lues ; actif = assujetti à la TVA ; autre = statut non fourni"}); L.fini()


def navigateur(S):   # sonde dans un vrai navigateur (pages publiques seulement, robots.txt appliqué) : forme, appels, captcha. Textes masqués sauf le texte général de la page
    import html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); p, n, g = _chrome(); vu = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch") and vu.append(f"{r.method} {r.url[:180]} {str(r.post_data)[:160] if r.post_data else ''}"))
    for nom, u in S:
        if not permis(u):
            print(f"[{nom}] {u} : interdit par robots.txt (ou illisible), non demandé", flush=True); continue
        vu.clear(); time.sleep(2)
        try:
            r = g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(6000); c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
            print(f"[{nom}] {r.status if r else None} {g.url[:150]} ; captcha={bool(re.search('captcha|turnstile|challenge-platform', c, re.I))} ; champs {[(i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '', i.nth(k).get_attribute('placeholder') or (i.nth(k).inner_text() or '')[:30]) for k in range(min(22, i.count()))]} ; texte {txt(c)[:900]!r} ; appels {vu[:10]}"[:3500], flush=True)
        except Exception as e:
            print(f"[{nom}] {u} {type(e).__name__} {str(e)[:120]}", flush=True)
    n.close(); p.stop()


def sondes89():   # 22.12 (21h) : petits registres à recherche publique, vus dans un navigateur
    navigateur([("na", "https://ipsearch.bipa.na/"), ("nu", "https://niue.companies.gov.nu/"), ("jm", "https://www.orcjamaica.com/CompanySearch.aspx"), ("jm", "https://www.orcjamaica.com/"), ("mo", "https://www.dsaj.gov.mo/"), ("iq", "https://tasjeel.mot.gov.iq/"), ("us-ne", "https://www.nebraska.gov/sos/corp/corpsearch.cgi?nav=search"), ("tn", "https://www.registre-entreprises.tn/"),
                ("bt", "https://www.moice.gov.bt/"), ("sx", "https://chamberofcommerce.sx/"), ("cw", "https://www.curacao-chamber.cw/"), ("vg", "https://www.bvifsc.vg/"), ("ad", "https://www.e-tramits.ad/"), ("gm", "https://www.registrar.gm/"), ("vc", "https://www.cipo.gov.vc/"), ("lc", "https://efile.rocip.gov.lc/"), ("gd", "https://www.caipo.gov.gd/"), ("dm", "https://www.cipo.gov.dm/"), ("kn", "https://www.fsrc.kn/"), ("ag", "https://abipco.gov.ag/")])


def niue():
    """22.12 : Niue Companies Office, recherche publique (niue.companies.gov.nu), sans compte ni captcha : la page liste toutes les entités. Lue dans un navigateur."""
    U = "https://niue.companies.gov.nu/"
    if not permis(U):
        raise RuntimeError("nu : interdit par robots.txt")
    p, n, g = _chrome(); g.goto(U, wait_until="networkidle", timeout=90000); g.wait_for_selector("table tbody tr", timeout=60000); V, tot, ent = {}, None, None
    for k in range(60):
        t = g.locator("body").inner_text(); m = re.search(r"(\d+) records? found", t); tot = int(m.group(1)) if m else tot
        ent = ent or [re.sub(r"[ .]*sort (?:as|des)cending.*", "", re.sub(r"\s+", " ", v)).strip() for v in g.locator("table thead th").all_inner_texts()]
        L = [[re.sub(r"\s+", " ", c).strip() for c in r.locator("td").all_inner_texts()] for r in g.locator("table tbody tr").all()]; av = len(V)
        for r in L:
            if len(r) >= 4 and re.fullmatch(r"[0-9]{3,10}", r[2]):
                V[r[2]] = r[:5]
        if tot and len(V) >= tot:
            break
        s = g.locator("ul.pagination a, .pagination a, [aria-label*='ext page']"); q = [s.nth(i) for i in range(s.count()) if (s.nth(i).inner_text() or "").strip() == str(k + 2) or re.search("next", (s.nth(i).get_attribute("aria-label") or ""), re.I)]
        if not q or (k and av == len(V)):
            break
        time.sleep(3); q[0].click(timeout=10000); g.wait_for_timeout(5000)
    n.close(); p.stop(); d = pd.DataFrame(list(V.values()), columns=["nom", "st", "numero", "forme_brute", "anciens"]); print(f"[nu] {len(d)} entités sur {tot} annoncées ; colonnes {ent} ; statuts {d['st'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().to_dict()}", flush=True)
    if not tot or len(d) < tot or tot < 100:
        raise RuntimeError("nu : lecture incomplète, rien n'est écrit")
    d["statut"] = d["st"].str.upper().map({"REGISTERED": "actif", "REMOVED": "radie"}).fillna("autre"); d["pays"] = "nu"; d["id"] = "nu:" + d["numero"]; d["numero_registre"] = d["numero"]; d["ville"] = "Alofi"; d["source"] = "Niue Companies Office (niue.companies.gov.nu)"; d["licence"] = "registre public, aucune licence écrite"
    ecrire("nu", avec_gleif("nu", d))


def sondes90():   # 22.12 (21h30) : Tunisie (RNE : recherche publique, bulletin officiel) et Jamaïque (recherche de sociétés) : appels, champs, volume, règles. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for u in ("https://www.registre-entreprises.tn/robots.txt", "https://www.orcjamaica.com/robots.txt"):
        b, h, d = voir("robots", u); print(f"[robots] {u} {h.get('Content-Type')} {(b or b'')[:500]!r}", flush=True)
    p, n, g = _chrome(); vu = []
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and re.search("rne-api|orcjamaica", r.url) and "zenedge" not in r.url:
            try:
                c = r.body().decode("utf-8", "replace"); vu.append(f"{r.request.method} {r.url[:240]} {r.status} {len(c)} ; corps {str(r.request.post_data)[:300]} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:50]} ; {re.findall(r'\"(?:total|count)[A-Za-z]*\":[0-9]+', c)[:4]} ; {masque(c[:500])}")
            except Exception as e:
                vu.append(f"{r.url[:200]} {type(e).__name__}")
    g.on("response", note); T = "https://www.registre-entreprises.tn/rne-public/"
    g.goto(T, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000); c = g.content(); print(f"[tn] liens {sorted(set(re.findall(r'href=\"([^\"]+)', c)))[:60]}", flush=True)
    for q in ("Recherche", "Bulletin officiel"):
        try:
            vu.clear(); g.goto(T, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(4000); l = g.get_by_text(q, exact=True); print(f"[tn] {q} : {l.count()}", flush=True); l.first.click(timeout=8000); g.wait_for_timeout(5000); c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
            print(f"[tn] {q} -> {g.url} ; captcha={bool(re.search('captcha', c, re.I))} ; champs {[(i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or i.nth(k).get_attribute('formcontrolname') or '', i.nth(k).get_attribute('placeholder') or (i.nth(k).inner_text() or '')[:30]) for k in range(min(25, i.count()))]} ; texte {txt(c)[300:1800]!r}", flush=True)
            for v in vu[:8]:
                print(f"[tn] appel {v}", flush=True)
        except Exception as e:
            print(f"[tn] {q} {type(e).__name__} {str(e)[:150]}", flush=True)
    J = "https://www.orcjamaica.com/CompanySearch.aspx"
    for q in ("LIMITED", "100", "1000", "50000"):
        try:
            vu.clear(); g.goto(J, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(3000); g.locator("#ctl00_Space_org_name").fill(q); time.sleep(3); g.locator("#ctl00_Space_btnSearch").click(timeout=8000); g.wait_for_timeout(8000); c = g.content(); i = c.find("Start your Search"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)
            print(f"[jm] « {q} » {g.url} {len(c)} ; captcha={bool(re.search('captcha', c, re.I))} ; {len(lg)} lignes ; {[txt(v)[:160] for v in lg[:1]]} {[masque(txt(v))[:200] for v in lg[1:4]]} ; mots {re.findall(r'(?i)[^<>]{0,60}(?:results|records|matches|found|page [0-9]+ of)[^<>]{0,60}', c)[:6]} ; {masque(txt(c))[600:1600] if len(lg) < 3 else ''}", flush=True)
        except Exception as e:
            print(f"[jm] {q} {type(e).__name__} {str(e)[:150]}", flush=True)
    c = g.content(); print(f"[jm] liens {[(txt(a)[:30], l) for l, a in re.findall(r'(?s)<a[^>]+href=.([^ >\"]+)[^>]*>(.*?)</a>', c) if re.search(r'(?i)polic|terms|condition|disclaim', a + l)][:8]}", flush=True)
    n.close(); p.stop()


def anguilla():
    """22.12 : Anguilla, Inland Revenue Department : « Business License Register » (PDF public, plusieurs éditions par an). Colonnes lues : contribuable, activité, type de licence. Adresse non gardée.
    Le numéro fiscal n'est gardé que pour une société (le contribuable peut être une personne)."""
    import hashlib, html as H, subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True)
    import pdfplumber
    vus, L = [], {}
    for u in ("https://ird.gov.ai/MediaCenter/Documents", "https://ird.gov.ai/"):
        if permis(u):
            b, h, d = voir("ai", u, pause=4); x = (b or b"").decode("utf-8", "replace"); vus.append((u, len(x)))
            for l, n in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x):
                l = urllib.parse.urljoin(u, H.unescape(l)); n = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", n)).strip()
                if re.search(r"(?i)licen[cs]e.{0,4}register|gst.{0,4}register", l + n) and l.lower().endswith(".pdf"):
                    L[l] = n
            if L:
                break
    print(f"[ai] pages {vus} ; listes {list(L.items())[:20]}", flush=True)
    L.setdefault("https://ird.gov.ai/Content/documents/Business License Register 1 August 2026.pdf", "édition connue")
    def jour(l):
        m = re.findall(r"(\d{1,2})\s+([A-Za-z]{3})[a-z]*\s+(20\d\d)", urllib.parse.unquote(l)); return max((pd.to_datetime(" ".join(v), format="%d %b %Y", errors="coerce") for v in m), default=pd.NaT)
    R = [(jour(l), l) for l in L if re.search(r"(?i)licen", l)]; R = [v for v in R if pd.notna(v[0])]; j, l = max(R); u = urllib.parse.quote(urllib.parse.unquote(l), safe=":/")
    if not permis(u):
        raise RuntimeError("ai : interdit par robots.txt")
    time.sleep(4); b = get(u); lignes, ent, der = [], None, None
    with pdfplumber.open(io.BytesIO(b)) as pdf:
        for q in pdf.pages:
            for t in q.extract_tables():
                for r in t:
                    r = [re.sub(r"\s+", " ", c or "").strip() for c in r]
                    if r and r[0].upper() == "TIN":
                        ent = r; continue
                    if len(r) >= 6 and re.fullmatch(r"[0-9-]{4,}", r[0]):
                        lignes.append(r)
        np = len(pdf.pages)
    d = pd.DataFrame([r[:7] + [""] * (7 - len(r)) for r in lignes], columns=["tin", "nom", "lieu", "adresse", "act", "typ", "cat"]); print(f"[ai] {l.rsplit('/', 1)[1]} ({j.date()}) : {np} pages, {len(d)} lignes, en-tête {ent}, contribuables {d['tin'].nunique()} ; types {d['typ'].value_counts().head(8).to_dict()}", flush=True)
    d = d[d["nom"].str.len().gt(1)].drop_duplicates("tin").reset_index(drop=True); soc = d["nom"].str.contains(FORME_BS, regex=True)
    if len(d) < 1000:
        raise RuntimeError(f"ai : {len(d)} contribuables seulement, rien n'est écrit")
    d["numero"] = d["tin"].where(soc, d["nom"].str.upper().map(lambda v: "N" + hashlib.sha1(v.encode()).hexdigest()[:12])); d = d.drop_duplicates("numero"); soc = soc.reindex(d.index)
    m = d["nom"].str.lower().str.replace(r"[.,]", "", regex=True); d["forme_brute"] = None
    for r, f in ((r"\b(?:ltd|limited)$", "Limited"), (r"\b(?:inc|incorporated)$", "Inc."), (r"\bllc$", "LLC"), (r"\b(?:corp|corporation)$", "Corporation"), (r"\b(?:co|company)$", "Company"), (r"\b(?:llp|lp|partnership)$", "Partnership")):
        d.loc[d["forme_brute"].isna() & m.str.contains(r, regex=True), "forme_brute"] = f
    d["activite_brute"] = d["act"].replace("", None); d["statut"] = "actif"; d["pays"] = "ai"; d["id"] = "ai:" + d["numero"]; d["ville"] = "The Valley"; d["numero_registre"] = None; d["source"] = "Inland Revenue Department (Anguilla), Business License Register"; d["licence"] = "registre public, aucune licence écrite"
    print(f"[ai] {len(d)} titulaires, dont {int(soc.sum())} noms de société", flush=True)
    ecrire("ai", avec_gleif("ai", d.reset_index(drop=True)), {"note": f"PARTIEL : titulaires d'une licence d'exploitation au {j.date()} ; lieu = capitale, l'adresse n'est pas gardée"})


def italie():   # NE PAS RELANCER : le téléchargement passe par un contrôle anti-robot (22.12). À reprendre avec les fichiers pris dans le Chrome de Louis.
    """22.12 : Italie, PARTIEL : listes du Registro Imprese (start-up et PME innovantes, fichiers publics refaits chaque semaine) + sociétés avec LEI (GLEIF). Pas le registre complet (captcha, payant)."""
    P = []
    for sorte, u in (("start-up innovante", "https://startup.registroimprese.it/isin/report?fileId=startup.zip"), ("PME innovante", "https://pminnovative.registroimprese.it/isin/report?fileId=pmi.zip")):
        if not permis(u):
            print(f"[it] {sorte} : interdit par robots.txt", flush=True); continue
        import http.cookiejar
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); base = u.split("/isin/")[0]; dos = "startup" if "startup" in base else "pminnovative"
        try:   # la page publique d'abord (elle ouvre la session), puis le fichier qu'elle propose
            x = op.open(urllib.request.Request(f"{base}/isin/static/{dos}/index.html", headers=UA), timeout=90).read().decode("utf-8", "replace"); l = [v for v in re.findall(r'href="([^"]*report[?]fileId=[^"]+)"', x) if "incubatori" not in v]; print(f"[it] {sorte} : liens {l}", flush=True)
            time.sleep(5); r = op.open(urllib.request.Request(urllib.parse.urljoin(base, l[0]) if l else u, headers=dict(UA, Referer=f"{base}/isin/static/{dos}/index.html")), timeout=300); b, h = r.read(), dict(r.headers)
            if b[:2] != b"PK":
                t = b.decode("utf-8", "replace"); print(f"[it] page rendue {r.geturl()} ; {re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', t))[:500]!r} ; captcha={'captcha' in t.lower()}", flush=True)
        except Exception as e:
            print(f"[it] {sorte} {type(e).__name__} {str(e)[:120]}", flush=True); b, h = None, {}
        if not b or b[:2] != b"PK":
            print(f"[it] {sorte} : pas de fichier zip ({(b or b'')[:20]!r}, {h.get('Content-Type')})", flush=True); continue
        z = zipfile.ZipFile(io.BytesIO(b)); noms = z.namelist(); f = max(noms, key=lambda n: z.getinfo(n).file_size); y = z.read(f)
        d = pd.read_excel(io.BytesIO(y), dtype=str) if re.search(r"(?i)xlsx?$", f) else pd.read_csv(io.BytesIO(y), dtype=str, sep=None, engine="python", encoding_errors="replace")
        d.columns = [re.sub(r"\s+", " ", str(c)).strip().lower() for c in d.columns]; print(f"[it] {sorte} : {noms} {d.shape} ; colonnes {list(d.columns)}", flush=True)
        c = {k: trouve(d, *v) for k, v in dict(nom=("denominazione",), numero=("codice fiscale",), forme_brute=("natura giuridica", "forma giuridica"), ville=("comune",), debut=("data iscrizione al registro delle imprese", "data iscrizione alla sezione ordinaria", "data costituzione", "data iscrizione"), activite_brute=("ateco 2007", "ateco", "attivita")).items()}; print(f"[it] colonnes choisies {c}", flush=True)
        e = pd.DataFrame({k: d[v] if v else None for k, v in c.items()}); e["sorte"] = sorte; P.append(e)
    if not P:
        raise RuntimeError("it : aucune liste lue, rien n'est écrit")
    d = pd.concat(P, ignore_index=True); d["numero"] = d["numero"].fillna("").str.replace(r"\D", "", regex=True).str.zfill(11); d = d[d["numero"].str.fullmatch(r"[0-9]{11}") & d["numero"].ne("0" * 11) & d["nom"].fillna("").str.strip().ne("")].drop_duplicates("numero").reset_index(drop=True)
    print(f"[it] {len(d)} sociétés, {d['sorte'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(12).to_dict()}", flush=True)
    if len(d) < 8000:
        raise RuntimeError(f"it : {len(d)} sociétés seulement, rien n'est écrit")
    d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip(); d["date_debut"] = pd.to_datetime(d["debut"], dayfirst=True, errors="coerce").dt.strftime("%Y-%m-%d"); d["ville"] = d["ville"].str.strip().str.title(); d["statut"] = "actif"; d["pays"] = "it"; d["id"] = "it:" + d["numero"]; d["numero_registre"] = d["numero"]
    d["source"] = "Registro Imprese, sections spéciales (startup.registroimprese.it)"; d["licence"] = "fichier public, aucune licence écrite"
    ecrire("it", avec_gleif("it", d), {"note": "PARTIEL : start-up et PME innovantes + sociétés avec un LEI"})


def sondes92():   # 22.12 (22h30) : Porto Rico, pourquoi la recherche ne répond plus au numéro 266 ? (états et durées seulement)
    p, n, g = _chrome(); vu = []; t0 = time.time()
    g.on("request", lambda r: "corporation/search" in r.url and vu.append(f"{time.time() - t0:.0f}s demande {r.method} {str(r.post_data)[:200]}")); g.on("response", lambda r: "corporation/search" in r.url and vu.append(f"{time.time() - t0:.0f}s réponse {r.request.method} {r.status}")); g.on("requestfailed", lambda r: "estado.pr.gov" in r.url and vu.append(f"{time.time() - t0:.0f}s échec {r.url[:90]} {r.failure}"))
    for N in (500000, 266, 1000):
        try:
            vu.clear(); r = g.goto("https://rcp.estado.pr.gov/en/search", wait_until="domcontentloaded", timeout=60000); g.wait_for_selector("#registry_number_txt", timeout=30000); g.wait_for_timeout(4000); g.locator("select").first.select_option("2"); g.locator("#registry_number_txt").fill(str(N)); g.wait_for_timeout(1500); g.locator("button[type=submit].search-btn-2").click(timeout=10000); g.wait_for_timeout(45000 if N == 266 else 15000)
            t = re.sub(r"\s+", " ", g.locator("body").inner_text()); print(f"[pr] > {N} : page {r.status} {g.url} ; {vu[:8]} ; captcha={'captcha' in g.content().lower()} ; messages {re.findall(r'(?i)[^.]{0,100}(?:error|unavailable|try again|limit|blocked|required)[^.]{0,100}', t)[:4]}", flush=True)
        except Exception as e:
            print(f"[pr] > {N} : {type(e).__name__} {str(e)[:150]} ; {vu[:8]}", flush=True)
    n.close(); p.stop()


def sondes93():   # 22.12 (23h) : Arménie, recherches et fiches vides en fin de passage : que rend le site ? (tailles et textes généraux seulement)
    B = "https://e-register.moj.am"; m = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); e = r2_json("am-avance/etat.json") or {}; F = e.get("faites", {}); n = list(F.items())
    print(f"[am] phase {e.get('phase')} ; {len(n)} recherches, vides {sum(1 for _, v in n if v == 0)} ; vides par tranche de 300 {[sum(1 for _, v in n[k:k + 300] if v == 0) for k in range(0, len(n), 300)]} ; fiches à lire {len(e.get('file', []))} ; erreurs {e.get('erreurs')} ; robots {permis(B + '/en/companies/1')}", flush=True)
    vus = sorted(e.get("vus", {}), reverse=True); derniers = [q for q, v in n[-5:]]
    for u in ["/hy/search/companies?" + urllib.parse.urlencode({"query": q}) for q in derniers[:2]] + [f"/en/companies/{i}" for i in (vus[:2] + vus[-1:])]:
        b, h, d = voir("am", B + u, pause=4); x = (b or b"").decode("utf-8", "replace"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style|svg)[ >].*?</\1>", "", x))); print(f"[am] {u.split('?')[0]} : {len(x)} car. {d:.1f}s ; liens {len(re.findall(r'/hy/companies/[0-9]+', x))} ; étiquette {'Registration number' in x} ; captcha={'captcha' in x.lower()} ; titre {re.findall(r'<title[^>]*>([^<]*)', x)[:1]} ; {m(t)[:300]} ; mots {re.findall(r'(?i)[^.<>]{0,60}(?:too many|limit|blocked|error|not found|չի գտնվել)[^.<>]{0,60}', t)[:3]}", flush=True)


def sondes94():   # 22.12 (23h30) : autres recherches publiques officielles citées par l'ICAEW (Anguilla, Dominique, Namibie, Irak, Nigeria)
    navigateur([("ai", "https://cres.gov.ai/bereg/searchbusinesspublic"), ("dm", "https://efiling.cipo.gov.dm/"), ("na", "https://www.bipa.na/search/"), ("iq", "https://tasjeel.mot.gov.iq/sh2/name"), ("ng", "https://icrp.cac.gov.ng/public-search")])


def sondes95():   # 22.12 (23h45) : Irak (listes par type de société), Namibie (recherche publique), Nigeria (recherche publique) : règles, volume, forme. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    for h in ("tasjeel.mot.gov.iq", "www.bipa.na", "cac.gov.ng", "icrp.cac.gov.ng"):
        b, e, d = voir("robots", f"https://{h}/robots.txt", pause=1); print(f"[robots] {h} {e.get('Content-Type')} {(b or b'')[:600]!r}", flush=True)
    p, n, g = _chrome(); B = "https://tasjeel.mot.gov.iq/sh2/name"; vu = []
    g.goto(B, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(3000); L = {}
    for l, a in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', g.content()):
        if txt(a) and l not in ("#", "") and "javascript" not in l:
            L[urllib.parse.urljoin(g.url, H.unescape(l))] = txt(a)
    print(f"[iq] liens {list(L.items())[:30]}", flush=True)
    for u, a in [v for v in L.items() if "tasjeel" in v[0] and v[0] != B][:14]:
        if not permis(u):
            print(f"[iq] {u} interdit par robots.txt", flush=True); continue
        time.sleep(4)
        try:
            g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(2500); c = g.content(); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c); print(f"[iq] {a} {u} : {len(c)} car. ; {len(lg)} lignes ; en-tête {txt(lg[0])[:200] if lg else ''!r} ; {[masque(txt(v))[:200] for v in lg[1:3]]} ; pages {sorted(set(re.findall(r'page=([0-9]+)', c)), key=int)[-3:]} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([a-zA-Z_]+)', c)[:8]} ; captcha={'captcha' in c.lower()}", flush=True)
        except Exception as e:
            print(f"[iq] {u} {type(e).__name__}", flush=True)
    if permis("https://www.bipa.na/search/"):
        for q in ("LIMITED", "2020/1", "SAFARI"):
            try:
                g.goto("https://www.bipa.na/search/", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(2500); g.locator("#search_by, [name=search_by]").first.select_option(label="Registration No" if q[0].isdigit() else "Business Name"); g.locator("#proposed_name, [name=proposed_name]").first.fill(q); time.sleep(3); g.locator("#proposed_name, [name=proposed_name]").first.press("Enter"); g.wait_for_timeout(9000); c = g.content(); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)
                print(f"[na] « {q} » {g.url[:140]} : {len(c)} car. ; {len(lg)} lignes ; en-tête {txt(lg[0])[:200] if lg else ''!r} ; {[masque(txt(v))[:200] for v in lg[1:4]]} ; mots {re.findall(r'(?i)[^<>]{0,50}(?:results?|records|entries|showing)[^<>]{0,50}', c)[:5]} ; captcha={'captcha' in c.lower()}", flush=True)
            except Exception as e:
                print(f"[na] {q} {type(e).__name__} {str(e)[:150]}", flush=True)
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and "cac.gov.ng" in r.url and not re.search("_rsc|ping|auth/me|wp-json", r.url):
            try:
                c = r.body().decode("utf-8", "replace"); vu.append(f"{r.request.method} {r.url[:220]} {r.status} {len(c)} ; corps {str(r.request.post_data)[:200]} ; clés {sorted(set(re.findall(r'\"([A-Za-z_]+)\":', c[:60000])))[:50]} ; {re.findall(r'\"(?:total|count)[A-Za-z]*\":[0-9]+', c)[:4]} ; {masque(c[:500])}")
            except Exception as e:
                vu.append(f"{r.url[:160]} {type(e).__name__}")
    g.on("response", note)
    if permis("https://cac.gov.ng/"):
        try:
            g.goto("https://cac.gov.ng/", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000); i = g.locator("input:visible"); print(f"[ng] {i.count()} champs {[i.nth(k).get_attribute('placeholder') for k in range(min(8, i.count()))]}", flush=True); i.first.fill("cement"); i.first.press("Enter"); g.wait_for_timeout(9000); c = g.content(); print(f"[ng] {g.url[:160]} ; captcha={bool(re.search('captcha|turnstile', c, re.I))} ; {masque(txt(c))[:700]}", flush=True)
        except Exception as e:
            print(f"[ng] {type(e).__name__} {str(e)[:150]}", flush=True)
        for v in vu[:6]:
            print(f"[ng] appel {v}", flush=True)
    n.close(); p.stop()


def sondes96():   # 22.12 (soir) : Namibie (pages, nombre total, statuts, conditions), Irak (recherche dans une catégorie : volume, colonnes). Textes masqués
    import html as H, http.cookiejar
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    N = "https://www.bipa.na/search/?search_by=name&proposed_name="
    for q in ("LIMITED", "a", "", "zz", "LIMITED&page_num=2", "LIMITED&paged=2", "LIMITED&page=2"):
        b, h, d = voir("na", N + q, pause=4); x = (b or b"").decode("utf-8", "replace"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); i = x.find("ajax-results-wrapper"); j = x.rfind("</table>"); T = [[txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in lg]
        print(f"[na] « {q} » {d:.1f}s {len(x)} ; {len(lg)} lignes ; premier {masque(T[1][0]) if len(T) > 1 else ''} n° {hash(T[1][1]) % 9999 if len(T) > 1 and len(T[1]) > 1 else ''} ; statuts {pd.Series([v[4] for v in T[1:] if len(v) > 4], dtype=object).value_counts().to_dict()} ; BO {pd.Series([v[5] for v in T[1:] if len(v) > 5], dtype=object).value_counts().to_dict()} ; formes de n° {sorted(set(masque(v[1]) for v in T[1:] if len(v) > 1))[:8]} ; après le tableau {re.sub(r'\s+', ' ', x[j:j + 1500])[:1100] if j > 0 and q in ('LIMITED', 'a') else ''}", flush=True)
        if q == "LIMITED":
            for m in list(re.finditer(r"(?i)admin-ajax|ajaxurl|load_more|pagination|data-page", x))[:8]:
                print(f"[na] >> {re.sub(r'\s+', ' ', x[max(0, m.start() - 200):m.start() + 300])!r}", flush=True)
    for page, q in (("national_page", "ال"), ("national_page", "شركة"), ("contributer", "ال"), ("forign_page", "ا"), ("Archive", "ال"), ("individual_project", "ال")):
        u = f"https://tasjeel.mot.gov.iq/sh2/{page}.aspx"; op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        try:
            time.sleep(3); x = op.open(urllib.request.Request(u, headers=UA), timeout=60).read().decode("utf-8", "replace"); f = _aspx(x); b = re.search(r'<input[^>]*name="btn_search"[^>]*>', x).group(0); v = re.search(r'value="([^"]*)"', b); f.update({"txt_search": q, "btn_search": H.unescape(v.group(1)) if v else ""}); f.update({"btn_search.x": "5", "btn_search.y": "5"} if 'type="image"' in b else {})
            time.sleep(3); t0 = time.time(); y = op.open(urllib.request.Request(u, data=urllib.parse.urlencode(f).encode(), headers=dict(UA, Referer=u)), timeout=180).read().decode("utf-8", "replace"); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); k = y.find("txt_search")
            print(f"[iq] {page} « {q} » : {time.time() - t0:.1f}s {len(y)} car. ; {len(lg)} lignes ; en-tête {txt(lg[0])[:300] if lg else ''!r} ; {[masque(txt(v))[:220] for v in lg[1:3]]} ; pages {sorted(set(re.findall(r'Page[$][0-9A-Za-z]+', y)))[:12]} ; {masque(txt(y[k:]))[:500] if len(lg) < 2 else ''} ; captcha={'captcha' in y.lower()}", flush=True)
        except Exception as e:
            print(f"[iq] {page} {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes97():   # 22.12 (soir) : Namibie (taille des pages, dernière page, recherche par numéro), Irak dans un navigateur. Textes masqués
    import html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    N = "https://www.bipa.na/search/?"; x = ""
    for q in ("search_by=name&proposed_name=LIMITED&bipa_page=2", "search_by=regno&proposed_name=2020", "search_by=regno&proposed_name=CC/2020", "search_by=regno&proposed_name=CC/2020/0001", "search_by=regno&proposed_name=/2020/", "search_by=regno&proposed_name=2016/1521", "search_by=name&proposed_name=TRADING"):
        b, h, d = voir("na", N + q.replace("CC/", "CC%2F").replace("=/", "=%2F").replace("20/", "20%2F").replace("16/", "16%2F"), pause=4); x = (b or b"").decode("utf-8", "replace"); T = [[txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
        print(f"[na] {q} : {d:.1f}s ; {len(T)} lignes ; numéros {[v[1] for v in T[1:4] if len(v) > 1]} ; dernière page {max([int(v) for v in re.findall(r'bipa_page=([0-9]+)', x)] or [0])} ; statuts {pd.Series([v[4] for v in T[1:] if len(v) > 4], dtype=object).value_counts().to_dict()}", flush=True)
        if "page=2" in q:
            print(f"[na] taille des pages : {re.findall(r'(?s)<form[^>]*per-page.*?</form>', x)[:1]}"[:900], flush=True)
    p, n, g = _chrome()
    for page, q in (("national_page", "النور"), ("national_page", "بغداد"), ("contributer", "مصرف"), ("simple", "علي"), ("Archive", "النور")):
        try:
            g.goto(f"https://tasjeel.mot.gov.iq/sh2/{page}.aspx", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(1500); g.locator("[name=txt_search]").fill(q); time.sleep(3); g.locator("[name=btn_search]").click(timeout=8000); g.wait_for_timeout(5000); c = g.content(); i = c.find("txt_search")
            print(f"[iq] {page} « {q} » {g.url} : {len(c)} car. ; tableaux {c.count('<table')} lignes {c.count('<tr')} ; en-têtes {[txt(v) for v in re.findall(r'(?s)<th[^>]*>(.*?)</th>', c)][:14]} ; étiquettes {sorted(set(re.findall(r'<span id=.([a-zA-Z0-9_]+)', c)))[:20]} ; pages {sorted(set(re.findall(r'Page[$][0-9A-Za-z]+', c)))[-4:]} ; {masque(txt(c[i:]))[:700]}", flush=True)
        except Exception as e:
            print(f"[iq] {page} {type(e).__name__} {str(e)[:150]}", flush=True)
    n.close(); p.stop()


def irak_lire(page, q, essais=4):
    """Une recherche dans une catégorie du registre irakien (sans « .aspx » : l'autre adresse perd la demande). Rend (en-têtes, lignes, nombre annoncé)."""
    import html as H, http.cookiejar
    u = f"https://tasjeel.mot.gov.iq/sh2/{page}"; txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    for k in range(essais):
        try:
            op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); time.sleep(3); x = op.open(urllib.request.Request(u, headers=UA), timeout=90).read().decode("utf-8", "replace"); f = _aspx(x); b = re.search(r'<(?:input|button)[^>]*name="btn_search"[^>]*>', x).group(0); v = re.search(r'value="([^"]*)"', b); f["txt_search"] = q
            f.update({"btn_search.x": "5", "btn_search.y": "5"} if 'type="image"' in b else {"btn_search": H.unescape(v.group(1)) if v else ""}); time.sleep(3)
            y = op.open(urllib.request.Request(u, data=urllib.parse.urlencode(f).encode(), headers=dict(UA, Referer=u)), timeout=600).read().decode("utf-8", "replace"); m = re.search(r'id="lbl_?[cC]ount"[^>]*>([^<]*)<', y); n = [re.sub(r"\D", "", w) for w in re.findall(r'id="lbl_?[cC]ount"[^>]*>(.*?)</span>', y, re.S)]
            return [txt(c) for c in re.findall(r"(?s)<th[^>]*>(.*?)</th>", y)], [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y) if "<td" in l], next((int(w) for w in n if w), None)
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise RuntimeError(f"iq : le site répond {e.code}, arrêt")
            err = f"HTTP {e.code}"
        except Exception as e:
            err = f"{type(e).__name__} {str(e)[:80]}"
        print(f"[iq] {page} : {err}", flush=True); time.sleep(20 * (k + 1))
    raise RuntimeError("iq : le site ne répond plus")


def sondes98():   # 22.12 (soir) : Irak, en-têtes et volume de chaque catégorie ; Namibie, taille des pages. Textes masqués
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t)))
    for page, q in (("national_page", "الظ"), ("national_page", "الف"), ("contributer", "ال"), ("forign_page", "ال"), ("simple", "ال"), ("individual_project", "ال"), ("Tadamony", "ال"), ("public", "ال"), ("gold", "ال"), ("kurd", "ال"), ("kurdar", "الف"), ("agency", "ال"), ("Archive", "الف")):
        t = time.time()
        try:
            e, l, n = irak_lire(page, q); print(f"[iq] {page} « {q} » {time.time() - t:.0f}s : {len(l)} lignes, annoncé {n} ; en-têtes {e} ; {[[masque(c)[:28] for c in v] for v in l[:2]]} ; valeurs courtes {[(e[k] if k < len(e) else k, pd.Series([v[k] for v in l if len(v) > k], dtype=object).value_counts().head(5).to_dict()) for k in range(len(e)) if l and 0 < len(set(v[k] for v in l if len(v) > k)) <= 12]}"[:3000], flush=True)
        except Exception as x:
            print(f"[iq] {page} {type(x).__name__} {str(x)[:120]}", flush=True)
    b, h, d = voir("na", "https://www.bipa.na/search/?search_by=name&proposed_name=TRADING", pause=4); x = (b or b"").decode("utf-8", "replace"); print(f"[na] {re.findall(r'(?s)<form[^>]*bipa-per-page-form.*?</form>', x)[:1]}"[:1500], flush=True)
    m = re.search(r'(?s)<select[^>]*name=.([a-z_]*per[a-z_]*).*?</select>', x); o = re.findall(r'<option[^>]*value=.?([0-9]+)', m.group(0)) if m else []; print(f"[na] {m.group(1) if m else None} {o}", flush=True)
    if o:
        b, h, d = voir("na", f"https://www.bipa.na/search/?search_by=name&proposed_name=TRADING&{m.group(1)}={o[-1]}", pause=4); x = (b or b"").decode("utf-8", "replace"); print(f"[na] {o[-1]} par page : {d:.1f}s {x.count('<tr')} lignes ; dernière page {max([int(v) for v in re.findall(r'bipa_page=([0-9]+)', x)] or [0])}", flush=True)


def sondes99():   # 22.12 (soir) : Porto Rico, durée de la recherche selon le numéro, et ce que contient le champ au moment du clic
    p, n, g = _chrome(); vu = []; t0 = time.time(); z = lambda: f"{time.time() - t0:.0f}s"
    g.on("request", lambda r: "corporation/search" in r.url and r.method == "POST" and vu.append(f"{z()} demande {json.loads(r.post_data or '{}').get('registryNumber')}")); g.on("response", lambda r: "corporation/search" in r.url and r.request.method == "POST" and vu.append(f"{z()} réponse {r.status}")); g.on("requestfailed", lambda r: "rceapi" in r.url and vu.append(f"{z()} échec {r.url[-40:]} {r.failure}"))
    g.goto("https://rcp.estado.pr.gov/en/search", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000)
    for N in (2068, 2300, 5000, 20000, 100000, 300000, 420000):
        try:
            vu.clear()
            if "results" in g.url:
                g.evaluate("window.$nuxt.$router.push('/en/search')"); g.wait_for_selector("#registry_number_txt", timeout=15000); g.wait_for_timeout(1500)
            g.locator("select").first.select_option("2"); c = g.locator("#registry_number_txt"); c.click(); c.press_sequentially(str(N), delay=60); g.wait_for_timeout(2500); av = c.input_value(); g.locator("button[type=submit].search-btn-2").click(timeout=10000)
            for _ in range(100):
                g.wait_for_timeout(1000)
                if any("réponse" in v or "échec" in v for v in vu):
                    break
            print(f"[pr] > {N} : champ {av!r} ; {vu[:6]} ; {g.url[-30:]}", flush=True)
            if not vu:
                t = re.sub(r"\s+", " ", g.locator("body").inner_text()); print(f"[pr] rien n'est parti ; {re.findall(r'(?i)[^.]{0,80}(?:error|required|invalid|must|please)[^.]{0,80}', t)[:4]}", flush=True)
        except Exception as e:
            print(f"[pr] > {N} : {type(e).__name__} {str(e)[:150]} ; {vu[:6]}", flush=True); g.goto("https://rcp.estado.pr.gov/en/search", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000)
    n.close(); p.stop()


def navigateur2(S, attente=8000):   # comme navigateur(), mais les tableaux ne sont jamais recopiés : en-têtes, nombre de lignes et une ligne masquée
    import html as H
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, n, g = _chrome(); vu = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch") and not re.search("google|facebook|youtube", r.url) and vu.append(f"{r.method} {r.url[:170]} {str(r.post_data)[:200] if r.post_data else ''}"))
    for nom, u in S:
        if not permis(u):
            print(f"[{nom}] {u} : interdit par robots.txt (ou illisible), non demandé", flush=True); continue
        vu.clear(); time.sleep(2)
        try:
            r = g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(attente); c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
            sc = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", sc); txt = propre(re.sub(r"(?s)<(table|tbody)[ >].*?</\1>", " (tableau) ", sc))
            print(f"[{nom}] {r.status if r else None} {g.url[:150]} ; captcha={bool(re.search('captcha|turnstile|challenge-platform', c, re.I))} ; champs {[(i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '', (i.nth(k).get_attribute('placeholder') or '')[:30]) for k in range(min(25, i.count()))]} ; en-têtes {[propre(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', sc)][:14]} ; {len(T)} lignes ; ligne {masque(propre(T[2]))[:200] if len(T) > 2 else ''} ; texte {txt[:900]!r} ; appels {vu[:10]}"[:3300], flush=True)
        except Exception as e:
            print(f"[{nom}] {u} {type(e).__name__} {str(e)[:120]}", flush=True)
    n.close(); p.stop()


def antilles(cc, U, source, communes, demande=None, ctx=None, autorise=None):
    """22.12 : Sainte-Lucie et Dominique, registre en ligne (même logiciel), recherche publique par morceau de nom, sans compte ; aucun captcha n'est demandé pour chercher ; robots.txt permis ; aucune condition d'usage trouvée.
    50 réponses au plus : on cherche les morceaux les plus fréquents des noms déjà lus, plus longs quand la réponse déborde (comme la Namibie).
    La réponse de Sainte-Lucie contient aussi administrateurs et actionnaires : ces colonnes ne sont jamais lues ni gardées. L'adresse n'est pas gardée, seulement la localité."""
    L = Lente(cc, "trading enterprises services construction limited holdings investments transport restaurant bar farm international group association foundation church school shop beauty tours rental real estate properties auto electrical plumbing cleaning catering consulting media design fashion boutique supermarket villa hotel cooperative".split(), 2.5); E = L.e; E.setdefault("faites", {}); PLEIN = 48; H = {**UA, "Content-Type": "application/json;charset=UTF-8"}; demande = demande or (lambda q: urllib.request.Request(U, data=json.dumps({"input": f"key=0,query={q}", "name": "EntitySearch"}).encode(), headers=H))
    if not (permis(U) if autorise is None else autorise):
        L.stop("interdit par robots.txt")
    def lieu(a):
        a = re.sub(r"[^a-z' ]", " ", (a or "").lower()); a = " " + re.sub(r"\s+", " ", a) + " "; k = [(a.rfind(f" {c.lower()} "), c) for c in communes]; k = [z for z in k if z[0] >= 0]
        return max(k)[1] if k else ""
    def chercher(q):
        import http.client
        for essai in range(6):
            try:
                L.attendre()
                with urllib.request.urlopen(demande(q), timeout=120, context=ctx) as r:
                    j = json.loads(r.read().decode("utf-8", "replace")); return (j if isinstance(j, list) else j["rows"]) or []
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
                if e.code == 500 and essai == 1:   # certaines recherches trop larges sont refusées par le site : on les compte comme pleines
                    return None
            except (OSError, ValueError, KeyError, http.client.HTTPException) as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[{cc}] {err}", flush=True); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    tour = 0
    while True:
        neufs = k = 0
        while E["file"] and L.tour():
            q = E["file"][0]; av = len(E["vus"]); r = chercher(q.lower())
            for o in r or []:
                n = (o.get("EntityNumber") or "").strip(); c = o.get("EntityID") or n
                E["vus"][c] = [re.sub(r"\s+", " ", o.get("EntityName") or "").strip(), n, (o.get("DateOfIncorporation") or "")[:10], (o.get("TypeName") or "").strip(), (o.get("StatusName") or "").strip(), lieu(o.get("PrincipalOfficeAddress"))]
            E["faites"][q.upper()] = 50 if r is None else len(r); E["file"].pop(0); neufs += len(E["vus"]) - av; k += 1
        tour += 1; print(f"[{cc}] {len(E['faites'])} recherches, {len(E['vus'])} entités, dont {neufs} nouvelles sur les {k} dernières ; pleines {sum(1 for v in E['faites'].values() if v >= PLEIN)}", flush=True)
        if k >= 250 and neufs < 0.01 * k and len(E["vus"]) > 3000 or len(E["faites"]) > 30000:
            break
        E["file"] = morceaux_suivants([v[0] for v in E["vus"].values()], E["faites"], PLEIN)
        if not E["file"]:
            break
    d = pd.DataFrame([(k, *v) for k, v in E["vus"].items()], columns=["cle", "nom", "num", "date_debut", "forme_brute", "etat", "ville"]); d = d[d["nom"].str.len().gt(1)].copy()
    print(f"[{cc}] {len(d)} entités ; statuts {d['etat'].value_counts().to_dict()} ; types {d['forme_brute'].value_counts().to_dict()} ; lieux {d['ville'].value_counts().head(15).to_dict()} ; numéros en double {int(d['num'].duplicated(keep=False).sum())} ; années {d['date_debut'].str[:4].value_counts().sort_index().tail(10).to_dict()}", flush=True)
    if len(d) < 5000:
        L.stop(f"{len(d)} entités seulement, récolte jugée incomplète")
    n = d["num"].str.replace(r"\s+", "", regex=True); d["numero"] = n.where(n.ne("") & ~n.duplicated(keep=False), n + "-" + d["cle"].astype(str).str[:8]); d = d.drop_duplicates("numero"); d["statut"] = d["etat"].str.lower().map(lambda x: "actif" if x == "active" else ("radie" if re.search("struck|dissol|cancel|ceased|remov", x) else "autre"))
    dt = pd.to_datetime(d["date_debut"], errors="coerce"); d["date_debut"] = dt.where((dt.dt.year > 1800) & (dt <= pd.Timestamp.now())).dt.strftime("%Y-%m-%d"); d["individuelle"] = d["forme_brute"].str.contains("Individual"); d["ville"] = d["ville"].replace("", None); d["numero_registre"] = d["num"].replace("", None)
    d["pays"] = cc; d["id"] = cc + ":" + d["numero"]; d["source"] = source; d["licence"] = "recherche publique, aucune licence écrite"
    ecrire(cc, avec_gleif(cc, d.reset_index(drop=True)), {"note": "lu par morceaux de nom ; « Inactive » = autre ; localité lue dans l'adresse"}); L.fini()


def sainte_lucie():
    antilles("lc", "http://efiling.rocip.gov.lc/api/1.0/services/loadInfoProc", "Saint Lucia, Registry of Companies and Intellectual Property (efiling.rocip.gov.lc)", ["Castries", "Gros Islet", "Vieux Fort", "Soufriere", "Micoud", "Dennery", "Laborie", "Choiseul", "Anse La Raye", "Canaries", "Rodney Bay"])


def saint_vincent():   # 22.12 : même logiciel ; le serveur n'envoie pas son certificat intermédiaire : il est vérifié avec celui publié par l'autorité ; robots.txt « Allow all URLs »
    U = "https://ecipo.gov.vc/api/NameSearchPage/search?app=11000000-0000-0000-0000-000000000011&query="
    antilles("vc", U, "Saint Vincent and the Grenadines, Commerce and Intellectual Property Office (ecipo.gov.vc)", ["Kingstown", "Georgetown", "Calliaqua", "Barrouallie", "Layou", "Chateaubelair", "Port Elizabeth", "Bequia", "Union Island", "Clifton", "Arnos Vale", "Mesopotamia", "Mustique", "Canouan"],
             demande=lambda q: urllib.request.Request(U + urllib.parse.quote(q), headers=UA), ctx=contexte_chaine("ecipo.gov.vc"), autorise=permis_chaine(U))


def dominique():
    antilles("dm", "https://efiling.cipo.gov.dm/api/api/1.0/services/loadInfoProc", "Dominica, Companies and Intellectual Property Office (efiling.cipo.gov.dm)", ["Roseau", "Portsmouth", "Marigot", "Berekua", "Grand Bay", "Mahaut", "Canefield", "Saint Joseph", "Wesley", "La Plaine", "Soufriere", "Pointe Michel", "Castle Bruce", "Calibishie", "Goodwill"])


def sondes110():   # 23.12 (1h30) : pourquoi certains robots.txt ne se lisent pas (panne, certificat, refus) ; Ouganda (recherche de noms) ; Marshall (bouton). Textes masqués
    from concurrent.futures import ThreadPoolExecutor
    def une(h):
        for sch in ("https", "http"):
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{sch}://{h}/robots.txt", headers=UA), timeout=40) as r:
                    return f"[{h}] {sch} {r.status} {r.headers.get('Content-Type')} {re.sub(chr(10), ' | ', r.read(700).decode('utf-8', 'replace')) if 'html' not in (r.headers.get('Content-Type') or '') else '(page html)'}"
            except urllib.error.HTTPError as e:
                return f"[{h}] {sch} HTTP {e.code}"
            except Exception as e:
                m = f"{type(e).__name__} {str(e)[:110]}"
        return f"[{h}] {m}"
    with ThreadPoolExecutor(8) as ex:
        for o in ex.map(une, ["eprijava.tax.gov.me", "efirma.tax.gov.me", "crps.me", "brs.rdb.rw", "org.rdb.rw", "brris.registrargeneral.gov.mw", "www.cipz.gov.zw", "rncenlinea.snc.gob.ve", "www.registropublico.gob.ni", "www.business.gov.om", "business.gov.om", "dcra.gov.gy", "www.citizenservices.gov.bt", "www.portaldocidadao.gov.mz", "rgd.legalaffairs.gov.tt", "ecipo.gov.vc", "gue.gov.st", "ned.moic.gov.la", "www.adbc.gov.ae", "ner.economy.ae",
                              "obrs-api.ursb.go.ug", "eregistry.ursb.go.ug", "portondinosilhas.gov.cv", "guichet-unique.dj", "www.opendata.gov.rs", "arbk.rks-gov.net", "opendata.rks-gov.net", "www.tmo.gov.om", "opendata.gov.om", "data.abudhabi", "bayanat.ae", "www.data.gov.sa", "portal.opendata.go.tz", "data.gov.et", "data.gov.mt", "opendata.gov.mk", "opendata.mofa.gov.qa", "www.registrocomercio.gob.bo", "sinat.gob.ni", "www.mef.gob.pa"]):
            print(o[:900], flush=True)
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, n, g = _chrome(); vu = []; rep = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch") and not re.search("google", r.url) and vu.append(f"{r.method} {r.url[:260]} {str(r.post_data)[:300] if r.post_data else ''}"))
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and "google" not in r.url:
            try:
                x = r.text(); rep.append(f"{r.status} {r.url[:140]} : {len(x)} car. {forme_json(json.loads(x))[:1300] if x[:1] in '[{' else ''}")
            except Exception:
                pass
    g.on("response", note)
    if permis("https://eregistry.ursb.go.ug/name-search"):
        try:
            g.goto("https://eregistry.ursb.go.ug/name-search", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(6000); g.locator("input[placeholder*='business name']").first.fill("trading"); g.locator("button:has-text('Check')").first.click(); g.wait_for_timeout(9000)
        except Exception as e:
            print(f"[ug] {type(e).__name__} {str(e)[:120]}", flush=True)
        print(f"[ug] {g.url} appels {vu[-5:]} ; réponses {rep[-4:]} ; {masque(propre(re.sub(r'(?s)<(script|style)[ >].*?</[^>]+>', '', g.content())))[-300:]}", flush=True)
    try:
        g.goto("https://resources.register-iri.com/CorpEntity/Corporate/Search", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(9000)
        print("[mh] éléments", g.evaluate("()=>[...document.querySelectorAll('a,button,[role=button],img')].filter(e=>e.offsetParent).map(e=>[e.tagName,e.id,(e.textContent||e.alt||'').trim().slice(0,25)]).slice(0,20)"), "types", g.evaluate("()=>[...document.querySelectorAll('select')].map(s=>[s.id,[...s.options].map(o=>o.text).join('|')])"), flush=True)
    except Exception as e:
        print(f"[mh] {type(e).__name__} {str(e)[:120]}", flush=True)
    n.close(); p.stop()


def sondes111():   # 23.12 (2h) : Ouganda (URSB), conditions d'usage, robots.txt, forme et plafond de la recherche publique de noms. Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); B = "https://obrs-api.ursb.go.ug/namesearch/search-v2?"
    p, n, g = _chrome(); g.goto("https://eregistry.ursb.go.ug/name-search", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000)
    L = g.evaluate("()=>[...document.querySelectorAll('a')].map(a=>[a.textContent.trim().slice(0,40),a.href])"); print(f"[ug] liens {L[:30]}", flush=True)
    for t, u in L:
        if re.search("(?i)terms", t):
            g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000); x = propre(re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content())); print(f"[ug] conditions {g.url} {len(x)} car. : {[x[max(0, m.start() - 250):m.end() + 300] for m in re.finditer('(?i)automated|scrap|robot|extract|reproduc|commercial|database|crawl|personal use', x)][:12]}", flush=True); print(f"[ug] début {x[:1500]!r}", flush=True); break
    n.close(); p.stop()
    if not permis(B):
        print("[ug] interdit par robots.txt", flush=True); return
    for q in ("name=trading&scope=&maxResults=25", "name=trading&scope=&maxResults=200", "name=trading&scope=&maxResults=25&page=2", "name=tra&scope=&maxResults=100", "name=a&scope=&maxResults=100", "name=kampala&scope=&maxResults=100&status=REGISTERED", "name=kampala&scope=&maxResults=100&type=public-company"):
        time.sleep(4)
        try:
            j = json.loads(get(B + q, 90)); l = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), []); v = q.split("=")[1].split("&")[0]
            print(f"[ug] {q} : {len(l)} réponses ; {forme_json(j)[:700]} ; contiennent {sum(v in json.dumps(o).lower() for o in l)} ; premières lettres {[str(o.get('name') or o.get('entityName') or '')[:3] for o in l[:3] + l[-3:]] if l and isinstance(l[0], dict) else ''}", flush=True)
        except Exception as e:
            print(f"[ug] {q} {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes112():   # 23.12 (2h15) : portails de données ouvertes pas encore vus : Macédoine du Nord (data.gov.mk, 10 s entre deux demandes), Abou Dhabi, Émirats ; titres et fichiers seulement
    for cc, b, qs, z in (("mk", "https://data.gov.mk", ("правни субјекти", "субјекти", "регистар", "компании", "даночни обврзници"), 11), ("mk", "https://opendata.gov.mk", ("субјекти",), 11), ("ae", "https://data.abudhabi", ("license", "commercial", "economic"), 3), ("ae", "https://opendata.fcsc.gov.ae", ("license", "company"), 3)):
        for q in qs:
            u = f"{b}/api/3/action/package_search?rows=15&q={urllib.parse.quote(q)}"
            if not permis(u):
                print(f"[{cc}] {b} : interdit par robots.txt (ou illisible)", flush=True); break
            time.sleep(z)
            try:
                j = json.loads(get(u, 60))["result"]; print(f"[{cc}] {b} {q!r} : {j['count']} jeux : " + " || ".join(f"{o.get('title')} [{o.get('license_title')}] {(o.get('organization') or {}).get('title')} {str(o.get('metadata_modified'))[:10]} " + ", ".join(f"{(r.get('name') or '')[:40]} {r.get('format')} {r.get('size')} {r.get('url')}" for r in o.get("resources", [])[:2]) for o in j["results"])[:3300], flush=True)
            except urllib.error.HTTPError as e:
                print(f"[{cc}] {b} HTTP {e.code}", flush=True); break
            except Exception as e:
                print(f"[{cc}] {b} {type(e).__name__} {str(e)[:120]}", flush=True); break
    navigateur2([("ae", "https://bayanat.ae/en/dataset?q=license"), ("ae", "https://data.abudhabi/opendata/search?query=license")])


def sondes113():   # 23.12 (2h30) : Marshall (une recherche : volume, pages, colonnes, règles). Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); U = "https://resources.register-iri.com/CorpEntity/Corporate/Search"
    if not permis(U):
        print("[mh] interdit par robots.txt", flush=True); return
    p, n, g = _chrome()
    for h in ("https://www.register-iri.com/privacy-policy/", "https://www.register-iri.com/"):
        try:
            if permis(h):
                g.goto(h, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(3000); x = propre(re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content())); print(f"[mh] {h} : {[x[max(0, m.start() - 200):m.end() + 250] for m in re.finditer('(?i)terms of use|automated|scrap|reproduc|commercial use', x)][:5]} ; liens {g.evaluate('()=>[...document.querySelectorAll(`a`)].filter(a=>/terms|disclaim|legal|privacy/i.test(a.textContent)).map(a=>[a.textContent.trim().slice(0,40),a.href]).slice(0,8)')}", flush=True)
        except Exception as e:
            print(f"[mh] {h} {type(e).__name__}", flush=True)
    for q, t in (("trading", "Corporation"), ("trad", "Limited Liability Company"), ("ocean", "Corporation")):
        try:
            time.sleep(4); g.goto(U, wait_until="domcontentloaded", timeout=60000); g.wait_for_selector("[id='pt1:r1:0:it3::content']", timeout=40000); g.wait_for_timeout(5000); g.fill("[id='pt1:r1:0:it3::content']", q); g.select_option("[id='pt1:r1:0:docType::content']", label=t); g.wait_for_timeout(2500); g.locator("a:text-is('Search')").first.click(); g.wait_for_timeout(12000)
            c = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content()); T = [masque(propre(l))[:140] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)]; T = [v for v in T if len(v) > 5]
            print(f"[mh] {q} {t} : {len(c)} car. ; {len(T)} lignes ; en-têtes {[propre(h)[:40] for h in re.findall(r'(?s)<th[^>]*>(.*?)</th>', c)][:12]} ; {T[-4:]} ; compte {re.findall(r'(?i)[0-9,]+ (?:results?|records?|entities|rows)|page [0-9]+ of [0-9]+|(?:more than|maximum|limit)[^<]{0,80}', c)[:6]} ; défilement {g.evaluate('()=>[...document.querySelectorAll(`div`)].filter(e=>e.scrollHeight>e.clientHeight+200&&e.clientHeight>60).map(e=>[e.id,e.scrollHeight,e.clientHeight]).slice(0,4)')} ; captcha={'captcha' in c.lower()}", flush=True)
        except Exception as e:
            print(f"[mh] {q} {type(e).__name__} {str(e)[:200]}", flush=True)
    n.close(); p.stop()


def permis_chaine(u):   # robots.txt d'un serveur dont la chaîne de certificats est incomplète (certificat vérifié avec l'intermédiaire publié par l'autorité)
    import urllib.robotparser
    q = urllib.parse.urlsplit(u); r = urllib.robotparser.RobotFileParser()
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://{q.netloc}/robots.txt", headers=UA), timeout=60, context=contexte_chaine(q.hostname)) as x:
            t = [] if "html" in (x.headers.get("Content-Type") or "") else x.read(200000).decode("utf-8", "replace").splitlines(); r.parse(t); print(f"[robots] {q.netloc} : {t[:12]}", flush=True)
    except urllib.error.HTTPError as e:
        print(f"[robots] {q.netloc} : HTTP {e.code}", flush=True); r.parse([]) if e.code in (404, 410) else setattr(r, "disallow_all", True)
    except Exception as e:
        print(f"[robots] {q.netloc} : {type(e).__name__} {str(e)[:120]}", flush=True); r.disallow_all = True
    r.modified(); return r.can_fetch(UA["User-Agent"], u)


def sondes114():   # 23.12 (3h) : serveurs à chaîne incomplète : Saint-Vincent, Trinité, Rwanda, Bhoutan ; une page et une recherche. Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); p, n, g = _chrome(); vu = []; rep = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch") and not re.search("google", r.url) and vu.append(f"{r.method} {r.url[:260]} {str(r.post_data)[:300] if r.post_data else ''}"))
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and not re.search("google|[.]html|translations|languages", r.url):
            try:
                x = r.text(); rep.append(f"{r.status} {r.url[:140]} : {len(x)} car. {forme_json(json.loads(x))[:1300] if x[:1] in '[{' else ''}")
            except Exception:
                pass
    g.on("response", note)
    for nom, u in (("vc", "https://ecipo.gov.vc/#/ep/clientcontrol/search"), ("tt", "https://rgd.legalaffairs.gov.tt/ttNameSearch/"), ("rw", "https://brs.rdb.rw/"), ("bt", "https://www.citizenservices.gov.bt/")):
        if not permis_chaine(u):
            print(f"[{nom}] interdit par robots.txt (ou illisible)", flush=True); continue
        vu.clear(); rep.clear(); time.sleep(3)
        try:
            g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(9000); c = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content()); i = g.locator("input:visible, select:visible, button:visible")
            print(f"[{nom}] {g.url[:150]} ; captcha={bool(re.search('captcha|turnstile', c, re.I))} ; champs {[(i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '', (i.nth(k).get_attribute('placeholder') or i.nth(k).inner_text() or '')[:30]) for k in range(min(20, i.count()))]} ; texte {propre(re.sub(r'(?s)<table.*?</table>', '', c))[:900]!r}\n[{nom}] appels {vu[:8]}\n[{nom}] réponses {rep[:5]}", flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:150]}", flush=True)
    n.close(); p.stop()


def sondes115():   # 23.12 (3h30) : Saint-Vincent (ecipo.gov.vc) : page et scripts de la recherche publique (certificat vérifié avec l'intermédiaire) ; textes masqués
    B = "https://ecipo.gov.vc/"; ctx = contexte_chaine("ecipo.gov.vc"); p, n, g = _chrome(); vu = []; rep = []
    def servir(route):   # les demandes du navigateur vers ce serveur passent par la connexion vérifiée
        r = route.request
        if not r.url.startswith(B):
            return route.abort()
        h = {k: v for k, v in r.headers.items() if k.lower() in ("accept", "content-type", "x-requested-with", "cookie", "user-agent")}; time.sleep(0.4)
        try:
            with urllib.request.urlopen(urllib.request.Request(r.url, data=r.post_data_buffer, headers=h, method=r.method), timeout=60, context=ctx) as x:
                b = x.read(); st, hh = x.status, {k: v for k, v in x.headers.items() if k.lower() in ("content-type", "set-cookie")}
        except urllib.error.HTTPError as e:
            b, st, hh = e.read(), e.code, {}
        if r.resource_type in ("xhr", "fetch"):
            t = b.decode("utf-8", "replace"); vu.append(f"{r.method} {r.url[:240]} {str(r.post_data)[:400] if r.post_data else ''}"); rep.append(f"{st} {r.url[:140]} : {len(t)} car. {forme_json(json.loads(t))[:1500] if t[:1] in '[{' else ''}")
        route.fulfill(status=st, headers=hh, body=b)
    g.route("**/*", servir)
    def etat(nom):
        c = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content()); i = g.locator("input:visible, select:visible, button:visible"); propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
        print(f"[vc] {nom} {g.url[:150]} ; captcha={bool(re.search('captcha|turnstile', c, re.I))} ; champs {[(i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '', (i.nth(k).get_attribute('placeholder') or i.nth(k).inner_text() or '')[:40]) for k in range(min(20, i.count()))]} ; {c.count('<tr')} lignes ; {len(c)} car.\n[vc] appels {vu[-8:]}\n[vc] réponses {rep[-5:]}", flush=True)
    try:
        g.goto(B + "#/ep/clientcontrol/search", wait_until="domcontentloaded", timeout=120000); g.wait_for_timeout(25000); etat("page")
        i = g.locator("input[type=text]:visible, input:not([type]):visible, input[type=search]:visible")
        if i.count():
            i.first.fill("trading"); b = g.locator("button:visible:has-text('Search'), input[type=button][value*=earch]:visible, a:visible:has-text('Search')"); (b.last.click() if b.count() else i.first.press("Enter")); g.wait_for_timeout(15000); etat("recherche")
    except Exception as e:
        print(f"[vc] {type(e).__name__} {str(e)[:200]}", flush=True); etat("erreur")
    n.close(); p.stop()


def sondes100():   # 22.12 (22h) : recherches publiques officielles pas encore ouvertes (Angola, Laos, Belize, Micronésie, Marshall, Fidji, Oman, Honduras, petites Antilles…)
    navigateur2([("ao", "https://gue.gov.ao/portal/publicacao"), ("la", "https://ebrs.moic.gov.la/#/publicSearch"), ("la2", "http://ned.moic.gov.la/index.php/en/"), ("bz", "https://obrs.bccar.bz/bereg/searchbusinesspublic"), ("fm", "https://www.roc.doj.gov.fm/index.php/services/fsm-corporation-listing"),
                 ("mh", "https://resources.register-iri.com/CorpEntity/Corporate/Search"), ("fj", "https://roc.digital.gov.fj/BuyInformation/Search"), ("vc", "https://ecipo.gov.vc/#/ep/clientcontrol/search"), ("lc", "http://efiling.rocip.gov.lc/"), ("bb", "https://caipo.gov.bb/search-our-database/"),
                 ("ag", "https://abipco.gov.ag/searchtheregister/"), ("hn", "https://rmprd.registrosccit.hn/scripts/consultaPublica.php"), ("om", "https://www.business.gov.om/portal/searchEstablishments"), ("sl", "https://oarg.gov.sl/Name_SEARCH/search.php"), ("tt", "https://rgd.legalaffairs.gov.tt/ttNameSearch/"),
                 ("cw", "https://www.curacaochamberofcommerce.com/registry-services/registry-search/"), ("tc", "https://kregistry.tcifsc.tc/kregistry/fweb/admin/requestSearchController.jsp"), ("gh", "https://orc.gov.gh/service-name-search.php"), ("ug", "https://obrs.ursb.go.ug/name-search"), ("st", "https://gue.gov.st/"), ("cd", "https://guichetunique.cd/")])


def forme_json(o, p="", n=0):   # clés et types d'une réponse JSON, valeurs masquées (nombres courts et booléens gardés)
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    if isinstance(o, dict):
        return "{" + ", ".join(f"{k}: {forme_json(v, k, n + 1)}" for k, v in list(o.items())[:45]) + "}" if n < 6 else "{…}"
    if isinstance(o, list):
        return f"[{len(o)} × {forme_json(o[0], p, n + 1) if o else ''}]"
    return str(o) if isinstance(o, (int, bool, float)) or o is None else masque(str(o))[:40]


def sondes101():   # 22.12 (22h15) : Belize (liste complète, pages), Laos (API de la recherche publique), Fidji, Barbade, Curaçao : volume, taille des pages, captcha, conditions. Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    for h in ("obrs.bccar.bz", "ebrs.moic.gov.la", "roc.digital.gov.fj", "caipo.gov.bb", "www.curacaochamberofcommerce.com"):
        b, _, _ = voir("robots", f"https://{h}/robots.txt"); print(f"[robots] {h} : {(b or b'')[:500]!r}", flush=True)
    p, n, g = _chrome(); vu = []; rep = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch", "document") and not re.search("google|facebook|youtube|cloudflareinsights", r.url) and vu.append(f"{r.method} {r.url[:420]} {str(r.post_data)[:500] if r.post_data else ''}"))
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and not re.search("google|translations|config[.]json|languages", r.url):
            try:
                x = r.text(); rep.append(f"{r.status} {r.url[:160]} : {len(x)} car. {forme_json(json.loads(x))[:1800] if x[:1] in '[{' else 'html ' + str(x.count('<tr')) + ' lignes'}")
            except Exception as e:
                rep.append(f"{r.url[:120]} {type(e).__name__}")
    g.on("response", note)
    def etat(nom):
        c = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content()); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)
        print(f"[{nom}] {g.url[:200]} ; {len(T)} lignes ; {masque(propre(T[2]))[:200] if len(T) > 2 else ''} ; pages {propre(' '.join(re.findall(r'(?is)<(?:ul|div|span|nav)[^>]*(?:paginat|pager|dataTables_info)[^>]*>(.*?)</(?:ul|div|span|nav)>', c)))[:300]!r}\n[{nom}] appels {vu[:8]}\n[{nom}] réponses {rep[:6]}", flush=True); vu.clear(); rep.clear()
    def essai(nom, f):
        try:
            time.sleep(3); f(); etat(nom)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:200]}", flush=True); etat(nom)
    # Belize
    def bz():
        g.goto("https://obrs.bccar.bz/bereg/searchbusinesspublic", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000); c = g.content()
        print(f"[bz] captcha : {[c[max(0, m.start() - 120):m.end() + 60] for m in re.finditer('(?i)captcha|turnstile', c)][:3]} ; listes {[(q.get_attribute('name') or q.get_attribute('id'), q.inner_text()[:260]) for q in g.locator('select').all()[:6]]} ; liens de pages {re.findall(r'(?i)(?:href|onclick)=.([^>]*(?:page|goto)[^>]*)>', c)[:6]} ; conditions {[(propre(b)[:40], a[:120]) for a, b in re.findall(r'(?s)<a[^>]+href=.([^ >]+).[^>]*>(.*?)</a>', c) if re.search('(?i)term|condition|privacy|disclaim', a + b)][:6]}", flush=True)
    essai("bz", bz)
    def bz2():
        s = g.locator("select"); k = next(i for i in range(s.count()) if re.search(r"\b100\b", s.nth(i).inner_text()) and s.nth(i).is_visible()); s.nth(k).select_option("100"); g.wait_for_timeout(6000)
    essai("bz-100", bz2)
    essai("bz-suite", lambda: (g.locator("a:has-text('2')").last.click(timeout=15000), g.wait_for_timeout(6000)))
    # Laos
    def la():
        try:
            g.goto("https://ebrs.moic.gov.la/#/publicSearch", wait_until="commit", timeout=60000)
        except Exception as e:
            print(f"[la] {type(e).__name__}", flush=True)
        g.wait_for_timeout(45000); print(f"[la] texte {propre(re.sub(r'(?s)<(script|style|table)[ >].*?</[^>]+>', '', g.content()))[:700]!r}", flush=True)
    essai("la", la)
    # Fidji
    essai("fj", lambda: (g.goto("https://roc.digital.gov.fj/BuyInformation/Search", wait_until="domcontentloaded", timeout=60000), g.wait_for_timeout(4000), g.fill("#SearchName", "trading"), g.click("[name=btn-search-submit], #btn-search-submit"), g.wait_for_timeout(8000)))
    # Barbade
    essai("bb", lambda: (g.goto("https://caipo.gov.bb/search-our-database/", wait_until="domcontentloaded", timeout=60000), g.wait_for_timeout(4000), g.fill("#dbNameParam", "trading"), g.select_option("#dbNameCon", index=1), g.click("#dbSearchBtn"), g.wait_for_timeout(9000)))
    # Curaçao
    essai("cw", lambda: (g.goto("https://www.curacaochamberofcommerce.com/registry-services/registry-search/", wait_until="domcontentloaded", timeout=60000), g.wait_for_timeout(4000), print("[cw] formulaire", re.findall(r"<form[^>]*>", g.content())[:4], flush=True)))
    n.close(); p.stop()


def sondes102():   # 22.12 (22h30) : Barbade (champs de date, conditions), Fidji (volume, pages), Laos (adresse complète de la liste), Curaçao (règles, un essai). Textes masqués
    import http.cookiejar
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def d(u, data=None, h={}, t=90):
        time.sleep(3)
        try:
            with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(data).encode() if data is not None else None, headers={**UA, **h}), timeout=t) as r:
                return r.read().decode("utf-8", "replace"), r.geturl(), r.headers
        except Exception as e:
            print(f"[demande] {u[:150]} {type(e).__name__} {str(e)[:120]}", flush=True); return "", "", {}
    # Barbade
    U = "https://caipo.gov.bb/search-our-database/"; x, _, _ = d(U)
    for m in list(re.finditer(r"searchDbApi|_search_con|date_search", x))[:3]:
        print(f"[bb] script : {re.sub(r'\s+', ' ', x[max(0, m.start() - 200):m.end() + 1500])[:1700]}", flush=True)
    print(f"[bb] listes {[re.sub(r'<[^>]+>', '|', q)[:900] for q in re.findall(r'(?s)<select[^>]*>(.*?)</select>', x)]} ; conditions {[(propre(b)[:40], a[:140]) for a, b in re.findall(r'(?s)<a[^>]+href=.([^ >]+).[^>]*>(.*?)</a>', x) if re.search('(?i)term|condition|privacy|disclaim', a + b)][:8]}", flush=True)
    j = [q for q in re.findall(r'<script[^>]+src=.([^ >"]+)', x) if "caipo" in q or q.startswith("/")]; print(f"[bb] scripts {j[:20]}", flush=True)
    for q in j[:12]:
        if re.search("jquery|bootstrap", q):
            continue
        y, _, _ = d(urllib.parse.urljoin(U, q.replace("&amp;", "&")))
        for m in list(re.finditer(r"searchDbApi", y))[:1]:
            print(f"[bb] {q} : {re.sub(r'\s+', ' ', y[max(0, m.start() - 3500):m.end() + 1200])}", flush=True)
    # Fidji
    U = "https://roc.digital.gov.fj/BuyInformation/"; x, _, _ = d(U + "Search"); t = re.search(r'__RequestVerificationToken[^>]*value="([^"]+)"', x)
    print(f"[fj] conditions {[(propre(b)[:40], a[:140]) for a, b in re.findall(r'(?s)<a[^>]+href=.([^ >]+).[^>]*>(.*?)</a>', x) if re.search('(?i)term|condition|privacy|disclaim', a + b)][:8]}", flush=True)
    for q in ("TRADING", "A"):
        y, f, _ = d(U + "Search", {"SearchNumber": "", "SearchName": q, "__RequestVerificationToken": t.group(1) if t else ""}); print(f"[fj] {q} : {len(y)} car. {f} ; messages {[propre(m)[:120] for m in re.findall(r'(?s)<[^>]*(?:validation|alert|error)[^>]*>(.*?)</', y) if propre(m)][:4]} ; adresses {sorted(set(re.findall(r'/BuyInformation/[A-Za-z?=&;0-9]+', y)))[:10]}", flush=True)
        filtre = re.search(r'GetSearchResults[^"\']*inputFilter=([^"\'&]*)', y); print(f"[fj] filtre {filtre.group(1)[:200] if filtre else None}", flush=True)
        for z in (10, 100):
            r, _, _ = d(U + f"GetSearchResults?take={z}&skip=0&page=1&pageSize={z}&inputFilter=" + (filtre.group(1) if filtre else urllib.parse.quote(q)), h={"X-Requested-With": "XMLHttpRequest"})
            print(f"[fj] {q} {z} : {forme_json(json.loads(r))[:900] if r[:1] in ('{', '[') and r else r[:200]!r}", flush=True)
    x, _, _ = d("https://roc.digital.gov.fj/Home/TermsOfUse"); print(f"[fj] conditions : {propre(re.sub(r'(?s)<(script|style)[ >].*?</[^>]+>', '', x))[:3500]!r}", flush=True)
    # Curaçao
    for h in ("https://www2.curacao-chamber.com/robots.txt",):
        x, _, _ = d(h); print(f"[cw] robots {x[:500]!r}", flush=True)
    if permis("https://www2.curacao-chamber.com/companyselect.asp"):
        x, f, _ = d("https://www2.curacao-chamber.com/companyselect.asp", {"name": "trading", "companyid": "", "languageabbrev": "ENG", "search": "Search"}); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)
        print(f"[cw] {len(x)} car. {f} ; {len(T)} lignes ; {[masque(propre(q))[:120] for q in T[:6]]} ; captcha={'captcha' in x.lower()} ; champs {re.findall(r'<(?:input|select|form)[^>]*>', x)[:12]} ; texte {propre(re.sub(r'(?s)<table.*?</table>', '', x))[:500]!r}", flush=True)
    # Laos
    p, n, g = _chrome(); vu = []; g.on("request", lambda r: "DynamicList" in r.url and vu.append(r.url)); rep = []
    def note(r):
        if "DynamicList" in r.url:
            try:
                rep.append(f"{r.status} {len(r.text())} car. {forme_json(r.json())[:2600]}")
            except Exception as e:
                rep.append(type(e).__name__)
    g.on("response", note)
    try:
        g.goto("https://ebrs.moic.gov.la/#/publicSearch", wait_until="commit", timeout=90000)
    except Exception as e:
        print(f"[la] {type(e).__name__}", flush=True)
    for _ in range(12):
        g.wait_for_timeout(15000)
        if rep:
            break
    g.wait_for_timeout(20000); c = g.content(); print(f"[la] {vu[:4]} ; {rep[:4]} ; {len(c)} car. ; captcha={'captcha' in c.lower()} ; champs {[(q.get_attribute('id') or q.get_attribute('name'), (q.get_attribute('placeholder') or '')[:30]) for q in g.locator('input:visible').all()[:15]]} ; texte {masque(propre(re.sub(r'(?s)<(script|style)[ >].*?</[^>]+>', '', c)))[:200]!r}", flush=True)
    n.close(); p.stop()


def demander_json(L, cc, faire, quoi):   # une demande polie : 6 essais, arrêt net sur 403 ou 429
    import http.client
    for essai in range(6):
        try:
            L.attendre()
            with urllib.request.urlopen(faire(), timeout=180) as r:
                return json.loads(r.read().decode("utf-8", "replace"))
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                L.stop(f"le site répond {e.code}, arrêt")
            err = f"HTTP {e.code}"
        except (OSError, ValueError, http.client.HTTPException) as e:
            err = f"{type(e).__name__} {str(e)[:80]}"
        print(f"[{cc}] {quoi} : {err}", flush=True); time.sleep(20 * (essai + 1))
    L.stop("le site ne répond plus")


def barbade():
    """22.12 : Barbade, Corporate Affairs and Intellectual Property Office, « Search Our Database » (caipo.gov.bb), recherche publique, sans compte ; robots.txt « Allow: / » ; aucune condition d'usage trouvée sur la page.
    La réponse donne nom, numéro, registre et date, avec un indicateur « truncated » : on demande par périodes, coupées en deux si la réponse est tronquée."""
    import datetime
    D = datetime.date; U = "https://caipo.gov.bb/sso/site/searchDbApi"; L = Lente("bb", [["1700-01-01", "1899-12-31"]] + [[f"{a}-01-01", f"{a + 9}-12-31"] for a in range(1900, 1980, 10)] + [[f"{a}-01-01", f"{a}-12-31"] for a in range(1980, D.today().year + 2)], 4.0)
    if not permis(U):
        L.stop("interdit par robots.txt")
    L.e.setdefault("tronquees", 0)
    while L.tour():
        a, b = L.e["file"][0]; q = {"date_search_con": "Between", "date_search_param": a, "date_search_param2": b} if a else {"date_search_con": "Empty"}
        j = demander_json(L, "bb", lambda: urllib.request.Request(U, data=urllib.parse.urlencode(q).encode(), headers={**UA, "X-Requested-With": "XMLHttpRequest"}), f"{a} {b}")
        if not isinstance(j.get("data"), list) and not a:   # « date vide » : filtre refusé par le site, sans importance (aucune fiche sans date vue)
            L.e["file"].pop(0); continue
        if not isinstance(j.get("data"), list):
            L.stop(f"réponse inattendue, champs {list(j)[:6]}")
        coupe = bool(j.get("truncated")) or (isinstance(j.get("total"), int) and j["total"] > len(j["data"])); L.e["file"].pop(0)
        if coupe and a and a != b:
            x, y = D.fromisoformat(a), D.fromisoformat(b); m = x + (y - x) // 2; L.e["file"] = [[a, str(m)], [str(m + datetime.timedelta(1)), b]] + L.e["file"]
        elif coupe:
            L.e["tronquees"] += 1
        for r in j["data"]:
            c, n = re.sub(r"\s+", " ", r.get("registration_category") or "").strip(), str(r.get("company_number") or "").strip(); L.e["vus"][f"{c}|{n}|{'' if n else r.get('company_name')}"] = [r.get("company_name"), r.get("registration_date")]
        print(f"[bb] {a} → {b} : {len(j['data'])} sur {j.get('total')}{' (tronquée)' if coupe else ''} ; {len(L.e['vus'])} entités", flush=True)
    d = pd.DataFrame([(*k.split("|", 2)[:2], *v) for k, v in L.e["vus"].items()], columns=["forme_brute", "num", "nom", "date_debut"]); d["nom"] = d["nom"].fillna("").str.replace(r"\s+", " ", regex=True).str.strip(); d = d[d["nom"].ne("")]
    print(f"[bb] {len(d)} entités ; registres {d['forme_brute'].value_counts().to_dict()} ; périodes tronquées {L.e['tronquees']} ; numéros vides {int(d['num'].eq('').sum())}", flush=True)
    if len(d) < 20000:
        L.stop(f"{len(d)} entités seulement, récolte jugée incomplète")
    import hashlib
    code = {f: "".join(m[0] for m in re.findall(r"[A-Z]+", f.upper()))[:5] for f in d["forme_brute"].unique()}; dbl = pd.Series(list(code.values())).duplicated(keep=False).tolist(); code = {f: c + (hashlib.sha1(f.encode()).hexdigest()[:2] if x else "") for (f, c), x in zip(code.items(), dbl)}
    d["numero"] = [f"{code[f]}-{n or hashlib.sha1(m.encode()).hexdigest()[:8]}" for f, n, m in zip(d["forme_brute"], d["num"], d["nom"])]; d = d.drop_duplicates("numero")
    dt = pd.to_datetime(d["date_debut"], errors="coerce"); d["date_debut"] = dt.where((dt.dt.year >= 1800) & (dt <= pd.Timestamp.now())).dt.strftime("%Y-%m-%d"); d["statut"] = "autre"; d["numero_registre"] = d["num"].replace("", None); d["pays"] = "bb"; d["id"] = "bb:" + d["numero"]
    d["source"] = "Business Barbados, Corporate Affairs and Intellectual Property Office (caipo.gov.bb)"; d["licence"] = "recherche publique, aucune licence écrite"
    ecrire("bb", avec_gleif("bb", d.reset_index(drop=True)), {"note": "statut actuel et adresse non fournis ; la forme est le nom du registre"}); L.fini()


FORMES_LA = {"IND_ENT": "Individual Enterprise", "SLIM_COMP": "Sole Limited Company", "LIM_COMP": "Limited Company", "LIM_PART": "Limited Partnership", "ORD_PART": "Ordinary Partnership", "PUB_COMP": "Public Company"}


def laos_corrige():   # 22.12 : formes en clair et entreprises individuelles marquées, sans relire le site
    r2().download_file("openfirm-site", "_state/europe/la/entreprises.parquet", "/tmp/la.parquet"); d = pd.read_parquet("/tmp/la.parquet")
    d["forme_brute"] = d["forme_brute"].map(lambda v: FORMES_LA.get(v, v)); d["individuelle"] = d["forme_brute"].eq("Individual Enterprise"); print(f"[la] formes {d['forme_brute'].value_counts().to_dict()}", flush=True)
    s = r2_json("la/stats.json") or {}; ecrire("la", d, {k: s[k] for k in ("annonce", "note") if k in s})


def laos():
    """22.12 : Laos, ministère de l'Industrie et du Commerce, registre des entreprises (ebrs.moic.gov.la, « publicSearch »), liste publique complète, sans compte ni captcha ; pas de robots.txt (404).
    La liste donne numéro, statut, dates, type, noms lao et anglais, province et district. Aucune donnée de personne n'y figure."""
    B = "https://ebrs.moic.gov.la/api/pub/DynamicList?__meta__formId=66bc9fc15c576735b24ed4a9&Page={}&PageSize={}&SortBy=RegistrationObjectInfo.RegistrationObjectNumber%20desc&IsCurrent=true"; N = 100
    L = Lente("la", ["pages"], 3.0); E = L.e; E.setdefault("page", 1); E.setdefault("total", 0); E.setdefault("taille", 0)
    if not permis(B):
        L.stop("interdit par robots.txt")
    while L.tour():
        j = demander_json(L, "la", lambda: urllib.request.Request(B.format(E["page"], N), headers={**UA, "Accept": "application/json"}), f"page {E['page']}"); r = j.get("Data") or []; E["total"] = j.get("Total") or E["total"]
        for o in r:
            g = lambda k: o.get(k) or ""
            E["vus"][g("RegistrationObjectInfo.RegistrationObjectNumber")] = [g("RegistrationObjectInfo.RegistrationObjectStatusId"), g("RegistrationObjectInfo.InitialRegistrationDate")[:10], g("BusinessEntity.EnterpriseType"), g("BusinessEntity.NameLao").strip(), g("BusinessEntity.NameEnglish").strip(), g("RegisteredAddressOfEntity.Province"), g("RegisteredAddressOfEntity.District")]
        if E["page"] in (1, 2, 20) or not r:
            print(f"[la] page {E['page']} : {len(r)} lignes ; {len(E['vus'])} entités sur {E['total']} annoncées", flush=True)
        if not r or E["page"] * max(1, min(N, len(r))) >= E["total"] + 5 * N:
            E["file"] = []
        E["page"] += 1
    d = pd.DataFrame([(k, *v) for k, v in E["vus"].items() if k], columns=["numero", "st", "date_debut", "forme_brute", "lao", "ang", "prov", "dist"])
    print(f"[la] {len(d)} entités sur {E['total']} annoncées ; statuts {d['st'].value_counts().to_dict()} ; types {d['forme_brute'].value_counts().to_dict()} ; provinces {d['prov'].value_counts().to_dict()} ; districts {d['dist'].nunique()} ; nom anglais {int(d['ang'].ne('').sum())}, nom lao {int(d['lao'].ne('').sum())} ; années {d['date_debut'].str[:4].value_counts().sort_index().to_dict()}", flush=True)
    if len(d) < 0.97 * E["total"] or len(d) < 100000:
        L.stop(f"{len(d)} entités sur {E['total']}, récolte jugée incomplète")
    s0 = d["st"].str.upper(); d["statut"] = "autre"; d.loc[s0.str.contains(r"(?:^|[-_ ])ACTIVE|REGISTERED$", regex=True), "statut"] = "actif"; d.loc[s0.str.contains("DISSOL|CANCEL|CLOSED|LIQUIDATED|TERMINAT|STRUCK|DEREG", regex=True), "statut"] = "radie"
    if d["statut"].eq("actif").sum() < 1000:
        L.stop("statuts non reconnus")
    d["nom"] = d["ang"].where(d["ang"].str.len().gt(1), d["lao"]); d["ville"] = d["prov"].str.replace(r"^[A-Z]+-", "", regex=True).str.replace(r"[_-]+", " ", regex=True).str.title().replace("", None); d["forme_brute"] = d["forme_brute"].map(FORMES_LA); d["individuelle"] = d["forme_brute"].eq("Individual Enterprise")
    d["pays"] = "la"; d["id"] = "la:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Laos, ministère de l'Industrie et du Commerce, registre des entreprises (ebrs.moic.gov.la)"; d["licence"] = "liste publique, aucune licence écrite"
    os.makedirs(f"{SORTIE}/la", exist_ok=True); d[["numero", "lao", "ang", "prov", "dist"]].to_parquet(f"{SORTIE}/la/noms_lao.parquet", index=False, compression="zstd")
    ecrire("la", avec_gleif("la", d.reset_index(drop=True)), {"annonce": E["total"], "note": "nom anglais quand il existe, sinon nom lao ; ville = province"}); L.fini()


def sondes103():   # 22.12 (22h45) : Curaçao (une recherche par numéro, plafond, colonnes, règles), Barbade et Laos : conditions d'usage ; Marshall (conditions). Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); U = "https://www2.curacao-chamber.com/companyselect.asp"
    for q in ({"name": "trading"}, {"name": "a"}, {"name": "holding b"}, {"companyid": "100"}, {"companyid": "9999"}):
        time.sleep(5)
        try:
            with urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode({"name": "", "companyid": "", "languageabbrev": "ENG", "search": "Search", **q}).encode(), headers=UA), timeout=90) as r:
                x = r.read().decode("latin-1"); fin = r.geturl()
            T = [[masque(propre(c))[:50] for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; hors = propre(re.sub(r"(?s)<(script|style)[ >].*?</\1>|<td.*?</td>", " ", x))
            print(f"[cw] {q} : {fin} {len(x)} car. ; {len(T)} lignes ; {T[1:4]} ; première ligne {propre(re.findall(r'(?s)<tr[^>]*>(.*?)</tr>', x)[0])[:500] if T else ''!r} ; liens {sorted(set(re.sub('[0-9]', '9', a) for a in re.findall(r'href=.([^ >]+)', x)))[:12]} ; hors tableau {hors[:200]!r}", flush=True)
        except Exception as e:
            print(f"[cw] {q} {type(e).__name__} {str(e)[:100]}", flush=True)
    for nom, u in (("bb", "https://caipo.gov.bb/"), ("bb", "https://caipo.gov.bb/forms-documents/"), ("cw", "https://www.curacaochamberofcommerce.com/"), ("mh", "https://www.register-iri.com/terms-of-use/")):
        if permis(u):
            time.sleep(2)
            try:
                x = get(u, 60).decode("utf-8", "replace"); print(f"[{nom}] {u} : liens d'usage {[(propre(b)[:40], a[:140]) for a, b in re.findall(r'(?s)<a[^>]+href=.([^ >]+).[^>]*>(.*?)</a>', x) if re.search('(?i)terms|condition|disclaim|legal', a + ' ' + propre(b)) and len(propre(b)) < 60][:8]} ; clauses {[propre(q)[:400] for q in re.findall(r'(?is)<(?:p|li)[^>]*>(?:(?!</(?:p|li)>).)*(?:reproduc|scrap|commercial use|copyright|automated)(?:(?!</(?:p|li)>).)*', x)][:4]}", flush=True)
            except Exception as e:
                print(f"[{nom}] {u} {type(e).__name__} {str(e)[:100]}", flush=True)


def sondes104():   # 22.12 (23h) : Curaçao, début de nom : longueur minimale, plafond, jokers (comptes seulement)
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); U = "https://www2.curacao-chamber.com/companyselect.asp"
    x = get("https://www.curacaochamberofcommerce.com/registry-services/registry-search/", 60).decode("utf-8", "replace"); print(f"[cw] règle du formulaire : {[propre(q)[:700] for q in re.findall(r'(?s)function check[A-Za-z]*[(].*?</script>', x)][:2]}", flush=True)
    for q in ("ab", "abc", "car", "the", "int", "inter", "curacao", "van", "%trading%", "stichting", "stichting a"):
        time.sleep(4)
        try:
            with urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode({"name": q, "companyid": "", "languageabbrev": "ENG", "search": "Search"}).encode(), headers=UA), timeout=120) as r:
                x = r.read().decode("latin-1")
            T = [[propre(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)][1:]; T = [t for t in T if len(t) == 4]; k = [t[0].lower() for t in T]; o = [t[2].lower() for t in T]
            print(f"[cw] {q!r} : {len(x)} car., {len(T)} réponses, {len({t[1] for t in T})} numéros ; commencent ainsi {sum(a.startswith(q) or b.startswith(q) for a, b in zip(k, o))}, contiennent {sum(q in a or q in b for a, b in zip(k, o))} ; message {re.findall(r'(?i)(there (?:is|are)[^<]{0,160}|too many[^<]{0,120}|maxim[^<]{0,120})', x)[:2]}", flush=True)
        except Exception as e:
            print(f"[cw] {q} {type(e).__name__} {str(e)[:100]}", flush=True)


def sondes105():   # 22.12 (23h15) : Curaçao, étiquettes d'un extrait public (jamais les valeurs, sauf forme juridique et statut)
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>|&nbsp;", " ", c)).strip(); U = "https://www2.curacao-chamber.com/"
    for n in ("100", "2500", "9999", "33000", "61000", "77000", "98000", "125000", "150000", "165000", "175000"):
        time.sleep(4)
        try:
            with urllib.request.urlopen(urllib.request.Request(U + "companyselect.asp", data=urllib.parse.urlencode({"name": "", "companyid": n, "languageabbrev": "ENG", "search": "Search"}).encode(), headers=UA), timeout=90) as r:
                x = r.read().decode("latin-1"); fin = r.geturl()
            l = re.search(r'excerpt[.]asp[^">]+', x)
            if not l:
                print(f"[cw] {n} : {fin} {len(x)} car. ; pas de fiche ; {re.findall(r'(?i)there is[^<]{0,60}', x)[:1]}", flush=True); continue
            time.sleep(4); y = urllib.request.urlopen(urllib.request.Request(U + l.group(0).replace("&amp;", "&"), headers=UA), timeout=90).read().decode("latin-1"); y = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", y)
            R = [[propre(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", t)] for t in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)]; e = [r[0][:45] for r in R if len(r) >= 2 and r[0].endswith(":") or len(r) >= 2 and len(r[0]) < 32]
            print(f"[cw] {n} : {re.sub('companyid=[0-9]+', '', l.group(0))} ; {len(y)} car. ; captcha={'captcha' in y.lower()} ; étiquettes {e[:40]} ; forme, statut {[r[:3] for r in R if r and re.search('(?i)legal ?form|status|regist.*date|liquid|dissol|deregist', r[0])][:6]}"[:2500], flush=True)
        except Exception as e:
            print(f"[cw] {n} {type(e).__name__} {str(e)[:100]}", flush=True)


def curacao():
    """22.12 : Curaçao, Chamber of Commerce & Industry, recherche publique « Registry Search » (www2.curacao-chamber.com), sans compte ni captcha ; robots.txt absent (404), aucune condition d'usage trouvée.
    À partir de 4 lettres, la réponse donne tous les noms qui commencent ainsi (sans plafond : 6 815 pour « stichting »). 1) débuts de nom les plus fréquents (noms GLEIF), jusqu'à épuisement ;
    2) les numéros encore absents, un par un. Les extraits sont protégés par un captcha : aucun n'est ouvert. L'adresse n'est pas gardée."""
    import html as H, http.client, collections
    U = "https://www2.curacao-chamber.com/companyselect.asp"; propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip(); L = Lente("cw", ["debuts"], 2.5); E = L.e; E.setdefault("etape", 0); E.setdefault("rendement", []); E.setdefault("vides", [])
    if not permis(U):
        L.stop("interdit par robots.txt")
    if not E["etape"]:
        r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet", columns=["Entity.LegalName", "Entity.LegalAddress.Country"]); c = collections.Counter()
        POIDS = {"CW": 60, "AW": 40, "SX": 40, "BQ": 40, "SR": 30, "NL": 6, "VE": 6, "PA": 4, "VG": 3, "DO": 3, "US": 1, "ES": 1, "CO": 2, "GB": 1, "BE": 1, "KY": 1}
        for n, p in zip(g["Entity.LegalName"].fillna(""), g["Entity.LegalAddress.Country"].fillna("")):
            q = re.sub(r"\s+", " ", re.sub(r"[^a-z0-9 ]", " ", n.lower())).strip()[:4]
            if p in POIDS and len(q) == 4:
                c[q] += POIDS[p]
        E["file"] = "stichting,inter,curacao,administratie,automobile,beauty,bouw,caribbean,construction,dutch,global,holding,kaya,maduro,mini,multi,restaurant,snack,supermarket,toko,trading,vereniging,willemstad".split(",") + [q for q, _ in c.most_common(9000)]; E["etape"] = 1; L.garder()
        print(f"[cw] {len(c)} débuts possibles, {len(E['file'])} retenus", flush=True)
    def lire(q):
        for essai in range(6):
            try:
                L.attendre()
                with urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode({"name": "", "companyid": "", "languageabbrev": "ENG", "search": "Search", **q}).encode(), headers=UA), timeout=180) as r:
                    x = r.read().decode("latin-1")
                if "excerpt.asp" not in x and "mainform" in x:   # aucun résultat : le formulaire est rendu à nouveau
                    return []
                v = []
                for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x):
                    m = re.search(r"companyid=([0-9]+)&(?:amp;)?establishmentnr=([0-9]+)&(?:amp;)?legalformid=([0-9]*)", l)
                    if m:
                        t = [propre(z) for z in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]; v.append((m.group(1), m.group(2), m.group(3), t[0], t[3] if "companyid" in q and q["companyid"] and len(t) > 3 else t[2]))
                if v:
                    return v
                raise ValueError(f"page inattendue ({len(x)} car.)")
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except (OSError, ValueError, http.client.HTTPException, IndexError) as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[cw] {'numéro' if q.get('companyid') else 'nom'} : {err}", flush=True); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    def poser(v):
        n = 0
        for num, et, f, com, off in v:
            if num not in E["vus"]:
                n += 1; E["vus"][num] = [off or com, com if com != off else "", f, et]
            elif int(et) < int(E["vus"][num][3]):
                E["vus"][num] = [off or com, com if com != off else "", f, et]
        return n
    while E["etape"] == 1 and L.tour():
        q = E["file"][0]
        E["rendement"] = (E["rendement"] + [poser(lire({"name": q}))])[-600:]; E["file"].pop(0)
        if len(E["rendement"]) == 600 and sum(E["rendement"]) < 0.004 * len(E["vus"]) or not E["file"]:
            m = sorted(int(k) for k in E["vus"]); haut = m[int(0.9995 * len(m))]; manque = [str(k) for k in range(1, haut + 200) if str(k) not in E["vus"]]
            print(f"[cw] fin des débuts de nom : {len(E['vus'])} entités, plus grand numéro courant {haut}, {len(manque)} numéros absents ; reste {len(E['file'])} débuts", flush=True); E["file"] = manque; E["etape"] = 2; L.garder()
    L.pause = 1.5
    while E["etape"] == 2 and L.tour():
        q = E["file"][0]; v = lire({"companyid": q}); poser(v); E["file"].pop(0); E["trouves"] = E.get("trouves", 0) + bool(v); E["cherches"] = E.get("cherches", 0) + 1
        if E["cherches"] % 2000 == 0:
            print(f"[cw] numéros : {E['trouves']} trouvés sur {E['cherches']} cherchés", flush=True)
    d = pd.DataFrame([(k, *v) for k, v in E["vus"].items()], columns=["numero", "nom", "commercial", "fj", "et"]); print(f"[cw] {len(d)} entités ; formes {d['fj'].value_counts().to_dict()} ; fins de nom par forme {({f: g['nom'].str.extract(r'(\S+)$', expand=False).str.upper().value_counts().head(3).to_dict() for f, g in d.groupby('fj') if len(g) > 200 and g['nom'].str.contains(r'(?i)[.]v[.]$|stichting|foundation').mean() > 0.3})}", flush=True)
    if len(d) < 30000:
        L.stop(f"{len(d)} entités seulement, récolte jugée incomplète")
    m = d["nom"].str.upper(); d["forme_brute"] = None
    for r, f in ((r"^STICHTING|^FUNDASHON|FOUNDATION", "Stichting"), (r"\bN[.]? ?V[.]?(?: |$|\()", "N.V."), (r"\bB[.]? ?V[.]?(?: |$|\()", "B.V."), (r"^VERENIGING|^ASOSIASHON", "Vereniging"), (r"\bC[.]? ?V[.]?$", "C.V."), (r"\bV[.]? ?O[.]? ?F[.]?$", "V.O.F."), (r"^COOPERATI|^COÖPERATI", "Coöperatie")):
        d.loc[d["forme_brute"].isna() & m.str.contains(r, regex=True), "forme_brute"] = f
    d["statut"] = "autre"; d["pays"] = "cw"; d["id"] = "cw:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Curaçao Chamber of Commerce & Industry (Registry Search)"; d["licence"] = "recherche publique, aucune licence écrite"
    ecrire("cw", avec_gleif("cw", d.reset_index(drop=True)), {"note": "statut actuel non fourni ; adresse non gardée"}); L.fini()


def sondes106():   # 22.12 (23h30) : autres recherches publiques officielles, vues dans un navigateur (robots.txt appliqué, tableaux masqués)
    navigateur2([("ng", "https://icrp.cac.gov.ng/public-search"), ("ng2", "https://search.cac.gov.ng/home"), ("me", "https://eprijava.tax.gov.me/TaxisPortal?lng=me"), ("me2", "https://efirma.tax.gov.me/"), ("rw", "https://brs.rdb.rw/"), ("mw", "https://brris.registrargeneral.gov.mw/"), ("zw", "https://www.cipz.gov.zw/"),
                 ("kw", "https://www.kcci.org.kw/newweb/"), ("bj", "https://www.ahilido.bj/entreprises"), ("ve", "https://rncenlinea.snc.gob.ve/"), ("ni", "https://www.registropublico.gob.ni/"), ("ae-az", "https://www.adbc.gov.ae/"), ("ae-shj", "https://www.sedd.ae/"), ("ae", "https://ner.economy.ae/"), ("ph", "https://bnrs.dti.gov.ph/search"),
                 ("gh", "https://orc.gov.gh/search-dissolved-companies.php"), ("cd", "https://eguce.net/recherche"), ("mz", "https://www.portaldocidadao.gov.mz/"), ("sz", "https://online.gov.sz/"), ("bt", "https://www.citizenservices.gov.bt/"), ("lk", "https://eroc.drc.gov.lk/home/search"), ("sr", "https://kkf.sr/"), ("gy", "https://dcra.gov.gy/search/"),
                 ("vi", "https://corporationsandtrademarks.vi.gov/"), ("gu", "https://www.govguamdocs.com/"), ("mp", "https://commerce.gov.mp/"), ("as", "https://www.americansamoa.gov/"), ("ms", "https://www.fscmontserrat.org/"), ("fk", "https://www.falklands.gov.fk/registry/"), ("sh", "https://www.sainthelena.gov.sh/"), ("gl", "https://datacvr.virk.dk/"), ("mo", "https://www.dsaj.gov.mo/robots.txt")], 7000)


def sondes107():   # 23.12 (0h) : Îles Vierges américaines (logiciel Catalyst) : liens, champs, volume, conditions ; Falkland (liste des sociétés ?). Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, n, g = _chrome()
    U = "https://corporationsandtrademarks.vi.gov/"
    if permis(U) and permis("https://www.corporationsandtrademarks.vi.gov/usvi-master/"):
        g.goto(U, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(6000); L = g.evaluate("()=>[...document.querySelectorAll('a')].map(a=>[a.textContent.trim().slice(0,50), a.href.slice(0,200)]).filter(a=>a[0])"); print(f"[vi] liens {L[:40]}", flush=True)
        t = propre(re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content())); print(f"[vi] texte {t[:3000]!r}", flush=True)
        for nom in ("Search for an Entity", "Corporation Search"):
            time.sleep(4); g.goto(U, wait_until="networkidle", timeout=90000); u = g.locator(f"a:has-text('{nom}'), button:has-text('{nom}'), input[value='{nom}']")
            if not u.count():
                print(f"[vi] {nom} : bouton absent", flush=True); continue
            h = u.first.get_attribute("href") or ""; g.goto(h, wait_until="networkidle", timeout=90000) if h.startswith("http") and not h.endswith("#") else u.first.click()
            try:
                g.wait_for_selector("#QueryString", timeout=30000)
            except Exception:
                pass
            g.wait_for_timeout(3000); print(f"[vi] {nom} : {g.url[:120]} ; champs {g.evaluate('()=>[...document.querySelectorAll(`input,select,button`)].filter(e=>e.offsetParent).map(e=>[e.id,e.name,e.className.slice(0,40),(e.options?[...e.options].map(o=>o.text).join(`|`):e.placeholder||e.textContent.trim()).slice(0,200)])')[:20]}", flush=True)
            if g.locator("#QueryString").count():
                for q in ("a", "trading", "1"):
                    time.sleep(4); g.fill("#QueryString", q); g.click("button.appSearchButton"); g.wait_for_timeout(9000); b = g.evaluate("()=>[...document.querySelectorAll('[class*=agerBanner],[class*=appPager],.appSearchResultsCount')].map(e=>e.innerText.replace(/\\s+/g,' ').slice(0,120)).slice(0,4)"); r = g.evaluate("()=>[...document.querySelectorAll('.registerItemSearch-results-page-line')].slice(0,2).map(e=>e.innerText.replace(/\\s+/g,' ').slice(0,300))")
                    print(f"[vi] {q!r} : {b} ; {len(r)} lignes ; {[masque(z) for z in r]} ; étiquettes {g.evaluate('()=>[...new Set([...document.querySelectorAll(`.appMinimalLabel`)].map(e=>e.textContent.trim()))].slice(0,12)')} ; états {g.evaluate('()=>[...new Set([...document.querySelectorAll(`.registerItemSearch-results-page-line abbr`)].map(e=>e.title))].slice(0,12)')} ; tailles {g.evaluate('()=>[...document.querySelectorAll(`select`)].map(s=>[...s.options].map(o=>o.text).join(`|`)).slice(0,4)')}", flush=True)
    n.close(); p.stop()
    for u in ("https://www.gov.fk/registry/companies/incorporated-companies", "https://www.gov.fk/registry/"):
        if permis(u):
            time.sleep(2)
            try:
                x = get(u, 60).decode("utf-8", "replace"); print(f"[fk] {u} : liens {[(propre(b)[:50], a[:150]) for a, b in re.findall(r'(?s)<a[^>]+href=.([^ >]+).[^>]*>(.*?)</a>', x) if re.search('(?i)compan|pdf|xls|list', a)][:25]} ; {x.count('<tr')} lignes", flush=True)
            except Exception as e:
                print(f"[fk] {u} {type(e).__name__} {str(e)[:100]}", flush=True)


def sondes108():   # 23.12 (0h30) : Sainte-Lucie, Dominique, RDC, Marshall, Eswatini, Sierra Leone, Ghana : une recherche publique chacun ; on s'arrête si un captcha est demandé. Textes masqués
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, n, g = _chrome(); vu = []; rep = []
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch", "document") and not re.search("google|facebook|youtube|cloudflareinsights|l5e", r.url) and vu.append(f"{r.method} {r.url[:260]} {str(r.post_data)[:300] if r.post_data else ''}"))
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and not re.search("google|translations|[.]html|languages|youtube", r.url):
            try:
                x = r.text(); rep.append(f"{r.status} {r.url[:140]} : {len(x)} car. {forme_json(json.loads(x))[:1300] if x[:1] in '[{' else ''}")
            except Exception:
                pass
    g.on("response", note)
    def etat(nom):
        c = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", g.content()); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c); cap = [q for q in ("iframe[src*=recaptcha]", "iframe[src*=turnstile]", "[class*=captcha]", "img[src*=aptcha]") if g.locator(q).count() and g.locator(q).first.is_visible()]
        print(f"[{nom}] {g.url[:200]} ; captcha visible {cap} ; {len(T)} lignes ; {masque(propre(T[2]))[:250] if len(T) > 2 else ''} ; liens d'usage {g.evaluate('()=>[...document.querySelectorAll(`a`)].filter(a=>/terms|condition|disclaim|legal/i.test(a.textContent)).map(a=>[a.textContent.trim().slice(0,40),a.href.slice(0,120)]).slice(0,5)')}\n[{nom}] appels {vu[-7:]}\n[{nom}] réponses {rep[-4:]}\n[{nom}] message {masque(propre(re.sub(r'(?s)<table.*?</table>', '', c)))[-300:]}", flush=True)
    def essai(nom, u, f):
        if not permis(u):
            print(f"[{nom}] interdit par robots.txt (ou illisible)", flush=True); return
        vu.clear(); rep.clear(); time.sleep(3)
        try:
            g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(7000); f(); g.wait_for_timeout(9000)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:160]}", flush=True)
        etat(nom)
    def ocrs():
        g.locator("[id=helpdesk-question]:visible").first.fill("trading"); g.locator("[id=helpdesk-question]:visible").first.press("Enter"); g.wait_for_timeout(3000); b = g.locator("button:visible:has-text('Search')"); b.count() and "search" not in g.url.lower() and b.first.click()
    essai("lc", "http://efiling.rocip.gov.lc/", ocrs); essai("dm", "https://efiling.cipo.gov.dm/", ocrs)
    def cd():
        i = g.locator("input[placeholder*='RCCM ou nom']").first; i.fill("trading"); i.press("Enter")
    essai("cd", "https://eguce.net/", cd)
    def mh():
        g.locator("[id='pt1:r1:0:it3::content']").fill("trading"); print("[mh] types", g.locator("[id='pt1:r1:0:docType::content']").inner_text()[:500], flush=True); b = g.locator("button:has-text('Search'), a:has-text('Search'), [id*=earch]:visible"); print("[mh] boutons", [b.nth(k).get_attribute("id") for k in range(min(8, b.count()))], flush=True); g.locator("[id='pt1:r1:0:it3::content']").press("Enter")
    essai("mh", "https://resources.register-iri.com/CorpEntity/Corporate/Search", mh)
    essai("sz", "https://online.gov.sz/", lambda: g.locator("a:has-text('Company Name Search')").first.click())
    essai("sl", "https://oarg.gov.sl/Name_SEARCH/search.php", lambda: (g.fill("[name=name]", "trading"), g.click("[name=btnSearch]")))
    essai("gh", "https://orc.gov.gh/service-name-search.php", lambda: print("[gh] cadres", g.evaluate("()=>[...document.querySelectorAll('iframe,form')].map(e=>e.src||e.action)"), "liens", g.evaluate("()=>[...document.querySelectorAll('a')].filter(a=>/dissol|search|list|download/i.test(a.textContent+a.href)).map(a=>[a.textContent.trim().slice(0,50),a.href]).slice(0,20)"), flush=True))
    n.close(); p.stop()


def sondes109():   # 23.12 (1h) : Sainte-Lucie et Dominique (même logiciel) : pages, plafond, sens de la recherche (comptes seulement)
    p, n, g = _chrome(); vus = {}
    g.on("response", lambda r: vus.update({r.url: r}) if r.request.resource_type == "script" or "searchpagedgrid" in r.url else None)
    g.goto("http://efiling.rocip.gov.lc/#/ocrs/search/trading/0", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(9000)
    for u, r in vus.items():
        try:
            x = r.text()
        except Exception:
            continue
        for m in list(re.finditer(r"EntitySearch|searchpagedgrid|OFFSET|pageSize", x))[:3] if "google" not in u else []:
            print(f"[lc] {u[:110]} : {re.sub(chr(92) + 's+', ' ', x[max(0, m.start() - 500):m.end() + 700])!r}", flush=True)
        if "searchpagedgrid.html" in u:
            print(f"[lc] grille {re.sub(chr(92) + 's+', ' ', x)[:1800]!r}", flush=True)
    n.close(); p.stop()
    for cc, U in (("lc", "http://efiling.rocip.gov.lc/api/1.0/services/loadInfoProc"), ("dm", "https://efiling.cipo.gov.dm/api/api/1.0/services/loadInfoProc")):
        if not permis(U):
            print(f"[{cc}] interdit par robots.txt", flush=True); continue
        for q in ("key=0,query=trading", "key=1,query=trading", "key=2,query=trading", "key=0,query=trading,page=2", "key=0,query=a", "key=0,query=", "key=0,query=ab", "key=0,query=2020", "key=0,query=/2020", "key=0,query=2020/"):
            time.sleep(3)
            try:
                with urllib.request.urlopen(urllib.request.Request(U, data=json.dumps({"input": q, "name": "EntitySearch"}).encode(), headers={**UA, "Content-Type": "application/json;charset=UTF-8"}), timeout=90) as r:
                    l = json.loads(r.read().decode("utf-8", "replace"))["rows"]
                v = q.split("query=")[1].split(",")[0]; print(f"[{cc}] {q!r} : {len(l)} lignes, {len({o.get('EntityID') for o in l})} fiches ; nom commence ainsi {sum((o.get('EntityName') or '').lower().startswith(v) for o in l)}, contient {sum(v in (o.get('EntityName') or '').lower() for o in l)}, numéro contient {sum(v in (o.get('EntityNumber') or '') for o in l)} ; années {sorted({str(o.get('DateOfIncorporation'))[:4] for o in l})[:12]} ; statuts {sorted({str(o.get('StatusName')) for o in l})[:8]} ; types {sorted({str(o.get('TypeName')).strip() for o in l})[:10]} ; triés {[(o.get('EntityName') or '')[:2] for o in l[:3] + l[-2:]]}", flush=True)
            except Exception as e:
                print(f"[{cc}] {q!r} {type(e).__name__} {str(e)[:120]}", flush=True)


def morceaux_suivants(noms, faites, plafond, n=300, mini=3, maxi=16):
    """Morceaux de noms à chercher ensuite : les plus fréquents dans les noms déjà lus, dont les parties plus courtes débordent (même méthode que l'Arménie).
    Un morceau déjà vu dans au moins « plafond » noms déborderait à coup sûr : on ne le demande pas au site, on passe tout de suite aux morceaux plus longs."""
    import collections
    noms = list({re.sub(r"\s+", " ", re.sub(r"[^A-Z0-9 ]", " ", v.upper())).strip() for v in noms}); plein = lambda q: faites.get(q, 0) >= plafond
    for _ in range(maxi):
        c = collections.Counter()
        for v in noms:
            vu = set()
            for i in range(len(v) - mini + 1):
                for t in range(mini, maxi):
                    q = v[i:i + t]
                    if len(q) < t or q[0] == " " or q[-1] == " ":
                        continue
                    if q not in faites:
                        if t == mini or plein(q[:-1]) or plein(q[1:]):
                            vu.add(q)
                        break
                    if not plein(q):
                        break
            c.update(vu)
        gros = [q for q, z in c.items() if z >= plafond]
        if not gros:
            break
        faites.update({q: plafond for q in gros})
    return [q for q, z in c.most_common(n) if z < plafond]


def namibie():
    """22.12 : Namibie, BIPA, recherche publique (www.bipa.na/search), sans compte ni captcha, robots.txt permis. Environ 300 réponses au plus par morceau de nom (50 par page) :
    on cherche les morceaux les plus fréquents des noms déjà lus, plus longs quand la réponse déborde. Plusieurs passages."""
    import html as H, http.client
    U = "https://www.bipa.na/search/?"; txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip(); PLEIN = 290
    L = Lente("na", "TRADING INVESTMENTS CONSTRUCTION LIMITED TRANSPORT ENTERPRISES SERVICES SAFARI CONSULTING PROPERTIES FARMING SUPPLIES CATERING LOGISTICS HOLDINGS ENGINEERING CLEANING FISHING MINING SECURITY GROUP PROJECTS TRUST ASSOCIATION SOLUTIONS".split(), 3.0); E = L.e; E.setdefault("faites", {})
    if not permis(U + "search_by=name"):
        L.stop("interdit par robots.txt")
    def page(q, k):
        for essai in range(6):
            try:
                L.attendre(); x = get(U + urllib.parse.urlencode({"search_by": "name", "proposed_name": q, "per_page": 50, "bipa_page": k}), 120).decode("utf-8", "replace")
                if "proposed_name" not in x:
                    raise ValueError("page sans formulaire")
                T = [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
                return [r for r in T if len(r) >= 5], max([int(v) for v in re.findall(r"bipa_page=([0-9]+)", x)] or [1])
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except (OSError, ValueError, http.client.HTTPException) as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[na] page {k} : {err}", flush=True); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    tour = 0
    while True:
        neufs = k = 0
        while E["file"] and L.tour():
            q = E["file"][0]; n = 0; av = len(E["vus"]); r, fin = page(q, 1); i = 1
            while True:
                n += len(r)
                for v in r:
                    if re.search(r"[0-9]", v[1]):
                        E["vus"][v[1]] = [v[0], v[2], v[3], v[4]]
                if i >= fin or not r:
                    break
                i += 1; r, _ = page(q, i)
            E["faites"][q] = n; E["file"].pop(0); neufs += len(E["vus"]) - av; k += 1
        tour += 1; print(f"[na] {len(E['faites'])} recherches, {len(E['vus'])} entités, dont {neufs} nouvelles sur les {k} dernières ; pleines {sum(1 for v in E['faites'].values() if v >= PLEIN)} ; plus grande réponse {max(E['faites'].values())}", flush=True)
        if k >= 250 and neufs < 0.03 * k * 50 and len(E["vus"]) > 50000 or len(E["faites"]) > 40000:
            break
        E["file"] = morceaux_suivants([v[0] for v in E["vus"].values()], E["faites"], PLEIN)
        if not E["file"]:
            break
    d = pd.DataFrame([(k, *v) for k, v in E["vus"].items()], columns=["numero", "nom", "deb", "fin", "st"]); print(f"[na] {len(d)} entités ; statuts {d['st'].value_counts().to_dict()} ; années {d['numero'].str.extract(r'((?:19|20)[0-9]{2})', expand=False).value_counts().sort_index().tail(12).to_dict()} ; débuts de numéro {d['numero'].str.extract(r'^([A-Z]*)', expand=False).value_counts().head(8).to_dict()}", flush=True)
    if len(d) < 50000:
        L.stop(f"{len(d)} entités seulement, récolte jugée incomplète")
    d["date_debut"], d["date_fin"] = (pd.to_datetime(d[c], format="%d-%b-%y", errors="coerce") for c in ("deb", "fin")); an = pd.to_numeric(d["numero"].str.extract(r"((?:19|20)[0-9]{2})", expand=False), errors="coerce")
    for c in ("date_debut", "date_fin"):   # année à deux chiffres : jamais dans le futur
        d[c] = d[c].where(~(d[c] > pd.Timestamp.now()), d[c] - pd.DateOffset(years=100)).dt.strftime("%Y-%m-%d")
    s0 = d["st"].str.upper(); d["statut"] = s0.map(lambda v: "actif" if v == "REGISTERED" else ("radie" if "DEREG" in v else "autre")); pre = d["numero"].str.extract(r"^([A-Z]*)", expand=False).fillna(""); m = d["nom"].str.upper()
    d["forme_brute"] = None; d.loc[pre.eq("CC") | m.str.contains(r"\bCC$", regex=True), "forme_brute"] = "Close Corporation"; d.loc[d["forme_brute"].isna() & m.str.contains(r"PROPRIETARY|\(PTY\)", regex=True), "forme_brute"] = "Proprietary Limited"; d.loc[d["forme_brute"].isna() & m.str.contains(r"SECTION 21|ASSOCIATION", regex=True), "forme_brute"] = "Association not for gain"; d.loc[d["forme_brute"].isna() & m.str.contains(r"\b(?:LIMITED|LTD)$", regex=True), "forme_brute"] = "Limited"
    d["pays"] = "na"; d["id"] = "na:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "BIPA, Business and Intellectual Property Authority (Namibie)"; d["licence"] = "recherche publique, aucune licence écrite"
    ecrire("na", avec_gleif("na", d), {"note": "lu par morceaux de nom ; adresse non fournie"}); L.fini()


def irak():
    """22.12 : Irak, دائرة تسجيل الشركات (ministère du Commerce), recherche publique par catégorie (tasjeel.mot.gov.iq/sh2), sans compte ni captcha, aucun robots.txt (404). La réponse est complète, sans pages.
    Le site rend une ligne par associé ou dirigeant : on ne lit QUE les colonnes de la société (nom, numéro de dossier, date, activité, statut, gouvernorat). Aucune donnée de personne n'est gardée."""
    LET = list("بتثجحخدذرزسشصضطظغفقكلمنهوي") + ["أ", "إ", "آ"]; CAT = {"contributer": ("M", "شركة مساهمة"), "forign_page": ("F", "شركة اجنبية"), "simple": ("B", "شركة بسيطة"), "individual_project": ("I", "مشروع فردي"), "Tadamony": ("T", "شركة تضامنية"), "public": ("P", "شركة عامة"), "kurd": ("K", "شركة اجنبية في كوردستان"), "Archive": ("A", "شركة مؤرشفة")}
    L = Lente("iq", [f"{c}|{q}" for c in CAT for q in ("ا", "ي", "ر", "ن")] + [f"national_page|ال{x}" for x in LET], 3.0); E = L.e; E.setdefault("faites", {})
    if not permis("https://tasjeel.mot.gov.iq/sh2/national_page"):
        L.stop("interdit par robots.txt")
    propre = lambda t: re.sub(r"\s+", " ", re.sub(r"[\u064b-\u0652\u0640]", "", t or "")).strip()
    def gouv(t):   # « العراق|بغداد|… » : pays, gouvernorat, puis l'adresse, qui n'est pas gardée
        v = [re.sub(r"^محافظة ", "", re.sub(r"[^\u0621-\u064a ]", "", x)).strip() for x in re.split(r"[|/\\-]", t)]; v = [x for x in v if len(x) > 1 and x != "العراق"]
        return re.sub(r"^العراق ?", "", v[0])[:25] if v else ""
    def poser(cat, q):
        try:
            ent, lignes, n = irak_lire(cat, q)
        except RuntimeError as e:
            if "arrêt" in str(e):
                L.stop(str(e))
            E["faites"][f"{cat}|{q}"] = -1; print(f"[iq] {cat} : recherche abandonnée", flush=True); return 0
        L.e["req"] += 2; ix = {propre(h): k for k, h in enumerate(ent)}; col = lambda *N: next((ix[propre(v)] for v in N if propre(v) in ix), None); av = len(E["vus"])
        cn, cd, ca, cs, cf, cl, cm, cx = col("اسم الشركة"), col("رقم الاضبارة"), col("النشاط"), col("تاريخ الشهادة", "تاريخ التسجيل"), col("شطب"), col("تصفية"), col("دمج"), col("عنوان الشركة", "العنوان", "المقر الرئيسي"); ce = col("عاملة او غير عاملة", "الحالة")
        if lignes and cn is None:
            L.stop(f"colonnes non reconnues dans {cat}")
        g = lambda r, c: propre(r[c]) if c is not None and c < len(r) else ""
        for r in lignes:
            nom = g(r, cn)
            if len(nom) < 2:
                continue
            num = re.sub(r"[^0-9]", "", g(r, cd)); etat = "شطب" if g(r, cf) == "YES" else ("تصفية" if g(r, cl) == "YES" else ("دمج" if g(r, cm) == "YES" else g(r, ce)))
            E["vus"][f"{cat}|{num}|{nom}"] = [g(r, cs)[:22], g(r, ca)[:60] if cat in ("national_page", "forign_page", "contributer") else "", etat, gouv(g(r, cx)) if cat in ("national_page", "public") else ""]
        E["faites"][f"{cat}|{q}"] = len(lignes); return len(E["vus"]) - av
    while True:
        neufs = k = 0
        while E["file"] and L.tour():
            c, q = E["file"][0].split("|", 1); v = poser(c, q); E["file"].pop(0); neufs += v; k += 1
            if c != "national_page" or k % 10 == 0:
                print(f"[iq] {c} : {E['faites'].get(f'{c}|{q}')} lignes, {v} nouvelles ; {len(E['vus'])} sociétés", flush=True)
        nat = [n.split("|", 2)[2] for n in E["vus"] if n.startswith("national_page")]; print(f"[iq] {len(E['faites'])} recherches, {len(E['vus'])} sociétés dont {len(nat)} à responsabilité limitée, {neufs} nouvelles sur les {k} dernières recherches", flush=True)
        if k >= 30 and neufs < 0.002 * max(1, len(nat)) or len(E["faites"]) > 1500:
            break
        import collections
        c = collections.Counter(w for n in nat for w in set(n.split()) if 3 <= len(w) <= 14); vu = {q.split("|", 1)[1] for q in E["faites"]}; gros = [q for q in vu if len(q) == 3 and q.startswith("ال")]
        E["file"] = [f"national_page|{w}" for w, z in c.most_common(6000) if w not in vu and z < 0.25 * len(nat) and not any(w.startswith(x) for x in gros)][:60]   # les mots « ال… » sont déjà couverts
        if not E["file"]:
            break
    d = pd.DataFrame([(*k.split("|", 2), *v) for k, v in E["vus"].items()], columns=["cat", "num", "nom", "deb", "act", "etat", "ville"]); print(f"[iq] {d['cat'].value_counts().to_dict()} ; états {d['etat'].value_counts().head(12).to_dict()} ; lieux {d['ville'].value_counts().head(30).to_dict()} ; activités {d['act'].value_counts().head(10).to_dict()} ; abandons {sum(1 for v in E['faites'].values() if v < 0)}", flush=True)
    if d["cat"].eq("national_page").sum() < 30000:
        L.stop("moins de 30 000 sociétés à responsabilité limitée, récolte jugée incomplète")
    import hashlib
    actifs = {(n, v) for n, v in zip(d.loc[d["cat"].ne("Archive"), "num"], d.loc[d["cat"].ne("Archive"), "nom"])}; d = d[[c != "Archive" or (n, v) not in actifs for c, n, v in zip(d["cat"], d["num"], d["nom"])]].copy()   # une société archivée déjà lue ailleurs n'est pas doublée
    P = {**{k: v[0] for k, v in CAT.items()}, "national_page": "L"}; F = {**{k: v[1] for k, v in CAT.items()}, "national_page": "شركة محدودة"}; base = d["cat"].map(P) + "-" + d["num"]; dbl = d["num"].eq("") | base.duplicated(keep=False)
    d["numero"] = [b if not x else f"{b}-{hashlib.sha1(n.encode()).hexdigest()[:8]}" for b, x, n in zip(base, dbl, d["nom"])]; d = d.drop_duplicates("numero"); d["forme_brute"] = d["cat"].map(F); d["individuelle"] = d["cat"].eq("individual_project")
    us = pd.to_datetime(d["deb"].str.extract(r"^([0-9]{1,2}/[0-9]{1,2}/[0-9]{4})", expand=False), format="%m/%d/%Y", errors="coerce"); eu = pd.to_datetime(d["deb"].str.replace(r"[\\/]", "-", regex=True).str.extract(r"^([0-9]{1,2}-[0-9]{1,2}-[0-9]{4})", expand=False), format="%d-%m-%Y", errors="coerce")
    dt = us.where(d["cat"].isin(["national_page", "Tadamony"]) & us.notna(), eu); d["date_debut"] = dt.where((dt.dt.year >= 1900) & (dt <= pd.Timestamp.now())).dt.strftime("%Y-%m-%d")
    d["statut"] = [("radie" if e == "شطب" else "autre") if e in ("شطب", "تصفية", "دمج") else ("autre" if c in ("Archive", "forign_page", "public") and e not in ("عاملة", "مستمرة") else "actif") for c, e in zip(d["cat"], d["etat"])]
    d["activite_brute"] = d["act"].replace("", None); d["ville"] = d["ville"].replace("", None); d["numero_registre"] = d["num"].replace("", None); d["pays"] = "iq"; d["id"] = "iq:" + d["numero"]; d["source"] = "دائرة تسجيل الشركات, ministère du Commerce d'Irak (tasjeel.mot.gov.iq)"; d["licence"] = "recherche publique, aucune licence écrite"
    ecrire("iq", avec_gleif("iq", d.reset_index(drop=True)), {"note": "registre fédéral ; actif = ni radiée, ni en liquidation, ni fusionnée ; archives et sociétés étrangères sans activité = autre"}); L.fini()


def fidji_session(q):
    """Une recherche publique du registre des Fidji (roc.digital.gov.fj) : le site garde le mot cherché dans la session, puis rend les réponses par pages."""
    import http.cookiejar
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); U = "https://roc.digital.gov.fj/BuyInformation/"
    with op.open(urllib.request.Request(U + "Search", headers=UA), timeout=90) as r:
        x = r.read().decode("utf-8", "replace")
    t = re.search(r'__RequestVerificationToken[^>]*value="([^"]+)"', x); time.sleep(2)
    with op.open(urllib.request.Request(U + "Search", data=urllib.parse.urlencode({"SearchNumber": "", "SearchName": q, "__RequestVerificationToken": t.group(1)}).encode(), headers=UA), timeout=120) as r:
        r.read()
    def page(skip, n):
        time.sleep(2)
        with op.open(urllib.request.Request(U + f"GetSearchResults?take={n}&skip={skip}&page={skip // n + 1}&pageSize={n}&inputFilter=", headers={**UA, "X-Requested-With": "XMLHttpRequest"}), timeout=180) as r:
            return json.loads(r.read().decode("utf-8", "replace"))
    return page


def sondes116():   # 23.12 (1h30) : Fidji (taille des pages, profondeur, couverture par lettre, conditions) et Belize (pages de 50, profondeur). Comptes et catégories seulement
    propre = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    print(f"[fj] permis {permis('https://roc.digital.gov.fj/BuyInformation/Search')}", flush=True)
    for u in ("http://mobile.digital.gov.fj/TermsOfUse/", "https://mobile.digital.gov.fj/TermsOfUse"):
        b, h, d = voir("fj-cond", u); x = propre((b or b"").decode("utf-8", "replace")); print(f"[fj-cond] {len(x)} car. : {x[:6000]!r}", flush=True)
        if len(x) > 500:
            break
    try:
        g = fidji_session("A")
        for sk, n in ((0, 1000), (0, 5000), (100000, 1000), (240000, 1000)):
            t = time.time(); j = g(sk, n); D = j.get("Data") or []
            print(f"[fj] A saut {sk} taille {n} : {len(D)} lignes, total {j.get('TotalRecords')}, {time.time() - t:.1f}s ; types {pd.Series([r.get('Type') for r in D]).value_counts().head(12).to_dict()} ; statuts {pd.Series([r.get('Status') for r in D]).value_counts().head(12).to_dict()} ; numéros {sorted({re.sub(r'[0-9]', '9', str(r.get('EntityNumber'))) for r in D})[:15]}", flush=True)
    except Exception as e:
        print(f"[fj] {type(e).__name__} {str(e)[:200]}", flush=True)
    for q in ("E", "I", "O", "U", "Y", "1", " ", "%", "LTD"):
        try:
            print(f"[fj] mot {q!r} : {fidji_session(q)(0, 10).get('TotalRecords')}", flush=True)
        except Exception as e:
            print(f"[fj] mot {q!r} : {type(e).__name__} {str(e)[:100]}", flush=True)
    U = "https://obrs.bccar.bz/bereg/searchbusinesspublic"; print(f"[bz] permis {permis(U)} {permis('https://obrs.bccar.bz/bereg/list/public/business.json')}", flush=True)
    p, n, g = _chrome(); vu = []
    g.on("response", lambda r: vu.append((r.status, r.url[:120])) if r.request.resource_type in ("xhr", "fetch") else None)
    try:
        r = g.goto(U, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(8000)
        print(f"[bz] {r.status} ; appels {vu[:6]} ; texte {propre(g.content())[:700]!r}", flush=True)
        for pn in (1, 600, 1225):
            j = g.evaluate("""async ([n, p]) => { const r = await fetch('/bereg/list/public/business.json', {method: 'POST', headers: {'Content-Type': 'application/json'}, body: JSON.stringify({PageSize: n, PageNumber: p})}); return [r.status, await r.text()]; }""", [50, pn])
            o = json.loads(j[1]) if j[1][:1] == "{" else {}; R = o.get("Records") or []
            print(f"[bz] page {pn} : {j[0]} ; {len(R)} lignes sur {o.get('TotalRecordCount')} ; colonnes {o.get('Map')} ; types {[pd.Series([str(x[k]) for x in R]).value_counts().head(8).to_dict() for k in range(len(R[0])) if pd.Series([str(x[k]) for x in R]).nunique() < 9] if R and isinstance(R[0], list) else forme_json(R)[:500]}", flush=True); time.sleep(3)
    except Exception as e:
        print(f"[bz] {type(e).__name__} {str(e)[:200]}", flush=True)
    n.close(); p.stop()


# Territoires sans registre propre : leurs entreprises sont inscrites dans le registre national d'un autre pays (23.12.2026)
TERRITOIRES = {"nf": ("au", "2899"), "cx": ("au", "6798"), "cc": ("au", "6799"), "ax": ("fi", "22"), "sj": ("no", ("9170", "9171", "9173", "9174", "9175", "9176", "9178", "8099"))}


def territoires():
    """Åland (Finlande, codes postaux 22…), Svalbard et Jan Mayen (Norvège), Norfolk, Christmas et Cocos (Australie) : extraits des bases nationales déjà récoltées, par code postal."""
    for src in ("fi", "no", "au"):
        r2().download_file("openfirm-site", f"_state/europe/{src}/entreprises.parquet", "/tmp/src.parquet"); d = pd.read_parquet("/tmp/src.parquet"); cp = d["code_postal"].fillna("").astype(str).str.strip()
        for cc, (s, pre) in TERRITOIRES.items():
            if s != src:
                continue
            x = d[cp.str.startswith(pre) & cp.str.len().eq(5 if src == "fi" else 4)].copy(); print(f"[{cc}] {len(x)} entités dans {src}", flush=True)
            if not len(x):
                continue
            x["pays"] = cc; x["id"] = cc + ":" + x["numero"].astype(str); ecrire(cc, x.reset_index(drop=True), {"note": f"extrait du registre national ({src}), par code postal ; déjà compté dans {src}", "inclus_dans": src})
        del d


OUTREMER = {"971": "gp", "972": "mq", "973": "gf", "974": "re", "975": "pm", "976": "yt", "977": "bl", "978": "mf"}


def outremer():
    """Outre-mer français inscrit à Sirene : siège dans le département ou la collectivité (stock des établissements), noms et statuts pris dans la base « fr » (oppositions déjà respectées)."""
    import duckdb
    meta = json.loads(get("https://www.data.gouv.fr/api/1/datasets/5b7ffc618b4c4169d30727e0/")); u = lambda r: (r.get("url", "") + " " + r.get("title", "")).lower().replace(" ", "")
    url = next(r["url"] for r in meta["resources"] if r.get("url", "").lower().endswith(".parquet") and "stocketablissement" in u(r) and not any(x in u(r) for x in ("liens", "histori", "doublons")))
    telecharger(url, "/tmp/etab.parquet"); r2().download_file("openfirm-site", "_state/europe/fr/entreprises.parquet", "/tmp/fr.parquet"); c = duckdb.connect(); c.execute("SET memory_limit='10GB'")
    c.execute("""CREATE TABLE s AS SELECT DISTINCT ON (siren) CAST(siren AS VARCHAR) AS siren, codeCommuneEtablissement AS com, codePostalEtablissement AS cp, libelleCommuneEtablissement AS lib FROM '/tmp/etab.parquet'
                 WHERE lower(CAST(etablissementSiege AS VARCHAR)) IN ('true', '1') AND (substr(codeCommuneEtablissement, 1, 2) = '97' OR substr(codeCommuneEtablissement, 1, 3) IN ('984', '986', '988'))"""); os.remove("/tmp/etab.parquet")
    d = c.execute("SELECT f.*, s.com, s.cp, s.lib FROM '/tmp/fr.parquet' f JOIN s ON CAST(f.numero AS VARCHAR) = s.siren").df(); d["cc"] = d["com"].str[:3].map({**OUTREMER, "984": "tf", "986": "wf", "988": "nc"})
    d.loc[d["com"].isin(["97123"]), "cc"] = "bl"; d.loc[d["com"].isin(["97127"]), "cc"] = "mf"   # anciens codes de Saint-Barthélemy et Saint-Martin
    print(f"[outremer] {len(d)} sièges ; {d['cc'].value_counts(dropna=False).to_dict()}", flush=True)
    for cc, x in d[d["cc"].notna()].groupby("cc"):
        x = x.copy(); x["pays"] = cc; x["id"] = cc + ":" + x["numero"].astype(str); x["code_postal"] = x["cp"]; x["ville"] = x["lib"].str.title(); x["source"] = "INSEE, base Sirene (unités légales et établissements)"
        if cc == "nc":   # 23.12 : le répertoire local (RIDET, clé nc-ridet) est lu en entier
            continue
        if cc in ("tf", "wf"):   # 23.12 : ces territoires ont leur propre répertoire ; Sirene n'en a qu'une part
            if len(x) >= 10:
                ecrire(cc, avec_gleif(cc, x.reset_index(drop=True)), {"partiel": True, "note": "très partiel : entreprises du territoire inscrites aussi à l'INSEE (Sirene), et LEI ; répertoire local non lu"})
            continue
        ecrire(cc, x.reset_index(drop=True), {"note": "siège dans le territoire ; déjà compté dans fr", "inclus_dans": "fr"})


def belize():
    """23.12 : Belize Companies & Corporate Affairs Registry (obrs.bccar.bz, « Search for a Business Entity »), liste publique complète, sans compte ni captcha ; robots.txt permis.
    On feuillette la liste avec les boutons de la page, dans un navigateur, sous notre nom. Tout refus (403, 429) ou contrôle anti-robot arrête la récolte.
    CONSTAT 23.12 (1h30) : contrôle anti-robot Cloudflare dès la 2e page (403, « Just a moment ») : non contourné, NE PAS RELANCER."""
    U = "https://obrs.bccar.bz/bereg/searchbusinesspublic"; L = Lente("bz", ["pages"], 3.0); E = L.e; E.setdefault("page", 0); E.setdefault("total", 0); E.setdefault("map", [])
    if not permis(U) or not permis("https://obrs.bccar.bz/bereg/list/public/business.json"):
        L.stop("interdit par robots.txt")
    p, n, g = _chrome(); est = lambda r: r.url.split("?")[0].endswith("/list/public/business.json")
    def lire(r):
        if r.status != 200:
            L.stop(f"le site répond {r.status}, arrêt")
        o = r.json(); E["map"] = o.get("Map") or E["map"]; E["total"] = o.get("TotalRecordCount") or E["total"]; R = o.get("Records") or []
        for x in R:
            x = list(x.values()) if isinstance(x, dict) else x; E["vus"][str(x[0])] = x
        return len(R)
    try:
        with g.expect_response(est, timeout=60000) as r:
            g.goto(U, wait_until="domcontentloaded", timeout=60000)
        lire(r.value); g.wait_for_timeout(3000)
        js = "() => [...document.querySelectorAll('[class*=jtable-page],[class*=jtable-goto]')].map(e => e.tagName + '.' + e.className).filter((x, i, t) => t.indexOf(x) === i).slice(0, 20)"
        print(f"[bz] commandes : {g.evaluate(js)} ; colonnes {E['map']}", flush=True)
        with g.expect_response(est, timeout=60000) as r:
            g.locator(".jtable-page-size-change select").select_option("50")
        lire(r.value); g.wait_for_timeout(1500); k = 1
        if E["page"] > 1:   # reprise : la liste « Go to page » n'a pas toutes les pages, on prend la plus proche avant
            v = [int(o) for o in g.evaluate("() => [...document.querySelectorAll('.jtable-goto-page select option')].map(o => o.value)") if o.isdigit() and int(o) <= E["page"]]; k = max(v or [1])
            if k > 1:
                with g.expect_response(est, timeout=60000) as r:
                    g.locator(".jtable-goto-page select").select_option(str(k))
                lire(r.value)
        while L.tour():
            if k * 50 >= E["total"]:
                E["file"] = []; break
            L.attendre()
            with g.expect_response(est, timeout=90000) as r:
                g.locator(".jtable-page-number-next").first.click()
            m = lire(r.value); k += 1; E["page"] = k
            if k in (2, 10, 100) or k % 300 == 0:
                print(f"[bz] page {k} : {m} lignes ; {len(E['vus'])} entités sur {E['total']}", flush=True)
            if not m:
                E["file"] = []
    except RuntimeError:
        raise
    except Exception as e:
        L.stop(f"page {E['page']} : {type(e).__name__} {str(e)[:150]}")
    finally:
        n.close(); p.stop()
    d = pd.DataFrame(list(E["vus"].values())); m = [str(c) for c in E["map"]]; d.columns = m if len(m) == d.shape[1] else [f"c{i}" for i in range(d.shape[1])]
    print(f"[bz] {len(d)} entités sur {E['total']} ; colonnes {list(d.columns)} ; catégories {({c: d[c].astype(str).value_counts().head(12).to_dict() for c in d.columns if d[c].astype(str).nunique() < 40})}", flush=True)
    if len(d) < 0.97 * E["total"]:
        L.stop("récolte jugée incomplète")
    t = lambda *w: next((d[c] for c in d.columns if all(re.search(q, c, re.I) for q in w)), pd.Series([None] * len(d)))
    o = pd.DataFrame({"numero": t("reg", "n(o|um)").astype(str).str.strip(), "nom": t("name").astype(str).str.strip(), "forme_brute": t("type"), "st": t("status").astype(str), "date_debut": pd.to_datetime(t("date"), errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d")})
    a = o["st"].str.strip().str.upper(); o["statut"] = "autre"; o.loc[a.str.match(r"(?:ACTIVE|REGISTERED|GOOD STANDING|IN GOOD)"), "statut"] = "actif"; o.loc[a.str.contains("STRUCK|DISSOL|CANCEL|CEASED|TERMINAT|REMOVED|DEREG|INACTIVE"), "statut"] = "radie"
    if o["statut"].eq("actif").sum() < 1000 or o["nom"].isin(["None", ""]).mean() > 0.2 or o["numero"].duplicated().mean() > 0.05:
        L.stop("colonnes ou statuts non reconnus")
    o = o.drop_duplicates("numero"); o["pays"] = "bz"; o["id"] = "bz:" + o["numero"]; o["numero_registre"] = o["numero"]; o["source"] = "Belize Companies & Corporate Affairs Registry (obrs.bccar.bz)"; o["licence"] = "recherche publique, aucune licence écrite"
    ecrire("bz", avec_gleif("bz", o.reset_index(drop=True)), {"annonce": E["total"], "note": "adresse non fournie"}); L.fini()


def sondes117():   # 23.12 (2h) : Macao, bulletin officiel : avis mensuels du registre du commerce (robots.txt : tout permis). Rubriques et comptes seulement
    import html as H
    print(f"[mo] permis {permis('https://bo.dsaj.gov.mo/bo/ii/2024/11/conservrca_cn.asp')}", flush=True)
    for a in (2000, 2003, 2006, 2010, 2015, 2020, 2024, 2026):
        vu = 0
        for i in range(5, 16):
            time.sleep(1)
            try:
                with urllib.request.urlopen(urllib.request.Request(f"https://bo.dsaj.gov.mo/bo/ii/{a}/{i:02d}/conservrca_cn.asp", headers=UA), timeout=60) as r:
                    b = r.read(); ct = r.headers.get("Content-Type"); u = r.geturl()
            except Exception as e:
                print(f"[mo] {a}/{i:02d} {type(e).__name__} {str(e)[:60]}", flush=True); continue
            x = b.decode("utf-8", "replace") if b.count(b"\xef\xbf\xbd") == 0 and "\ufffd" not in b.decode("utf-8", "replace") else b.decode("big5", "replace")
            t = [re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", l))).strip() for l in re.split(r"(?i)<br ?/?>|</p>|</div>|</tr>|</td>|</h\d>", x)]; t = [l for l in t if l]
            tit = pd.Series([l[:150] for l in t if ":" not in l and "：" not in l and re.search(r"(?i)regist|dissolu|altera|encerr|cancel|transfer|fus[aã]o|liquid", l)]).value_counts()
            et = pd.Series([re.split(r"[:：]", l)[0][:60] for l in t if re.search(r"[:：]", l) and len(re.split(r"[:：]", l)[0]) < 60]).value_counts()
            print(f"[mo] {a}/{i:02d} : {len(b)} o, {ct}, {len(t)} lignes ; rubriques {tit.head(30).to_dict()} ; étiquettes {et[et > 4].head(30).to_dict()}", flush=True); vu += 1
            if vu == 1:
                break


def sondes118():   # 23.12 (2h30) : Macao, suite : mois publiés, PDF des années avant 2024, adresses de 2025 et 2026 (comptes seulement)
    import html as H
    B = "https://bo.dsaj.gov.mo"
    def lis(u):
        time.sleep(1)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                return r.read()
        except Exception as e:
            return f"{type(e).__name__} {str(e)[:60]}"
    for a, i in ((2026, 50), (2026, 46), (2026, 11), (2025, 11), (2025, 50), (2001, 8)):
        for u in (f"{B}/bo/ii/{a}/{i:02d}/bo{i:02d}_cn.asp",):
            x = lis(u)
            if isinstance(x, str):
                print(f"[mo] {a}/{i} index {x}", flush=True); continue
            x = x.decode("utf-8", "replace"); l = [(re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:50], h[:90]) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x)]
            print(f"[mo] {a}/{i} index : {len(l)} liens ; {[q for q in l if re.search(r'商業|登記|conserv|registo', q[0] + q[1], re.I)][:15]} ; exemples {l[12:22]}", flush=True)
    import subprocess, tempfile
    for a in (2025, 2024, 2023, 2022, 2021, 2020, 2015, 2010, 2005, 2001):
        pub = []
        for i in range(1, 54) if a in (2024, 2025) else range(1, 16):
            x = lis(f"{B}/bo/ii/{a}/{i:02d}/conservrca_cn.asp")
            if isinstance(x, str):
                continue
            x = x.decode("utf-8", "replace"); f = sorted(set(re.findall(r'(?i)href="([^"]+\.pdf)"', x))); pub.append((i, len(x), len(re.findall("登記編號", x)), f[:3]))
        print(f"[mo] {a} : numéros {pub}", flush=True)
        f = next((h for _, _, _, q in pub for h in q if "conserv" in h), None)
        if f:
            u = f if f.startswith("http") else (B + "/" + f.lstrip("/") if f.startswith("/") else f"{B}/bo/ii/{a}/{next(i for i, _, _, q in pub if f in q):02d}/{f}")
            b = lis(u)
            if isinstance(b, str):
                print(f"[mo] {a} pdf {u[-60:]} {b}", flush=True); continue
            p = tempfile.mktemp(".pdf"); open(p, "wb").write(b); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
            t = subprocess.run(["pdftotext", "-layout", p, "-"], capture_output=True).stdout.decode("utf-8", "replace"); q = [re.sub(r"\s+", " ", z).strip() for z in t.split("\n") if z.strip()]
            et = pd.Series([re.split(r"[:：]", z)[0][:40] for z in q if re.search(r"[:：]", z)]).value_counts()
            print(f"[mo] {a} pdf {len(b)} o, {t.count(chr(12))} pages, {len(t)} signes ; étiquettes {et.head(14).to_dict()} ; rubriques {[z[:110] for z in q if re.search(r'(?i)regist[oa] inicial|dissolu|encerramento|altera|constitui|matr[ií]cul', z)][:12]}", flush=True)


def sondes119():   # 23.12 (2h40) : Belize, une seule visite pour lire le motif du refus ; Oman, jeux de données ; autres portails (comptes seulement)
    U = "https://obrs.bccar.bz/bereg/searchbusinesspublic"
    try:
        p, n, g = _chrome(); est = lambda r: r.url.split("?")[0].endswith("/list/public/business.json")
        with g.expect_response(est, timeout=60000) as r:
            g.goto(U, wait_until="domcontentloaded", timeout=60000)
        print(f"[bz] 1re réponse {r.value.status}", flush=True); g.wait_for_timeout(8000)
        with g.expect_response(est, timeout=60000) as r:
            g.locator(".jtable-page-number-next").first.click()
        v = r.value; print(f"[bz] page suivante {v.status} ; en-têtes {({k: w[:80] for k, w in v.headers.items() if k in ('server', 'content-type', 'cf-ray', 'x-cache', 'via', 'www-authenticate')})} ; corps {re.sub(r'<[^>]+>|[ \n]+', ' ', v.text())[:500] if v.status != 200 else len(v.text())}", flush=True)
        n.close(); p.stop()
    except Exception as e:
        print(f"[bz] {type(e).__name__} {str(e)[:200]}", flush=True)
    R = {"om": ["https://opendata.gov.om/api/3/action/package_search?q=commercial&rows=50", "https://opendata.gov.om/data.json", "https://opendata.gov.om/api/explore/v2.1/catalog/datasets?limit=100"],
         "jo": ["https://opendata.gov.jo/api/3/action/package_search?q=companies&rows=50"], "by": ["https://egr.gov.by/api/v2/egr/getRegNumByState/1", "https://data.gov.by/robots.txt"],
         "me": ["https://data.gov.me/api/1/datasets/?q=privredn&page_size=20"], "tj": ["https://andoz.tj/robots.txt"], "ae": ["https://www.dubaipulse.gov.ae/robots.txt"], "do": ["https://dgii.gov.do/robots.txt"],
         "mv": ["https://business.egov.mv/robots.txt"], "kw": ["https://www.moci.gov.kw/robots.txt"], "bd": ["https://app.roc.gov.bd/robots.txt", "http://data.gov.bd/api/3/action/package_search?q=company&rows=20"],
         "bw": ["https://www.cipa.co.bw/robots.txt"], "ph": ["https://data.gov.ph/robots.txt"], "bm": ["https://www.gov.bm/robots.txt"], "bj": ["https://monentreprise.bj/robots.txt"], "dj": ["https://guichet-unique-djib.com/robots.txt"]}
    for cc, us in R.items():
        for u in us:
            try:
                if not u.endswith("robots.txt") and not permis(u):
                    print(f"[{cc}] {u[:80]} interdit par robots.txt", flush=True); continue
                time.sleep(1)
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=25) as r:
                    b = r.read(3_000_000).decode("utf-8", "replace"); s = r.status
                tt = re.findall(r'"title"\s*:\s*"([^"]{3,90})"', b)
                print(f"[{cc}] {u[:80]} {s}, {len(b)} signes ; {tt[:40] if tt else re.sub(r'\s+', ' ', b)[:300]}", flush=True)
            except Exception as e:
                print(f"[{cc}] {u[:80]} {type(e).__name__} {str(e)[:90]}", flush=True)


def sondes120():   # 23.12 (2h45) : Macao, trois questions : pages 1999-2005 en texte ? reconnaissance des PDF numérisés (temps, champs lus) ? plateforme mensuelle depuis 11.2024 (comptes seulement)
    import subprocess, html as H
    B = "https://bo.dsaj.gov.mo"
    def lis(u):
        time.sleep(1)
        with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
            return r.read()
    for a, i in ((2001, 2), (2001, 7), (2003, 8), (2004, 8)):
        try:
            x = lis(f"{B}/bo/ii/{a}/{i:02d}/conservrca_cn.asp").decode("big5hkscs", "replace"); l = re.findall(r'(?i)(?:href|src)="([^"]+)"', x)
            print(f"[mo] {a}/{i} : {[q for q in l if not re.search(r'(?i)[.](css|js|gif)|/cn/|online|reader|javascript', q)][:25]}", flush=True)
        except Exception as e:
            print(f"[mo] {a}/{i} {type(e).__name__} {str(e)[:80]}", flush=True)
    try:
        p, n, g = _chrome(); U = "https://eservice3.rn.dsaj.gov.mo/commercial/platform/monthly/list?lang=pt_PT"; vus = []
        g.on("response", lambda r: vus.append(f"{r.status} {r.url.split('?')[0][-70:]}") if "month-announcement" in r.url else None)
        r = g.goto(U, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(12000); t = g.inner_text("body")
        print(f"[mo] plateforme : {r.status} ; {len(t)} signes ; {len(re.findall(r'20[0-9]{2}/[0-9]{2}/[0-9]{2}', t))} listes ; {vus[:6]}", flush=True); n.close(); p.stop()
    except Exception as e:
        print(f"[mo] plateforme : {type(e).__name__} {str(e)[:150]}", flush=True)
    subprocess.run("sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils tesseract-ocr tesseract-ocr-chi-tra tesseract-ocr-por", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for u in ("2010/03/conservrca-3-2010.pdf", "2023/04/conservrca-4-2023.pdf"):
        try:
            open("/tmp/m.pdf", "wb").write(lis("https://images.bo.dsaj.gov.mo//bo/ii/" + u)); i = subprocess.run("pdfinfo /tmp/m.pdf | egrep 'Pages|Page size'; pdfimages -list -f 5 -l 5 /tmp/m.pdf | tail -2", shell=True, capture_output=True).stdout.decode()
            print(f"[mo] {u} : {re.sub(r'\s+', ' ', i)}", flush=True); subprocess.run("rm -f /tmp/pg*; pdftoppm -r 200 -gray -f 5 -l 6 /tmp/m.pdf /tmp/pg", shell=True)
            for la in ("por", "chi_tra+por"):
                for f in sorted(glob_pg())[:2]:
                    t0 = time.time(); t = subprocess.run(["tesseract", f, "-", "-l", la, "--psm", "4"], capture_output=True).stdout.decode("utf-8", "replace")
                    print(f"[mo]   {la} {f[-6:]} : {time.time() - t0:.0f} s, {len(t)} signes ; registo {len(re.findall(r'(?i)registo *[:：]?', t))}, n° (SO) {len(re.findall(r'[0-9]{3,6} *[(（] *S[O0]', t))}, português {len(re.findall(r'(?i)portugu', t))}, inglês {len(re.findall(r'(?i)ingl', t))}, sede {len(re.findall(r'(?i)sede', t))}, chinês {len(re.findall(r'(?i)chin[eê]s', t))}", flush=True)
        except Exception as e:
            print(f"[mo] {u} {type(e).__name__} {str(e)[:120]}", flush=True)


def glob_pg():
    import glob
    return glob.glob("/tmp/pg*")


MO_SECTIONS = [("radie", r"(?i)extin[cç]|encerramento|cessa[cç]|cancelament|消滅|關閉|結業|註銷"), ("autre", r"(?i)dissolu|解散"),   # dissoute, pas encore éteinte
               ("actif", r"(?i)registo inicial|首次登記|constitutiv|設立|cria[cç][aã]o|mudan[cç]a|altera[cç]|變更|fus[aã]o|合併|cis[aã]o|分立|transforma|transmiss|轉移|continua|nomea")]


def mo_fiches(lignes):
    """Macao, liste mensuelle du registre (texte du Boletim Oficial ou texte reconnu) -> fiches {num, type, zh, pt, en, ville, statut}. Le numéro est avant ou après le nom selon les années.
    Les adresses ne sont pas gardées : seulement Macau, Taipa ou Coloane. Une rubrique est une ligne courte, sans « : »."""
    out, r, sec, lab = [], {}, None, None
    def clore():
        nonlocal r, lab
        if r.get("num") and (r.get("zh") or r.get("pt") or r.get("en")):
            s = r.pop("sede", ""); r["ville"] = "Taipa" if re.search(r"(?i)氹仔|taipa", s) else ("Coloane" if re.search(r"(?i)路環|coloane", s) else ("Macau" if re.search(r"(?i)澳門|macau", s) else None))
            r["statut"], r["cree"] = sec or ("actif", False); r.pop("x", None); out.append(r)
        r, lab = {}, None
    for l in lignes:
        l = re.sub(r"\s+", " ", l).strip()
        if not l:
            continue
        n = re.search(r"([0-9][0-9 ]{0,6})\s*[(（\[{]\s*([SC5E])\s*[O0QM]\s*[)）\]}]?", l) if re.search(r"(?i)regist|登記編號|編號|n[º°o*]", l) else None
        if n:
            if r.get("num"):
                clore()
            r["num"], r["type"] = n.group(1).replace(" ", ""), {"S": "SO", "5": "SO", "C": "CO", "E": "EM"}[n.group(2)]; lab = None; continue
        if re.search(r"(?i)^\W*(商業名稱|商业名称|.{0,8}\bFirma\b)", l) and not re.search(r"[:：]\s*\S", l):
            if r.get("num") and (r.get("zh") or r.get("pt") or r.get("en")):
                clore()
            lab = None; continue
        m = re.match(r"(?i)^.{0,14}?(chin[eêéè&]s|portugu[eêéè&]s|ingl[eêéè&]s|domic[ií]lio|sede|capital|romaniza\S*)\s*[:：;.]?\s*(.*)$", l)
        if m:
            k = m.group(1).lower(); lab = "zh" if k[:2] == "ch" else "pt" if k[:2] == "po" else "en" if k[:2] == "in" else "sede" if k[:2] in ("do", "se") else "x"; r[lab] = m.group(2).strip(); continue
        s = next((a for a, w in MO_SECTIONS if re.search(w, l)), None)
        if s and len(l) < 130 and not re.search(r"[0-9]{3}", l):
            clore(); sec = (s, bool(re.search(r"(?i)inicial|constitutiv|cria[cç][aã]o|首次|設立", l))); continue
        if lab and lab != "x" and len(l) < 160 and not re.fullmatch(r"[\W0-9]*", l):   # suite d'une valeur sur la ligne suivante
            r[lab] = (r[lab] + " " + l).strip()
    clore(); return out


def macao_annee(a):
    """23.12 : Macao, listes mensuelles du registre du commerce publiées au Boletim Oficial (bo.dsaj.gov.mo, robots.txt : tout permis). Une année par tâche ; pages numérisées lues par
    reconnaissance de texte (Tesseract). Résultat gardé dans R2 (mo-avance, jamais public) ; macao() assemble ensuite."""
    import subprocess, html as H, glob, shutil; from concurrent.futures import ThreadPoolExecutor
    def lis(u, n=4):
        for e in range(n):
            time.sleep(1.2 if not e else 20 * e)
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180) as r:
                    return r.read()
            except urllib.error.HTTPError as x:
                if x.code in (403, 429):
                    raise RuntimeError(f"le site répond {x.code}, arrêt")
                if x.code == 404:
                    return None
            except Exception:
                pass
        raise RuntimeError(f"{u[-60:]} illisible")
    B = "https://bo.dsaj.gov.mo"
    if not permis(B + "/bo/ii/2024/11/conservrca_cn.asp"):
        raise RuntimeError("interdit par robots.txt")
    num = range(1, 54)   # numéros hebdomadaires de la 2e série ; la liste mensuelle est dans l'un d'eux (les autres répondent 404)
    ocr = False; rec = []; bilan = {}; textes = {}
    for i in num:
        b = lis(f"{B}/bo/ii/{a}/{i:02d}/conservrca_cn.asp")
        if b is None:
            continue
        x = b.decode("big5hkscs", "replace"); pdf = sorted(set(re.findall(r'(?i)href="([^"]+cons[^"/]+\.pdf)"', x))) or list(dict.fromkeys(re.findall(r'(?i)href="([^"]*image\d+\.gif)"', x))); L = []   # 1999-2004 : une image GIF par page
        if len(x) > 60000 or not pdf:
            L = [H.unescape(re.sub(r"<[^>]+>", "", l)) for l in re.split(r"(?i)<br ?/?>|</p>|</div>|</tr>|</td>|</h\d>", re.sub(r"(?is)<(script|style).*?</\1>", "", x))]
        for u in pdf if not L or len(x) < 60000 else []:
            if not ocr:
                subprocess.run("sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils tesseract-ocr tesseract-ocr-chi-tra tesseract-ocr-por", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, check=True); ocr = True
            d = lis(u if u.startswith("http") else f"{B}/{u.lstrip('/')}" if "/" in u else f"{B}/bo/ii/{a}/{i:02d}/{u}")
            if d is None:
                bilan[i] = "pdf absent"; continue
            shutil.rmtree("/tmp/mopg", ignore_errors=True); os.makedirs("/tmp/mopg"); open("/tmp/mo.pdf", "wb").write(d)
            if u.lower().endswith(".gif"):
                subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pillow"], check=True) if "PIL" not in sys.modules else None
                from PIL import Image
                g = Image.open("/tmp/mo.pdf").convert("L"); k = max(1, round(1650 / g.width))
                if u == pdf[0]:
                    print(f"[mo-{a}] n° {i} : images {g.size}, agrandies {k} fois", flush=True)
                g.resize((g.width * k, g.height * k), Image.LANCZOS).save("/tmp/mopg/p.png")
            else:
                subprocess.run(["pdftoppm", "-r", "200", "-gray", "/tmp/mo.pdf", "/tmp/mopg/p"], check=True)
            lire = lambda f: subprocess.run(["tesseract", f, "-", "-l", "chi_tra+por", "--psm", "4", "-c", "preserve_interword_spaces=0"], capture_output=True, env={**os.environ, "OMP_THREAD_LIMIT": "1"}).stdout.decode("utf-8", "replace")
            with ThreadPoolExecutor(os.cpu_count() or 4) as ex:
                for t in ex.map(lire, sorted(glob.glob("/tmp/mopg/*"))):
                    L += t.split("\n")
        textes[i] = L; f = mo_fiches(L); n = sum(bool(re.search(r"(?i)登記編號|n[º°] ?do ?regist", l)) for l in L); bilan[i] = (len(f), n)
        for r in f:
            r["date"] = f"{a}-{i:02d}"; r["ocr"] = bool(pdf)
        rec += f
        print(f"[mo-{a}] n° {i} : {len(pdf)} pdf, {len(L)} lignes, {n} numéros vus, {len(f)} fiches {pd.Series([r['type'] + ' ' + r['statut'] for r in f]).value_counts().to_dict()}", flush=True)
    r2().put_object(Bucket="openfirm-site", Key=f"_state/europe/mo-avance/{a}.json", Body=json.dumps(rec, ensure_ascii=False).encode())
    import gzip; r2().put_object(Bucket="openfirm-site", Key=f"_state/europe/mo-avance/texte-{a}.json.gz", Body=gzip.compress(json.dumps(textes, ensure_ascii=False).encode()))   # pour relire sans refaire la reconnaissance
    print(f"[mo-{a}] {len(bilan)} listes mensuelles ; {len(rec)} fiches, {len({(r['num'], r['type']) for r in rec})} numéros différents ; ville {sum(bool(r['ville']) for r in rec)} ; nom latin {sum(bool(r.get('pt') or r.get('en')) for r in rec)}", flush=True)


def sondes121():   # 23.12 (2h50) : Macao, titres des rubriques (comptes et titres seulement)
    import html as H
    for a, i in ((2024, 1), (2024, 6), (2024, 41)):
        x = urllib.request.urlopen(urllib.request.Request(f"https://bo.dsaj.gov.mo/bo/ii/{a}/{i:02d}/conservrca_cn.asp", headers=UA), timeout=90).read().decode("big5hkscs", "replace"); n = 0
        for l in re.split(r"(?i)<br ?/?>|</p>|</div>|</tr>|</td>|</h\d>", x):
            l = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", "", l))).strip()
            n += bool(re.search("登記編號", l))
            if re.search(r"[\u4e00-\u9fff]", l) and re.search(r"[a-zç]{4}", l) and not re.search(r"[:：0-9]", l) and not re.search(r"Firma$", l) and len(l) < 140:
                print(f"[mo] {a}/{i} après {n} numéros : {l}", flush=True)
        time.sleep(1.5)


def macao():
    """23.12 : Macao, assemblage des listes mensuelles lues par macao_annee (mo-avance/<année>.json) : état de chaque numéro d'inscription d'après son dernier avis.
    Garde-fous contre les erreurs de reconnaissance : numéro d'une nouvelle inscription éloigné des autres du même mois = écarté ; avis dont le nom ne ressemble pas au nom connu de ce numéro = ignoré."""
    import difflib
    E, ans = [], []
    for a in range(1999, 2025):
        x = r2_json(f"mo-avance/{a}.json")
        if x:
            E += x; ans.append(a)
    if len(ans) < 18:
        raise RuntimeError(f"mo : {len(ans)} années lues seulement ({ans})")
    from collections import defaultdict
    par = defaultdict(list); bil = defaultdict(int)
    for r in E:
        r["n"] = int(r["num"]); par[(r["date"], r["type"], bool(r.get("cree")))].append(r)
    ok = []
    for (d, ty, cree), v in sorted(par.items(), key=lambda k: (k[0][0], not k[0][2])):
        if cree and len(v) >= 8:
            med = sorted(r["n"] for r in v)[len(v) // 2]; w = [r for r in v if abs(r["n"] - med) < 4000]; bil["numéro improbable"] += len(v) - len(w); v = w
        ok += v
    norme = lambda s: re.sub(r"\W+", "", str(s or "")).upper()
    pareil = lambda a, b: any(norme(a.get(c)) and norme(b.get(c)) and difflib.SequenceMatcher(None, norme(a[c]), norme(b[c])).ratio() >= 0.6 for c in ("zh", "pt", "en"))
    S = {}; plus = defaultdict(int)
    for r in ok:
        if r.get("cree"):
            plus[r["type"]] = max(plus[r["type"]], r["n"]) if abs(r["n"] - plus[r["type"]]) < 8000 or not plus[r["type"]] else plus[r["type"]]
    for r in ok:
        k = (r["type"], r["n"]); s = S.get(k)
        if s is None:
            if r["n"] > plus[r["type"]] + 500 or r["n"] == 0:
                bil["numéro au-delà du dernier"] += 1; continue
            S[k] = {**r, "vu": 1}; continue
        if not pareil(r, s):
            if s["vu"] == 1 and s.get("ocr") and r.get("cree"):   # la création fait foi sur un avis isolé
                S[k] = {**r, "vu": 1}
            bil["nom différent, avis ignoré"] += 1; continue
        s["vu"] += 1; s["statut"] = r["statut"] if s["statut"] != "radie" else "radie"; s["ville"] = r["ville"] or s["ville"]; s["cree"] = s.get("cree") or r.get("cree")
        for c in ("zh", "pt", "en"):
            if r.get(c) and (s.get("ocr") or not r.get("ocr")):
                s[c] = r[c]
        s["ocr"] = s.get("ocr") and r.get("ocr")
    d = pd.DataFrame(S.values()); print(f"[mo] {len(E)} avis, années {ans} ; {len(d)} inscriptions ; {dict(bil)} ; {d.groupby(['type', 'statut']).size().to_dict()} ; création lue {int(d['cree'].fillna(False).astype(bool).sum())}, texte reconnu seul {int(d['ocr'].fillna(False).astype(bool).sum())}", flush=True)
    for c in ("zh", "pt", "en"):
        d[c] = d[c].fillna("").str.strip(" .:;-") if c in d else ""
    o = pd.DataFrame({"numero_registre": d["n"].astype(str) + " (" + d["type"] + ")", "nom": d["pt"].where(d["pt"].str.len() > 2, d["en"].where(d["en"].str.len() > 2, d["zh"])), "statut": d["statut"], "ville": d["ville"], "individuelle": d["type"].eq("CO"),
                      "forme_brute": d["type"].map({"SO": "(société, forme non précisée)", "CO": "Empresário comercial, pessoa singular (自然人商業企業主)", "EM": "Empresa comercial (商業企業)"})})
    f = (d["zh"] + " " + d["pt"] + " " + d["en"]); so = d["type"].eq("SO")
    for lib, w in (("Sociedade anónima (股份有限公司)", r"(?i)股份有限公司|\bS\.? ?A\.?$|\bS\.A\."), ("Sociedade unipessoal por quotas (一人有限公司)", r"(?i)一人有限公司|unipessoal|sociedade unipessoal"), ("Sociedade por quotas (有限公司)", r"(?i)有限公司|limitada|\blda\b|limited|\bltd\b")):
        m = so & f.str.contains(w, regex=True) & o["forme_brute"].eq("(société, forme non précisée)"); o.loc[m, "forme_brute"] = lib
    o["numero"] = d["type"] + "-" + d["n"].astype(str); o["pays"] = "mo"; o["id"] = "mo:" + o["numero"]; o["licence"] = "publication officielle, aucune licence écrite"
    o["source"] = f"Boletim Oficial da RAEM, listes mensuelles du registo comercial ({min(ans)} à {max(ans)})"
    o = o[o["nom"].str.len() > 1].reset_index(drop=True)
    o.loc[o["statut"].eq("actif"), "statut"] = "autre"   # dernière liste d'octobre 2024, plus de 13 mois : situation actuelle non connue
    ecrire("mo", avec_gleif("mo", o), {"annees": ans, "note": f"situation actuelle non connue ; listes mensuelles jusqu'à {max(ans)} ; après octobre 2024 plateforme fermée aux robots ; années numérisées lues par reconnaissance de texte", "partiel": True})


def sondes122():   # 23.12 (2h55) : Palestine, Arabie saoudite, Émirats, Jordanie : pages officielles de données ouvertes (liens de fichiers seulement)
    import html as H
    def page(cc, u, motif=r"(?i)csv|xls|zip|json|dataset|download|compan|commercial|شركات|تجاري", n=40):
        try:
            r0 = u.split("/")[0] + "//" + u.split("/")[2] + "/robots.txt"
            if not permis(u):
                print(f"[{cc}] {u[:90]} : interdit par robots.txt ou illisible", flush=True); return ""
            time.sleep(1.5)
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=40) as r:
                b = r.read(4_000_000).decode("utf-8", "replace"); s = r.status
            l = [(re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:60], h[:130]) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b)]; l = list(dict.fromkeys(q for q in l if re.search(motif, q[0] + q[1])))
            print(f"[{cc}] {u[:90]} {s}, {len(b)} signes, {len(l)} liens utiles : {l[:n]}", flush=True); return b
        except Exception as e:
            print(f"[{cc}] {u[:90]} {type(e).__name__} {str(e)[:90]}", flush=True); return ""
    page("ps", "https://www.opendata.ps/ar/organization/mne"); page("ps", "https://www.opendata.ps/ar/dataset?tags=companies"); page("ps", "http://www.opendata.ps/")
    page("sa", "https://mc.gov.sa/en/OpenData/Pages/default.aspx"); page("ae", "https://www.moet.gov.ae/en/open-data"); page("ae", "https://www.moet.gov.ae/en/moec-opendata?delta=40", n=60)
    page("jo", "https://opendata.gov.jo/en/dataset/commercial-registry-654-2020"); page("jo", "https://www.opendata.gov.jo/dataset/MIGRATED-658-2020")


def sondes123():   # 23.12 (3h) : Maurice (liste TVA de la MRA), Dubaï et Abu Dhabi (licences, portails ouverts) : comptes seulement
    import subprocess
    def lis(cc, u, n=60_000_000):
        if not permis(u):
            print(f"[{cc}] {u[:100]} : interdit par robots.txt ou illisible", flush=True); return None
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                b = r.read(n); print(f"[{cc}] {u[:100]} : {r.status}, {len(b)} o, {r.headers.get('Content-Type')}, modifié {r.headers.get('Last-Modified')}", flush=True); return b
        except Exception as e:
            print(f"[{cc}] {u[:100]} : {type(e).__name__} {str(e)[:90]}", flush=True); return None
    b = lis("mu", "https://www.mra.mu/download/ListofVATRegPersons.pdf")
    if b and b[:4] == b"%PDF":
        open("/tmp/mu.pdf", "wb").write(b); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
        t = subprocess.run(["pdftotext", "-layout", "/tmp/mu.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); L = [l for l in t.split("\n") if l.strip()]
        print(f"[mu] {t.count(chr(12))} pages, {len(L)} lignes ; numéros de TVA {len(set(re.findall(r'(?m)^\s*(\d{7,8})\b', t)))} ; BRN société C {len(set(re.findall(r'\bC\d{6,9}\b', t)))}, particulier I {len(set(re.findall(r'\bI\d{6,9}\b', t)))}, autres {pd.Series(re.findall(r'\b([A-Z])\d{6,9}\b', t)).value_counts().to_dict()} ; en-tête {[re.sub(r'\s+', ' ', l)[:160] for l in L[:6] if not re.search(r'\d{7}', l)]}", flush=True)
    for u in ("https://www.mra.mu/", "https://www.mra.mu/index.php/taxes-duties/vat"):
        x = lis("mu", u, 3_000_000)
        if x:
            print(f"[mu]   {[h[:120] for h in re.findall(r'href=\"([^\"]+)\"', x.decode('utf-8', 'replace')) if re.search(r'(?i)list|regist.*(pdf|xls)|vat', h)][:25]}", flush=True)
    for u in ("https://data.bayanat.ae/en_GB/dataset?organization=dubaipulse&groups=business-registration", "https://data.bayanat.ae/en_GB/dataset?res_format=CSV&q=license", "https://addata.gov.ae/dataset/commercial-licenses-emirate-abu-dhabi-2021", "https://data.dubai/robots.txt"):
        x = lis("ae", u, 3_000_000)
        if x:
            x = x.decode("utf-8", "replace"); print(f"[ae]   {list(dict.fromkeys(h[:110] for h in re.findall(r'href=\"([^\"]+)\"', x) if re.search(r'(?i)dataset/|csv|download|resource', h)))[:30]}", flush=True)


def maurice():
    """23.12 : Maurice, liste officielle des assujettis à la TVA (Mauritius Revenue Authority, PDF trimestriel, avec le numéro BRN du registre des entreprises). PARTIEL : le registre lui-même (CBRD) a un captcha et un
    robots.txt qui interdit tout. Sociétés et organismes seulement ; les particuliers (BRN en « I ») ne sont pas gardés."""
    import subprocess
    U = "https://www.mra.mu/download/ListofVATRegPersons.pdf"
    if not permis(U):
        raise RuntimeError("mu : interdit par robots.txt")
    telecharger(U, "/tmp/mu.pdf"); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    t = subprocess.run(["pdftotext", "-layout", "/tmp/mu.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")
    etat = re.search(r"as at\s+(\d{2}\.\d{2}\.\d{4})", t); L = []; col = None; rate = 0
    for l in t.replace("\f", "\n").split("\n"):
        if re.search(r"Trade Name", l):
            col = None
        m = re.match(r"^\s*(?:VAT)?(\d{7,8})\s+([A-Z]\d{6,9}[A-Z]?)\s+(\S.*)$", l)
        if m:
            p = re.split(r"\s{2,}", m.group(3).strip()); L.append([m.group(1), m.group(2), p[0], p[1] if len(p) > 1 else ""]); continue
        if re.match(r"^\s*(?:VAT)?\d{7,8}\b", l):
            rate += 1
        elif l.strip() and L and not re.search(r"(?i)page|registration|registered|number|trade name", l) and len(l) - len(l.lstrip()) < 70:   # nom coupé sur deux lignes
            L[-1][2] += " " + re.split(r"\s{2,}", l.strip())[0]
    d = pd.DataFrame(L, columns=["tva", "brn", "nom", "enseigne"]).drop_duplicates("brn")
    print(f"[mu] état {etat.group(1) if etat else None} ; {len(d)} numéros BRN, {rate} lignes sans BRN ; types {d['brn'].str[0].value_counts().to_dict()} ; longueur des noms {d['nom'].str.len().describe().round(1).to_dict()} ; avec enseigne {int(d['enseigne'].ne('').sum())}", flush=True)
    d = d[~d["brn"].str.startswith("I")]; F = {"C": "Company", "F": "Foundation / Association", "P": "Partnership (Société)"}
    if len(d) < 25000 or rate > 2000 or not etat:
        raise RuntimeError("mu : liste jugée incomplète")
    o = pd.DataFrame({"numero": d["brn"], "numero_registre": d["brn"], "nom": d["nom"], "forme_brute": d["brn"].str[0].map(F).fillna("(société, forme non précisée)"), "statut": "actif", "individuelle": False, "pays": "mu"})
    o["id"] = "mu:" + o["numero"]; o["source"] = f"Mauritius Revenue Authority, List of VAT Registered Persons au {etat.group(1)}"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("mu", avec_gleif("mu", o.reset_index(drop=True)), {"etat": etat.group(1), "partiel": True, "note": "assujettis à la TVA seulement ; actif veut dire inscrit à la TVA ; adresse non fournie"})


def sondes124():   # 23.12 (3h10) : Togo, répertoire officiel des contribuables actifs (OTR) ; structure et comptes seulement
    import html as H
    def lis(u):
        if not permis(u):
            print(f"[tg] {u[:120]} : interdit par robots.txt ou illisible", flush=True); return ""
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60) as r:
                b = r.read(20_000_000); print(f"[tg] {u[:120]} : {r.status}, {len(b)} o, {r.headers.get('Content-Type')}", flush=True); return b.decode("utf-8", "replace")
        except Exception as e:
            print(f"[tg] {u[:120]} : {type(e).__name__} {str(e)[:90]}", flush=True); return ""
    x = lis("https://www.otr.tg/repertoire/index.php/contribuables-actifs/au-31-mai-2026-partie-1-2.html")
    tr = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x); c = [[re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in tr]
    masque = lambda s: re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", s))[:40]
    print(f"[tg] {len(tr)} lignes ; en-tête {c[:2] if c else []} ; exemples masqués {[[masque(q) for q in l] for l in c[2:6]]} ; tailles {pd.Series([len(l) for l in c]).value_counts().to_dict()}", flush=True)
    l = list(dict.fromkeys((re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:60], h[:120]) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(r"(?i)repertoire|contribuable|actif|pdf|xls|partie|page|start", h)))
    print(f"[tg] {len(l)} liens : {l[:45]}", flush=True); print(f"[tg] cadres {re.findall(r'(?i)<(?:iframe|embed|object)[^>]+(?:src|data)=.([^ >]+)', x)[:6]}", flush=True)


def sondes125():   # 23.12 (3h20) : Fidji (liste TVA de la FRCS), Togo (OTR), Niger (DGI) : liens de fichiers et comptes seulement
    import html as H
    def lis(cc, u, motif=None, n=40):
        if not permis(u):
            print(f"[{cc}] {u[:120]} : interdit par robots.txt ou illisible", flush=True); return ""
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45) as r:
                b = r.read(20_000_000); x = b.decode("utf-8", "replace")
            l = list(dict.fromkeys((re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:60], h[:140]) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if motif and re.search(motif, h + t)))
            print(f"[{cc}] {u[:120]} : {r.status}, {len(b)} o, {r.headers.get('Content-Type')} ; {len(l)} liens {l[:n]}", flush=True); return x
        except Exception as e:
            print(f"[{cc}] {u[:120]} : {type(e).__name__} {str(e)[:90]}", flush=True); return ""
    M = r"(?i)vat.?regist|registered.?(tax|vat|person)|taxpayer|active|\.xls|liste|contribuable|repertoire|list-of"
    for u in ("https://frcs.org.fj/", "https://www.frcs.org.fj/?s=vat+registered+taxpayers", "https://frcs.org.fj/?s=active+vat", "https://www.frcs.org.fj/our-services/taxation/vat/"):
        lis("fj", u, M)
    for u in ("https://www.otr.tg/repertoire/", "https://www.otr.tg/repertoire/index.php/contribuables-actifs.html", "https://www.otr.tg/repertoire/index.php/contribuables-actifs", "https://www.otr.tg/index.php/fr/"):
        lis("tg", u, M + "|actif|partie")
    for u in ("https://www.impots.gouv.ne/", "https://impots.gouv.ne/", "https://www.dgi.gouv.ne/"):
        lis("ne", u, M + "|actif")


def _pdf_texte(b):
    import subprocess
    open("/tmp/x.pdf", "wb").write(b); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    return subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def sondes126():   # 23.12 (3h30) : listes fiscales officielles : Fidji (FRCS), Tonga (MORC), Sri Lanka (IRD) ; structure masquée et comptes
    masque = lambda s: re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", s))[:170]
    for cc, u in (("fj", "https://frcs.org.fj/files/2026/05/VAT-Registered-Taxpayers-March-2026.pdf"), ("to", "https://www.revenue.gov.to/sites/default/files/inline-files/existing%20CT%20Registered%20Companies_0.pdf"),
                  ("to", "https://www.revenue.gov.to/sites/default/files/inline-files/Registration%20Listing%20by%20Tax%20Type.pdf"), ("lk", "https://www.ird.gov.lk/en/Type%20of%20Taxes/SVAT_Downloads/SVAT_RIS_20240101.pdf")):
        if not permis(u):
            print(f"[{cc}] {u[-70:]} : interdit par robots.txt ou illisible", flush=True); continue
        time.sleep(1.5)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
                b = r.read(); lm = r.headers.get("Last-Modified")
            t = _pdf_texte(b); L = [l for l in t.split("\n") if l.strip()]
            print(f"[{cc}] {u[-70:]} : {len(b)} o, modifié {lm}, {t.count(chr(12))} pages, {len(L)} lignes ; commencent par un numéro {sum(bool(re.match(r'\s*[0-9-]{5,}', l)) for l in L)} ; ltd {len(re.findall(r'(?i)\b(?:ltd|limited|pte|pvt)\b', t))}", flush=True)
            for l in L[:3] + L[50:56]:
                print(f"[{cc}]    {masque(l) if re.search(r'[0-9]{4}', l) else l[:170]}", flush=True)
        except Exception as e:
            print(f"[{cc}] {u[-70:]} : {type(e).__name__} {str(e)[:100]}", flush=True)
    for cc, u in (("lk", "https://www.ird.gov.lk/"), ("lk", "https://www.ird.gov.lk/en/Type%20of%20Taxes/SitePages/VAT.aspx"), ("to", "https://www.revenue.gov.to/"), ("fj", "https://frcs.org.fj/?s=vat+registered+taxpayers")):
        try:
            if not permis(u):
                print(f"[{cc}] {u} : interdit par robots.txt ou illisible", flush=True); continue
            x = urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=45).read(4_000_000).decode("utf-8", "replace")
            print(f"[{cc}] {u} : {len(x)} ; {list(dict.fromkeys(h[:150] for h in re.findall(r'(?i)href=.([^\"\' >]+)', x) if re.search(r'(?i)regist|vat|taxpayer|list|xls', h)))[:30]}", flush=True)
        except Exception as e:
            print(f"[{cc}] {u} : {type(e).__name__} {str(e)[:100]}", flush=True)


def pdf_tables(u, chemin, chaine=False):
    """23.12 : lignes des tableaux d'un PDF officiel (pdfplumber : les noms coupés sur deux lignes restent dans leur case)."""
    import subprocess
    if not (permis_chaine(u) if chaine else permis(u)):
        raise RuntimeError(f"interdit par robots.txt : {u[-60:]}")
    if chaine:   # serveur qui n'envoie pas son certificat intermédiaire : vérifié avec celui publié par l'autorité
        open(chemin, "wb").write(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=180, context=contexte_chaine(urllib.parse.urlsplit(u).hostname)).read())
    else:
        telecharger(u, chemin)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    L = []; tete = ""
    with pdfplumber.open(chemin) as p:
        n = len(p.pages); tete = (p.pages[0].extract_text() or "")[:600]
        for g in p.pages:
            for t in g.extract_tables():
                L += [[re.sub(r"\s+", " ", str(c or "")).strip() for c in l] for l in t]
            g.close()
    print(f"[pdf] {u[-60:]} : {n} pages, {len(L)} lignes de tableau", flush=True)
    return L, tete


def fidji(reg=None):   # reg : lignes du registre qui viennent d'être lues (fj-roc) ; sinon celles de la base sont gardées
    """23.12 : Fidji, liste officielle des assujettis à la TVA (Fiji Revenue & Customs Service, PDF). Complète le registre des sociétés (clé fj-roc), où manquent des sociétés en activité (24.12 : 37 des 44 sociétés à LEI actif en sont absentes).
    Les particuliers ne sont pas gardés (numéro fiscal en 01 ou 02)."""
    p = urllib.request.urlopen(urllib.request.Request("https://frcs.org.fj/?s=vat+registered+taxpayers", headers=UA), timeout=60).read().decode("utf-8", "replace")
    U = next(iter(re.findall(r'href="(https://(?:www\.)?frcs\.org\.fj/files/20\d\d/\d\d/VAT-Registered-Taxpayers-[^"]+\.pdf)"', p)), "https://frcs.org.fj/files/2026/05/VAT-Registered-Taxpayers-March-2026.pdf")
    L, tete = pdf_tables(U, "/tmp/fj.pdf"); etat = re.search(r"as at\s+(.{6,24}?20\d\d)", tete)
    print(f"[fj] formes de ligne {pd.Series([tuple(re.sub(r'[0-9]', '9', re.sub(r'[^\W\d_]+', 'x', c))[:14] for c in l) for l in L]).value_counts().head(4).to_dict()}", flush=True); R = []
    for l in L:   # une seule case par ligne : « début du nom, numéro, date, fin du nom »
        t = " ".join(c for c in l if c); m = re.search(r"\b(\d{8,11})\b", t); q = re.search(r"\b(\d\d/\d\d/\d{4})\b", t)
        if m:
            n = t.replace(m.group(1), " ", 1)
            R.append((m.group(1), re.sub(r"\s+", " ", n.replace(q.group(1), " ", 1) if q else n).strip(), q.group(1) if q else None))
    d = pd.DataFrame(R, columns=["tin", "nom", "date"]).drop_duplicates("tin")
    print(f"[fj] {U[-50:]} ; état {etat.group(1) if etat else None} ; {len(d)} numéros ; débuts {d['tin'].str[:2].value_counts().to_dict()} ; avec forme de société {d['nom'].str.contains(r'(?i)limited|\bltd\b|\bpte\b|company|\binc\b').groupby(d['tin'].str[:2]).sum().to_dict()}", flush=True)
    soc = d["nom"].str.contains(r"(?i)\b(?:limited|ltd|pte|inc|llc|company|corporation)\b"); d = d[soc | ~d["tin"].str[:2].isin(["01", "02", "11", "12"])]; soc = soc.reindex(d.index)
    if len(d) < 8000 or not etat:
        raise RuntimeError(f"fj : {len(d)} sociétés, liste jugée incomplète")
    o = pd.DataFrame({"numero": d["tin"], "numero_registre": "TIN " + d["tin"], "nom": d["nom"].str.rstrip(" ."), "statut": "actif", "individuelle": False, "pays": "fj"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[soc, "forme_brute"] = "Limited company"; o.loc[d["nom"].str.contains(r"(?i)\b(?:pte|private)\b"), "forme_brute"] = "Private company limited (Pte Ltd)"
    o["id"] = "fj:TIN" + o["numero"]; o["source"] = f"Fiji Revenue & Customs Service, VAT Registered Taxpayers ({etat.group(1)})"; o["licence"] = "publication officielle, aucune licence écrite"
    if reg is None:
        r2().download_file("openfirm-site", "_state/europe/fj/entreprises.parquet", "/tmp/fj-base.parquet"); a = pd.read_parquet("/tmp/fj-base.parquet"); reg = a[a["source"].fillna("").str.contains("Registrar")].drop(columns=["lei"])
    cle = lambda x: x.fillna("").str.upper().str.replace(r"\b(?:PTE|PRIVATE|LTD|LIMITED)\b|[^A-Z0-9]", "", regex=True); kr, ko = cle(reg["nom"]), cle(o["nom"]); vivant = set(kr[reg["statut"].eq("actif")]) - {""}
    double = ko.isin(set(kr[reg["statut"].eq("actif")]) - {""}); reg = reg.copy(); flou = reg["statut"].eq("radie") & kr.isin(set(ko) - {""}) & ~kr.isin(vivant)
    reg.loc[flou, "statut"] = "autre"   # radiée au registre mais assujettie à la TVA sous le même nom : situation incertaine
    print(f"[fj] registre {len(reg)} lignes ; TVA {len(o)}, dont {int(double.sum())} déjà actives au registre sous le même nom et {int(ko.isin(set(kr) - {''}).sum())} de même nom en tout ; {int(flou.sum())} radiées remises en « autre »", flush=True)
    o = pd.concat([reg, o[~double]], ignore_index=True)
    ecrire("fj", avec_gleif("fj", o), {"etat": etat.group(1), "partiel": True, "note": "registre public des sociétés et noms commerciaux, où manquent des sociétés en activité, complété par la liste des assujettis à la TVA (actif y veut dire inscrit à la TVA) ; adresse non fournie"})


def tonga():
    """23.12 : Tonga, liste officielle des inscrits à la taxe à la consommation (Ministry of Revenue & Customs, PDF). PARTIEL : le registre (businessregistries.gov.to) a un captcha.
    Le PDF contient des particuliers avec leur date de naissance : ils sont écartés dès la lecture, rien n'en est gardé."""
    B = "https://www.revenue.gov.to/sites/default/files/inline-files/"
    L, _ = pdf_tables(B + "existing%20CT%20Registered%20Companies_0.pdf", "/tmp/to1.pdf", True); R = []
    for l in L:
        i = next((k for k, c in enumerate(l) if re.fullmatch(r"\d{6,8}", c)), None)
        if i is not None and len(l) >= i + 7 and re.search(r"(?i)^non", l[i + 4]) and not re.search(r"(?i)sole trader", l[i + 5]):
            R.append((l[i], l[i + 1], l[i + 2], l[i + 3], l[i + 5], l[i + 6]))
    d = pd.DataFrame(R, columns=["tin", "nom", "ile", "village", "forme", "date"]).drop_duplicates("tin"); nb = sum(any(re.fullmatch(r"\d{6,8}", c) for c in l) for l in L)
    try:   # 2e liste officielle : noms plus complets
        M, _ = pdf_tables(B + "Registration%20Listing%20by%20Tax%20Type.pdf", "/tmp/to2.pdf", True); N = {}
        for l in M:
            i = next((k for k, c in enumerate(l) if re.fullmatch(r"\d{6,8}", c)), None)
            if i is not None and len(l) > i + 1:
                N[l[i]] = l[i + 1]
        n2 = d["tin"].map(N); long = n2.fillna("").str.len() > d["nom"].str.len(); d.loc[long, "nom"] = n2[long]; print(f"[to] 2e liste : {len(N)} numéros, {int(long.sum())} noms complétés", flush=True)
    except Exception as e:
        print(f"[to] 2e liste non lue : {type(e).__name__} {str(e)[:100]}", flush=True)
    print(f"[to] {nb} lignes numérotées, {len(d)} sociétés et organismes ; formes {d['forme'].value_counts().to_dict()} ; îles {d['ile'].value_counts().head(8).to_dict()} ; dates {pd.to_datetime(d['date'], errors='coerce', dayfirst=True).max()}", flush=True)
    if nb < 600 or len(d) < 100:   # 23.12 : 821 inscrits, dont 131 sociétés et organismes seulement (le reste : indépendants, écartés)
        raise RuntimeError("to : liste jugée incomplète")
    o = pd.DataFrame({"numero": d["tin"], "numero_registre": "TIN " + d["tin"], "nom": d["nom"], "forme_brute": d["forme"].replace("", None), "statut": "actif", "ville": d["village"].str.replace("’", "'"), "individuelle": False, "pays": "to"})
    o["id"] = "to:" + o["numero"]; o["source"] = "Tonga, Ministry of Revenue & Customs, Consumption Tax Registration List"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("to", avec_gleif("to", o.reset_index(drop=True)), {"partiel": True, "note": "inscrits à la taxe à la consommation seulement ; actif veut dire inscrit à cette taxe"})


def _lignes_html(x):
    """23.12 : lignes des tableaux d'une page HTML, une liste de cases par ligne."""
    import html as H
    return [[re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x)]


def _page(u, essais=3, ctx=None):
    """23.12 : une page, essayée de nouveau sur une coupure ; arrêt net sur un refus (403, 429)."""
    for k in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90, context=ctx) as r:
                return r.read(60_000_000).decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 405, 429) or k == essais - 1:
                raise
        except Exception:
            if k == essais - 1:
                raise
        time.sleep(8 * (k + 1))


def gabon():
    """23.12 : Gabon, répertoire public des contribuables (Direction Générale des Impôts, dgi.ga/contribuables) : NIF, nom, ville, forme, registre de commerce, création, cessation.
    PARTIEL : contribuables immatriculés seulement. Dirigeants, téléphones et e-mails ne sont pas gardés ; les entreprises individuelles sont écartées."""
    B = "https://dgi.ga/contribuables/?recherche=&lignes=100&tri=0&ordre=asc&registre_page="
    if not permis(B + "2"):
        raise RuntimeError("ga : interdit par robots.txt")
    R = {}; total = None; i = 0; col = None; copie = None
    while total is None or i * 100 < total:
        i += 1; t0 = time.time(); x = _page(B + str(i)); L = _lignes_html(x)
        if total is None:
            total = int(re.sub(r"\D", "", re.search(r"sur\s*(?:<[^>]+>)?\s*([\d\s\u00a0\u202f]+)", re.sub(r"&nbsp;|&#8239;|&#160;", " ", x[x.lower().index("<table") - 3000:])).group(1)))
            col = [re.sub(r"\s*[↑↓↕].*", "", c) for c in next(l for l in L if len(l) > 12)]; copie = re.search(r"récupérée le ([^.<]{6,30}\d{4})", x); print(f"[ga] {total} contribuables annoncés ; colonnes {col}", flush=True)
        n = 0
        for l in L:
            if len(l) == len(col) and l[0].isdigit():
                R[l[0]] = [None if c in ("—", "-", "") else c for c in l[:14]]; n += 1
        if n == 0:
            raise RuntimeError(f"ga : page {i} vide")
        if i % 60 == 0:
            print(f"[ga] page {i} : {len(R)} numéros", flush=True)
        time.sleep(max(0, 1.1 - (time.time() - t0)))
    d = pd.DataFrame(list(R.values()), columns=col[:14]); print(f"[ga] {len(d)} numéros ; formes {d['Forme juridique'].fillna('(vide)').value_counts().head(25).to_dict()} ; avec cessation {int(d['Date de cessation'].notna().sum())}, mise en sommeil {int(d['Date de mise en sommeil'].notna().sum())}, registre {int(d['Registre de commerce'].notna().sum())}", flush=True)
    if len(d) < total * 0.98:
        raise RuntimeError(f"ga : {len(d)} sur {total}")
    ind = d["Forme juridique"].str.contains(r"(?i)individu|personne physique|affaire personnelle|particulier|profession lib", na=False); d = d[~ind & d["Raison sociale"].notna()]; J = lambda s: pd.to_datetime(s, format="%d/%m/%y", errors="coerce")
    def jour(s):
        v = J(s); v = v.where(~(v > pd.Timestamp.now()), v - pd.DateOffset(years=100)); return v.dt.strftime("%Y-%m-%d").where(v.notna(), None)
    o = pd.DataFrame({"numero": d["NIF"] + d["Clé"].fillna(""), "nom": d["Raison sociale"], "forme_brute": d["Forme juridique"], "ville": d["Ville"], "date_debut": jour(d["Date de création"]), "date_fin": jour(d["Date de cessation"]), "individuelle": False, "pays": "ga"})
    o["numero_registre"] = d["Registre de commerce"].fillna("NIF " + o["numero"]); o["statut"] = "actif"; o.loc[d["Date de mise en sommeil"].notna(), "statut"] = "autre"; o.loc[d["Date de cessation"].notna(), "statut"] = "radie"
    o["id"] = "ga:" + o["numero"]; c = copie.group(1) if copie else None; o["source"] = "Gabon, Direction Générale des Impôts, répertoire des contribuables" + (f" (copie du {c})" if c else ""); o["licence"] = "publication officielle, aucune licence écrite"
    print(f"[ga] {int(ind.sum())} entreprises individuelles écartées ; {len(o)} gardées ; statuts {o['statut'].value_counts().to_dict()} ; villes {o['ville'].value_counts().head(6).to_dict()}", flush=True)
    ecrire("ga", avec_gleif("ga", o.reset_index(drop=True)), {"etat": c, "partiel": True, "note": "contribuables immatriculés ; actif veut dire sans date de cessation ni de mise en sommeil"})


def mali():
    """23.12 : Mali, liste publique des contribuables au régime réel (Direction Générale des Impôts, dgi.gouv.ml/reel). PARTIEL : assujettis à la TVA. Un nom sans forme ni mot de société est tenu pour un particulier et écarté."""
    U = "https://www.dgi.gouv.ml/reel/"
    if not permis(U):
        raise RuntimeError("ml : interdit par robots.txt")
    x = _page(U); L = [l for l in _lignes_html(x) if len(l) >= 6 and re.fullmatch(r"\d{6,10}[A-Z]?", l[0])]; maj = re.search(r'(?i)article:modified_time" content="(\d{4}-\d\d-\d\d)', x) or re.search(r'dateModified":"(\d{4}-\d\d-\d\d)', x)
    d = pd.DataFrame([l[:6] for l in L], columns=["nif", "nom", "impot", "compte", "statut", "centre"]); print(f"[ml] page modifiée le {maj.group(1) if maj else None} ; {len(d)} lignes, {d['nif'].nunique()} numéros ; impôts {d['impot'].value_counts().head(5).to_dict()} ; statuts {d['statut'].value_counts().to_dict()} ; centres {d['centre'].value_counts().head(8).to_dict()}", flush=True)
    d = d.drop_duplicates("nif"); f = d["nom"].str.replace(".", "", regex=False).str.upper()
    F = [(r"\bSARL\s?U\b|\bSARLU\b|\bSURL\b", "SARL unipersonnelle"), (r"\bSARL\b", "SARL"), (r"\bSASU?\b", "SAS"), (r"\bSA\b", "SA"), (r"\bGIE\b", "GIE"), (r"\bSCI\b", "SCI"), (r"\bSNC\b", "SNC"), (r"\bCOOPERATIVE|\bCOOP\b|\bSCOOPS?\b", "Coopérative"), (r"\bASSOCIATION\b|\bONG\b", "Association")]; d["forme"] = None
    for r, n in F:
        d.loc[d["forme"].isna() & f.str.contains(r), "forme"] = n
    mot = f.str.contains(r"\b(?:SOCIETE|STE|COMPAGNIE|COMPANY|BANQUE|GROUPE?|AGENCE|OFFICE|CENTRE|CLINIQUE|HOTEL|CABINET|BUREAU|PROJET|MINISTERE|INSTITUT|ECOLE|LTD|LIMITED|INTERNATIONAL|CORPORATION|HOLDING|INDUSTRIES?|MINING|TRADING|SERVICES)\b") & ~d["nom"].str.contains(",")
    print(f"[ml] avec forme {d['forme'].value_counts().to_dict()} ; avec mot de société {int((mot & d['forme'].isna()).sum())} ; écartés {int((~mot & d['forme'].isna()).sum())}", flush=True); d = d[mot | d["forme"].notna()]
    if len(d) < 2500:
        raise RuntimeError(f"ml : {len(d)} sociétés, liste jugée incomplète")
    o = pd.DataFrame({"numero": d["nif"], "numero_registre": "NIF " + d["nif"], "nom": d["nom"], "forme_brute": d["forme"].fillna("(société, forme non précisée)"), "statut": "autre", "individuelle": False, "pays": "ml"}); j = maj.group(1) if maj else None
    if j and (pd.Timestamp.now() - pd.Timestamp(j)).days < 400:   # la liste dit « Actif », mais la page peut dater : au-delà de 13 mois, la situation actuelle n'est pas connue
        o["statut"] = d["statut"].str.lower().map(lambda s: "actif" if s == "actif" else "autre")
    o["id"] = "ml:" + o["numero"]; o["source"] = "Mali, Direction Générale des Impôts, contribuables au régime réel" + (f" (page du {j})" if j else ""); o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("ml", avec_gleif("ml", o.reset_index(drop=True)), {"etat": j, "partiel": True, "note": "contribuables au régime réel seulement, tous publiés comme actifs ; la page n'est plus mise à jour, situation actuelle non connue ; adresse non fournie"})


def srilanka():
    """23.12 : Sri Lanka, dernière liste officielle des sociétés inscrites au SVAT (Inland Revenue Department, PDF au 01.01.2024). TRÈS PARTIEL et ancien : statut laissé à « autre » ; le registre (eROC) ne s'interroge qu'avec un jeton interne."""
    import subprocess
    U = "https://www.ird.gov.lk/en/Type%20of%20Taxes/SVAT_Downloads/SVAT_RIS_20240101.pdf"
    if not permis(U):
        raise RuntimeError("lk : interdit par robots.txt")
    telecharger(U, "/tmp/lk.pdf"); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    t = subprocess.run(["pdftotext", "-layout", "/tmp/lk.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace"); R = []
    for l in t.replace("\f", "\n").split("\n"):
        m = re.match(r"^\s*(\d{9})\s+(\S.*?)\s{2,}(\d{3,6})\b", l) or re.match(r"^\s*(\d{9})\s+(\S.*)$", l)
        if m:
            R.append((m.group(1), re.sub(r"\s+", " ", m.group(2))))
    d = pd.DataFrame(R, columns=["tin", "nom"]).drop_duplicates("tin"); soc = d["nom"].str.contains(r"(?i)\b(?:ltd|limited|pte|pvt|plc|company|bank|authority|board|corporation|partnership|university|ministry|holdings?|lanka|group|industries|international)\b"); print(f"[lk] {len(R)} lignes, {len(d)} numéros, {int(soc.sum())} sociétés ou organismes", flush=True); d = d[soc]
    if len(d) < 3500:
        raise RuntimeError("lk : liste jugée incomplète")
    o = pd.DataFrame({"numero": d["tin"], "numero_registre": "TIN " + d["tin"], "nom": d["nom"], "statut": "autre", "individuelle": False, "pays": "lk"}); o["forme_brute"] = "(société, forme non précisée)"
    o.loc[o["nom"].str.contains(r"(?i)\bltd\b|limited"), "forme_brute"] = "Limited company"; o.loc[o["nom"].str.contains(r"(?i)\b(?:pvt|private|pte)\b"), "forme_brute"] = "Private limited company (Pvt Ltd)"; o.loc[o["nom"].str.contains(r"(?i)\bplc\b"), "forme_brute"] = "Public limited company (PLC)"
    o["id"] = "lk:" + o["numero"]; o["source"] = "Sri Lanka, Inland Revenue Department, SVAT Registered Identified Suppliers (01.01.2024)"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("lk", avec_gleif("lk", o.reset_index(drop=True)), {"etat": "2024-01-01", "partiel": True, "note": "sociétés inscrites au SVAT au 01.01.2024 ; situation actuelle non connue"})


def sondes127():   # 23.12 (3h50) : Tonga : pourquoi robots.txt est illisible ici ; Burundi (quitus fiscal de l'OBR), Angola (listes de contribuables) : structure masquée et comptes
    masque = lambda s: re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", s))[:170]
    try:
        with urllib.request.urlopen(urllib.request.Request("https://www.revenue.gov.to/robots.txt", headers=UA), timeout=60) as r:
            print(f"[to] robots {r.status} {len(r.read())} o", flush=True)
    except Exception as e:
        print(f"[to] robots : {type(e).__name__} {str(e)[:200]}", flush=True)
    u = "https://obr.bi/index.php/quitus-fiscal/2389-quitus-fiscal-20258-2026"; F = ["https://obr.bi/images/pdf/Quitus-fiscal-2024-2025.pdf"]
    try:
        if permis(u):
            x = _page(u); F = [urllib.parse.urljoin(u, h) for h in dict.fromkeys(re.findall(r'(?i)(?:href|src|data)="([^"]+\.(?:pdf|xlsx?))', x))] + F; print(f"[bi] {len(x)} car. ; {F[:12]}", flush=True)
        else:
            print("[bi] interdit par robots.txt ou illisible", flush=True)
    except Exception as e:
        print(f"[bi] {type(e).__name__} {str(e)[:150]}", flush=True)
    A = "https://www.ucm.minfin.gov.ao/cs/groups/public/documents/document/"
    for cc, f in [("bi", f) for f in F[:4]] + [("ao", A + "aw40/mzk2/~edisp/minfin4396502.pdf"), ("ao", A + "aw43/mzqx/~edisp/minfin7341613.pdf"), ("ao", A + "aw43/mzqx/~edisp/minfin7341612.pdf"), ("ao", A + "aw43/mty5/~edisp/minfin7169423.pdf")]:
        try:
            if not permis(f):
                print(f"[{cc}] {f[-60:]} : interdit par robots.txt ou illisible", flush=True); continue
            time.sleep(1.5)
            with urllib.request.urlopen(urllib.request.Request(f, headers=UA), timeout=90) as r:
                b = r.read(); lm = r.headers.get("Last-Modified")
            t = _pdf_texte(b); L = [l for l in t.split("\n") if l.strip()]
            print(f"[{cc}] {f[-60:]} : {len(b)} o, modifié {lm}, {t.count(chr(12))} pages, {len(L)} lignes ; avec un numéro long {sum(bool(re.search(r'[0-9]{9,}', l)) for l in L)} ; sociétés {len(re.findall(r'(?i)LDA|LIMITADA|SURL|SPRL|S[.]?A[.]?\b|SOCIETE', t))}", flush=True)
            for l in L[:4] + L[40:44]:
                print(f"[{cc}]    {masque(l) if re.search(r'[0-9]{4}', l) else l[:170]}", flush=True)
        except Exception as e:
            print(f"[{cc}] {f[-60:]} : {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes128():   # 23.12 (4h10) : Bénin (liste TVA de la DGI, serveur sans certificat intermédiaire), Thaïlande (portail national data.go.th, fichiers du DBD) : liens et comptes seulement
    U = "https://www.impots.finances.gouv.bj/la-dgi-publie-la-liste-des-entreprises-assujetties-a-la-tva/"
    try:
        if permis_chaine(U):
            c = contexte_chaine("www.impots.finances.gouv.bj")
            x = urllib.request.urlopen(urllib.request.Request(U, headers=UA), timeout=60, context=c).read(5_000_000).decode("utf-8", "replace")
            F = [urllib.parse.urljoin(U, h) for h in dict.fromkeys(re.findall(r'(?i)(?:href|src|data)="([^"]+\.(?:pdf|xlsx?|csv))', x))]; date = re.search(r'(?i)published_time" content="([^"]+)', x)
            print(f"[bj] {len(x)} car. ; publié {date.group(1) if date else None} ; {F[:10]}", flush=True)
            for f in F[:3]:
                time.sleep(2); b = urllib.request.urlopen(urllib.request.Request(f, headers=UA), timeout=120, context=c).read(60_000_000); print(f"[bj] {f[-60:]} : {len(b)} o, {b[:5]!r}", flush=True)
                if b[:4] == b"%PDF":
                    t = _pdf_texte(b); L = [l for l in t.split("\n") if l.strip()]; print(f"[bj] {t.count(chr(12))} pages, {len(L)} lignes, avec IFU {sum(bool(re.search(r'[0-9]{13}', l)) for l in L)}, sociétés {len(re.findall(r'(?i)SARL|S[.]?A[.]?\b|SOCIETE', t))} ; {[re.sub(r'[0-9]', '9', re.sub(r'[^\W\d_]', 'x', l))[:150] for l in L[10:14]]} ; en-tête {L[:4]}"[:1500], flush=True)
        else:
            print("[bj] interdit par robots.txt ou illisible", flush=True)
    except Exception as e:
        print(f"[bj] {type(e).__name__} {str(e)[:200]}", flush=True)
    for b in ("https://data.go.th", "https://opendata.data.go.th", "https://opendata.dbd.go.th", "https://gdcatalog.go.th"):
        u = b + "/api/3/action/package_search?rows=100&q=" + urllib.parse.quote("นิติบุคคล")
        try:
            if not permis(u):
                print(f"[th] {b} : /api/ interdit par robots.txt ou illisible", flush=True); continue
            j = json.loads(_page(u, 1))["result"]; R = [(p.get("name"), r.get("format"), r.get("url") or "", (r.get("last_modified") or r.get("created") or "")[:10]) for p in j["results"] for r in p.get("resources", [])]
            V = [r for r in R if re.search(r"(?i)csv|xls", str(r[1]) + r[2])]; print(f"[th] {b} : {j['count']} jeux, {len(V)} tableaux ; serveurs {pd.Series([urllib.parse.urlsplit(r[2]).netloc for r in V]).value_counts().head(6).to_dict()} ; années {pd.Series([r[3][:4] for r in V]).value_counts().to_dict()}", flush=True)
            for r in sorted(V, key=lambda r: r[3], reverse=True)[:12]:
                print(f"[th]    {r[3]} {r[0][:50]} {r[2][-90:]}", flush=True)
        except Exception as e:
            print(f"[th] {b} : {type(e).__name__} {str(e)[:150]}", flush=True)


def ouganda():
    """23.12 : Ouganda, liste officielle en cours des contribuables dispensés de retenue (Uganda Revenue Authority, semestrielle). TRÈS PARTIEL : le registre (URSB) a un captcha.
    La page montre un tableau paginé dans un cadre : lu dans un navigateur, une page à la fois."""
    U = "https://ura.go.ug/en/domestic-taxes/tax-exemption/withholding-tax-exemption-list/"
    if not permis(U):
        raise RuntimeError("ug : interdit par robots.txt")
    p, n, g = _chrome(); g.goto(U, wait_until="domcontentloaded", timeout=90000); g.wait_for_timeout(8000)
    f = next((f for f in g.frames if f.locator("text=/Total of [0-9]+ records/").count()), None)
    if not f or not permis(f.url):
        raise RuntimeError(f"ug : tableau introuvable ou interdit ({[urllib.parse.urlsplit(x.url).netloc for x in g.frames]})")
    t = f.locator("body").inner_text(); total = int(re.search(r"Total of (\d+) records", t).group(1)); per = re.search(r"Period (\S+) To (\S+)", t, re.I); R = {}; print(f"[ug] {urllib.parse.urlsplit(f.url).netloc} ; {total} lignes annoncées ; période {per.groups() if per else None}", flush=True)
    for i in range(total // 10 + 5):
        L = [[re.sub(r"\s+", " ", c).strip() for c in l] for l in f.evaluate("()=>[...document.querySelectorAll('tbody tr')].map(r=>[...r.cells].map(c=>c.innerText))")]; av = len(R)
        for l in L:
            if len(l) >= 7 and re.fullmatch(r"\d{10}", l[1]):
                R[l[1]] = l
        s = f.locator(".ui-paginator-next").first
        if "disabled" in (s.get_attribute("class") or "") or len(R) == av:
            break
        tete = L[0][1] if L and len(L[0]) > 1 else ""; s.click(); time.sleep(1.2)
        for _ in range(20):
            if f.evaluate("()=>{const r=[...document.querySelectorAll('tbody tr')].find(r=>r.cells.length>6);return r?r.cells[1].innerText.trim():''}") != tete:
                break
            g.wait_for_timeout(500)
    n.close(); p.stop(); d = pd.DataFrame([(l[1], l[2]) for l in R.values()], columns=["tin", "nom"]); soc = d["nom"].str.contains(r"(?i)\b(?:limited|ltd|smc|company|bank|plc|authority|university|school|association|foundation|hospital|church|trust|corporation|b\.?v|inc|llc|society|sacco|ngo|international|council|ministry|agency|cooperative|union|uganda|services|fund|board|institute|partners|associates|advocates)\b")
    print(f"[ug] {len(d)} numéros lus sur {total} ; {int(soc.sum())} sociétés ou organismes, {int((~soc).sum())} noms écartés (peut-être des particuliers)", flush=True)
    if len(d) < total * 0.95:
        raise RuntimeError("ug : lecture incomplète")
    d = d[soc]; o = pd.DataFrame({"numero": d["tin"], "numero_registre": "TIN " + d["tin"], "nom": d["nom"], "statut": "actif", "individuelle": False, "pays": "ug"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[d["nom"].str.contains(r"(?i)\b(?:limited|ltd)\b"), "forme_brute"] = "Limited company"; o.loc[d["nom"].str.contains(r"(?i)\bsmc\b"), "forme_brute"] = "Single member company (SMC)"; o.loc[d["nom"].str.contains(r"(?i)\bplc\b"), "forme_brute"] = "Public limited company (PLC)"
    o["id"] = "ug:" + o["numero"]; e = per.group(2) if per else None; o["source"] = f"Uganda Revenue Authority, Withholding Tax Exemption List (jusqu'au {e})"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("ug", avec_gleif("ug", o.reset_index(drop=True)), {"etat": e, "partiel": True, "note": "contribuables dispensés de retenue seulement ; actif veut dire inscrit sur la liste en cours"})


def sondes129():   # 23.12 (4h40) : registres de fournisseurs de l'État : Uruguay (RUPE, données ouvertes) ; Philippines (BIR, gros retenants) ; structure et comptes seulement
    D = "https://catalogodatos.gub.uy/dataset/cbe2defd-d214-4e5b-9b52-424f3688b2cf"
    try:
        print(f"[uy] robots : page {permis(D)}, fichiers {permis(D + '/resource/x/download/a.csv')}", flush=True); x = _page(D)
        F = list(dict.fromkeys(re.findall(r'href="([^"]+/download/[^"]+)"', x))); lic = re.search(r'(?is)license.{0,300}?>([^<]{8,80})</a>', x); print(f"[uy] {len(F)} fichiers ; {[f[-45:] for f in F]} ; licence {lic.group(1).strip() if lic else None}", flush=True)
        for f in ([f for f in F if re.search(r"rupe", f, re.I)] or ["https://catalogodatos.gub.uy/dataset/cbe2defd-d214-4e5b-9b52-424f3688b2cf/resource/d4d44089-2f41-46ef-a8ab-fa5c3e3589c1/download/rupe-agosto-2026.csv"])[:2]:
            time.sleep(1.5); telecharger(f, "/tmp/uy.csv"); b = open("/tmp/uy.csv", "rb").read(); t = b.decode("utf-8", "replace") if b.count(b"\xc3") else b.decode("latin-1"); s = max(";,|\t", key=t[:2000].count)
            d = pd.read_csv(io.StringIO(t), sep=s, dtype=str, on_bad_lines="skip"); print(f"[uy] {f[-45:]} : {len(b)} o, {len(d)} lignes ; colonnes { {c: (int(d[c].notna().sum()), int(d[c].nunique())) for c in d.columns} }", flush=True)
            for c in d.columns:
                if d[c].nunique() <= 40:
                    print(f"[uy]    {c} : {d[c].value_counts().head(20).to_dict()}", flush=True)
                else:
                    print(f"[uy]    {c} : formes {d[c].dropna().map(lambda v: re.sub('[0-9]', '9', re.sub(r'[^\\W\\d_]+', 'x', v))[:24]).value_counts().head(4).to_dict()}", flush=True)
    except Exception as e:
        print(f"[uy] {type(e).__name__} {str(e)[:200]}", flush=True)
    for u in ("https://www.bir.gov.ph/list-of-top-withholding-agents", "https://www.bir.gov.ph/top-withholding-agents", "https://www.bir.gov.ph/transparency-seal"):
        try:
            if permis(u):
                x = _page(u, 1); print(f"[ph] {u} : {len(x)} ; {list(dict.fromkeys(h[-90:] for h in re.findall(r'(https?:[^\"<> ]+?[.](?:pdf|xlsx?))', x) if re.search('(?i)twa|withhold|agent', h)))[:12]}", flush=True)
            else:
                print(f"[ph] {u} : interdit par robots.txt ou illisible", flush=True)
        except Exception as e:
            print(f"[ph] {u} : {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes130():   # 23.12 (4h50) : registres de fournisseurs de l'État : catalogue OCDS (Open Contracting), Zimbabwe (PRAZ), Malawi (PPDA), Salvador (COMPRASAL) ; structure et comptes seulement
    B = "https://data.open-contracting.org"; txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    try:
        u = B + "/en/search/"; print(f"[ocds] robots : liste {permis(u)}, fichiers {permis(B + '/en/publication/147/download?name=full.jsonl.gz')}, csv {permis(B + '/en/publication/147/download?name=full.csv.tar.gz')}", flush=True)
        ids = list(dict.fromkeys(re.findall(r"/en/publication/(\d+)", _page(u)))); print(f"[ocds] {len(ids)} publications", flush=True)
        for i in ids:
            time.sleep(1); x = _page(f"{B}/en/publication/{i}", 2); t = re.search(r"(?is)<title>(.*?)</title>", x); lic = re.search(r"(?is)licen[sc]e.{0,400}?<(?:a|dd|p|td)[^>]*>(.*?)</", x); dl = re.findall(r'download\?name=(full\.[a-z.]+)', x); par = re.search(r"(?is)Parties.{0,300}?([\d,]{3,})", x); fin = re.findall(r"20\d\d", txt(x)[:3000])
            print(f"[ocds] {i} | {txt(t.group(1))[:80] if t else None} | {txt(lic.group(1))[:60] if lic else None} | {sorted(set(dl))} | parties {par.group(1) if par else None} | {max(fin) if fin else None}", flush=True)
    except Exception as e:
        print(f"[ocds] {type(e).__name__} {str(e)[:200]}", flush=True)
    for cc, u in (("zw", "https://egp.praz.org.zw/cms-home-pages/reg-merchants?url=egp-Q21zSG9tZVBhZ2VzL3JlZ19tZXJjaGFudHM%3D&page=1&direction=SupplierRegDetail.id+DESC,SupplierRegDetail.approval_date+DESC"), ("zw", "https://egp.praz.org.zw/egp-Q21zSG9tZVBhZ2VzL3JlZ19tZXJjaGFudHM="), ("sv", "https://unac.gob.sv/comprasalweb/proveedores"), ("mw", "https://ppda.mw/storage/documents/resources/List%20of%20Registered%20Suppliers.pdf"), ("zw", "https://zilslib.co.zw/wp-content/uploads/2026/09/Government-Gazette-Vol.-66-Extraordinary-PRAZ-Approved-List-4.9.26.pdf")):
        try:
            if not permis(u):
                print(f"[{cc}] {u[:90]} : interdit par robots.txt ou illisible", flush=True); continue
            time.sleep(1.5)
            with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=90) as r:
                b = r.read(80_000_000); lm = r.headers.get("Last-Modified")
            if b[:4] == b"%PDF":
                t = _pdf_texte(b); L = [l for l in t.split("\n") if l.strip()]; print(f"[{cc}] {u[-60:]} : {len(b)} o, {lm}, {t.count(chr(12))} pages, {len(L)} lignes ; {L[:5]} ; {[re.sub('[0-9]', '9', re.sub(r'[^\\W\\d_]', 'x', l))[:140] for l in L[30:36]]}"[:1800], flush=True)
            else:
                x = b.decode("utf-8", "replace"); L = _lignes_html(x); print(f"[{cc}] {u[:80]} : {len(x)} car., {len(L)} lignes ; en-tête {L[:2]}"[:700] + f" ; {[[re.sub('[0-9]', '9', re.sub(r'[^\\W\\d_]', 'x', c))[:30] for c in l] for l in L[3:5]]} ; pages {sorted({int(q) for q in re.findall(r'page=([0-9]+)', x)})[-3:]} ; {re.findall(r'(?i)(?:showing|total|page)[^<]{0,60}[0-9]+[^<]{0,40}', x)[:4]}"[:900], flush=True)
        except Exception as e:
            print(f"[{cc}] {u[:90]} : {type(e).__name__} {str(e)[:150]}", flush=True)


def zimbabwe():
    """23.12 : Zimbabwe, registre public des fournisseurs de l'État (PRAZ, egp.praz.org.zw) : nom, catégorie, ville, date d'inscription. PARTIEL : le registre des sociétés n'a pas de recherche ouverte.
    Seulement les fournisseurs établis au Zimbabwe ; adresse non gardée."""
    import base64
    U = "https://egp.praz.org.zw/cms-home-pages/reg-merchants?url=egp-Q21zSG9tZVBhZ2VzL3JlZ19tZXJjaGFudHM%3D&page={}&direction=SupplierRegDetail.id+DESC%2CSupplierRegDetail.approval_date+DESC"
    if not permis_chaine(U.format(2)):
        raise RuntimeError("zw : interdit par robots.txt")
    ctx = contexte_chaine('egp.praz.org.zw'); R = {}; n = 1; i = 0; total = 0; vides = 0
    while i < n:
        i += 1; t0 = time.time(); x = _page(U.format(i), 3, ctx); m = re.search(r"of\s+([\d,]+),\s*showing.{0,80}?out of\s+([\d,]+)", re.sub(r"<[^>]+>", "", x), re.S)
        if m:
            n = int(m.group(1).replace(",", "")); total = int(m.group(2).replace(",", ""))
        elif i == 1:
            raise RuntimeError("zw : nombre de pages introuvable")
        k = 0
        for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x):
            c = _lignes_html("<tr>" + re.sub(r"(?s)<!--.*?-->", "", l) + "</tr>")[0]; v = re.search(r"/egp-([A-Za-z0-9+/=_-]{20,})", l); w = re.search(r"view_category/(\d+)", l)   # le lien est codé en base 64 ou en clair
            if len(c) >= 9 and (v or w):
                s = v.group(1) if v else ""; q = w.group(1) if w else base64.b64decode(s + "=" * (-len(s) % 4)).decode("latin-1").rsplit("/", 1)[-1]
                if q.isdigit():
                    R[q] = (c[0], c[2], c[3], c[4], c[5], c[6], c[8][:10]); k += 1
        vides = 0 if k else vides + 1
        if vides >= 3:
            raise RuntimeError(f"zw : pages vides à partir de {i - 2}")
        if i % 200 == 0:
            print(f"[zw] page {i} sur {n} : {len(R)} fournisseurs", flush=True)
        time.sleep(max(0, 1.1 - (time.time() - t0)))
    d = pd.DataFrame([(k, *v) for k, v in R.items()], columns=["num", "nom", "cat", "lieu", "etat", "province", "ville", "date"]); print(f"[zw] {len(d)} lus sur {total} ; catégories {d['cat'].value_counts().head(15).to_dict()} ; pays {d['etat'].value_counts().head(6).to_dict()}", flush=True)
    if len(d) < total * 0.97:
        raise RuntimeError(f"zw : {len(d)} sur {total}")
    d = d[d["etat"].eq("Zimbabwe") & ~d["cat"].str.contains(r"(?i)individual|consultant") & d["nom"].str.len().gt(2)]; d = d[d["cat"].ne("") | d["nom"].str.contains(SOCIETE)]; f = d["nom"]   # sans catégorie ni mot de société : peut-être un particulier
    o = pd.DataFrame({"numero": "PRAZ-" + d["num"], "numero_registre": None, "nom": f, "statut": "autre", "ville": d["ville"].str.title(), "individuelle": False, "pays": "zw"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[f.str.contains(r"(?i)\b(?:pvt|private|p/l|limited|ltd)\b"), "forme_brute"] = "Private limited company (Pvt Ltd)"; o.loc[f.str.contains(r"(?i)\bpbc\b|private business corp"), "forme_brute"] = "Private business corporation (PBC)"
    o["id"] = "zw:" + o["numero"]; o["source"] = "Zimbabwe, PRAZ, registre public des fournisseurs de l'État"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("zw", avec_gleif("zw", o.reset_index(drop=True)), {"partiel": True, "note": "fournisseurs inscrits auprès de la PRAZ seulement ; numéro d'inscription PRAZ, pas de numéro de registre ; situation au registre des sociétés non connue"})


SOCIETE = re.compile(r"(?i)\b(?:limited|ltd|ltda|limitada|lda|llc|llp|inc|incorporated|plc|pte|pvt|pty|private|bhd|corp|corporation|company|compan[ií]a|compagnie|sociedad|societ[eéà]|sociedade|enterprises?|empresa|entreprise|group|groupe|grupo|holdings?|cooperativa?|co-operative|sacco|asociaci[oó]n|association|fundaci[oó]n|foundation|consorcio|consortium|joint venture|industr\w+|international|internacional|services?|servicios|suppl\w+|suministros|traders?|trading|comercial\w*|construc\w+|contract\w+|engineer\w+|ingenier\w+|consult\w+|agenc\w+|investments?|inversiones|solutions?|soluciones|technolog\w+|tecnolog\w+|systems?|sistemas|bank|banco|university|universidad|hospital|cl[ií]nic\w+|hotels?|motors?|farmac\w+|pharma\w*|laborator\w+|distribui?dora?|importadora|transport\w*|insurance|seguros|stores?|ventures?|associates|sarl|sas|gmbh|bv|b\.v|gie|s\.? ?r\.? ?l|s\.a\.|s\.? ?a\.?(?: ?de ?c\.? ?v\.?|\W*$)|s\. ?de ?r\. ?l|e\.?i\.?r\.?l|a\.? ?s\.?|d\.?o\.?o)(?=\W|$)")

SOCIETE_AUTRES = re.compile(r"(?i)\b(?:gmbh|og|kg|ag|aps|a/s|v\.?o\.?f|spa|snc|srls|soc|coop|unipessoal|αε|α\.ε|επε|ικε|οε|εε|еоод|оод|ад|еад|ет|дззд|осоо|ооо|оао|зао|ип|cv|pt|ud|firma|obrt|d\.?o\.?o)(?=\W|$)|εταιρ|ανωνυμ|บริษัท|ห้างหุ้นส่วน|จำกัด|บมจ|ร้าน")   # 23.12 : formes en grec, cyrillique, thaï et indonésien, communes à TED et OCDS


def fournisseurs(cc, pubs, noms_pays=(), base=None):
    """23.12 : fournisseurs de l'État d'un pays, tirés des données officielles d'achats publics au format OCDS (Data Registry d'Open Contracting Partnership, publications des administrations).
    PARTIEL : seulement les entreprises vues dans un marché public ; ni statut, ni date de création. Un nom sans aucun mot de société est tenu pour un particulier et écarté."""
    B = "https://data.open-contracting.org/en/publication/"; R = dict(base or {}); vus = 0; pers = 0; hors = 0; licences = []; der = ""
    cle = lambda n: re.sub(r"\W+", " ", n.upper()).strip()
    for pub in pubs:
        u = f"{B}{pub}/download?name=full.jsonl.gz"
        if not permis(u):
            raise RuntimeError(f"{cc} : interdit par robots.txt")
        x = _page(f"{B}{pub}"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)[ >].*?</\1>", "", x))); m = re.search(r"Publisher.{1,8}s licen[sc]e\s*:?\s*(.{3,160}?)\s*(?:See permissions|Publication policy|Main language|OCID prefix)", t)
        m = m or re.search(r"(?is)licen[sc]e.{0,400}?<(?:a|dd|p|td)[^>]*>\s*([^<]{3,300}?)\s*</", x)
        if not m or re.search(r"(?i)has not declared a licen|without one|cannot assume permission", m.group(1)):
            print(f"[{cc}] publication {pub} : licence {'non déclarée' if m else 'illisible'}, non lue", flush=True); continue
        lic = m.group(1).strip()
        if re.search(r"(?i)\bNC\b|non-?\s?commercial|\bND\b|no-?\s?deriv", lic):
            print(f"[{cc}] publication {pub} : licence {lic}, usage commercial interdit, non lue", flush=True); continue
        licences.append(lic[:120])
        ch = f"/tmp/ocds-{pub}.gz"; telecharger(u, ch)
        with gzip.open(ch, "rt", encoding="utf-8", errors="replace") as f:
            for l in f:
                try:
                    r = json.loads(l)
                except Exception:
                    continue
                r = r.get("compiledRelease") or r; der = max(der, str(r.get("date") or "")[:10] if str(r.get("date") or "")[:4] <= str(pd.Timestamp.now().year) else ""); P = {str(p.get("id")): p for p in r.get("parties") or []}
                S = [p for p in P.values() if set(p.get("roles") or []) & {"supplier", "tenderer", "payee"}] + [P.get(str(s.get("id"))) or s for a in r.get("awards") or [] for s in a.get("suppliers") or []]
                for p in S:
                    n = re.sub(r"\s+", " ", str(p.get("name") or "")).strip(" .,-")
                    if len(n) < 3 or not re.search(r"[^\W\d_]{2}", n):
                        continue
                    vus += 1; a = p.get("address") or {}; pays = str(a.get("countryName") or "").strip().lower()
                    if pays and noms_pays and not any(q in pays for q in noms_pays) and pays not in (cc,):
                        hors += 1; continue
                    if not SOCIETE.search(n) and not SOCIETE_AUTRES.search(n):
                        pers += 1; continue
                    k = cle(n); v = R.setdefault(k, [n, None, None]); i = p.get("identifier") or {}; s = str(i.get("scheme") or "")
                    if not v[1] and i.get("id") and re.search(r"\d{4}", str(i["id"])) and len(str(i["id"])) < 30:
                        v[1] = (s + " " + str(i["id"])).strip()
                    v[2] = v[2] or a.get("locality") or a.get("region")
        os.remove(ch); print(f"[{cc}] publication {pub} ({licences[-1]}) : cumul {len(R)} entreprises, {vus} mentions, {pers} noms sans mot de société, {hors} d'un autre pays ; dernière date {der}", flush=True)
    if len(R) < 150:
        raise RuntimeError(f"{cc} : {len(R)} fournisseurs, trop peu")
    import hashlib
    d = pd.DataFrame([(k, *v) for k, v in R.items()], columns=["cle", "nom", "reg", "ville"])
    o = pd.DataFrame({"numero": "OCDS-" + d["cle"].map(lambda k: hashlib.sha1(k.encode()).hexdigest()[:12]), "numero_registre": d["reg"], "nom": d["nom"], "forme_brute": "(entreprise, forme non précisée)", "statut": "autre", "ville": d["ville"].map(lambda v: str(v)[:60] if v and re.search(r"[^\W\d_]{3}", str(v)) else None), "individuelle": False, "pays": cc})
    o["id"] = cc + ":" + o["numero"]; o["source"] = " + ".join((["TED, journal officiel des marchés publics de l'UE"] if base else []) + (["Achats publics officiels (OCDS), Open Contracting Data Registry"] if licences else [])); o["licence"] = " ; ".join((["TED : réutilisation autorisée, source à citer"] if base else []) + list(dict.fromkeys(licences))); print(f"[{cc}] avec identifiant {int(d['reg'].notna().sum())}, avec ville {int(o['ville'].notna().sum())}", flush=True)
    ecrire(cc, avec_gleif(cc, o), {"etat": der, "partiel": True, "note": "entreprises vues dans des marchés publics seulement ; numéro interne ; situation au registre non connue"})


def jamaique():
    """23.12 : Jamaïque, registre public des fournisseurs de l'État (Public Procurement Commission, gojep.gov.jm). TRÈS PARTIEL ; le registre des sociétés (orcjamaica.com) n'est pas lu."""
    U = "https://www.gojep.gov.jm/epps/ncc/report/registration.do?T01_ps=100&d-16498-p={}"
    if not permis(U.format(1)):
        raise RuntimeError("jm : interdit par robots.txt")
    R = []; total = None; i = 0
    while total is None or i * 100 < total:
        i += 1; x = _page(U.format(i)); m = re.search(r"([\d,]+)\s+results in total", re.sub(r"<[^>]+>", " ", x)); total = int(m.group(1).replace(",", "")) if m else total
        if total is None:
            raise RuntimeError("jm : total introuvable")
        R += [l for l in _lignes_html(x) if len(l) >= 5 and l[0].isdigit() and l[2].startswith("PPCREG")]; time.sleep(2)
    d = pd.DataFrame([l[1:5] for l in R], columns=["nom", "num", "etat", "type"]); print(f"[jm] {len(d)} inscriptions lues sur {total} ; pays {d['etat'].value_counts().head(5).to_dict()}", flush=True)
    if len(d) < total * 0.97:
        raise RuntimeError("jm : lecture incomplète")
    f = d["nom"]; ltd = f.str.contains(r"(?i)\b(?:limited|ltd|company|incorporated|inc|corporation|bank|university|authority)\b"); pers = f.str.contains(r"(?i)\bt[/-]?\s?as?\b"); d = d[d["etat"].eq("Jamaica") & (ltd | (~pers & f.map(lambda n: bool(SOCIETE.search(n)))))]; d = d.assign(k=d["nom"].str.upper().str.replace(r"\W+", " ", regex=True).str.strip()).drop_duplicates("k")
    o = pd.DataFrame({"numero": d["num"], "numero_registre": None, "nom": d["nom"], "statut": "autre", "individuelle": False, "pays": "jm"}); o["forme_brute"] = "(entreprise, forme non précisée)"; o.loc[o["nom"].str.contains(r"(?i)\b(?:limited|ltd)\b"), "forme_brute"] = "Limited company"
    o["id"] = "jm:" + o["numero"]; o["source"] = "Jamaïque, Public Procurement Commission, fournisseurs inscrits (GOJEP)"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("jm", avec_gleif("jm", o.reset_index(drop=True)), {"partiel": True, "note": "fournisseurs de l'État inscrits seulement ; situation au registre des sociétés non connue"})


# 23.12 : pays sans registre ouvert, lus par leurs marchés publics (numéros des publications officielles du Data Registry ; OpenTender écarté, usage commercial interdit)
OCDS = {"ug": ((130,), ("uganda",)), "ke": ((147, 13), ("kenya",)), "gh": ((85,), ("ghana",)), "ng": ((64, 102, 103, 104, 105, 106, 107, 116, 118, 125, 127, 163, 86), ("nigeria",)), "lr": ((156,), ("liberia",)), "rw": ((145,), ("rwanda",)), "tz": ((152,), ("tanzania",)), "zm": ((3,), ("zambia",)),
        "za": ((143,), ("south africa",)), "np": ((36, 35), ("nepal",)), "kg": ((29,), ("kyrgyz", "кыргыз", "киргиз")), "id": ((101,), ("indonesia",)), "in": ((131, 77), ("india",)), "th": ((158,), ("thailand", "ไทย")),
        "bo": ((20,), ("bolivia",)), "cr": ((16,), ("costa rica",)), "gt": ((142,), ("guatemala",)), "hn": ((122, 25, 123, 113), ("honduras",)), "pa": ((120,), ("panam",)), "pt": ((38,), ("portugal",)), "nl": ((133,), ("nederland", "netherlands", "nld")),
        "bg": ((162,), ("bulgaria", "българия", "bgr")), "hr": ((80,), ("croatia", "hrvatska", "hrv")), "it": ((117, 28), ("ital", "ita")), "gr": ((161,), ("greece", "ελλ", "grc"))}


def ocds_groupe(*codes):
    """23.12 : plusieurs pays à la suite dans un seul job (peu de places cette nuit) ; un échec n'arrête pas les autres."""
    ok = []
    for cc in codes:
        try:
            fournisseurs(cc, *OCDS[cc]); ok.append(cc)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__} {str(e)[:200]}", flush=True)
    print(f"[ocds] écrits : {ok}", flush=True)
    if not ok:
        raise RuntimeError("aucun pays écrit")


def ted(*codes):
    """23.12 : entreprises attributaires de marchés publics de l'UE, par l'interface publique de TED (sans clé), avis depuis novembre 2023 ; pour les pays de l'UE dont le registre demande un compte ou un captcha.
    PARTIEL, réuni avec les données OCDS du pays quand il y en a. Le LEI complète comme partout."""
    C3 = {"at": "AUT", "bg": "BGR", "dk": "DNK", "gr": "GRC", "hr": "HRV", "hu": "HUN", "it": "ITA", "nl": "NLD", "pt": "PRT"}; U = "https://api.ted.europa.eu/v3/notices/search"; ok = []
    if not permis(U):
        raise RuntimeError("ted : interdit par robots.txt")
    plat = lambda v: [str(w) for x in v.values() for w in (x if isinstance(x, list) else [x])] if isinstance(v, dict) else [str(w) for w in v] if isinstance(v, list) else [str(v)] if v else []
    for cc in codes:
        a = r2_json(f"{cc}/stats.json") or {}
        if a and not a.get("partiel") and "GLEIF" not in str(a.get("source") or ""):   # 24.12 : le registre lui-même est lu (Autriche), les marchés publics ne le remplacent pas
            print(f"[{cc}] registre déjà lu, marchés publics non repris", flush=True); ok.append(cc); continue
        R = {}; jeton = None; n = 0; total = None; pers = 0; der = ""
        try:
            while True:
                q = {"query": f"winner-country IN ({C3[cc]}) AND publication-date >= 20231101 SORT BY publication-date DESC", "fields": ["publication-date", "winner-name", "winner-identifier", "winner-country", "winner-city"], "limit": 250, "scope": "ALL", "paginationMode": "ITERATION"}
                if jeton:
                    q["iterationNextToken"] = jeton
                for k in range(4):
                    try:
                        with urllib.request.urlopen(urllib.request.Request(U, data=json.dumps(q).encode(), headers={**UA, "Content-Type": "application/json", "Accept": "application/json"}), timeout=90) as r:
                            j = json.loads(r.read())
                        break
                    except urllib.error.HTTPError as e:
                        t = e.read()[:300]
                        if e.code in (400, 401, 403, 429) or k == 3:
                            raise RuntimeError(f"HTTP {e.code} {t!r}")
                    except Exception:
                        if k == 3:
                            raise
                    time.sleep(10 * (k + 1))
                L = j.get("notices") or []; total = j.get("totalNoticeCount", total); jeton = j.get("iterationNextToken"); n += len(L)
                if n == len(L):
                    print(f"[{cc}] TED : {total} avis ; forme {forme_json(L[0])[:500] if L else None}", flush=True)
                for a in L:
                    N, P, I, V = (plat(a.get(c)) for c in ("winner-name", "winner-country", "winner-identifier", "winner-city")); der = max(der, str(a.get("publication-date") or "")[:10])
                    meme = len(N) == len(P)   # un avis peut avoir plusieurs gagnants : on ne relie nom, pays et numéro que si les listes ont la même longueur
                    if not meme and set(P) != {C3[cc]}:
                        continue
                    for i, nom in enumerate(N):
                        nom = re.sub(r"\s+", " ", nom).strip(" .,-")
                        if (meme and P[i] != C3[cc]) or len(nom) < 3:
                            continue
                        num = I[i] if len(I) == len(N) and re.search(r"\d{4}", I[i]) and len(I[i]) < 30 else None
                        if not SOCIETE.search(nom) and not re.search(r"(?i)\b(?:gmbh|og|kg|ag|aps|a/s|ivs|k/s|b\.?v\.?|n\.?v\.?|v\.?o\.?f\.?|spa|s\.?p\.?a\.?|snc|sas|srls|soc|coop|kft|zrt|nyrt|bt|unipessoal|αε|α\.ε\.?|επε|ικε|οε|εε|еоод|оод|ад|еад|ет|дззд|obrt|j\.?d\.?o\.?o)(?=\W|$)|εταιρ|ανωνυμ", nom):
                            pers += 1; continue
                        v = R.setdefault(re.sub(r"\W+", " ", nom.upper()).strip(), [nom, None, None]); v[1] = v[1] or num; v[2] = v[2] or (V[i] if len(V) == len(N) else None)
                if not L or not jeton or n >= (total or 0):
                    break
                time.sleep(1.1)
            print(f"[{cc}] TED : {n} avis lus sur {total}, {len(R)} entreprises, {pers} noms sans mot de société écartés ; dernier {der}", flush=True)
            if total and n < total * 0.85:   # 23.12 : le total compte aussi des avis que l'interface ne rend pas (5 à 10 %)
                raise RuntimeError("lecture incomplète")
            p = OCDS.get(cc, ((), ())); fournisseurs(cc, *p, base=R); ok.append(cc)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__} {str(e)[:400]}", flush=True)
    print(f"[ted] écrits : {ok}", flush=True)
    if not ok:
        raise RuntimeError("aucun pays écrit")


def malouines():
    """23.12 : Îles Malouines, registre officiel des sociétés en ligne (services.registry.gov.fk, accès public gratuit) : COMPLET. robots.txt : « Allow: / », search=yes. Actionnaires et dirigeants jamais gardés."""
    import html as H
    B = "https://services.registry.gov.fk/companies"; R = {}; total = None; i = 0
    if not permis(B + "?page=2"):
        raise RuntimeError("fk : interdit par robots.txt")
    while total is None or i * 20 < total:
        i += 1; x = _page(f"{B}?page={i}"); m = re.search(r"([\d,]+)\s+companies found", re.sub(r"<[^>]+>", " ", x)); total = int(m.group(1).replace(",", "")) if m else total
        if total is None:
            raise RuntimeError("fk : total introuvable")
        for a in re.findall(r'(?s)<a [^>]*href="/companies/[^"?]+"[^>]*>(.*?)</a>', x):
            t = [H.unescape(re.sub(r"\s+", " ", re.sub(r"(?s)<svg.*?</svg>|<[^>]+>", " ", q))).strip() for q in re.findall(r"(?s)<(?:h3|span)[^>]*>.*?</(?:h3|span)>", a)]
            if len(t) < 6 or "Registration:" not in t:
                continue
            v = lambda k: t[t.index(k) + 1] if k in t and t.index(k) + 1 < len(t) else None
            R[v("Registration:")] = (t[0], t[1], v("Type:"), v("Incorporated:"), t[-1] if "Falkland" in t[-1] else "")
        time.sleep(1.5)
    d = pd.DataFrame([(k, *r) for k, r in R.items()], columns=["num", "nom", "etat", "forme", "date", "adresse"]); print(f"[fk] {len(d)} sociétés lues sur {total} ; statuts {d['etat'].value_counts().to_dict()} ; formes {d['forme'].value_counts().to_dict()}", flush=True)
    if len(d) < total * 0.97:
        raise RuntimeError("fk : lecture incomplète")
    o = pd.DataFrame({"numero": d["num"], "numero_registre": d["num"], "nom": d["nom"], "forme_brute": d["forme"], "statut": d["etat"].map({"Active": "actif", "Inactive": "radie"}).fillna("autre"), "date_debut": pd.to_datetime(d["date"], format="%d %b %Y", errors="coerce").dt.strftime("%Y-%m-%d"), "individuelle": False, "pays": "fk"})
    o["ville"] = d["adresse"].str.extract(r"(Stanley|Mount Pleasant|Goose Green|Fox Bay)")[0]; o["id"] = "fk:" + o["numero"].str.replace(r"\s+", "-", regex=True); o["source"] = "Falkland Islands Government, Companies Registry"; o["licence"] = "registre public gratuit, aucune licence écrite"
    ecrire("fk", avec_gleif("fk", o), {"note": "registre complet au jour de la lecture"})


def angola():
    """23.12 : Angola, liste officielle des contribuables au régime général de la TVA (Administração Geral Tributária, PDF). PARTIEL : le registre (GUE) n'a pas de liste. Entreprises seulement (NIF à 10 chiffres) ;
    les particuliers ont un NIF avec des lettres et ne sont pas gardés."""
    import subprocess
    U = "https://www.ucm.minfin.gov.ao/cs/groups/public/documents/document/aw40/mzk2/~edisp/minfin4396502.pdf"
    if not permis(U):
        raise RuntimeError("ao : interdit par robots.txt")
    telecharger(U, "/tmp/ao.pdf"); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    t = subprocess.run(["pdftotext", "-layout", "/tmp/ao.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace"); f = re.search(r"CreationDate:\s*(.+)", subprocess.run(["pdfinfo", "/tmp/ao.pdf"], capture_output=True).stdout.decode("utf-8", "replace")); R = []; rate = 0
    for l in t.replace("\f", "\n").split("\n"):
        m = re.match(r"^\s*(\d{9,10})\s+(\S.*?)\s+(Regime\s+\S+)\s+(\d\d[/-]\d\d[/-]\d{4})\s*$", l)
        if m:
            R.append((m.group(1), re.sub(r"\s+", " ", m.group(2)).lstrip("* ").strip(), m.group(3), m.group(4)))
        elif re.match(r"^\s*\d{9,10}\b", l):
            rate += 1
    d = pd.DataFrame(R, columns=["nif", "nom", "regime", "date"]).drop_duplicates("nif"); der = pd.to_datetime(d["date"].str.replace("-", "/"), format="%d/%m/%Y", errors="coerce").max(); print(f"[ao] PDF du {f.group(1) if f else None} ; dernier début de régime {der} ; {len(R)} lignes, {rate} non lues ; {len(d)} numéros ; régimes {d['regime'].value_counts().head(4).to_dict()} ; premiers chiffres {d['nif'].str[0].value_counts().head(5).to_dict()}", flush=True)
    if len(d) < 14000 or rate > 1500:
        raise RuntimeError("ao : liste jugée incomplète")
    e = der.strftime("%Y-%m-%d"); vieux = (pd.Timestamp.now() - der).days > 400; g = d["nom"]
    o = pd.DataFrame({"numero": d["nif"], "numero_registre": "NIF " + d["nif"], "nom": g, "statut": "autre" if vieux else "actif", "individuelle": False, "pays": "ao"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[g.str.contains(r"(?i)\b(?:lda|limitada)\b"), "forme_brute"] = "Sociedade por quotas (Lda)"; o.loc[g.str.contains(r"(?i)unipessoal|\(SU\)|sociedade unipessoal"), "forme_brute"] = "Sociedade unipessoal"; o.loc[g.str.contains(r"(?i)\bS\.? ?A\.?\W*$|sociedade an[oó]nima"), "forme_brute"] = "Sociedade anónima (SA)"
    o["id"] = "ao:" + o["numero"]; o["source"] = f"Angola, Administração Geral Tributária, contribuables au régime général de la TVA (jusqu'au {e})"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("ao", avec_gleif("ao", o.reset_index(drop=True)), {"etat": e, "partiel": True, "note": "assujettis au régime général de la TVA seulement" + (" ; liste ancienne, situation actuelle non connue" if vieux else " ; actif veut dire inscrit à la TVA")})


def burundi():
    """23.12 : Burundi, contribuables en règle (quitus fiscal, Office Burundais des Recettes, PDF annuel). TRÈS PARTIEL. Un nom sans aucun mot de société est tenu pour un particulier et écarté."""
    U = "https://obr.bi/images/QUITUS_FISCAL_2025-2026_1_copy.pdf"
    if not permis(U):
        raise RuntimeError("bi : interdit par robots.txt")
    with urllib.request.urlopen(urllib.request.Request(U, headers=UA), timeout=120) as r:
        b = r.read()
    if b[:4] != b"%PDF":
        raise RuntimeError(f"bi : le site ne rend pas le PDF à GitHub ({len(b)} o)")
    R = []; L = _pdf_texte(b).split("\n")
    for l in L:
        m = re.match(r"^\s*\d+\s+(\d{9,10})\s+(\S.*?)(?:\s{2,}\S*)?\s*$", l)
        if m:
            R.append((m.group(1), re.sub(r"\s+", " ", re.sub(r"\s+\d{4,6}$", "", m.group(2)))))
    d = pd.DataFrame(R, columns=["nif", "nom"]).drop_duplicates("nif"); soc = d["nom"].map(lambda n: bool(SOCIETE.search(n))) | d["nom"].str.contains(r"(?i)\b(?:ets|etablissements?|s\.?p\.?r\.?l|spru|surl|su|sprl|coop\w*|ong|asbl|projet|office|centre|lyc[eé]e|[eé]cole|brasserie|savonnerie|usine|garage|alimentation|quincaillerie|boutique|burundi)\b")
    print(f"[bi] {len(L)} lignes, {len(d)} numéros, {int(soc.sum())} sociétés ou organismes, {int((~soc).sum())} noms écartés", flush=True); d = d[soc]
    if len(d) < 200:
        raise RuntimeError("bi : liste jugée incomplète")
    o = pd.DataFrame({"numero": d["nif"], "numero_registre": "NIF " + d["nif"], "nom": d["nom"], "forme_brute": "(entreprise, forme non précisée)", "statut": "actif", "individuelle": False, "pays": "bi"})
    o["id"] = "bi:" + o["numero"]; o["source"] = "Burundi, Office Burundais des Recettes, quitus fiscal 2025-2026"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("bi", avec_gleif("bi", o.reset_index(drop=True)), {"etat": "2025-2026", "partiel": True, "note": "contribuables ayant le quitus fiscal 2025-2026 seulement ; actif veut dire en règle avec l'impôt"})


def uruguay():
    """23.12 : Uruguay, registre des fournisseurs de l'État (RUPE, catalogodatos.gub.uy, fichier ouvert mensuel) : RUT, dénomination, localité, état. PARTIEL : le registre du commerce (DGR) n'a pas de liste ouverte.
    « BAJA DGI » = fermée auprès des impôts ; « EN INGRESO » = inscription commencée, statut non affirmé. Les noms sans mot de société (particuliers) et les cédules d'identité sont écartés."""
    D = "https://catalogodatos.gub.uy/dataset/cbe2defd-d214-4e5b-9b52-424f3688b2cf"
    if not permis(D) or not permis(D + "/resource/x/download/a.csv"):
        raise RuntimeError("uy : interdit par robots.txt")
    x = _page(D); M = ["enero", "febrero", "marzo", "abril", "mayo", "junio", "julio", "agosto", "se[pt]*iembre", "octubre", "noviembre", "diciembre"]; F = []
    for f in dict.fromkeys(re.findall(r'href="([^"]+/download/[^"]+)"', x)):
        m = re.search(r"rupe-([a-z]+)-(20\d\d)\.csv", f)
        if m:
            F.append((int(m.group(2)) * 100 + next(i + 1 for i, q in enumerate(M) if re.fullmatch(q, m.group(1))), urllib.parse.urljoin(D, f)))
    mois, f = max(F); telecharger(f, "/tmp/uy.csv"); b = open("/tmp/uy.csv", "rb").read()
    try:
        t = b.decode("utf-8-sig")
    except UnicodeDecodeError:
        t = b.decode("cp1252", "replace")
    d = pd.read_csv(io.StringIO(t), sep=max(";,|\t", key=t[:2000].count), dtype=str, on_bad_lines="skip"); lic = re.search(r"(?is)(Licencia[^<]{4,80})<", x); d = d[d["pais_prov"].str.contains("Uruguay", case=False, na=False)]; n0 = len(d)
    d["rut"] = d["identificacion_prov"].str.replace(r"\D", "", regex=True); soc = d["denominacion_social_prov"].fillna("").map(lambda n: bool(SOCIETE.search(n) or re.search(r"(?i)\b(?:s\.?a\.?s|s\.?h|s\.?c|s\.?g|unipersonal|cooperativa|intendencia|liceo|escuela|club|comisi[oó]n|centro|instituto|iglesia|federaci[oó]n|sindicato)\b\.?", n)))
    print(f"[uy] fichier {mois} : {n0} fournisseurs uruguayens ; longueurs du numéro {d['rut'].str.len().value_counts().head(5).to_dict()} ; états {d['estado_prov'].value_counts().to_dict()} ; sociétés {int(soc.sum())}, écartés {int((~soc).sum())}", flush=True)
    d = d[soc & d["rut"].str.len().eq(12)].drop_duplicates("rut")
    if len(d) < 20000:
        raise RuntimeError(f"uy : {len(d)} sociétés, trop peu")
    g = d["denominacion_social_prov"].str.strip(); v = d["localidad_prov"].where(~d["localidad_prov"].str.contains("(?i)sin dato", na=True), d["departamento_prov"])
    o = pd.DataFrame({"numero": d["rut"], "numero_registre": "RUT " + d["rut"], "nom": g, "statut": d["estado_prov"].map({"ACTIVO": "actif", "BAJA DGI": "radie"}).fillna("autre"), "ville": v.where(~v.str.contains("(?i)sin dato", na=True), None), "individuelle": False, "pays": "uy"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    for r, k in ((r"(?i)\bs\.? ?a\.?\W*$|sociedad an[oó]nima", "Sociedad anónima (SA)"), (r"(?i)\bs\.? ?r\.? ?l\b|\bltda\b|limitada", "Sociedad de responsabilidad limitada (SRL)"), (r"(?i)\bs\.?a\.?s\b", "Sociedad por acciones simplificada (SAS)"), (r"(?i)cooperativa", "Cooperativa"), (r"(?i)asociaci[oó]n", "Asociación"), (r"(?i)fundaci[oó]n", "Fundación")):
        o.loc[g.str.contains(r), "forme_brute"] = k
    o["id"] = "uy:" + o["numero"]; o["source"] = f"Uruguay, ARCE, Registro Único de Proveedores del Estado ({mois // 100}-{mois % 100:02d}), catalogodatos.gub.uy"; o["licence"] = lic.group(1).strip() if lic else "données ouvertes du gouvernement uruguayen"
    ecrire("uy", avec_gleif("uy", o.reset_index(drop=True)), {"etat": f"{mois // 100}-{mois % 100:02d}", "partiel": True, "note": "fournisseurs de l'État seulement ; radié veut dire fermé auprès des impôts (DGI)"})


def mozambique():
    """23.12 : Mozambique, fournisseurs de l'État inscrits au Cadastro Único (UFSA, recherche publique par province) : NUIT, nom, province, date. PARTIEL : le registre des entités légales n'a pas de recherche ouverte."""
    B = "https://www.ufsa.gov.mz/query/Busca_inscritoscef.php?"; P = ["CABO DELGADO", "CIDADE DE MAPUTO", "GAZA", "INHAMBANE", "MANICA", "MAPUTO", "NAMPULA", "NIASSA", "SOFALA", "TETE", "ZAMBÉZIA"]; R = {}; plein = []
    if not permis(B + "provincia=GAZA&dado="):
        raise RuntimeError("mz : interdit par robots.txt")
    def lit(p, q):
        time.sleep(1.5); n = 0
        for l in _lignes_html(_page(B + urllib.parse.urlencode({"provincia": p, "dado": q}))):
            if len(l) >= 5 and re.fullmatch(r"20\d\d[A-Z]\d+", l[0]):
                R[l[0]] = l[1:5]; n += 1
        return n
    for p in P:
        n = lit(p, ""); print(f"[mz] {p} : {n} lignes ; cumul {len(R)}", flush=True)
        if n >= 9990:   # la recherche s'arrête à 10 000 réponses : on coupe par début de NUIT, d'année, puis par morceau de nom
            for q in [str(a) for a in range(2016, 2027)] + [f"40{k}" for k in range(10)] + [f"40{k}{j}" for k in (0, 1, 2) for j in range(10)] + ["1", "UNIPESSOAL", "COMERCIAL", "CONSTRU", "SERVI", "CONSULT", "TRANSPORT", "TRADING", "GROUP", "LIMITADA", "SA", "ZA", "VI", "TE", "MO", "XI", "WA", "UN", "SO", "PRO", "RA", "NA", "MA", "TA", "TO"]:
                av = len(R); k = lit(p, q); plein += [q] if k >= 9990 else []
                if len(R) != av or k:
                    print(f"[mz] {p} + « {q} » : {k} réponses, {len(R) - av} nouvelles", flush=True)
    d = pd.DataFrame([(k, *v) for k, v in R.items()], columns=["cert", "nom", "nuit", "prov", "date"]); d["j"] = pd.to_datetime(d["date"], format="%d/%m/%Y", errors="coerce"); print(f"[mz] {len(d)} inscriptions, {d['nuit'].nunique()} NUIT ; dernière {d['j'].max()} ; coupées à 10 000 : {plein}", flush=True)
    d = d[d["nuit"].str.fullmatch(r"\d{9}")].sort_values("j").drop_duplicates("nuit", keep="last"); soc = d["nom"].map(lambda n: bool(SOCIETE.search(n))) | d["nuit"].str.startswith("4"); print(f"[mz] {int(soc.sum())} entreprises, {int((~soc).sum())} noms de particuliers écartés ; premiers chiffres {d['nuit'].str[0].value_counts().to_dict()}", flush=True); d = d[soc]
    if len(d) < 8000:
        raise RuntimeError("mz : trop peu")
    g = d["nom"]; o = pd.DataFrame({"numero": d["nuit"], "numero_registre": "NUIT " + d["nuit"], "nom": g, "statut": "autre", "ville": d["prov"].str.title().replace({"Cidade De Maputo": "Maputo"}), "individuelle": False, "pays": "mz"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[g.str.contains(r"(?i)\b(?:lda|limitada)\b"), "forme_brute"] = "Sociedade por quotas (Lda)"; o.loc[g.str.contains(r"(?i)unipessoal"), "forme_brute"] = "Sociedade unipessoal"; o.loc[g.str.contains(r"(?i)\bs\.? ?a\.?\W*$"), "forme_brute"] = "Sociedade anónima (SA)"
    o["id"] = "mz:" + o["numero"]; o["source"] = "Mozambique, UFSA, Cadastro Único dos fornecedores do Estado"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("mz", avec_gleif("mz", o.reset_index(drop=True)), {"partiel": True, "note": "fournisseurs de l'État inscrits seulement ; situation au registre non connue"})


def bhoutan():
    """23.12 : Bhoutan, liste publique des soumissionnaires inscrits (e-GP, ministère des Finances) : nom de l'entreprise, district, date d'inscription. PARTIEL : le registre des sociétés n'a pas de liste ouverte.
    Aucun numéro publié : l'identifiant vient du nom. Adresses électroniques jamais gardées ; noms sans mot d'entreprise (particuliers) écartés."""
    import hashlib
    U = "https://www.egp.gov.bt/BidderListPublic.jsp"
    if not permis(U):
        raise RuntimeError("bt : interdit par robots.txt")
    time.sleep(2); b = urllib.parse.urlencode({"procurementCategory": "", "type": "", "workCategory": "", "registrationYear": "", "bidderType": "", "dzongkhag": "", "generate": "Generate"}).encode()
    with urllib.request.urlopen(urllib.request.Request(U, data=b, headers={**UA, "Referer": U}), timeout=280) as r:
        x = r.read().decode("utf-8", "replace")
    L = [(l[1], l[3], l[4], l[5]) for l in _lignes_html(x) if len(l) >= 6 and l[0].isdigit()]
    d = pd.DataFrame(L, columns=["nom", "date", "etat", "district"]); print(f"[bt] {len(d)} inscrits ; pays {d['etat'].value_counts().head(4).to_dict()} ; dernière inscription {d['date'].str[6:10].max() if len(d) else None}", flush=True)
    d = d[d["etat"].eq("Bhutan") & d["nom"].str.len().gt(3)]; d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip()
    mot = d["nom"].map(lambda n: bool(SOCIETE.search(n) or re.search(r"(?i)\b(?:builders?|works?|shop|house|furniture|products?|distributors?|dealers?|enterpris\w*|entp|tshongkhang|zorig|unit|centre|center|workshop|automobiles?|electric\w*|hardware|agro|farm|studio|press|printing|designs?|architect\w*|tours|travels?|media|pvt|firm|mart|sales|hiring|machinery|dairy|bakery|restaurant|crafts?|nursery|green|power|infra\w*|developers?|venture|sawmill|timber|wood\w*|steel|computers?|digital|tech|network\w*|creations?|academy|institute|school|college|office|division|mills?|foods?|medicals?|equipments?|books?|stationer\w*|garments?|tailor\w*|textiles?)\b", n)))
    print(f"[bt] {int(mot.sum())} entreprises, {int((~mot).sum())} noms écartés", flush=True); d = d[mot].copy(); d["cle"] = d["nom"].str.upper().str.replace(r"\W+", "", regex=True) + "|" + d["district"]; d = d.drop_duplicates("cle", keep="last")
    if len(d) < 3000:
        raise RuntimeError(f"bt : {len(d)}, trop peu")
    f = d["nom"]; o = pd.DataFrame({"numero": d["cle"].map(lambda c: "EGP-" + hashlib.sha1(c.encode()).hexdigest()[:12]), "numero_registre": None, "nom": f, "statut": "autre", "ville": d["district"], "individuelle": False, "pays": "bt"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[f.str.contains(r"(?i)\b(?:pvt|private|limited|ltd)\b"), "forme_brute"] = "Private limited company (Pvt Ltd)"
    o["id"] = "bt:" + o["numero"]; o["source"] = "Bhoutan, ministère des Finances, e-GP, Registered Bidder List"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("bt", avec_gleif("bt", o.reset_index(drop=True)), {"partiel": True, "note": "entreprises inscrites aux marchés publics seulement ; situation au registre non connue"})


def sondes131():   # 23.12 (5h) : structure des tableaux des listes officielles du Malawi et du Zimbabwe (en-têtes en clair, lignes masquées), et réponse du robots.txt de la PRAZ
    import subprocess
    try:
        with urllib.request.urlopen(urllib.request.Request("https://egp.praz.org.zw/robots.txt", headers=UA), timeout=60) as r:
            print(f"[zw] robots : {r.status} {r.headers.get('Content-Type')} {r.geturl()}", flush=True)
    except Exception as e:
        print(f"[zw] robots : {type(e).__name__} {str(e)[:200]}", flush=True)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    m = lambda c: re.sub("[0-9]", "9", re.sub(r"[^\W\d_]", "x", str(c or "")))[:40]
    for cc, u in (("mw", "https://ppda.mw/storage/documents/resources/List%20of%20Registered%20Suppliers.pdf"), ("zw", "https://zilslib.co.zw/wp-content/uploads/2026/09/Government-Gazette-Vol.-66-Extraordinary-PRAZ-Approved-List-4.9.26.pdf")):
        try:
            if not permis(u):
                print(f"[{cc}] interdit", flush=True); continue
            telecharger(u, f"/tmp/{cc}.pdf")
            with pdfplumber.open(f"/tmp/{cc}.pdf") as p:
                for k in (0, 1, 2, len(p.pages) // 2, len(p.pages) - 1):
                    g = p.pages[k]; T = g.extract_tables(); t = (g.extract_text() or "").split("\n")
                    print(f"[{cc}] page {k + 1}/{len(p.pages)} : {len(T)} tableaux {[(len(x), len(x[0]) if x else 0) for x in T][:4]} ; {[[m(c) for c in l] for x in T[:1] for l in x[:5]]} ; texte {len(t)} lignes, {[l[:110] for l in t[:12]] if k == 0 else [m(l) + '|' + str(len(l)) for l in t[:8]]}"[:1900], flush=True)
                    c = [w["text"] for w in g.extract_words()[:400] if w["text"].isupper() and w["text"].lower() in ("name", "supplier", "category", "address", "registration", "number", "no", "bidder", "code")]; print(f"[{cc}] mots d'en-tête {c[:20]}", flush=True)
                    g.close()
                q = "".join((p.pages[i].extract_text() or "") for i in range(0, len(p.pages), 40)); print(f"[{cc}] mots fréquents : {pd.Series(re.findall(r'(?i)[(](?:pvt|private)[)]|limited|ltd|expir[a-z]+|categor[a-z]+|PR[0-9]{3,}|[A-Z]{1,3}[0-9]{3,}', q)).str.replace('[0-9]', '9', regex=True).value_counts().head(20).to_dict()}", flush=True)
        except Exception as e:
            print(f"[{cc}] {type(e).__name__} {str(e)[:200]}", flush=True)


def banque_mondiale():
    """23.12 : titulaires de contrats financés par la Banque mondiale (search.worldbank.org/api/contractdata ; jeu « Contract Awards », CC BY 4.0), pour les pays qui n'ont encore que les LEI.
    TRÈS PARTIEL. Le pays est celui où le fournisseur est enregistré, selon la Banque. Un nom sans mot de société (consultants particuliers) est écarté."""
    import hashlib, subprocess, unicodedata
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pycountry"], check=True); import pycountry
    U = "https://search.worldbank.org/api/contractdata?format=json&rows=1000&os={}&fl=supp_name,supplier_countryshortname,suppinfo,contr_sgn_date&srt=contr_sgn_date%20desc,id%20asc"
    if not permis(U.format(0)):
        raise RuntimeError("bm : interdit par robots.txt")
    PLUS = {"democratic republic of the congo": "cd", "republic of the congo": "cg", "republic of kosovo": "xk", "kosovo": "xk", "north macedonia, republic of": "mk", "state of palestine": "ps", "egypt, arab republic of": "eg", "congo, democratic republic of": "cd", "congo, dem. rep.": "cd", "democratic republic of congo": "cd", "congo, republic of": "cg", "congo, rep.": "cg", "republic of congo": "cg", "gambia, the": "gm", "yemen, republic of": "ye", "yemen, rep.": "ye", "cote d'ivoire": "ci", "iran, islamic republic of": "ir", "korea, republic of": "kr", "west bank and gaza": "ps", "lao people's democratic republic": "la", "kyrgyz republic": "kg", "macedonia, former yugoslav republic": "mk", "micronesia, federated states of": "fm", "micronesia, fed. sts.": "fm", "swaziland": "sz", "cape verde": "cv", "turkey": "tr", "turkiye": "tr", "timor-leste": "tl", "vietnam": "vn", "venezuela, republica bolivariana de": "ve", "st. lucia": "lc", "st. vincent and the grenadines": "vc", "st. kitts and nevis": "kn", "russian federation": "ru", "syrian arab republic": "sy", "bahamas, the": "bs", "slovak republic": "sk", "brunei": "bn", "macao sar, china": "mo", "hong kong sar, china": "hk", "czech republic": "cz", "sao tome and principe": "st", "british virgin islands": "vg", "guinea-bissau": "gw", "tanzania": "tz", "moldova": "md", "bolivia": "bo"}
    plat = lambda s: unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().lower().strip(); K = {}; inconnus = {}
    def code(p, iso=None):
        p = re.sub(r"\s+", " ", plat(p))
        if p not in K:
            q = re.sub(r"^the ", "", re.sub(r"(?:^|\b)(?:the )?(?:(?:democratic socialist|islamic|federal democratic|federative|bolivarian|plurinational|oriental|co-operative|arab|hashemite|independent|socialist|people's|kingdom|commonwealth|state|union|republic|state) ?)+ of (?:the (?:union of )?)?", "", p)).strip(" ,")
            c = PLUS.get(p) or (None if p in ("world", "democratic republic of the congo") else PLUS.get(q))
            if not c:
                try:
                    c = pycountry.countries.lookup(p).alpha_2.lower()
                except LookupError:
                    try:
                        c = pycountry.countries.lookup(q).alpha_2.lower() if "congo" not in p else None
                    except LookupError:
                        x = pycountry.countries.get(alpha_2=str(iso or "").upper()) if p != "world" and len(str(iso or "")) == 2 else None; c = x.alpha_2.lower() if x else None
            K[p] = c
        if not K[p]:
            inconnus[p] = inconnus.get(p, 0) + 1
        return K[p]
    R = {}; n = 0; total = None; os_ = 0; der = {}; ecartes = 0; vides = 0
    while total is None or os_ < total:
        for k in range(4):
            try:
                time.sleep(1.1)
                with urllib.request.urlopen(urllib.request.Request(U.format(os_), headers=UA), timeout=120) as r:
                    j = json.loads(r.read())
                break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429) or k == 3:
                    raise
            except Exception:
                if k == 3:
                    raise
            time.sleep(15 * (k + 1))
        if total is None:
            print(f"[bm] forme {forme_json(j)[:900]}", flush=True)
        total = int(str(j.get("total") or 0).replace(",", "")); C = j.get("contract") or j.get("contracts") or j.get("rows") or j.get("documents") or []
        C = list(C.values()) if isinstance(C, dict) else C; os_ += 1000; vides = 0 if C else vides + 1
        if vides > 2:
            break
        for c in C:
            n += 1; S = c.get("suppinfo") or [{"name": c.get("supp_name"), "country": c.get("supplier_countryshortname")}]; S = list(S.values()) if isinstance(S, dict) else S
            for s in S:
                if not isinstance(s, dict):
                    continue
                m = s.get("name") or s.get("supp_name"); p = s.get("countryname") or s.get("country") or c.get("supplier_countryshortname"); m = m[0] if isinstance(m, list) and m else m; p = p[0] if isinstance(p, list) and p else p
                m = re.sub(r"\s+", " ", str(m or "")).strip(" .,-*")
                if len(m) < 3 or not p:
                    continue
                cc = code(p, s.get("country"))
                if not cc:
                    continue
                if not SOCIETE.search(m) and not SOCIETE_AUTRES.search(m) and not re.search(r"(?i)\b(?:ets|etablissements?|bureau|cabinet|soci[eé]t[eé]|ste|sa|sarlu?|suarl|eurl|spa|btp|ong|univers\w+|institut\w*|minist\w+|cent(?:re|er|ro)|office|press|computers?|electronics?|builders?|traders|travaux|b[aâ]timent)\b", m):
                    ecartes += 1; continue
                R.setdefault(cc, {}).setdefault(re.sub(r"\W+", " ", m.upper()).strip(), m); der[cc] = max(der.get(cc, ""), str(c.get("contr_sgn_date") or "")[:10])
        if os_ % 50000 == 0:
            print(f"[bm] {n} contrats lus sur {total}", flush=True)
    print(f"[bm] {n} contrats lus sur {total} ; {len(R)} pays ; {sum(map(len, R.values()))} entreprises ; {ecartes} noms écartés ; pays non reconnus {dict(sorted(inconnus.items(), key=lambda t: -t[1])[:15])}", flush=True)
    if n < (total or 0) * 0.9 or not n:
        raise RuntimeError("bm : lecture incomplète")
    ok = {}; passe = []
    for x in ("ch", "kp"):   # créés par erreur par le premier passage du 23.12 (kp : sociétés du Sud mal classées, probable)
        if (r2_json(f"{x}/stats.json") or {}).get("bm"):
            for f in ("entreprises.parquet", "stats.json"):
                r2().delete_object(Bucket="openfirm-site", Key=f"_state/europe/{x}/{f}")
            print(f"[bm] fichiers {x} du premier passage retirés", flush=True)
    for cc, D in sorted(R.items()):
        if cc in ("ch", "us", "kp"):   # la Suisse a sa propre base ; les États-Unis sont lus État par État
            passe.append(cc); continue
        try:
            a = r2_json(f"{cc}/stats.json") or {}
            if not (str(a.get("source") or "").startswith("GLEIF") or a.get("bm") or not a) or len(D) < 10:   # un vrai registre ou une meilleure liste existe déjà
                passe.append(cc); continue
            o = pd.DataFrame({"numero": ["BM-" + hashlib.sha1(k.encode()).hexdigest()[:12] for k in D], "numero_registre": None, "nom": list(D.values()), "forme_brute": "(entreprise, forme non précisée)", "statut": "autre", "individuelle": False, "pays": cc})
            o["id"] = cc + ":" + o["numero"]; o["source"] = "Banque mondiale, titulaires de contrats (Contract Awards)"; o["licence"] = "CC BY 4.0"
            ecrire(cc, avec_gleif(cc, o), {"partiel": True, "bm": True, "note": "très partiel : entreprises vues dans des contrats financés par la Banque mondiale, et LEI ; numéro interne ; registre non lu"}); ok[cc] = len(D)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__} {str(e)[:200]}", flush=True)
    print(f"[bm] écrits : {ok} ; laissés : {passe}", flush=True)
    if not ok:
        raise RuntimeError("aucun pays écrit")


def sondes132():   # 23.12 (5h) : listes publiques de fournisseurs de l'État, pays encore sans source ; structure seulement
    grouper([
        ("kz", ["https://goszakup.gov.kz/ru/registry/supplierreg", "https://goszakup.gov.kz/ru/registry/supplierreg?count_record=50&page=2"]),
        ("rw", ["https://www.umucyo.gov.rw/", "https://www.umucyo.gov.rw/index.do"]),
        ("et", ["https://production.egp.gov.et/egp/bids/all", "https://egp.ppa.gov.et/", "http://etrade.gov.et/"]),
        ("zm", ["https://eprocure.zppa.org.zm/epps/ncc/report/registration.do", "https://eprocure.zppa.org.zm/epps/home.do"]),
        ("by", ["https://goszakupki.by/participants", "https://goszakupki.by/", "https://icetrade.by/"]),
        ("az", ["https://etender.gov.az/", "https://www.etender.gov.az/main/competition/list"]),
        ("vn", ["https://muasamcong.mpi.gov.vn/", "https://muasamcong.mpi.gov.vn/web/guest/approved-contractors-list"]),
        ("kh", ["https://www.gdpp.gov.kh/", "https://www.tax.gov.kh/en/"]),
        ("tn", ["https://www.tuneps.tn/", "https://www.marchespublics.gov.tn/"]),
        ("mg", ["https://www.armp.mg/", "https://siigmp.mg/"]),
        ("sn", ["https://www.marchespublics.sn/", "https://www.arcop.sn/"]),
        ("bf", ["https://www.dgcmef.gov.bf/", "https://www.arcop.bf/"]),
        ("cv", ["https://www.ecompras.cv/", "https://www.arap.cv/"]),
        ("ni", ["http://www.nicaraguacompra.gob.ni/", "https://www.gestion.nicaraguacompra.gob.ni/siscae/portal"]),
        ("ve", ["http://rncenlinea.snc.gob.ve/", "http://www.snc.gob.ve/"]),
        ("gy", ["https://npta.gov.gy/", "https://www.npta.gov.gy/prequalified/"]),
        ("ls", ["https://www.ppa.org.ls/", "https://www.rsl.org.ls/"]),
        ("sz", ["https://www.esppra.co.sz/", "https://www.esppra.co.sz/sppra/tender.php"]),
        ("gm", ["https://gppa.gm/", "https://www.gppa.gm/registered-suppliers"]),
        ("mv", ["https://bandeyri.egov.mv/", "https://www.finance.gov.mv/public-procurement"]),
        ("tj", ["https://zakupki.gov.tj/", "https://eprocurement.gov.tj/"]),
        ("tl", ["https://www.mof.gov.tl/", "https://eprocurement.gov.tl/"]),
        ("bw", ["https://www.ppra.co.bw/", "https://ipms.ppadb.co.bw/"]),
    ], 8)


def inde_idp():
    """23.12 : Inde, sociétés immatriculées de 2016 à 2023 (ministère des Affaires des sociétés, fichier ouvert repris par India Data Portal, ODC-By). PARTIEL : rien avant 2016 ni après 2023 ; statut à la date du fichier, donc « autre »."""
    ok = None
    for B in ("https://ckan.indiadataportal.com", "https://ckandev.indiadataportal.com"):
        try:
            a = f"{B}/dataset/company-registrations"; print(f"[in] {B} : page {permis(a)}, fichier {permis(a + '/resource/x/download/y.csv')}, api {permis(B + '/api/3/action/package_show')}", flush=True)
            if not permis(a):
                continue
            x = _page(a); F = [u for u in dict.fromkeys(re.findall(r'href="([^"]+/download/[^"]+)"', x))] or [u for q in dict.fromkeys(re.findall(r'href="(/dataset/[^"]+/resource/[0-9a-f-]{36})"', x)) for u in re.findall(r'href="([^"]+/download/[^"]+)"', _page(B + q))]
            lic = re.search(r"(?is)license.{0,200}?>([^<]*(?:Open|Creative)[^<]*)<", x); print(f"[in] fichiers {[f[-70:] for f in F]} ; licence {lic.group(1).strip() if lic else None}", flush=True)
            F = [urllib.parse.urljoin(B, f) for f in F if f.lower().split("?")[0].endswith((".csv", ".zip", ".gz", ".parquet"))]
            if F and all(permis(f) for f in F):
                ok = F; break
        except Exception as e:
            print(f"[in] {B} : {type(e).__name__} {str(e)[:200]}", flush=True)
    if not ok:
        raise RuntimeError("in : fichier introuvable ou interdit")
    P = []
    for i, f in enumerate(dict.fromkeys(ok)):
        telecharger(f, f"/tmp/in{i}"); d = pd.read_parquet(f"/tmp/in{i}") if f.endswith("parquet") else pd.read_csv(f"/tmp/in{i}", dtype=str, on_bad_lines="skip", low_memory=False, compression="zip" if f.endswith("zip") else "gzip" if f.endswith("gz") else None)
        d.columns = [c.lower().strip() for c in d.columns]; print(f"[in] {f[-60:]} : {len(d)} lignes, {list(d.columns)}", flush=True)
        if {"llpin", "llp_name"} <= set(d.columns):   # sociétés à responsabilité limitée (LLP) ; jamais les associés
            d = d.rename(columns={"llpin": "cin", "llp_name": "company_name", "llp_status": "company_status", "incorporation_date": "registration_date"}); d["company_class"] = "Limited Liability Partnership"
        if {"cin", "company_name"} <= set(d.columns):
            P.append(d)
    d = pd.concat(P, ignore_index=True); d["cin"] = d["cin"].str.strip().str.upper(); d = d[d["cin"].str.len().between(7, 21) & d["company_name"].notna()].drop_duplicates("cin", keep="last"); print(f"[in] {len(d)} sociétés ; statuts {d['company_status'].value_counts().head(15).to_dict()} ; classes {d['company_class'].value_counts().head(8).to_dict() if 'company_class' in d else None} ; catégories {d['company_category'].value_counts().head(8).to_dict() if 'company_category' in d else None}", flush=True)
    if len(d) < 200000:
        raise RuntimeError(f"in : {len(d)} sociétés, trop peu")
    deb = pd.to_datetime(d["registration_date"], errors="coerce"); print(f"[in] immatriculées du {deb.min()} au {deb.max()}", flush=True); adr = d.get("company_address", pd.Series(None, index=d.index)).astype(str)
    st = d["company_status"].fillna("").str.lower(); o = pd.DataFrame({"numero": d["cin"], "numero_registre": d["cin"], "nom": d["company_name"].str.strip(), "forme_brute": d.get("company_class", d.get("company_type")), "statut": st.map(lambda s: "radie" if re.search(r"strike|struck|dissol|amalgam|liquidated", s) else "autre"), "date_debut": deb.dt.strftime("%Y-%m-%d"), "code_postal": adr.str.extract(r"(\d{6})(?!.*\d{6})", expand=False), "ville": d.get("state_name", pd.Series(None, index=d.index)).astype(str).str.title(), "individuelle": False, "pays": "in"})
    o["id"] = "in:" + o["numero"]; o["source"] = "Inde, Ministry of Corporate Affairs, Company Registrations 2016-2023 (India Data Portal)"; o["licence"] = "Open Data Commons Attribution License (ODC-By)"
    ecrire("in", avec_gleif("in", o.reset_index(drop=True)), {"etat": str(deb.max())[:10], "partiel": True, "note": "sociétés immatriculées de 2016 à 2023 seulement ; situation actuelle non connue ; la ville est l'État indien"})


def malawi():
    """23.12 : Malawi, liste officielle des fournisseurs inscrits (PPDA, PDF de juillet 2024, inscriptions valables jusqu'en 2025). PARTIEL et ANCIEN : statut « autre ». Noms sans mot d'entreprise écartés ; adresse non gardée, seulement la ville quand elle est reconnue."""
    import hashlib
    L, _ = pdf_tables("https://ppda.mw/storage/documents/resources/List%20of%20Registered%20Suppliers.pdf", "/tmp/mw.pdf"); V = "Lilongwe|Blantyre|Mzuzu|Zomba|Limbe|Mangochi|Kasungu|Salima|Karonga|Balaka|Dedza|Mchinji|Ntcheu|Liwonde|Nkhotakota|Mulanje|Thyolo|Rumphi|Mzimba|Chikwawa|Nsanje|Dowa|Ntchisi|Machinga|Phalombe|Chiradzulu|Mwanza|Neno|Luchenza|Nkhata Bay|Chitipa|Likoma"
    R = [(l[0], l[1], l[2]) for l in L if len(l) >= 3 and re.search(r"\d+/\d+/20\d\d", l[2]) and len(l[0]) > 2]; d = pd.DataFrame(R, columns=["nom", "lieu", "fin"]).drop_duplicates("nom")
    mot = d["nom"].map(lambda n: bool(SOCIETE.search(n) or re.search(r"(?i)\b(?:builders?|works|shop|house|furniture|products?|distributors?|dealers?|centre|center|workshop|electrical\w*|electronics?|hardware|agro\w*|farm\w*|studios?|press|print\w*|designs?|architects?|tours|travels?|media|mart|sales|hire|machinery|bakery|restaurant|catering|lodge|civil|plumb\w*|garage|auto\w*|motors?|computers?|digital|tech\w*|network\w*|academy|institute|school|college|foods?|medicals?|equipments?|books\w*|stationer\w*|garments?|tailor\w*|textiles?|clean\w*|security|energy|solar|water|drilling|events?|graphics|commodities|merch\w*|general|cars?|spares|fashions?|wear|creations?|properties|estates?|logistics|vision|global|africa|malawi)\b", n)))
    print(f"[mw] {len(d)} fournisseurs, {int(mot.sum())} entreprises, {int((~mot).sum())} noms écartés", flush=True); d = d[mot]
    if len(d) < 2000:
        raise RuntimeError("mw : liste jugée incomplète")
    f = d["nom"]; o = pd.DataFrame({"numero": f.map(lambda n: "PPDA-" + hashlib.sha1(re.sub(r"\W+", "", n.upper()).encode()).hexdigest()[:12]), "numero_registre": None, "nom": f, "forme_brute": "(entreprise, forme non précisée)", "statut": "autre", "ville": d["lieu"].str.extract(f"(?i)({V})", expand=False).str.title(), "individuelle": False, "pays": "mw"}).drop_duplicates("numero")
    o.loc[o["nom"].str.contains(r"(?i)\b(?:limited|ltd)\b"), "forme_brute"] = "Limited company"; o["id"] = "mw:" + o["numero"]; o["source"] = "Malawi, PPDA, List of Registered Suppliers (juillet 2024)"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("mw", avec_gleif("mw", o.reset_index(drop=True)), {"etat": "2024-07", "partiel": True, "note": "fournisseurs de l'État inscrits en 2024 seulement ; situation actuelle non connue"})


def ohada():
    """23.12 : fichier régional du registre du commerce (RCCM) de l'OHADA, 17 pays d'Afrique : liste publique des personnes morales et des coopératives (rccm.ohada.org, « mettre à la disposition du public une information officielle » ; pas de robots.txt, aucune condition publiée).
    On lit ce que la page affiche : dénomination, numéro RCCM, forme, date de saisie, état, commune. Jamais les personnes physiques ni les dirigeants. PARTIEL : chaque pays ne transmet qu'une part de son registre.
    Les bases existantes (Cameroun, Togo, Niger, Guinée…) sont complétées, jamais remplacées."""
    import html as H
    B = "https://rccm.ohada.org/prsCompany/"; U = B + "getAjaxBootGridList"
    try:
        get("https://rccm.ohada.org/robots.txt", 60); libre = permis(U); print(f"[ohada] robots.txt présent, permis : {libre}", flush=True)
    except urllib.error.HTTPError as e:   # 404 = absent, donc permis
        libre = e.code == 404; print(f"[ohada] robots.txt : HTTP {e.code} {dict(e.headers).get('Server')} {re.sub(r'<[^>]*>|[ ]{2,}', ' ', e.read(1500).decode('utf-8', 'replace'))[:300]!r}", flush=True)
    if not libre:
        raise RuntimeError("ohada : robots.txt interdit ou illisible, rien n'est lu")
    av = r2_json("ohada-avance/etat.json") or {}   # lecture reprise si le passage précédent a été coupé (moins de 3 jours)
    if av.get("jour", "") < (pd.Timestamp.now() - pd.Timedelta(days=3)).strftime("%Y-%m-%d") or av.get("fini"):
        av = {}
    V = av.get("V") or {}; attendu = 0; propre = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]*>", " ", str(s or "")))).strip()
    pages = dict(av.get("pages") or {}); N = av.get("taille") or 100; sautees = list(av.get("sautees") or [])
    if N == 500:   # pages de 500 trop lourdes pour le site (délais dépassés) : on repart à la même ligne par pages de 100
        N = 100; pages = {t: 5 * n for t, n in pages.items()}; av["pages"] = pages; sautees = [[t, 5 * n - k] for t, n in sautees for k in range(5)]
    depart = time.time(); depart = time.time()   # le site met environ 100 s par demande quelle que soit la page : 500 lignes d'un coup ne répondent pas (23.12)
    garder = lambda: r2().put_object(Bucket="openfirm-site", Key="_state/europe/ohada-avance/etat.json", Body=json.dumps({"jour": time.strftime("%Y-%m-%d"), "taille": N, "pages": pages, "sautees": sautees, "V": V}, ensure_ascii=False).encode())
    for t in ("M", "K"):
        i = (av.get("pages") or {}).get(t, 0) + 1; total = None
        while total is None or (i - 1) * N < total:
            if time.time() - depart > 4.5 * 3600:
                garder(); raise RuntimeError(f"ohada : {len(V)} lues, avancement gardé, à relancer pour la suite")
            c = {"current": i, "rowCount": N, "searchPhrase": "", "typePrs": t, **{k: "" for k in ("companyShortName", "companyName", "nRccm", "refDos", "active", "ident", "typeLegalForm", "tradeName")}}
            t0 = time.time()
            for k in range(4):
                time.sleep(1.2 if not k else 40 * k)
                try:
                    q = urllib.request.Request(U, data=urllib.parse.urlencode(c).encode(), headers={**UA, "X-Requested-With": "XMLHttpRequest", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"})
                    with urllib.request.urlopen(q, timeout=300) as r:
                        j = json.loads(r.read())
                    break
                except urllib.error.HTTPError as e:
                    if e.code in (401, 403, 429):
                        raise RuntimeError(f"ohada : le site répond {e.code}, arrêt")
                    print(f"[ohada] {t} page {i} : HTTP {e.code}", flush=True)
                except Exception as e:
                    print(f"[ohada] {t} page {i} : {type(e).__name__}", flush=True)
            else:
                sautees.append([t, i]); print(f"[ohada] {t} page {i} sautée après 4 essais", flush=True)
                if total is None or sautees[-3:] == [[t, i - 2], [t, i - 1], [t, i]]:   # le site ne répond plus : on garde et on s'arrête
                    sautees = [q for q in sautees if q[0] != t or q[1] < i - 2]; pages[t] = max(0, i - 3); garder(); raise RuntimeError(f"ohada : {t} page {i} sans réponse, {len(V)} lues gardées, à relancer")
                pages[t] = i; i += 1; continue
            if total is None:
                total = int(j["total"]); attendu += total; print(f"[ohada] type {t} : {total} annoncées", flush=True)
            for l in j["rows"]:
                V[l["id"]] = [propre(l.get(k)) for k in ("companyName", "nRccm", "typeLegalForm", "dateEntry", "active", "address")] + [t]
            if not j["rows"]:
                break
            pages[t] = i
            if i == 1 and len(j["rows"]) < min(N, total):   # le site limite la taille : on suit la sienne
                N = len(j["rows"]); print(f"[ohada] taille de page ramenée à {N}", flush=True)
            if i < 6 or i % 10 == 0:
                garder(); print(f"[ohada] {t} page {i} : {len(V)} lues, {time.time() - t0:.0f} s la page", flush=True)
            i += 1
    r2().put_object(Bucket="openfirm-site", Key="_state/europe/ohada-avance/etat.json", Body=json.dumps({"jour": time.strftime("%Y-%m-%d"), "fini": True}).encode())
    if len(V) < 0.9 * attendu:
        raise RuntimeError(f"ohada : {len(V)} lues sur {attendu}, incomplet")
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["ref", "nom", "rccm", "forme", "saisie", "etat", "adresse", "type"])
    d["cc"] = d["ref"].str[:2].str.lower(); d = d[d["nom"].ne("")]
    print(f"[ohada] {len(V)} lues sur {attendu} ; pays {d['cc'].value_counts().to_dict()} ; états {d['etat'].str.replace(r'[|0-9(].*', '', regex=True).str.strip().value_counts().head(8).to_dict()} ; formes {d['forme'].value_counts().head(20).to_dict()}", flush=True)
    s = pd.to_datetime(d["saisie"], format="%d/%m/%y", errors="coerce"); an = d["rccm"].str.extract(r"-((?:19|20)\d\d)-", expand=False)
    d["debut"] = s.dt.strftime("%Y-%m-%d").where(s.dt.strftime("%Y").eq(an))   # date de saisie = immatriculation seulement si l'année est celle du numéro
    v = d["adresse"].str.split(",").str[-1].str.strip(); d["ville"] = v.where(~v.str.lower().isin(["null", "", "n/a"]) & v.str.fullmatch(r"[^\d]{2,40}").fillna(False))
    ex = d["etat"].str.lower(); d["statut"] = "autre"; d.loc[ex.str.startswith("immatricul"), "statut"] = "actif"; d.loc[ex.str.contains("radi|dissou|clôtur"), "statut"] = "radie"
    cle = lambda x: x.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True); faits = []; pays17 = OHADA17; os.makedirs(f"{SORTIE}/ohada", exist_ok=True)
    for cc, g in d.groupby("cc"):
        if cc not in pays17:
            print(f"[ohada] préfixe {cc} inconnu : {len(g)} lignes laissées", flush=True); continue
        o = pd.DataFrame({"numero": g["rccm"].where(g["rccm"].ne(""), g["ref"]), "nom": g["nom"], "forme_brute": g["forme"], "statut": g["statut"], "date_debut": g["debut"], "ville": g["ville"], "pays": cc, "individuelle": False}).drop_duplicates("numero")
        o["numero_registre"] = o["numero"]; o["id"] = cc + ":" + o["numero"]; o["source"] = "OHADA, fichier régional du RCCM"; o["licence"] = "publication officielle, aucune licence écrite"
        o.reindex(columns=COLS).to_parquet(f"{SORTIE}/ohada/{cc}.parquet", index=False, compression="zstd")
        try:
            r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", f"/tmp/a-{cc}.parquet"); a = pd.read_parquet(f"/tmp/a-{cc}.parquet")
        except Exception as e:
            if "404" not in str(e):   # base peut-être présente : ne pas risquer de l'écraser
                print(f"[{cc}] ÉCHEC : base existante illisible ({type(e).__name__}), rien n'est écrit", flush=True); continue
            a = None
        if a is not None:
            a = a[~a["source"].fillna("").str.contains("GLEIF|OHADA")]
        if a is not None and len(a):   # la base nationale garde ses lignes ; l'OHADA n'ajoute que les sociétés absentes
            n0 = len(o); o = o[~cle(o["numero"]).isin(set(cle(a["numero"])) | set(cle(a["numero_registre"])) - {""}) & ~cle(o["nom"]).isin(set(cle(a["nom"])))]
            print(f"[{cc}] base existante {len(a)} lignes, OHADA {n0}, {len(o)} ajoutées", flush=True); o = pd.concat([a.drop(columns=["lei"], errors="ignore"), o], ignore_index=True)
        try:
            ecrire(cc, avec_gleif(cc, o.reset_index(drop=True)), {"partiel": True, "note": "fichier régional OHADA : seulement les sociétés transmises par le pays" + (", en plus de la source nationale" if a is not None and len(a) else "")}); faits.append(cc)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__} {e}", flush=True)
    print(f"[ohada] écrits : {faits}", flush=True)
    if not faits:
        raise RuntimeError("ohada : aucun pays écrit")


def philippines_ouvert():
    """23.12 : Philippines, portail « PhilGEPS Open Data » (open.philgeps.gov.ph, pas de robots.txt, aucune clause contre la reprise dans les conditions) : fournisseurs inscrits, recherche publique par mot du nom, réponse entière sans plafond.
    PARTIEL : fournisseurs de l'État seulement. Numéro SEC gardé quand il est affiché. Consultants particuliers et noms sans mot d'entreprise écartés ; permis et attestations fiscales non gardés. (philgeps.gov.ph répond 500 sur robots.txt : non lu.)"""
    import hashlib, html as H
    B = "https://open.philgeps.gov.ph"; A = f"{B}/analytics/load/merchantInfo"; U = f"{B}/analytics/merchant/load/"
    if not (permis(A) and permis(U)):
        raise RuntimeError("ph : interdit par robots.txt")
    MOTS = "inc corp company cooperative opc ltd limited partnership foundation association trading enterprise construction builders marketing service general suppl store shop pharma hotel resort center industr printing hospital clinic medical laborator catering restaurant food computer system technolog solution motor auto engineer consult contract develop manufactur transport logistic agri farm water power energy electr security insurance travel tours media design furniture hardware school college universit bank holding international group venture merchandis distribut product equipment dealer garments graphics publishing ".split()
    V = {}; ech = []; propre = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]*>", " ", s))).strip(); debut = time.time()
    for m in MOTS:
        for k in range(4):
            time.sleep(4 if not k else 60 * k)
            try:
                t = re.search(r"template:\s*'([^']+)'", get(A, 90).decode("utf-8", "replace")).group(1); time.sleep(1)
                with urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode({"template": t, "keyword": m}).encode(), headers={**UA, "X-Requested-With": "XMLHttpRequest", "Referer": A}), timeout=300) as r:
                    x = r.read().decode("utf-8", "replace")
                break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    raise RuntimeError(f"ph : le site répond {e.code}, arrêt")
                print(f"[ph] « {m} » : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[ph] « {m} » : {type(e).__name__}", flush=True)
        else:
            ech.append(m); continue
        n0 = len(V); n = 0
        for nom, forme, reste in re.findall(r"(?s)<td><a[^>]*>(.*?)</a>(.*?)</td>\s*<th>(.*?)</th>", x):
            nom, forme, reste = propre(nom), propre(forme), propre(reste); n += 1; s = re.search(r"SEC:\s*([A-Z0-9-]{5,20})", reste); d = re.search(r"Approved Date:\s*(\d{4})/(\d\d)/(\d\d)", reste)
            V.setdefault((nom.upper(), forme), [nom, forme, s.group(1) if s else None])
        print(f"[ph] « {m} » : {n} réponses, {len(V) - n0} nouvelles ; cumul {len(V)}", flush=True)
    print(f"[ph] {len(V)} fournisseurs en {int(time.time() - debut)} s ; mots sans réponse {ech}", flush=True)
    if len(ech) > 8 or len(V) < 40000:
        raise RuntimeError("ph : liste jugée incomplète")
    d = pd.DataFrame(V.values(), columns=["nom", "forme", "sec"]); print(f"[ph] formes {d['forme'].value_counts().head(12).to_dict()}", flush=True)
    seul = d["forme"].str.contains(r"(?i)sole|single"); d = d[~d["forme"].str.contains(r"(?i)individual|consultant") & (~seul | d["nom"].map(lambda n: bool(SOCIETE.search(n))))]
    o = pd.DataFrame({"numero": ["PHILGEPS-" + hashlib.sha1((re.sub(r"\W+", "", n.upper()) + "|" + f).encode()).hexdigest()[:12] for n, f in zip(d["nom"], d["forme"])], "numero_registre": d["sec"], "nom": d["nom"], "forme_brute": d["forme"], "statut": "autre", "individuelle": d["forme"].str.contains(r"(?i)sole|single"), "pays": "ph"}).drop_duplicates("numero")
    print(f"[ph] {len(o)} gardés, dont {int(o['numero_registre'].notna().sum())} avec numéro SEC", flush=True)
    o["id"] = "ph:" + o["numero"]; o["source"] = "Philippines, PS-PhilGEPS Open Data, Registered Merchants"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("ph", avec_gleif("ph", o.reset_index(drop=True)), {"partiel": True, "note": "fournisseurs de l'État inscrits seulement ; situation au registre non connue"})


def etat_monde():
    """Lecture seule : total, actives, date et caractère partiel de chaque base (comptes seulement), pour le tableau de suivi. N'écrit rien."""
    c = r2(); P = []; t = None
    while True:
        r = c.list_objects_v2(Bucket="openfirm-site", Prefix="_state/europe/", Delimiter="/", **({"ContinuationToken": t} if t else {}))
        P += [x["Prefix"].split("/")[-2] for x in r.get("CommonPrefixes", [])]; t = r.get("NextContinuationToken")
        if not t:
            break
    for p in sorted(P):
        s = r2_json(f"{p}/stats.json")
        if s:
            print("ETAT " + json.dumps([p, s.get("total"), s.get("actives"), s.get("lu_le"), "socle" if "GLEIF" in (s.get("source") or "") else "partiel" if s.get("partiel") else "", (s.get("note") or "")[:90]], ensure_ascii=False), flush=True)
        else:
            print(f"ETAT-SANS {p}", flush=True)


def sondes133():   # 23.12 (3h) : listes fiscales et fournisseurs, pays encore sans source ; structure seulement
    grouper([
        ("it", ["https://www.rna.gov.it/open-data/aiuti", "https://www.rna.gov.it/open-data", "https://www.rna.gov.it/"]),
        ("xk", ["https://opendata.rks-gov.net/", "https://arbk.rks-gov.net/", "https://e-prokurimi.rks-gov.net/"]),
        ("rs", ["https://data.gov.rs/sr/datasets/?q=privredna", "https://data.gov.rs/api/1/datasets/?q=privredni&page_size=20", "https://jnportal.ujn.gov.rs/"]),
        ("my", ["https://cims.cidb.gov.my/smis/regcontractor/reglocalsearchcontractor.vbhtml", "https://data.gov.my/data-catalogue", "https://www.cidb.gov.my/"]),
        ("ke", ["https://tenders.go.ke/suppliers", "https://tenders.go.ke/", "https://egpkenya.go.ke/"]),
        ("tz", ["https://nest.go.tz/suppliers", "https://nest.go.tz/"]),
        ("sc", ["https://src.gov.sc/", "https://src.gov.sc/vat-registered-businesses/", "https://www.src.gov.sc/pages/vat.aspx"]),
        ("ma", ["https://data.gov.ma/data/fr/dataset?q=entreprises", "https://www.marchespublics.gov.ma/"]),
        ("dz", ["https://sidjilcom.cnrc.dz/", "https://www.cnrc.dz/"]),
        ("om", ["https://etendering.tenderboard.gov.om/product/publicDash?viewFlag=NewTenders", "https://etendering.tenderboard.gov.om/product/ReportAction?eventFlag=RegisteredVendorsReport"]),
        ("qa", ["https://monaqasat.mof.gov.qa/", "https://www.data.gov.qa/explore/?q=companies"]),
        ("bh", ["https://www.tenderboard.gov.bh/", "https://www.data.gov.bh/explore/?q=company"]),
        ("sa", ["https://open.data.gov.sa/ar/datasets?q=شركات", "https://tenders.etimad.sa/"]),
        ("tr", ["https://data.tuik.gov.tr/", "https://www.kap.org.tr/tr/bist-sirketler"]),
        ("eg", ["https://etenders.gov.eg/", "https://www.fra.gov.eg/"]),
        ("mv", ["https://www.mira.gov.mv/", "https://www.mira.gov.mv/TaxpayerSearch.aspx", "https://business.egov.mv/"]),
        ("tt", ["https://www.ird.gov.tt/vat-registrants", "https://oprtt.org/", "https://www.ird.gov.tt/"]),
        ("bw", ["https://www.burs.org.bw/", "https://www.burs.org.bw/index.php/tax/vat"]),
        ("ls", ["https://www.rsl.org.ls/", "https://www.lra.org.ls/"]),
        ("sz", ["https://www.ers.org.sz/", "https://www.sra.org.sz/"]),
        ("zm", ["https://www.zra.org.zm/", "https://www.zppa.org.zm/"]),
        ("vu", ["https://customsinlandrevenue.gov.vu/", "https://tenders.gov.vu/"]),
        ("pg", ["https://www.irc.gov.pg/", "https://www.procurement.gov.pg/"]),
        ("gy", ["https://www.gra.gov.gy/", "https://www.gra.gov.gy/business/vat/registered-vat-businesses/", "https://www.gra.gov.gy/list-of-vat-registrants/"]),
        ("ag", ["https://ird.gov.ag/", "https://ird.gov.ag/registered-businesses/"]),
        ("kn", ["https://www.sknird.com/", "https://www.sknird.com/vat-registered-businesses/"]),
        ("gd", ["https://ird.gd/", "https://ird.gd/vat-registered-businesses/"]),
        ("bz", ["https://bts.gov.bz/", "https://bts.gov.bz/gst-registered-businesses/"]),
        ("sr", ["https://belastingdienst.sr/", "https://www.surinamechamber.com/"]),
        ("aw", ["https://www.impuesto.aw/", "https://www.arubachamber.com/"]),
        ("cv", ["https://www.dnre.gov.cv/", "https://portondinosilhas.gov.cv/", "https://www.arap.cv/"]),
        ("st", ["https://gue.gov.st/", "https://impostos.gov.st/", "https://financas.gov.st/"]),
        ("sl", ["https://www.nra.gov.sl/", "https://www.nra.gov.sl/gst-registered-businesses", "https://www.nppa.gov.sl/"]),
        ("gm", ["https://www.gra.gm/", "https://www.gra.gm/vat-registered-businesses"]),
        ("er", ["https://shabait.com/"]), ("dj", ["https://www.odpic.dj/", "https://www.ccd.dj/", "https://guichet-unique.dj/"]),
        ("mm", ["https://www.dica.gov.mm/", "https://www.ird.gov.mm/"]),
        ("pk", ["https://www.pec.org.pk/", "https://www.fbr.gov.pk/"]),
        ("lb", ["https://www.ppa.gov.lb/", "http://www.finance.gov.lb/"]),
        ("ye", ["https://moit.gov.ye/"]), ("ly", ["https://www.economy.gov.ly/", "https://ltnet.net/"]), ("sd", ["https://www.tax.gov.sd/"]), ("ss", ["https://mojca.gov.ss/", "https://nra.gov.ss/"]),
        ("ki", ["https://www.mcic.gov.ki/", "https://mfep.gov.ki/"]), ("pw", ["https://www.palaufinance.gov.pw/", "https://www.fic.pw/"]), ("tv", ["https://finance.gov.tv/"]),
        ("mp", ["https://finance.gov.mp/", "https://commerce.gov.mp/"]), ("as", ["https://www.americansamoa.gov/"]), ("ms", ["https://customs.gov.ms/", "https://www.gov.ms/"]), ("sh", ["https://www.sainthelena.gov.sh/"]), ("tc", ["https://www.gov.tc/"]), ("vg", ["https://www.bvifsc.vg/regulated-entities"]), ("ky", ["https://www.cima.ky/search-entities-cima"]), ("bm", ["https://www.bma.bm/regulated-entities"]),
        ("je", ["https://www.jerseyfsc.org/industry/regulated-entities/", "https://sts-prod.jerseyfsc.org/"]), ("gg", ["https://www.gfsc.gg/regulated-entities", "https://portal.guernseyregistry.com/"]), ("im", ["https://www.iomfsa.im/register-search/"]), ("gi", ["https://www.fsc.gi/regulated-entities"]),
    ], 12)


def malaisie():
    """23.12 : Malaisie, registre public des entreprises du bâtiment (CIDB, cims.cidb.gov.my ; robots.txt n'écarte pas cette page, aucun captcha) : nom, État, district, inscription en cours ou expirée. PARTIEL : le registre des sociétés (SSM) est payant.
    Une page de 1 000 lignes toutes les trois secondes. Téléphone et télécopie jamais gardés ; noms sans mot d'entreprise écartés (peut-être des particuliers)."""
    U = "https://cims.cidb.gov.my/smis/regcontractor/reglocalsearchcontractor.vbhtml"
    if not permis(U):
        raise RuntimeError("my : interdit par robots.txt")
    V = {}
    for val, st in (("1", "actif"), ("2", "autre")):
        i = 1; n = 1; tot = 0; lu = 0
        while i <= n:
            c = {"comName": "", "ComState": "", "ComCategoryID": "", "CidbRegno": "", "ComDistrict": "", "ComSpecID": "", "ComGradeID": "", "seltype": "1", "selvalidity": val, "ssmno": "", "btnfilter": "Carian", "hdnpagesize": "1000", "hdnctpage": str(i), "hdntotpage": "0", "hdnsortcol": "ComName", "hdnsortdir": "0", "hdntotalrecs": "0", "hdnexportopts": "", "txtgoto": "", "selpagesize": "1000"}
            for k in range(5):
                time.sleep(3 if not k else 45 * k)
                try:
                    with urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode(c).encode(), headers={**UA, "Referer": U}), timeout=180) as r:
                        x = r.read().decode("utf-8", "replace")
                    L = re.findall(r'(?s)<tr>((?:(?!</tr>).)*?data-flag="([0-9a-f-]{36})".*?)</tr>', x)
                    if L or i == n > 1:
                        break
                except urllib.error.HTTPError as e:
                    if e.code in (401, 403, 429):
                        raise RuntimeError(f"my : le site répond {e.code}, arrêt")
                    print(f"[my] page {i} : HTTP {e.code}", flush=True)
                except Exception as e:
                    print(f"[my] page {i} : {type(e).__name__}", flush=True)
            else:
                raise RuntimeError(f"my : page {i} sans réponse, rien n'est écrit")
            if i == 1:
                h = lambda q: int((re.search(rf'<input[^>]*name="{q}"[^>]*value="(\d+)"', x) or re.search(rf'<input[^>]*value="(\d+)"[^>]*name="{q}"', x)).group(1)); n, tot = h("hdntotpage"), h("hdntotalrecs"); print(f"[my] {st} : {tot} annoncées, {n} pages", flush=True)
            for l, f in L:
                q = _lignes_html("<tr>" + l + "</tr>")[0]; lu += 1
                V.setdefault(f, [q[1], q[2], q[3], q[4], st])
            if i % 50 == 0:
                print(f"[my] {st} page {i} : {len(V)}", flush=True)
            i += 1
        if lu < tot * 0.97:
            raise RuntimeError(f"my : {lu} lignes lues sur {tot}")
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["ref", "nom", "grade", "etat", "district", "st"]); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip()
    mot = d["nom"].map(lambda n: bool(SOCIETE.search(n) or re.search(r"(?i)\b(?:s\.?/?b|sdn|bhd|plt|resources?|jaya|maju|bina|binaan|empire|works?|karya|perniagaan|pembinaan|kejuruteraan|usaha|usahawan|global|builders?|development|contractors?|kontraktor|electrical|elektrik|elektrikal|mechanical|machinery|maintenance|landscape|renovation|design\w*|decor\w*|interior|aircond\w*|air-cond|cool\w*|power|energy|steel|metal|welding|plumbing|management|marketing|network|synergy|sinar|cahaya|utama|perkasa|gemilang|warisan|niaga|perusahaan|koperasi|syarikat|pertubuhan|concept|creative|creation|legacy|venture|vision|mega|multi\w*|prima|teknik|techni\w*|tech|teknologi|serv[ia]s|sales|hardware|home|land|properties|one|city|projects?|partners?|team|bersatu|sejahtera|bestari|permai|abadi|setia|jati|murni|integrated|dynamic|logistic\w*|tools|rental|hire|glass|aluminium|furniture|kitchen|roof\w*|paint\w*|piling|crane|scaffold\w*|security|solar|water|pump|fire|lift|communications?|telecom\w*|civil|structure|infra\w*|consortium)\b", n)))
    pers = d["nom"].str.contains(r"(?i)\b(?:bin|binti|bt|a/l|a/p)\b") & ~d["nom"].str.contains(r"(?i)enterprise|sdn|construction|trading"); print(f"[my] {len(d)} entreprises, {int((~mot).sum())} noms sans mot d'entreprise et {int((mot & pers).sum())} noms de personnes écartés ; États {d['etat'].value_counts().head(16).to_dict()} ; inscriptions {d['st'].value_counts().to_dict()}", flush=True); d = d[mot & ~pers]
    d = d.sort_values("st").assign(k=d["nom"].str.upper().str.replace(r"\W+", "", regex=True) + "|" + d["etat"]).drop_duplicates("k"); print(f"[my] {len(d)} après regroupement des inscriptions répétées", flush=True)
    f = d["nom"]; o = pd.DataFrame({"numero": "CIDB-" + d["ref"].str.replace("-", "").str[:16], "numero_registre": None, "nom": f, "forme_brute": "(entreprise, forme non précisée)", "statut": d["st"], "ville": d["district"].str.title().where(d["district"].ne("")), "individuelle": None, "pays": "my"})
    o.loc[f.str.contains(r"(?i)\bSDN\b"), "forme_brute"] = "Sendirian Berhad (Sdn. Bhd.)"; o.loc[f.str.contains(r"(?i)\b(?:BERHAD|BHD)\b") & ~f.str.contains(r"(?i)\bSDN|SENDIRIAN"), "forme_brute"] = "Berhad (Bhd.)"; o.loc[f.str.contains(r"(?i)\bPLT\b"), "forme_brute"] = "Perkongsian Liabiliti Terhad (PLT)"
    o = o.drop_duplicates("numero"); o["id"] = "my:" + o["numero"]; o["source"] = "Malaisie, CIDB, registre des entreprises du bâtiment"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("my", avec_gleif("my", o.reset_index(drop=True)), {"partiel": True, "note": "entreprises du bâtiment seulement (CIDB) ; actif veut dire inscription CIDB en cours ; la ville est le district"})


def sondes134():   # 23.12 (3h20) : registres publics d'entreprises du bâtiment et listes voisines, pays encore sans source ; structure seulement
    grouper([
        ("za", ["https://portal.cidb.org.za/RegisterOfContractors/", "https://registers.cidb.org.za/PublicContractors/ContractorSearch", "https://www.cidb.org.za/"]),
        ("ke", ["https://nca.go.ke/contractors/", "https://nca.go.ke/online-services/search-registered-contractors/", "https://www.nca.go.ke/"]),
        ("tz", ["https://www.crb.go.tz/contractors", "https://www.crb.go.tz/", "https://nest.go.tz/tenders/awarded-contracts"]),
        ("vn", ["https://nangluchdxd.gov.vn/Tochuc", "https://nangluchdxd.gov.vn/"]),
        ("pk", ["https://verification.pec.org.pk/v/constructor", "https://www.pec.org.pk/registration/constructors-operators/", "https://www.pec.org.pk/downloads/"]),
        ("tr", ["https://yambis.csb.gov.tr/", "https://www.ito.org.tr/tr/bilgi-bankasi/firma-bilgileri"]),
        ("zm", ["https://www.ncc.org.zm/contractors/", "https://www.ncc.org.zm/"]),
        ("bw", ["https://www.ppra.co.bw/registered-contractors", "https://www.cipa.co.bw/"]),
        ("np", ["https://bolpatra.gov.np/egp/", "https://www.dor.gov.np/"]),
        ("bd", ["https://www.eprocure.gov.bd/resources/common/AllTenders.jsp?h=t", "https://www.eprocure.gov.bd/"]),
        ("eg", ["https://tasheed.org/", "https://www.tasheed.org/members"]),
        ("jo", ["https://www.jcca.org.jo/", "https://www.jcca.org.jo/Contractors"]),
        ("sa", ["https://contractors.sca.sa/", "https://muqawil.org/ar/contractors", "https://muqawil.org/en/contractors"]),
        ("kw", ["https://capt.gov.kw/en/", "https://capt.gov.kw/en/companies/"]),
        ("qa", ["https://www.qatarchamber.com/", "https://qatarcid.com/"]),
        ("ae", ["https://www.dubaichambers.com/", "https://www.moec.gov.ae/en/national-economic-register"]),
        ("lb", ["https://www.ccib.org.lb/", "https://www.lebanon-industry.gov.lb/"]),
        ("et", ["https://etrade.gov.et/", "https://www.mot.gov.et/", "https://egp.gov.et/"]),
        ("rw", ["https://www.rppa.gov.rw/", "https://www.rdb.rw/"]),
        ("kh", ["https://www.moc.gov.kh/", "https://www.tax.gov.kh/en/gdtnotification"]),
        ("mm", ["https://www.myco.dica.gov.mm/", "https://www.ird.gov.mm/", "https://www.mpa.gov.mm/"]),
        ("mg", ["https://www.impots.mg/", "https://edbm.mg/"]),
        ("mr", ["https://www.guichetunique.mr/", "https://impots.gov.mr/", "https://armp.mr/"]),
        ("dz", ["https://sidjilcom.cnrc.dz/web/cnrc/recherche-de-base", "https://www.andi.dz/"]),
        ("tm", ["https://exchange.gov.tm/", "https://www.minfin.gov.tm/"]),
        ("sm", ["https://www.agency.sm/", "https://www.registroimprese.sm/"]),
        ("mc", ["https://www.monacochamber.mc/", "https://www.ccaf.mc/"]),
        ("rs", ["https://pretraga.apr.gov.rs/", "https://data.gov.rs/sr/organizations/agentsija-za-privredne-registre/"]),
        ("me", ["https://www.cdb.me/", "https://cejn.gov.me/", "https://www.tax.gov.me/"]),
        ("xk", ["https://arbk.rks-gov.net/", "https://arbk.rks-gov.net/page.aspx?id=1,1", "https://krpp.rks-gov.net/"]),
        ("by", ["https://kartoteka.by/", "https://portal.nalog.gov.by/grp/", "https://egr.gov.by/api/swagger-ui.html"]),
        ("kg", ["https://zakupki.gov.kg/popp/view/order/list.xhtml", "https://register.minjust.gov.kg/"]),
        ("lr", ["https://lbr.gov.lr/"]), ("cv", ["https://www.igae.gov.cv/", "https://kiosk.gov.cv/"]), ("km", ["https://impots.gov.km/", "https://anpi-comores.km/"]),
        ("ht", ["https://dgi.gouv.ht/", "https://cnmp.gouv.ht/", "https://www.mci.gouv.ht/"]), ("sr", ["https://www.kkf.sr/"]), ("ni", ["https://www.nicaraguacompra.gob.ni/", "https://www.dgi.gob.ni/"]), ("ve", ["http://www.snc.gob.ve/", "http://declaraciones.seniat.gob.ve/"]),
        ("mv", ["https://mira.gov.mv/", "https://bandeyri.finance.gov.mv/"]), ("bn", ["https://www.mofe.gov.bn/", "https://www.roc.gov.bn/"]), ("ps", ["https://www.pcu.ps/", "https://www.shiraa.gov.ps/", "https://www.moec.gov.ps/"]), ("sy", ["http://www.moct.gov.sy/"]), ("af", ["https://afghanistan.acbr.gov.af/", "https://acbr.gov.af/", "https://ageops.net/"]), ("ir", ["https://rrk.ir/", "https://sajar.mporg.ir/"]),
        ("nz", ["https://www.nzbn.govt.nz/", "https://www.gets.govt.nz/", "https://catalogue.data.govt.nz/dataset?q=companies"]), ("cn", ["https://jzsc.mohurd.gov.cn/data/company", "http://www.ccgp.gov.cn/"]),
    ], 12)


MOTS_BTP = re.compile(r"(?i)\b(?:cc|pty|npc|\(pty\)|projects?|civils?|build\w*|plumb\w*|works?|general|develop\w*|properties|property|maintenance|electrical\w*|electric|resources?|electro\w*|paint\w*|roof\w*|cleaning|security|catering|enterprises?|logistics?|investments?|tradings?|management|solutions?|roads?|plant|hire|steel|weld\w*|renovat\w*|paving|landscap\w*|environmental|designs?|multi\w*|africa\w*|global|primary|co-?operative|co-op|sa|rsa|jv|sons|bros|brothers|group|fencing|earthworks?|mining|energy|water|power|air|fire|tiling|ceilings?|carpent\w*|cabinet\w*|concrete|structures?|infrastructure|consult\w*|professionals?|technical|tech\w*|network\w*|communications?|telecoms?|installations?|repairs?|refrigeration|cooling|aircon\w*|mechanical|instrumentation|automation|irrigation|drilling|boreholes?|pumps?|pipelines?|surfac\w*|marking|signs?|demolition|waste|refuse|gardens?|horticultur\w*|farming|agri\w*|supplies|supplier|distributors?|sales|events?|travel|transport|motors?|home|homes|housing|house|interiors?|kitchens?|glass|aluminium|furniture|creations?|concepts?|empire|holdings?|industries|industrial|manufactur\w*|fabricat\w*|corporation|business|women|youth|community|trust|partnership|(?:19|20)\d\d)\b|\d")


def _btp_garde(n):   # nom d'entreprise du bâtiment ; deux à quatre mots sans aucun mot d'entreprise = peut-être un particulier, écarté
    return bool(SOCIETE.search(n) or MOTS_BTP.search(n) or not re.fullmatch(r"[A-Za-zÀ-ÿ'.-]+(?: [A-Za-zÀ-ÿ'.-]+){1,3}", n))


def afrique_du_sud():
    """23.12 : Afrique du Sud, registre public des entreprises du bâtiment (CIDB, Register of Contractors, portal.cidb.org.za ; pas de robots.txt, aucun compte, aucun captcha). PARTIEL : le registre des sociétés (CIPC) demande un compte.
    La page affiche 20 lignes ; on demande la même liste par 500, une demande à la fois, en plusieurs passages si besoin. Numéro CRS, nom, état de l'inscription, province, ville ; aucune personne."""
    import base64, gzip as gz, http.cookiejar
    B = "https://portal.cidb.org.za"; A = B + "/RegisterOfContractors/"
    if not permis(A):
        raise RuntimeError("za : interdit par robots.txt")
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def lire(u, corps=None, h={}):
        with op.open(urllib.request.Request(u, data=corps, headers={**UA, "Accept-Encoding": "gzip", **h}), timeout=240) as r:
            b = r.read(); return (gz.decompress(b) if r.headers.get("Content-Encoding") == "gzip" else b).decode("utf-8", "replace")
    def ouvrir():
        import html as H
        x = lire(A); u = re.search(r'data-get-url="([^"]+)"', x).group(1); l = json.loads(base64.b64decode(H.unescape(re.search(r"""data-view-layouts=["']([^"']+)["']""", x).group(1))))[0]
        t = re.search(r"""value=["']([^"']+)["']""", lire(B + "/_layout/tokenhtml")).group(1); return B + u, l["Base64SecureConfiguration"], t
    L = Lente("za", [1], 1.5, 4.3 * 3600); V = L.e["vus"]; url, conf, jeton = ouvrir(); fini = False
    while time.time() - L.t0 < L.budget:
        i = L.e["file"][0]; j = None
        for k in range(5):
            L.attendre()
            try:
                j = json.loads(lire(url, json.dumps({"base64SecureConfiguration": conf, "sortExpression": "name ASC", "search": "", "page": i, "pageSize": 500, "pagingCookie": "", "filter": None, "metaFilter": None, "nlSearchFilter": "", "timezoneOffset": 0, "customParameters": []}).encode(), {"Content-Type": "application/json; charset=utf-8", "Accept": "application/json", "__RequestVerificationToken": jeton, "X-Requested-With": "XMLHttpRequest", "Referer": A}))
                if "Records" in j:
                    break
            except urllib.error.HTTPError as e:
                if e.code == 429:
                    L.garder(); raise RuntimeError("za : le site limite les demandes (429), avancement gardé")
                print(f"[za] page {i} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[za] page {i} : {type(e).__name__}", flush=True)
            time.sleep(30 * (k + 1)); url, conf, jeton = ouvrir()
        if not j or "Records" not in j:
            L.garder(); raise RuntimeError(f"za : page {i} sans réponse, avancement gardé")
        for r in j["Records"]:
            a = {q["Name"]: str(q.get("DisplayValue") or "").strip() for q in r["Attributes"]}
            V[a.get("nv_crsnumber") or r["Id"]] = [a.get("name", ""), a.get("statuscode", ""), a.get("nv_provinceid", ""), a.get("nv_cityid", "")]
        L.e["file"] = [i + 1]
        if i % 50 == 0:
            print(f"[za] page {i} : {len(V)} entreprises", flush=True)
        if time.time() - L.sauve > 900:
            L.garder()
        if not j.get("MoreRecords"):
            fini = True; break
    L.garder(); d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["crs", "nom", "etat", "province", "ville"]); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip(); d = d[d["nom"].str.len().gt(1)]; g = d["nom"].map(_btp_garde)
    print(f"[za] {'liste finie' if fini else 'temps écoulé'} à la page {L.e['file'][0]} : {len(d)} inscrits, {int((~g).sum())} noms sans mot d'entreprise écartés ; états {d['etat'].value_counts().head(6).to_dict()} ; provinces {d['province'].value_counts().head(12).to_dict()}", flush=True); d = d[g]; f = d["nom"]
    o = pd.DataFrame({"numero": "CRS-" + d["crs"], "numero_registre": f.str.extract(r"\b((?:19|20)\d\d/\d{6}/\d\d)\b", expand=False), "nom": f, "forme_brute": "(entreprise, forme non précisée)", "statut": d["etat"].map({"Active": "actif"}).fillna("autre"), "ville": d["ville"].str.title().where(d["ville"].ne("")), "individuelle": None, "pays": "za"})
    o.loc[f.str.contains(r"(?i)\b(?:pty|limited|ltd)\b"), "forme_brute"] = "Private Company (Pty) Ltd"; o.loc[f.str.contains(r"(?i)\bCC$"), "forme_brute"] = "Close Corporation (CC)"
    o["id"] = "za:" + o["numero"]; o["source"] = "Afrique du Sud, CIDB, Register of Contractors"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("za", avec_gleif("za", o.reset_index(drop=True)), {"partiel": True, "parcours_complet": fini, "note": "entreprises du bâtiment seulement (CIDB) ; actif veut dire inscription CIDB en cours"})
    if fini:
        L.fini()


def jordanie():
    """23.12 : Jordanie, liste publique de l'Association des entrepreneurs en construction (JCCA, inscription obligatoire par la loi) : nom de l'entreprise, numéro de membre, ville. TRÈS PARTIEL : le registre des sociétés (CCD) reste fermé. Ni dirigeant ni téléphone gardés."""
    U = "https://backend.jcca.org.jo/api/frontend/contractors/search?page={}"
    if not permis(U.format(1)):
        raise RuntimeError("jo : interdit par robots.txt")
    V = {}; i = n = 1; tot = 0
    while i <= n:
        for k in range(4):
            time.sleep(1.1 if not k else 40 * k)
            try:
                j = json.loads(get(U.format(i), 90)); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    raise RuntimeError(f"jo : le site répond {e.code}, arrêt")
            except Exception as e:
                print(f"[jo] page {i} : {type(e).__name__}", flush=True)
        else:
            raise RuntimeError(f"jo : page {i} sans réponse")
        n = int(j["pagination"]["last_page"]); tot = int(j["pagination"]["total"])
        for q in j["data"]:
            V[str(q["membership_number"] or q["id"])] = [re.sub(r"\s+", " ", q.get("company_name") or "").strip(), q.get("city")]
        i += 1
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["num", "nom", "ville"]); g = d["nom"].str.contains(r"شرك|مؤسس|مقاول|شركاه|للانشاء|للإنشاء|مجموعة|ائتلاف|فرع|ذ\.?\s?م|[A-Za-z]{4}"); print(f"[jo] {len(d)} inscrits lus sur {tot}, {int((~g).sum())} noms sans mot d'entreprise écartés", flush=True)
    if len(d) < tot * 0.95:
        raise RuntimeError("jo : lecture incomplète")
    d = d[g]; f = d["nom"]; o = pd.DataFrame({"numero": "JCCA-" + d["num"], "numero_registre": None, "nom": f, "forme_brute": "(entreprise, forme non précisée)", "statut": "autre", "ville": d["ville"], "individuelle": f.str.contains("^مؤسسة"), "pays": "jo"})
    o.loc[f.str.contains(r"ذ\.?\s?م\.?\s?م"), "forme_brute"] = "شركة ذات مسؤولية محدودة"; o.loc[f.str.contains("^مؤسسة"), "forme_brute"] = "مؤسسة فردية"; o["id"] = "jo:" + o["numero"]; o["source"] = "Jordanie, JCCA, entrepreneurs en construction"; o["licence"] = "publication de l'association, aucune licence écrite"
    ecrire("jo", avec_gleif("jo", o.reset_index(drop=True)), {"partiel": True, "note": "entreprises du bâtiment seulement ; situation au registre non connue"})


def zimbabwe_noms():
    """23.12 : Zimbabwe, une fois : la 1re base ne garde pas la catégorie des inscrits ; un nom sans aucun mot de société est marqué « individuelle », par prudence (peut-être un particulier)."""
    r2().download_file("openfirm-site", "_state/europe/zw/entreprises.parquet", "/tmp/zw.parquet"); d = pd.read_parquet("/tmp/zw.parquet"); st = r2_json("zw/stats.json")
    m = ~d["nom"].fillna("").str.contains(SOCIETE) & d["lei"].isna(); print(f"[zw] {len(d)} lignes, {int(m.sum())} noms sans mot de société marqués", flush=True)
    d["individuelle"] = d["individuelle"].fillna(False).astype(bool) | m
    ecrire("zw", d, {k: st[k] for k in ("partiel", "note")})



def sondes135():   # 23.12 (7h45) : pays sans liste trouvée ; pages officielles, structure seulement
    grouper([
        ("ph", ["https://www.sec.gov.ph/wp-content/uploads/2023/10/2023Notice_List-of-Corporations-for-Revocation-due-to-Non-Use-of-Corporate-Charter-corrected.pdf", "https://www.sec.gov.ph/wp-content/uploads/2019/12/2015Suspension_2008RegisteredCorporations.pdf", "https://www.sec.gov.ph/?p=26917", "https://sec.gov.ph/category/order-revocation-pr-2023"]),
        ("hn", ["https://www.sar.gob.hn/wp-content/uploads/2025/11/Bases-de-datos.pdf", "https://www.sar.gob.hn/"]),
        ("sx", ["https://www.chamberofcommerce.sx/", "https://www.smn-news.com/index.php/st-maarten-st-martin-news/41792-coci-launches-online-registry-search-option.html"]),
        ("kn", ["https://nia.gov.kn/companies-registry/", "https://www.fsrc.kn/"]),
        ("mz", ["https://www.portaldogoverno.gov.mz/por/Governo/Legislacao/Boletins-da-Republica", "https://www.inm.gov.mz/"]),
        ("sl", ["https://oarg.gov.sl/Name_SEARCH/search.php", "https://oarg.gov.sl/"]),
        ("ao", ["https://gue.gov.ao/portal/", "https://gue.gov.ao/portal/publicacao"]),
        ("ly", ["https://cr.economy.gov.ly/", "https://www.economy.gov.ly/"]),
        ("om", ["https://business.gov.om/", "https://www.business.gov.om/ieasy/"]),
        ("tz", ["https://ors.brela.go.tz/", "https://www.brela.go.tz/"]),
        ("ps", ["https://www.mne.gov.ps/"]),
        ("mp", ["https://www.registrar.cnmi.gov/", "https://registrar.cnmi.gov/efs/"]),
        ("lk", ["https://www.drc.gov.lk/", "https://eroc.drc.gov.lk/"]),
        ("et", ["https://etrade.gov.et/"]),
        ("ad", ["https://www.bopa.ad/"]),
        ("dj", ["https://ccd.dj/"]),
        ("gy", ["https://dcraguyana.org/"]),
        ("bg", ["https://portal.registryagency.bg/"]),
        ("bt", ["https://www.moice.gov.bt/", "https://www.g2c.gov.bt/"]),
        ("gh", ["https://orc.gov.gh/"]),
        ("mw", ["https://www.registrargeneral.gov.mw/"]),
        ("ga", ["https://www.anpigabon.ga/", "https://jo.gouv.ga/"]),
    ], 8)


def sondes136():   # 23.12 (7h50) : Ghana (sociétés dissoutes), Angola (publications), Saint-Martin néerlandais, Sierra Leone : liens et structure seulement
    import html as H
    for nom, us in (("gh", ["https://orc.gov.gh/"]), ("ao", ["https://gue.gov.ao/sigue2"]), ("sx", ["https://www.chamberofcommerce.sx/services/business-registry/"])):
        for u in us:
            try:
                b = get(urllib.parse.urljoin(u, "/robots.txt"), 40).decode("utf-8", "replace"); print(f"[{nom}] robots : {re.sub(chr(10), ' | ', chr(10).join(l for l in b.split(chr(10)) if not l.startswith('#')))[:900]}", flush=True)
                if not permis(u):
                    print(f"[{nom}] interdit"); continue
                x = _page(u); L = sorted({(urllib.parse.urljoin(u, H.unescape(l))[:170], re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", n)).strip()[:50]) for l, n in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', x)})
                L = [q for q in L if re.search(r"(?i)dissol|publica|search|regist|compan|empresa|busca|consult", " ".join(q))]
                for q in L[:45]:
                    print(f"[{nom}] {q}", flush=True)
                print(f"[{nom}] champs {masque_html(' '.join(re.findall(r'(?s)<(?:form|input|select|iframe|script)[^>]*(?:action|name|src)=[^>]*>', x)))[:2500]}", flush=True)
                M = [q[0] for q in L if (nom == "gh" and "dissol" in q[0].lower()) or (nom == "ao" and "publica" in q[0].lower())][:3]
                for m in M:
                    if permis(m):
                        time.sleep(2); y = _page(m); print(f"[{nom}] {m} : {len(y)} car., {len(re.findall('<tr', y))} lignes, captcha {'captcha' in y.lower()} ; {masque_html(' '.join(re.findall(r'(?s)<(?:form|input|select|th|iframe)[^>]*>', y)))[:900]} ; {[re.sub(r'<[^>]+>', '', t).strip()[:40] for t in re.findall(r'(?s)<th[^>]*>(.*?)</th>', y)][:15]} ; scripts {re.findall(r'(?:url|fetch|ajax)[^\n]{0,140}', y)[:8]} ; pages {sorted(set(re.findall(r'[?&]page=\d+', y)))[-3:]} ; {re.findall(r'(?i)[^<>]{0,60}(?:showing|total|results|resultados|registos)[^<>]{0,60}', y)[:6]}", flush=True)
            except Exception as e:
                print(f"[{nom}] {u} {type(e).__name__} {str(e)[:200]}", flush=True)


def sondes137():   # 23.12 (7h45) : Angola, publications de sociétés : règles du site, puis forme d'une réponse (texte masqué)
    b = get("https://gue.gov.ao/robots.txt", 40).decode("utf-8", "replace"); print("[ao] " + re.sub(r"\s*\n\s*#?\s*", " | ", b[:2600]), flush=True)
    for u in ("https://gue.gov.ao/sigue2/publicacao?empresa=" + q for q in ("comercio", "construcoes")):
        if not permis(u):
            print("[ao] interdit"); return
        time.sleep(3); x = _page(u); c = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x); i = max(c.find('name="telefone"'), 0)
        print(f"[ao] {len(x)} car. ; liens de pages {sorted(set(re.findall(r'[?&](?:amp;)?page=(\d+)', x)), key=int)[-3:]} ; cartes {len(re.findall(r'(?i)class=.[^>]*card', c))} ; {re.findall(r'(?i)[^<>]{0,50}(?:resultad|registo|total)[^<>]{0,50}', c)[:8]}", flush=True)
        print("[ao] forme " + re.sub(r"\s+", " ", re.sub(r">([^<]*)<", lambda m: ">" + (re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", m.group(1))) if not re.search(r"(?i)^\s*(?:nif|data|sede|objec?to|capital|empresa|s[oó]cio|gerente|resumo|local|forma|tipo|ver|detalhe)[^<]{0,25}$", m.group(1)) else m.group(1)) + "<", c[i:i + 14000]))[:3800], flush=True)


def angola_gue():
    """23.12 : Angola, publications officielles des sociétés (Guiché Único da Empresa, gue.gov.ao, recherche publique sans compte ni captcha ; robots.txt « User-agent: * Allow: / », Content-Signal search=yes).
    On lit seulement la liste des résultats : dénomination, NIF, forme, date. Jamais les fiches, les associés ni les recherches par personne. Lecture en plusieurs passages ; la base est complétée à chaque passage."""
    import html as H
    U = "https://gue.gov.ao/sigue2/publicacao?empresa={}&page={}"
    if not permis(U.format("comercio", 2)):
        raise RuntimeError("ao : interdit par robots.txt")
    TERMES = [", lda", "comercio", "(su)", "prestacao", ", s.a", "cooperativa"]
    L = Lente("ao", [[t, 1] for t in TERMES], 1.2, 4.3 * 3600); V = L.e["vus"]; nb = L.e.setdefault("totaux", {}); coupe = None
    if not L.e["file"] and nb:   # cycle fini : la liste est dans l'ordre d'arrivée, on reprend seulement à la dernière page lue de chaque mot
        L.e["file"] = [[t, max(1, nb[t] // 10)] for t in TERMES]
    def lire(t, n):
        L.attendre(); x = _page(U.format(urllib.parse.quote(t), n)); m = re.search(r"([\d.,]+)\s*Resultado", x); neuf = lus = 0
        for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x):
            i = re.search(r"/publicacao/ver/[^/\"]+/([A-Za-z0-9+=%]+)", l); c = re.findall(r"(?is)<td[^>]*>(.*?)</td>", l)
            if not i or len(c) < 4:
                continue
            p = re.split(r"(?i)<br\s*/?>", c[1]); q = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s))).strip(); lus += 1; k = i.group(1); neuf += k not in V
            j = re.search(r"\d{4}-\d\d-\d\d", p[1] if len(p) > 1 else ""); V[k] = [q(p[0]), q(c[2]), q(c[3]), j.group(0) if j else ""]
        return int(re.sub(r"\D", "", m.group(1))) if m else 0, lus, neuf
    try:
        if not nb:
            for t in TERMES:
                nb[t] = lire(t, 1)[0]
            print(f"[ao] totaux annoncés {nb}", flush=True); L.garder()
        vide = 0
        while L.tour():
            t, n = L.e["file"][0]; tot, lus, neuf = lire(t, n)
            if tot:
                nb[t] = tot
            vide = vide + 1 if not lus else 0
            if vide >= 3 and (n - 1) * 10 < nb[t]:
                L.stop(f"pages vides à partir de la page {n - 2}")
            L.e["pages"] = L.e.get("pages", 0) + 1
            if n % 500 == 0:
                print(f"[ao] « {t} » page {n} sur {nb[t] // 10 + 1} : {len(V)} publications", flush=True)
            if n * 10 >= nb[t]:
                L.e["file"].pop(0); print(f"[ao] « {t} » fini : {len(V)} publications", flush=True)
            else:
                L.e["file"][0][1] = n + 1
    except RuntimeError as e:   # temps écoulé ou refus du site : l'avancement est gardé, la base est quand même complétée
        coupe = e; L.garder()
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["ref", "nom", "nif", "forme", "date"]); print(f"[ao] {len(d)} publications ; NIF {d['nif'].str.replace(r'[0-9]', '9', regex=True).str.replace(r'[A-Z]', 'A', regex=True).value_counts().head(6).to_dict()} ; formes {d['forme'].value_counts().head(12).to_dict()} ; années {d['date'].str[:4].value_counts().head(12).to_dict()}", flush=True)
    d = d[d["nif"].str.fullmatch(r"[5-9]\d{9}") & d["nom"].str.len().gt(2) & ~d["forme"].str.contains(r"(?i)individual")].sort_values("date").drop_duplicates("nif", keep="last"); g = d["nom"] + " " + d["forme"]
    o = pd.DataFrame({"numero": d["nif"], "numero_registre": "NIF " + d["nif"], "nom": d["nom"], "statut": "autre", "individuelle": False, "pays": "ao"}); o["forme_brute"] = "(entreprise, forme non précisée)"
    o.loc[g.str.contains(r"(?i)\b(?:lda|limitada)\b"), "forme_brute"] = "Sociedade por quotas (Lda)"; o.loc[g.str.contains(r"(?i)unipessoal|\(SU\)"), "forme_brute"] = "Sociedade unipessoal"; o.loc[g.str.contains(r"(?i)\bS\.? ?A\.?\W*$|sociedade an[oó]nima"), "forme_brute"] = "Sociedade anónima (SA)"
    o["id"] = "ao:" + o["numero"]; o["source"] = "Angola, Guiché Único da Empresa, publications officielles de sociétés"; o["licence"] = "publication officielle ; robots.txt : recherche permise"
    r2().download_file("openfirm-site", "_state/europe/ao/entreprises.parquet", "/tmp/ao0.parquet"); a = pd.read_parquet("/tmp/ao0.parquet"); a = a[~a["source"].fillna("").str.contains("Guiché Único")]
    o = o[~o["numero"].isin(set(a["numero"].astype(str)))]; print(f"[ao] {len(a)} lignes gardées (TVA, LEI), {len(o)} ajoutées", flush=True)
    ecrire("ao", pd.concat([a, o.reindex(columns=COLS)], ignore_index=True), {"partiel": True, "note": "sociétés publiées par le Guiché Único da Empresa, liste TVA et LEI ; situation actuelle non connue" + ("" if not L.e["file"] else " ; lecture en cours")})
    print(f"[ao] {'reste ' + str(L.e['file']) + ' ; ' + str(coupe) if L.e['file'] else 'lecture finie'}", flush=True)
    if not L.e["file"]:
        L.garder()


def sondes138():   # 23.12 (7h50) : Timor oriental (listes PDF), Saint-Martin néerlandais, Îles Marshall : règles et structure seulement
    import html as H, subprocess
    try:
        for u in ("https://serve.gov.tl/listcompaniesregistered/",):
            print(f"[tl] permis {permis(u)}", flush=True); x = _page(u); L = list(dict.fromkeys((urllib.parse.urljoin(u, H.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", n)).strip()[:80]) for l, n in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x) if re.search(r"(?i)\.pdf|\.xls|download|drive", l)))
            print(f"[tl] {len(L)} fichiers {L[:60]}", flush=True)
            for f, _ in L[:3]:
                if permis(f):
                    b = get(f, 180); open("/tmp/tl.pdf", "wb").write(b); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
                    t = subprocess.run(["pdftotext", "-layout", "/tmp/tl.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); l = [q for q in t.split("\n") if q.strip()]
                    print(f"[tl] {f[-60:]} {len(b)} octets, {len(l)} lignes ; forme {[re.sub(r'[^\W\d_]', 'x', re.sub(r'[0-9]', '9', q))[:150] for q in l[3:9]]} ; en-tête {l[:3]}", flush=True)
    except Exception as e:
        print(f"[tl] {type(e).__name__} {str(e)[:200]}", flush=True)
    for nom, u in (("sx", "https://www.chamberofcommerce.sx/?page_id=5476"), ("mh", "https://resources.register-iri.com/CorpEntity/Corporate/Search"), ("mh", "https://www.register-iri.com/corporate/business-entities/entity-search/"), ("mh", "https://www.register-iri.com/terms-of-use/")):
        try:
            b = urllib.parse.urlsplit(u); print(f"[{nom}] {u} permis {permis(u)}", flush=True)
            if not permis(u):
                continue
            x = _page(u); i = [m.start() for m in re.finditer(r"(?i)ajax|admin-ajax|CorpEntity|registry", x)][:200]; t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
            print(f"[{nom}] {len(x)} car. captcha {'captcha' in x.lower()} ; {masque_html(x)[:1500]} ; scripts {sorted(set(re.findall(r'<script[^>]+src=.([^\"]+?)[\"\x27]', x)))[-12:]} ; appels {[re.sub(r'\s+', ' ', q)[:220] for q in re.findall(r'(?s)(?:\$\.(?:ajax|get|post)|fetch|ajaxurl|action)\s*[(:=].{0,220}', x)][:8]} ; texte {t[-1800:]!r}", flush=True)
        except Exception as e:
            print(f"[{nom}] {u} {type(e).__name__} {str(e)[:200]}", flush=True)


def sondes139():   # 23.12 (7h55) : Saint-Martin néerlandais (appel de la recherche), Îles Marshall (forme d'une réponse), Timor (tableaux)
    x = _page("https://www.chamberofcommerce.sx/?page_id=5476"); n = 0
    j = _page("https://www.chamberofcommerce.sx/wp-content/uploads/wp-coder/script-1.js?ver=5.0.2_1731150265"); print(f"[sx] script {len(j)} : {re.sub(r'[ ]*\n[ ]*', ' ', j)[:4500]}", flush=True)
    for q in re.findall(r"(?s)<script(?![^>]*src)[^>]*>(.*?)</script>", x):
        if re.search(r"(?i)coci|registry|fetch\(", q) and n < 3:
            n += 1; print(f"[sx] en ligne : {re.sub(r'\s+', ' ', q)[:1200]}", flush=True)
    for u in ("https://www.register-iri.com/robots.txt", "https://resources.register-iri.com/robots.txt"):
        try:
            print(f"[mh] {u} {re.sub(chr(10), ' | ', get(u, 40).decode('utf-8', 'replace'))[:500]}", flush=True)
        except Exception as e:
            print(f"[mh] {u} {type(e).__name__} {str(e)[:80]}", flush=True)
    x = _page("https://www.register-iri.com/corporate/business-entities/entity-search/"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))); print(f"[mh] page {t[:200]} … {[t[max(0, m.start() - 200):m.start() + 400] for m in re.finditer(r'(?i)entity search|terms|disclaimer', t)][:5]}", flush=True)
    x = _page("https://resources.register-iri.com/CorpEntity/Corporate/Search"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))); print(f"[mh] texte {t[:2500]}", flush=True)


def timor():
    """23.12 : Timor oriental, listes officielles des sociétés inscrites publiées par le SERVE (PDF, 2020 à 2022). Sociétés seulement : la liste des entrepreneurs individuels (ENIN) n'est pas lue, ni les colonnes des associés et administrateurs."""
    R = []; der = ""
    B = "https://serve.gov.tl/wp-content/uploads/"
    for f, forme in (("2020/11/Data-UNIPESOAL-LDA-september.pdf", "Sociedade unipessoal, Lda."), ("2022/10/Data-LDA-september.pdf", "Sociedade por quotas (Lda.)"), ("2022/10/Data-SA-oct26-Copy.pdf", "Sociedade anónima (S.A.)"), ("2022/10/Data-RP-september.pdf", "Representação permanente"), ("2022/10/Data-EP-LAST.pdf", "Empresa pública (E.P.)")):
        L, tete = pdf_tables(B + f, "/tmp/tl.pdf"); n = 0; rate = 0; i_n, i_s, i_t = 1, 2, 3; tetes = []
        for c in L:
            if any(re.search(r"(?i)nome da firma", q) for q in c):
                g = lambda m, z: next((i for i, q in enumerate(c) if re.search(m, q)), z); i_n, i_s, i_t = g(r"(?i)nome da firma", 1), g(r"(?i)sede", 2), g(r"(?i)\btin", 3); tetes.append(c); continue
            m = re.match(r"^(.*?)[\s,(]*\(?\s*(\d{1,2})\s*[-/.]\s*(\d{1,2})\s*[-/.]\s*(\d{4})\s*\)?\s*$", c[i_n]) if len(c) > max(i_n, i_s, i_t) else None
            t = re.search(r"\d{6,9}", c[i_t]) if len(c) > i_t else None
            if not m or not (1 <= int(m.group(3)) <= 12 and 1 <= int(m.group(2)) <= 31):
                nom, d = (c[i_n], None) if len(c) > i_n and t and len(c[i_n]) > 3 else (None, None); rate += 1
            else:
                nom, d = m.group(1), f"{m.group(4)}-{int(m.group(3)):02d}-{int(m.group(2)):02d}"
            if nom and t:
                R.append((re.sub(r"[\s,(]+$", "", nom), d, c[i_s], t.group(0), forme)); n += 1
        print(f"[tl] {forme} : {n} sociétés, {rate} dates illisibles ; en-tête {tetes[:1]}", flush=True)
    d = pd.DataFrame(R, columns=["nom", "date", "sede", "tin", "forme"]).drop_duplicates("tin", keep="last"); der = d["date"].dropna(); der = der[der.between("2013-01-01", "2023-12-31")].max()
    print(f"[tl] {len(d)} sociétés ; dernière inscription {der} ; sièges {d['sede'].str.split(',').str[-1].str.strip().str.title().value_counts().head(12).to_dict()} ; années {d['date'].str[:4].value_counts().head(12).to_dict()}", flush=True)
    if len(d) < 3000:
        raise RuntimeError(f"tl : {len(d)} sociétés seulement")
    o = pd.DataFrame({"numero": d["tin"], "numero_registre": "TIN " + d["tin"], "nom": d["nom"], "statut": "autre", "date_debut": d["date"], "ville": d["sede"].str.replace(r"(?i)[\s,.;-]*\btimor\s*-?\s*l(?:este|orosa['’]?e)\b[\s.]*$", "", regex=True).str.split(",").str[-1].str.strip(" .-").str.title(), "individuelle": False, "pays": "tl", "forme_brute": d["forme"]})
    o["id"] = "tl:" + o["numero"]; o["source"] = "Timor oriental, SERVE, listes des sociétés inscrites"; o["licence"] = "publication officielle, aucune licence écrite"
    ecrire("tl", avec_gleif("tl", o.reset_index(drop=True)), {"etat": der, "partiel": True, "note": "sociétés inscrites depuis mai 2013, listes officielles jusqu'en décembre 2023 ; sans entrepreneurs individuels ; situation actuelle non connue"})


def sondes140():   # 23.12 (8h) : dans un navigateur, forme des réponses : Îles Marshall (registre officiel) et Saint-Martin néerlandais ; textes masqués
    import subprocess
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); c = b.new_context(user_agent=UA["User-Agent"])
        try:
            g = c.new_page(); R = []; g.on("request", lambda r: R.append((r.method, r.url[:220], (r.post_data or "")[:300])) if r.resource_type in ("xhr", "fetch") else None); g.on("response", lambda r: R.append(("RÉP", r.status, r.url[:120], M((r.text() or "")[:300]))) if r.request.resource_type in ("xhr", "fetch") and "google" not in r.url else None)
            g.goto("https://www.chamberofcommerce.sx/?page_id=5476", timeout=90000); g.wait_for_timeout(5000)
            print(f"[sx] cadres {[f.url[:150] for f in g.frames]} ; champs {g.evaluate('[...document.querySelectorAll(`input,button,select`)].map(e=>[e.tagName,e.id,e.name,e.placeholder,(e.innerText||``).slice(0,30)].join(`|`)).slice(0,30)')}", flush=True)
            for f in g.frames:
                q = f.locator("input[type=text]:visible, input[type=search]:visible, input:not([type]):visible")
                if q.count():
                    q.first.fill("trading"); q.first.press("Enter"); g.wait_for_timeout(1500); s = f.locator("button:visible", has_text=re.compile("search", re.I))
                    if s.count():
                        s.first.click()
                    g.wait_for_timeout(6000); t = f.evaluate("document.body.innerText"); print(f"[sx] cadre {f.url[:100]} ; lignes {f.locator('table tr').count()} ; {re.findall(r'(?i)[^\n]{0,40}(?:showing|results|page|total)[^\n]{0,60}', t)[:6]} ; table {M(' / '.join(f.locator('table tr').all_inner_texts()[:4]))[:500]}", flush=True); break
            print(f"[sx] appels {R[:14]}", flush=True)
        except Exception as e:
            print(f"[sx] {type(e).__name__} {str(e)[:300]}", flush=True)
        try:
            g = c.new_page(); g.goto("https://resources.register-iri.com/CorpEntity/Corporate/Search", timeout=90000); g.wait_for_timeout(5000)
            for nom, contient in (("ship", False), ("holdings", True), ("aaro", False)):
                g.locator("[id='pt1:r1:0:it6::content']").fill(nom)
                if contient:
                    g.locator("[id='pt1:r1:0:sor2:_1']").check()
                t0 = time.time(); g.get_by_role("button", name="Search", exact=True).first.click(); g.wait_for_timeout(9000); t = g.evaluate("document.body.innerText"); n = g.locator("table tr").count()
                print(f"[mh] « {nom} » contient {contient} : {time.time() - t0:.0f} s, {n} lignes, texte {len(t)} ; {re.findall(r'(?i)[^\n]{0,60}(?:records?|results?|rows|page|found|more than|maximum)[^\n]{0,80}', t)[:8]} ; début {M(t[600:1500])!r} ; fin {M(t[-500:])!r}", flush=True)
                print(f"[mh] boutons {g.evaluate('[...document.querySelectorAll(`button,a[role=button],a`)].map(e=>(e.id+`|`+(e.innerText||e.title||``)).slice(0,60)).filter(x=>!/iri.com/.test(x)).slice(0,30)') if nom == 'ship' else ''}", flush=True)
                r = g.get_by_text(re.compile(r"^\s*(?:Return|Back|New Search|Return to Search)", re.I))
                if g.locator("[id='pt1:r1:0:it6::content']").count() == 0:
                    g.goto("https://resources.register-iri.com/CorpEntity/Corporate/Search", timeout=90000); g.wait_for_timeout(4000)
        except Exception as e:
            print(f"[mh] {type(e).__name__} {str(e)[:300]}", flush=True)
        b.close()


def sondes141():   # 23.12 (8h) : Sierra Leone (recherche officielle de noms), Honduras (chambre de Tegucigalpa), Uruguay (Diario Oficial) : règles et forme, textes masqués
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for u in ("https://www.oarg.gov.sl/Name_SEARCH/search.php", "https://oarg.gov.sl/Name_SEARCH/search.php", "https://www.ccit.hn/registromercantil", "https://ccit.hn/registro-mercantil/", "https://www.impo.com.uy/diariooficial/", "https://www.impo.com.uy/bases/avisos"):
        try:
            if not permis(u):
                print(f"[141] {u} interdit par robots.txt", flush=True); continue
            x = _page(u); print(f"[141] {u} {len(x)} car. ; captcha {bool(re.search(r'(?i)captcha|turnstile', x))} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >\"]+)', x)[:12]} ; texte {T(x)[:700]!r}", flush=True)
            print(f"[141] liens {[l for l in re.findall(r'href=.([^\" >]+)', x) if re.search(r'(?i)regist|socied|empresa|pdf|aviso|search', l)][:12]}", flush=True)
        except Exception as e:
            print(f"[141] {u} {type(e).__name__} {str(e)[:120]}", flush=True)
        time.sleep(1)


def sondes142():   # 23.12 (8h) : Îles Marshall avec le type de société (exigé par la page), et message d'erreur du registre de Saint-Martin
    import subprocess
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    for k in ({"companyName": "trading", "registryNumber": ""}, {"companyName": "", "registryNumber": "1000"}):
        try:
            r = urllib.request.urlopen(urllib.request.Request("https://www.chamberofcommerce.sx/wp-admin/admin-ajax.php", data=urllib.parse.urlencode({"action": "handle_form_submission", **k}).encode(), headers=UA), timeout=60).read().decode("utf-8", "replace"); print(f"[sx] {len(r)} car. ; {re.findall(r'\"error\":\"([^\"]*)', r)[:1] or M(r[:400])}", flush=True)
        except Exception as e:
            print(f"[sx] {type(e).__name__} {str(e)[:200]}", flush=True)
        time.sleep(2)
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); g = b.new_page(user_agent=UA["User-Agent"]); U = "https://resources.register-iri.com/CorpEntity/Corporate/Search"
        for nom, contient, typ in (("ship", False, "Corporation"), ("holdings", True, "Limited Liability Company")):
            try:
                g.goto(U, timeout=90000); g.wait_for_timeout(4000)
                s = g.locator("select").first; print(f"[mh] choix {s.locator('option').all_inner_texts()} ; id {s.get_attribute('id')}", flush=True)
                s.select_option(label=typ); g.wait_for_timeout(1500); g.locator("[id='pt1:r1:0:it6::content']").fill(nom)
                if contient:
                    g.get_by_label("Contains").check(); g.wait_for_timeout(800)
                g.get_by_text("Search", exact=True).last.click(); g.wait_for_timeout(12000); t = g.evaluate("document.body.innerText"); y = g.content()
                print(f"[mh] « {nom} » {typ} : adresse {g.url[-60:]} ; texte {len(t)}, page {len(y)} ; {[q.strip()[:140] for q in re.findall(r'(?i)[^\n]*(?:records?|results|rows|page |found|more than|maximum|required|error|must)[^\n]*', t)][:8]} ; lignes {[M(l)[:160] for l in g.locator('table tr').all_inner_texts() if l.strip()][-6:]} ; ids {[q for q in re.findall(r'id=\"([^\"]+)\"', y) if re.search(r'(?i)next|::nb|_nx|scroller|::db|:t\d', q)][:12]} ; fin {M(t[-300:])!r}", flush=True)
            except Exception as e:
                print(f"[mh] {type(e).__name__} {str(e)[:400]}", flush=True)
        b.close()


def sondes143():   # 23.12 (8h) : Îles Marshall (que envoie le bouton ?)
    import subprocess
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); g = b.new_page(user_agent=UA["User-Agent"]); U = "https://resources.register-iri.com/CorpEntity/Corporate/Search"
        g.on("request", lambda r: r.method == "POST" and "register-iri" in r.url and print(f"[mh] POST {re.sub(r'ViewState=[^&]*', 'ViewState=…', r.post_data or '')[:500]}", flush=True)); g.on("requestfailed", lambda r: print(f"[mh] échec {r.url[:100]} {r.failure}", flush=True)); g.on("console", lambda m: m.type == "error" and print(f"[mh] console {m.text[:200]}", flush=True))
        g.on("response", lambda r: r.request.method == "POST" and "register-iri" in r.url and print(f"[mh] réponse {r.status} {len(r.text())} car. ; {re.findall(r'(?i)(?:records?|more than|maximum|must|required|error)[^<]{0,100}', r.text())[:5]}", flush=True))
        try:
            g.goto(U, timeout=90000); g.wait_for_timeout(5000); y = g.content()
            print(f"[mh] boutons {[re.sub(r'\s+', ' ', q)[:300] for q in re.findall(r'<(?:a|button|div|span)[^>]*(?:role=.button|onclick)[^>]*>(?:(?!</a>|</button>).){0,120}', y)][:8]}", flush=True)
            g.locator("[id='pt1:r1:0:docType::content']").select_option(label="Corporation"); g.wait_for_timeout(2000)
            f = g.locator("[id='pt1:r1:0:it6::content']"); f.click(); f.press_sequentially("ship", delay=60); f.press("Tab"); g.wait_for_timeout(2000)
            s = g.locator("a:visible, button:visible, [role=button]:visible").filter(has_text=re.compile(r"^\s*Search\s*$")); print(f"[mh] {s.count()} boutons Search ; {s.first.evaluate('e=>e.outerHTML')[:400]}", flush=True)
            s.first.click(); g.wait_for_timeout(12000); t = g.evaluate("document.body.innerText"); print(f"[mh] après : texte {len(t)} ; {M(t[:300])!r} ; {g.locator('tr').count()} lignes ; {[M(l)[:140] for l in g.locator('tr').all_inner_texts() if l.strip()][8:14]}", flush=True)
        except Exception as e:
            print(f"[mh] {type(e).__name__} {str(e)[:400]}", flush=True)
        b.close()


def sondes144():   # 23.12 (8h) : Honduras (recherche publique du registre de Tegucigalpa), Sierra Leone (résultats d'une recherche de nom)
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for u in ("https://www.oarg.gov.sl/robots.txt", "https://oarg.gov.sl/robots.txt", "https://rmprd.registrosccit.hn/robots.txt"):
        try:
            print(f"[144] {u} {get(u, 40).decode('utf-8', 'replace')[:300]!r}", flush=True)
        except Exception as e:
            print(f"[144] {u} {type(e).__name__} {str(e)[:120]}", flush=True)
    for u in ("https://rmprd.registrosccit.hn/scripts/consultaPublica.php",):
        try:
            if permis(u):
                x = _page(u); print(f"[144] {u} {len(x)} car. ; captcha {bool(re.search(r'(?i)captcha|turnstile', x))} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >\"]+)', x)[:16]} ; texte {T(x)[:900]!r}", flush=True)
        except Exception as e:
            print(f"[144] {u} {type(e).__name__} {str(e)[:120]}", flush=True)
    u = "https://oarg.gov.sl/Name_SEARCH/check.php"
    try:
        if permis(u):
            x = urllib.request.urlopen(urllib.request.Request(u, data=b"name=limited", headers=UA), timeout=60).read().decode("utf-8", "replace"); print(f"[144] Sierra Leone « limited » : {len(x)} car. ; {x.count('<tr')} lignes ; {M(T(x))[:700]!r}", flush=True)
    except Exception as e:
        print(f"[144] {u} {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes145():   # 23.12 (8h) : Îles Marshall, deuxième recherche dans la même session (la première recharge la page)
    import subprocess
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "playwright"], check=True)
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        b = p.chromium.launch(channel="chrome"); g = b.new_page(user_agent=UA["User-Agent"]); R = []
        g.on("response", lambda r: R.append(r) if r.request.method == "POST" and "event=" in (r.request.post_data or "") else None)
        g.goto("https://resources.register-iri.com/CorpEntity/Corporate/Search", timeout=90000); g.wait_for_timeout(5000)
        for essai in (1, 2, 3):
            try:
                g.locator("[id='pt1:r1:0:docType::content']").select_option(label="Corporation"); f = g.locator("[id='pt1:r1:0:it6::content']"); f.click(); f.press_sequentially("ship", delay=60); f.press("Tab"); g.wait_for_timeout(1000)
                g.locator("a[role=button]:visible").filter(has_text=re.compile(r"^\s*Search\s*$")).first.click(); g.wait_for_timeout(2500)
                for r in R[-1:]:
                    try:
                        q = r.text(); print(f"[mh] essai {essai} : réponse {r.status} {r.headers.get('content-type')} {len(q)} car. ; {re.sub(r'\s+', ' ', q)[:500]!r}", flush=True)
                    except Exception as e:
                        print(f"[mh] essai {essai} : {r.status} corps illisible ; en-têtes {dict(list(r.headers.items())[:12])}", flush=True)
                g.wait_for_timeout(9000); t = g.evaluate("document.body.innerText"); print(f"[mh] essai {essai} : texte {len(t)}, {g.locator('tr').count()} lignes, témoins {[c['name'] for c in g.context.cookies()]} ; {M(t[-400:])!r}", flush=True)
                if len(t) > 1500:
                    break
            except Exception as e:
                print(f"[mh] {type(e).__name__} {str(e)[:300]}", flush=True)
        b.close()


def sondes146():   # 23.12 (8h) : Sainte-Hélène, adresse du registre des sociétés en ligne (annoncé gratuit)
    for u in ("https://www.sainthelena.gov.sh/public-services/registry", "https://www.sainthelena.gov.sh/public-services/registry/", "https://sthelenaregistry.com/", "https://registry.sainthelena.gov.sh/"):
        try:
            if not permis(u):
                print(f"[sh] {u} interdit", flush=True); continue
            x = _page(u); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
            print(f"[sh] {u} {len(x)} car. ; liens {[(l[:120], re.sub(r'<[^>]+>|\s+', ' ', z).strip()[:50]) for l, z in re.findall(r'(?s)<a[^>]*href=.([^\" >]+)[^>]*>(.*?)</a>', x) if re.search(r'(?i)regist|compan|search|parbo', l + z)][:25]} ; {[t[max(0, m.start() - 200):m.start() + 200] for m in re.finditer(r'(?i)accessed online|website maintained', t)][:3]}", flush=True)
        except Exception as e:
            print(f"[sh] {u} {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes147():   # 23.12 (8h) : Sainte-Hélène, registre des sociétés cr.gov.sh (textes masqués pour les résultats)
    T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))); vus = set(); file = ["http://cr.gov.sh/robots.txt", "https://cr.gov.sh/", "http://cr.gov.sh/", "http://cr.gov.sh/intro.htm"]
    while file and len(vus) < 14:
        u = file.pop(0)
        if u in vus:
            continue
        vus.add(u)
        try:
            if not u.endswith("robots.txt") and not permis(u):
                print(f"[sh] {u} interdit par robots.txt", flush=True); continue
            x = get(u, 40).decode("utf-8", "replace"); print(f"[sh] {u} {len(x)} car. ; captcha {bool(re.search(r'(?i)captcha|turnstile', x))} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} ; champs {re.findall(r'(?i)<(?:input|select)[^>]*name=.([^ >\"]+)', x)[:14]} ; liens {re.findall(r'(?i)(?:href|src)=[\"\']?([^\"\' >]+)', x)[:25]} ; texte {T(x)[:900]!r}", flush=True)
            for l in re.findall(r"(?i)<(?:a|frame|iframe)[^>]*(?:href|src)=[\"\']?([^\"\' >#]+)", x):
                v = urllib.parse.urljoin(u, l)
                if urllib.parse.urlsplit(v).hostname in ("cr.gov.sh", "www.cr.gov.sh") and re.search(r"(?i)search|index|compan|terms|condition|menu|main|list|regist", v):
                    file.append(v)
        except Exception as e:
            print(f"[sh] {u} {type(e).__name__} {str(e)[:120]}", flush=True)
        time.sleep(1)


def sondes148b():   # 23.12 (9h15) : registres autorisés par Louis malgré leurs règles (carte du 23.12, 9 h 07) : clés et tailles, valeurs masquées. Aruba, Nouvelle-Calédonie, Féroé, Colombie-Britannique, Zambie
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t)))
    def essai(nom, f):
        try:
            f()
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:200]}", flush=True)
        time.sleep(2)
    J = lambda u: json.loads(get(u, 90))
    def aw():
        j = J("https://api.arubachamber.com/api/v1/public/bedrijf/search?searchTerm=&includeActief=true&includeInactief=true&take=100&skip=300"); l = j["resultSet"]; print(f"[aw] { {k: v for k, v in j.items() if not isinstance(v, list)} } ; {len(l)} ; clés {[(k, type(v).__name__) for k, v in l[0].items()]}", flush=True)
        for r in l[:3]:
            print(f"[aw] {M(json.dumps(r, ensure_ascii=False))[:900]}", flush=True)
        print(f"[aw] formes {pd.Series([json.dumps(r.get('rechtsvorm'), ensure_ascii=False) for r in l]).value_counts().head(12).to_dict()} ; types {pd.Series([json.dumps(r.get('bedrijfstype'), ensure_ascii=False) for r in l]).value_counts().head(8).to_dict()}", flush=True)
    essai("aw", aw)
    def nc():
        j = J("https://data.gouv.nc/api/explore/v2.1/catalog/datasets?limit=20&where=" + urllib.parse.quote('search("ridet") or search("entreprises")'))
        for d in j["results"]:
            m = d["metas"]["default"]; print(f"[nc] {d['dataset_id']} : {m.get('records_count')} lignes ; {m.get('title')} ; licence {m.get('license')} ; maj {m.get('data_processed')} ; champs {[f['name'] for f in d['fields']][:30]}", flush=True)
    essai("nc", nc)
    def fo():
        print(f"[fo] robots {get('https://www.skraseting.fo/robots.txt', 40)[:300]!r}", flush=True); x = _page("https://www.skraseting.fo/"); s = re.findall(r'src=.([^ >"\']+?js)', x); print(f"[fo] {len(x)} car. ; scripts {s[:6]}", flush=True)
        for q in s[:4]:
            y = get(urllib.parse.urljoin("https://www.skraseting.fo/", q), 60).decode("utf-8", "replace"); print(f"[fo] {q} {len(y)} ; {sorted(set(re.findall(r'[\"\'`](/?api/[^\"\'`\s]{2,90})', y)))[:30]} ; captcha {bool(re.search('(?i)captcha', y))}", flush=True)
    essai("fo", fo)
    def bc():
        O = "https://orgbook.gov.bc.ca/api/v4/search/topic?page_size=100&page=1&q="
        for q in ("BC0700", "BC07000", "BC070000", "FM0100", "S00700", "0700123", "*"):
            t0 = time.time(); j = J(O + q); l = j.get("results") or []; print(f"[bc] {q} : total {j.get('total')} en {time.time() - t0:.1f}s ; numéros {[r.get('source_id') for r in l[:4]]} ; clés {list(l[0])[:14] if l else ''} ; forme {M(json.dumps(l[0]))[:500] if l and q == 'BC0700' else ''}", flush=True); time.sleep(2)
    essai("bc", bc)
    def zm():
        for q in ("120190000", "1202000", "ZAMBIA"):
            j = J("https://xatu.pacra.org.zm:8344/api/v1/Search/registrysearch?SortyBy=entity%20name&Direction=ASC&Searchtext=" + q); print(f"[zm] {q} : {len(j)} ; clés {list(j[0]) if j else ''} ; statuts {pd.Series([o.get('entityStatus') for o in j]).value_counts().head(5).to_dict() if j else ''}", flush=True); time.sleep(3)
    essai("zm", zm)


def sondes149b():   # 23.12 (9h20) : registres autorisés par Louis, suite : Féroé (liste entière), Aruba (adresse), Nouvelle-Calédonie (RIDET), Zambie et Fidji (portée d'une recherche). Valeurs masquées
    import http.cookiejar
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); J = lambda u: json.loads(get(u, 90))
    def essai(nom, f):
        try:
            f()
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:200]}", flush=True)
    def fo():
        j = J("https://www.skraseting.fo/api/felagsskrain/getall"); l = j if isinstance(j, list) else next(v for v in j.values() if isinstance(v, list)); print(f"[fo] {type(j).__name__} {len(l)} ; {[(k, type(v).__name__, M(v)[:40]) for k, v in l[0].items()] if isinstance(l[0], dict) else M(l[0])}", flush=True)
        for k in l[0]:
            v = pd.Series([str(r.get(k)) for r in l]); print(f"[fo] {k} : {v.nunique()} valeurs {v.value_counts().head(8).to_dict() if v.nunique() < 60 else ''}", flush=True)
    essai("fo", fo)
    def aw():
        l = J("https://api.arubachamber.com/api/v1/public/bedrijf/search?searchTerm=&includeActief=true&includeInactief=true&take=100&skip=300")["resultSet"]; a = [r["vestigingAdres"] for r in l if r["vestigingAdres"]]
        for k in a[0]:
            v = pd.Series([str(r.get(k)) for r in a]); print(f"[aw] adresse {k} : {v.nunique()} ; {v.value_counts().head(5).to_dict() if k.lower() in ('stad', 'plaats', 'regio', 'land', 'wijk', 'eiland', 'landcode') else M(v.iloc[0])[:30]}", flush=True)
    essai("aw", aw)
    def nc():
        for q in ('title like "ridet"', 'search(default.title, "entreprises actives")', 'search("rid7")', 'publisher like "isee"'):
            j = J("https://data.gouv.nc/api/explore/v2.1/catalog/datasets?limit=30&where=" + urllib.parse.quote(q)); print(f"[nc] {q} : {j.get('total_count')} ; {[(d['dataset_id'], d['metas']['default'].get('records_count')) for d in j['results']]}", flush=True); time.sleep(1.5)
    essai("nc", nc)
    def zm():
        X = "https://xatu.pacra.org.zm:8344/api/v1/Search/registrysearch?SortyBy=entity%20name&Direction={}&Searchtext="
        for q in ("AGRO", "ZZ", "QU", "KAF", "KAFU", "MUTALE T"):
            for s in ("ASC", "DESC"):
                l = [(o["entityName"] or "").upper() for o in J(X.format(s) + urllib.parse.quote(q))]; print(f"[zm] {q} {s} : {len(l)} ; commence {sum(n.startswith(q) for n in l)}, mot commence {sum(any(w.startswith(q) for w in n.split()) for n in l)}, contient {sum(q in n for n in l)} ; triés {l == sorted(l)} ; initiales {sorted({n[:1] for n in l})}", flush=True); time.sleep(3)
    essai("zm", zm)
    def fj():
        U = "https://roc.digital.gov.fj/BuyInformation/"; o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        d = lambda u, p=None, h={}: o.open(urllib.request.Request(u, data=urllib.parse.urlencode(p).encode() if p else None, headers={**UA, **h}), timeout=60).read().decode("utf-8", "replace")
        x = d(U + "Search"); t = re.search(r'__RequestVerificationToken[^>]*value="([^"]+)"', x); print(f"[fj] page {len(x)} car. ; captcha {bool(re.search('(?i)captcha', x))}", flush=True)
        for q in ("TRADING", "ENT", "A"):
            time.sleep(2); y = d(U + "Search", {"SearchNumber": "", "SearchName": q, "__RequestVerificationToken": t.group(1) if t else ""}); f = re.search(r'GetSearchResults[^"\']*inputFilter=([^"\'&]*)', y)
            r = d(U + "GetSearchResults?take=100&skip=0&page=1&pageSize=100&inputFilter=" + (f.group(1) if f else urllib.parse.quote(q)), h={"X-Requested-With": "XMLHttpRequest"}); print(f"[fj] {q} : page {len(y)}, filtre {bool(f)} ; réponse {len(r)} {forme_json(json.loads(r))[:900] if r[:1] in ('{', '[') and r else M(r[:200])}", flush=True)
    essai("fj", fj)


def ca_bc():   # Colombie-Britannique : OrgBook BC (interface officielle, licence ouverte ; robots.txt interdit /api/, lecture autorisée par Louis le 23.12, 9 h 07). Par début de numéro, 100 par page, au plus une demande par seconde
    import gzip
    # au moins 4 caractères par recherche, 1 000 réponses au plus (10 pages de 100)
    R = [f"{p}{n:0{4 - len(p)}d}|0" for p, m in (("BC", 20), ("FM", 13), ("LP", 13), ("CP", 12), ("XP", 12), ("XS", 12), ("XL", 12), ("LL", 12), ("MF", 12), ("GP", 12), ("SP", 12), ("PA", 12), ("QA", 12), ("QB", 12), ("QC", 12), ("QD", 12), ("QE", 12), ("FI", 12), ("A", 140), ("S", 120), ("C", 160)) for n in range(m)] + [f"{p}{n}|0" for p in ("LLC", "XCP", "BEN", "CUL", "ULC", "REG", "LIC") for n in range(10)]
    L = Lente("ca-bc", R, 3.0)
    if L.e.get("version") != 2:
        L.e.update({"version": 2, "file": R, "vus": {}, "morceaux": 0, "lues": 0})
    O = "https://orgbook.gov.bc.ca/api/v4/search/topic?page_size=100"; K = "_state/europe/ca-bc-avance/"; neuf = {}; garder0 = L.garder
    D = []   # durées et erreurs depuis la dernière sauvegarde
    def garder():
        v = [x for x in D if not isinstance(x, str)]; print(f"[ca-bc] {len(v)} réponses, {sum(v) / max(1, len(v)):.1f} s en moyenne, {max(v or [0]):.0f} s au plus, erreurs {pd.Series([x for x in D if isinstance(x, str)], dtype=object).value_counts().to_dict()}", flush=True); D.clear()
        if neuf:   # lignes gardées en morceaux, l'état reste léger
            n = L.e["morceaux"] = L.e.get("morceaux", 0) + 1; r2().put_object(Bucket="openfirm-site", Key=f"{K}m{n:05d}.json.gz", Body=gzip.compress(json.dumps(neuf, ensure_ascii=False).encode())); L.e["lues"] = L.e.get("lues", 0) + len(neuf); neuf.clear()
        garder0(); print(f"[ca-bc] {L.e['req']} demandes, {L.e.get('lues', 0)} lignes gardées, reste {len(L.e['file'])} débuts, le premier {L.e['file'][:1]}", flush=True)
    L.garder = garder
    def page(q, n):
        for essai in range(5):
            L.attendre(); t0 = time.time()
            try:
                j = json.loads(get(f"{O}&page={n}&q={q}", 15)); D.append(time.time() - t0); return j
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                if e.code in (400, 404):
                    print(f"[ca-bc] {q} page {n} : HTTP {e.code}", flush=True)
                    return {"results": [], "total": 0}
            except Exception as e:
                D.append(f"{type(e).__name__} {str(e)[:60]}")
            time.sleep((3, 15, 40, 80, 120)[essai])   # connexion parfois perdue, la reprise passe aussitôt
        L.stop("le site ne répond plus")
    while L.tour():
        q, n = L.e["file"][0].split("|"); n = int(n) or 1; j = page(q, n); T = j.get("total") or 0; l = j.get("results") or []
        if n == 1 and T > 1000 and len(q) < 9:
            L.e["file"][:1] = [f"{q}{c}|0" for c in "0123456789"]; continue
        for r in l:
            if not str(r.get("source_id") or "").upper().startswith(q):
                continue   # le début est aussi cherché dans les noms
            a = {x.get("type"): x.get("value") for x in r.get("attributes") or []}; nm = [x for x in r.get("names") or [] if x.get("type") == "entity_name" and x.get("text")]; nm = [x["text"] for x in nm if x.get("language") in (None, "en")] or [x["text"] for x in nm]
            if nm:
                neuf[r["source_id"]] = [nm[0], a.get("entity_type"), a.get("entity_status"), (a.get("registration_date") or r.get("effective_date") or "")[:10], bool(r.get("inactive"))]
        L.e["file"][0] = f"{q}|{n + 1}"
        if n * 100 >= T or not l:
            L.e["file"].pop(0)
    L.garder(); V = {}
    for n in range(1, L.e.get("morceaux", 0) + 1):
        V.update(json.loads(gzip.decompress(r2().get_object(Bucket="openfirm-site", Key=f"{K}m{n:05d}.json.gz")["Body"].read())))
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["numero", "nom", "forme_brute", "etat", "date_debut", "inactif"]); T = page("*", 1).get("total") or 0
    print(f"[ca-bc] {len(d)} sur {T} annoncées ; débuts {d['numero'].str.extract(r'^([A-Z]*)')[0].value_counts().head(15).to_dict()} ; états {d['etat'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(20).to_dict()}", flush=True)
    if len(d) < 0.8 * T:
        L.stop("moins de 80 % des entités annoncées")
    d["statut"] = d["etat"].map({"ACT": "actif", "HIS": "radie"}).fillna("autre"); d["individuelle"] = d["forme_brute"].eq("SP"); d["pays"] = "ca-bc"; d["id"] = "ca-bc:" + d["numero"]; d["numero_registre"] = d["numero"]
    d["source"] = "OrgBook BC (BC Registries)"; d["licence"] = "Open Government Licence – British Columbia"; ecrire("ca-bc", d); L.fini()


def aruba():   # 23.12 : registre de la Chambre de commerce d'Aruba (interface publique du site ; conditions : copie soumise à accord ; lecture autorisée par Louis le 23.12, 9 h 07). Jamais les dirigeants
    L = Lente("aw", [str(k) for k in range(0, 70000, 100)], 2.0); T = L.e.get("total", 0)
    while L.tour():
        k = int(L.e["file"][0])
        if T and k >= T:
            L.e["file"].pop(0); continue
        for essai in range(4):
            L.attendre()
            try:
                j = json.loads(get(f"https://api.arubachamber.com/api/v1/public/bedrijf/search?searchTerm=&includeActief=true&includeInactief=true&take=100&skip={k}", 90)); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
            except Exception:
                pass
            time.sleep(30 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        T = L.e["total"] = j["totalRowCount"]
        for r in j["resultSet"]:
            a = r.get("vestigingAdres") or {}; L.e["vus"][r["dossiernummerString"]] = [r.get("bedrijfsnaam") or r.get("handelsnaam"), (r.get("rechtsvorm") or "").replace("<NIET INGEVULD>", "") or None, bool(r.get("isActief")), a.get("plaatsnaam") or a.get("regio"), r.get("bedrijfstype")]
        L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "forme_brute", "actif", "ville", "type"]); d = d[d["nom"].notna()]
    print(f"[aw] {len(d)} sur {T} ; formes {d['forme_brute'].value_counts().head(20).to_dict()} ; types {d['type'].value_counts().to_dict()} ; actives {int(d['actif'].sum())} ; régions {d['ville'].value_counts().head(10).to_dict()}", flush=True)
    if len(d) < 0.95 * T:
        L.stop("moins de 95 % des entités annoncées")
    d["statut"] = d["actif"].map({True: "actif", False: "radie"}); d["individuelle"] = d["forme_brute"].fillna("").str.contains("EENMANS"); d["ville"] = d["ville"].str.title(); d["pays"] = "aw"; d["id"] = "aw:" + d["numero"]; d["numero_registre"] = d["numero"]
    d["source"] = "Kamer van Koophandel en Nijverheid Aruba, handelsregister"; d["licence"] = "consultation publique (zone grise acceptée)"; ecrire("aw", avec_gleif("aw", d.reset_index(drop=True))); L.fini()


def ridet():   # 23.12 : Nouvelle-Calédonie, entreprises actives au RIDET (ISEE, data.gouv.nc, Licence Ouverte 2.0 ; robots.txt interdit /api/, lecture autorisée par Louis le 23.12, 9 h 07)
    D = "https://data.gouv.nc/api/explore/v2.1/catalog/datasets/entreprises-actives-au-ridet"; m = json.loads(get(D, 90)); print(f"[nc] champs {[(f['name'], f['label'][:50]) for f in m['fields']]} ; maj {m['metas']['default'].get('data_processed')} ; licence {m['metas']['default'].get('license')}", flush=True)
    time.sleep(1.5); telecharger(D + "/exports/csv?delimiter=%3B", "/tmp/nc.csv"); d = pd.read_csv("/tmp/nc.csv", sep=";", dtype=str); print(f"[nc] {len(d)} lignes ; {[(c, int(d[c].notna().sum()), d[c].nunique(), d[c].value_counts().head(6).to_dict() if d[c].nunique() < 60 else '') for c in d.columns]}", flush=True)
    c = lambda *m: next((x for x in d.columns for y in m if re.fullmatch(y, x)), None)
    num, nom, forme, com, naf, deb = c("rid7", "rid", "ridet"), c("denomination", "designation", "raison_sociale", "nom.*"), c("formjur", "forme_juridique", "libelle_forme.*", "libelle_formjur", "forme.*"), c("libelle_commune", "commune", "com.*"), c("naf_libelle", "libelle_naf", "code_ape", "ape", "code_naf", "naf.*", "activite.*"), c("date_.*crea.*")
    print(f"[nc] choisis : {num} {nom} {forme} {com} {naf} {deb}", flush=True)
    if not num or not nom:
        raise RuntimeError("nc : numéro ou nom non reconnu, rien n'est écrit")
    v = lambda x: d[x] if x else None
    o = pd.DataFrame({"pays": "nc", "numero": d[num], "nom": d[nom], "forme_brute": v(forme), "statut": "actif", "ville": v(com), "activite_brute": v(naf), "date_debut": v(deb).str[:10] if deb else None}, index=d.index); o = o[o["nom"].notna() & o["numero"].notna()].drop_duplicates("numero")
    o["individuelle"] = o["forme_brute"].fillna("").str.contains(r"(?i)physique|individuel|affaires? personnel|^1\d*$|patent"); o["id"] = "nc:" + o["numero"]; o["numero_registre"] = o["numero"]; o["source"] = "ISEE Nouvelle-Calédonie, RIDET (entreprises actives)"; o["licence"] = "Licence Ouverte 2.0"
    print(f"[nc] formes {o['forme_brute'].value_counts().head(25).to_dict()}", flush=True)
    print(f"[nc] {len(o)} entreprises, {int(o['individuelle'].sum())} individuelles", flush=True); ecrire("nc", avec_gleif("nc", o.reset_index(drop=True)), {"note": "entreprises actives seulement", "etat": str(d["date_entreprises_actives"].max())[:10]})


def fidji_registre():   # 23.12 : Fidji, registre des sociétés et des noms commerciaux (roc.digital.gov.fj, recherche publique ; conditions d'utilisation restrictives, lecture autorisée par Louis le 23.12, 9 h 07). Nom, numéro, type, état ; jamais les fiches
    L = Lente("fj", [f"{q}|0" for q in (*"AEIOUY", *"0123456789")], 2.0); Z = L.e.get("taille", 1000); U = "https://roc.digital.gov.fj/BuyInformation/GetSearchResults"; ici = [None]; prevu = {}
    if not L.e["file"] and not L.e["vus"]:
        L.e["file"] = [f"{q}|0" for q in (*"AEIOUY", *"0123456789")]
    L.e["file"] = [x for x in L.e["file"] if "&" not in x]
    import http.cookiejar
    nav = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); P = "https://roc.digital.gov.fj/BuyInformation/Search"
    def ouvrir(q):   # le site garde la recherche dans la session : on l'envoie d'abord, comme la page
        x = nav.open(urllib.request.Request(P, headers=UA), timeout=90).read().decode("utf-8", "replace"); t = re.search(r'__RequestVerificationToken[^>]*value="([^"]+)"', x); L.attendre()
        nav_rep = nav.open(urllib.request.Request(P, data=urllib.parse.urlencode({"SearchNumber": "", "SearchName": q, "__RequestVerificationToken": t.group(1) if t else ""}).encode(), headers=UA), timeout=150)
        m = re.match(rb"\s*(\d+)\s*$", nav_rep.read()); prevu[q] = int(m.group(1)) if m else 0; ici[0] = q; L.attendre()   # la page répond le nombre de résultats
    while L.tour():
        q, k = L.e["file"][0].split("|"); k = int(k)
        for essai in range(4):
            L.attendre()
            try:
                if ici[0] != q:
                    ouvrir(q)
                for attente in (0, 15, 40, 90):   # grande recherche : le site met du temps à la préparer et répond 0 en attendant
                  time.sleep(attente)
                  j = json.loads(nav.open(urllib.request.Request(f"{U}?take={Z}&skip={k}&page={k // Z + 1}&pageSize={Z}&inputFilter={urllib.parse.quote(q)}", headers={**UA, "X-Requested-With": "XMLHttpRequest"}), timeout=150).read())
                  if j.get("TotalRecords") or not prevu.get(q):
                      break
                break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                print(f"[fj] {q} {k} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[fj] {q} {k} : {type(e).__name__}", flush=True)
            ici[0] = None
            time.sleep(30 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        l = j.get("Data") or []; n = j.get("TotalRecords") or 0
        if not n and prevu.get(q):   # trop grand pour le site : on précise d'un caractère (contient « A » = contient « AB », « AC »…)
            print(f"[fj] « {q} » : {prevu[q]} annoncées mais non rendues, recherche découpée", flush=True); L.e["file"].pop(0)
            if len(q) < 4:
                # sans « & » (le site ne rend jamais rien) ; un nom qui contient une lettre déjà finie (A, puis E…) est déjà lu
                L.e["file"][:0] = [f"{q}{c}|0" for c in "ABCDEFGHIJKLMNOPQRSTUVWXYZ " if c == q[0] or c not in "AEIOUY".partition(q[0])[0]]
            ici[0] = None; continue
        if k == 0:
            print(f"[fj] « {q} » : {n} rendues sur {prevu.get(q)} annoncées, {len(l)} par page, {len(L.e['vus'])} déjà lues", flush=True)
            if 0 < len(l) < min(Z, n):
                Z = L.e["taille"] = len(l)
        for r in l:
            if r.get("EntityNumber") and r.get("EntityName"):
                L.e["vus"][r["EntityNumber"]] = [r["EntityName"], r.get("Type"), r.get("Status")]
        L.e["file"][0] = f"{q}|{k + len(l)}"
        if not l or k + len(l) >= n:
            L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "forme_brute", "etat"]); e = d["etat"].fillna("").str.lower()
    print(f"[fj] {len(d)} entités ; types {d['forme_brute'].value_counts().head(15).to_dict()} ; états {d['etat'].value_counts().head(20).to_dict()}", flush=True)
    print(f"[fj] états par type {d.groupby(['forme_brute', 'etat']).size().sort_values(ascending=False).head(40).to_dict()} ; débuts de numéro {d['numero'].str.extract(r'^([A-Za-z]*)')[0].value_counts().head(10).to_dict()}", flush=True)
    if len(d) < 200000:
        L.stop("récolte jugée incomplète")
    d["statut"] = "autre"; d.loc[e.str.fullmatch(r"active|registered|current|renewed"), "statut"] = "actif"; d.loc[e.str.contains(r"de-?regist|dissol|struck|cancel|ceased|expired|removed|terminat|wound"), "statut"] = "radie"
    d["individuelle"] = d["forme_brute"].fillna("").str.contains("(?i)business name"); d["nom"] = d["nom"].str.strip(" '-"); d["pays"] = "fj"; d["id"] = "fj:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Fiji Registrar of Companies (recherche publique)"; d["licence"] = "consultation publique (zone grise acceptée)"
    fidji(d[d["nom"].ne("")].reset_index(drop=True)); L.fini()


def sondes150b():   # 23.12 (9h30) : Féroé (recherche des sociétés), Zambie (recherche à deux mots)
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); y = get("https://www.skraseting.fo/scripts/all.compiled.js", 60).decode("utf-8", "replace")
    print(f"[fo] adresses {sorted(set(re.findall(r'(?i)[\"\'`](/?[a-z]+/[a-z0-9/_?=&.-]{3,80})[\"\'`]', y)))[:60]}", flush=True)
    for m in list(re.finditer(r"(?i)\$http|/api/skraseting|\.ajax", y))[:12]:
        print(f"[fo] script {re.sub(r'\s+', ' ', y[max(0, m.start() - 120):m.end() + 260])}", flush=True)
    x = _page("https://www.skraseting.fo/"); print(f"[fo] formulaires {re.findall(r'<form[^>]*>', x)[:4]} ; champs {re.findall(r'<(?:input|select)[^>]*>', x)[:12]} ; liens {sorted(set(re.findall(r'href=.([^ >\"\']+)', x)))[:40]}", flush=True)
    for q in ("AGRO F", "AGRO FARM", "AGROF", "MWANSA E", "MWANSA ENTERPRISES"):
        l = [(o["entityName"] or "").upper() for o in json.loads(get("https://xatu.pacra.org.zm:8344/api/v1/Search/registrysearch?SortyBy=entity%20name&Direction=ASC&Searchtext=" + urllib.parse.quote(q), 90))]; print(f"[zm] {q} : {len(l)} ; commence {sum(n.startswith(q) for n in l)}, contient {sum(q in n for n in l)}", flush=True); time.sleep(3)


def sondes151():   # 23.12 (9h35) : OrgBook BC, portée des débuts de numéro et limite de pages
    O = "https://orgbook.gov.bc.ca/api/v4/search/topic?page_size=100&page={}&q={}"
    for q, n in (("BC0", 1), ("BC07", 1), ("BC070", 1), ("BC0700", 1), ("BC0700", 3), ("BC1", 1), ("BC12", 1), ("BC123", 1), ("BC1234", 1), ("FM01", 1), ("FM010", 1), ("FM0100", 1), ("FM0100", 9), ("FM0100", 10), ("limited", 10), ("limited", 11), ("limited", 100), ("limited", 101), ("0700", 1), ("A0100", 1), ("S0050", 1)):
        try:
            time.sleep(1); t0 = time.time(); j = json.loads(get(O.format(n, q), 60)); l = [str(r.get("source_id")) for r in j.get("results") or []]; print(f"[bc] {q} page {n} : total {j.get('total')}, {len(l)} lignes, {sum(x.startswith(q) for x in l)} par le numéro, ex. {l[:3]}, {time.time() - t0:.1f}s", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[bc] {q} page {n} : HTTP {e.code} {e.read(200)!r}", flush=True)
        except Exception as e:
            print(f"[bc] {q} page {n} : {type(e).__name__}", flush=True)


def sondes152():   # 23.12 (9h40) : Féroé, page de recherche des sociétés (valeurs masquées)
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); B = "https://www.skraseting.fo/"; T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for u in ("fo/feloeg/leita-i-skrasetingum", "fo/kunning/hagtoel", "fo/kunning/nyggjastu-skrasetingar", "fo/feloeg/leita-i-skrasetingum?q=sp%2Ff", "fo/leita?q=sp%2Ff"):
        try:
            time.sleep(2); x = _page(B + u); i = x.find("<h1"); i = max(i, 0); print(f"[fo] {u} {len(x)} car. ; captcha {bool(re.search('(?i)captcha', x))} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} ; champs {re.findall(r'<(?:input|select|button)[^>]*>', x)[:10]} ; angular {re.findall(r'ng-[a-z]+=.[^\"]{1,80}', x)[:12]} ; cadres {re.findall(r'<iframe[^>]*>', x)[:3]} ; lignes {x.count('<tr')} ; script {[re.sub(r'\s+', ' ', q)[:500] for q in re.findall(r'(?s)<script(?![^>]*src)[^>]*>(.*?)</script>', x) if 'api' in q or 'ajax' in q][:3]} ; texte {T(x[i:])[:500]!r}", flush=True)
            print(f"[fo] liens {sorted({l for l in re.findall(r'href=.([^ >\"\']+)', x) if re.search(r'(?i)skrasetingum|felag|hentar|page|leita|xls|csv|pdf', l)})[:20]}", flush=True)
        except Exception as e:
            print(f"[fo] {u} {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes153():   # 23.12 (9h45) : Féroé, forme des résultats de la page de recherche (permise par robots.txt) ; valeurs masquées
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); B = "https://www.skraseting.fo/fo/feloeg/leita-i-skrasetingum?"; T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for q in ({"name": "sp/f"}, {"name": "9645"}, {"name": "4000"}, {"name": "a"}, {"fromDate": "01-01-2025", "toDate": "31-01-2025"}, {"fromDate": "01-01-2000", "toDate": "31-12-2000"}, {"name": "p/f", "page": "2"}):
        try:
            time.sleep(2); q = {"name": "", "fromDate": "", "toDate": "", **q}; u = B + urllib.parse.urlencode(q); print(f"[fo] permis {permis(u)}", flush=True); x = _page(u); L = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)
            print(f"[fo] {q} : {len(x)} car., {len(L)} lignes ; en-têtes {[T(c) for c in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:8]} ; {[M(T(l))[:260] for l in L[1:4]]} ; brut {M(re.sub(r'\s+', ' ', L[1]))[:300] if len(L) > 1 else ''} ; pages {sorted(set(re.findall(r'[?&](?:amp;)?page=\d+', x)))[:6]}", flush=True)
        except Exception as e:
            print(f"[fo] {q} {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes154():   # 23.12 (9h50) : Féroé, structure d'une page de résultats ; valeurs masquées
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); B = "https://www.skraseting.fo/fo/feloeg/leita-i-skrasetingum?"; T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    S = lambda b: re.sub(r">([^<]+)<", lambda m: ">" + M(m.group(1)) + "<", re.sub(r"\s+", " ", b))
    for q in ("name=9645&fromDate=&toDate=", "name=4000&fromDate=&toDate=", "name=sp%2Ff&fromDate=&toDate="):
        time.sleep(2); x = _page(B + q); i = x.find('value="Leita"'); i = i if i > 0 else x.find("value=Leita>"); print(f"[fo] {q} : {S(x[i:i + 3200])}", flush=True); print(f"[fo] dernière page {max([int(n) for n in re.findall(r'page=(\d+)', x)] or [0])} ; mots {[w for w in re.findall(r'(?i)(?:Skrás\. ?Nr|Dagur|Lýsing|Navn|Støða|Býur|úrslit)[^<]{0,30}', T(x))][:10]}", flush=True)


def feroe():   # 23.12 : Îles Féroé, registre des sociétés (skraseting.fo, page publique de recherche, permise par robots.txt ; seule l'interface /api/ est interdite et n'est pas utilisée). Numéro par numéro
    import html as H
    T = lambda x: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip(); B = "https://www.skraseting.fo/fo/feloeg/leita-i-skrasetingum?fromDate=&toDate=&name="
    if not permis(B + "1"):
        raise RuntimeError("fo : robots.txt interdit, rien n'est lu")
    L = Lente("fo", [str(n) for n in range(1, 9701)], 1.5)
    while L.tour():
        n = L.e["file"][0]
        for essai in range(4):
            L.attendre()
            try:
                x = get(B + n, 60).decode("utf-8", "replace"); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
            except Exception:
                pass
            time.sleep(30 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        t = re.search(r"(?s)<table class=.?tblResult.*?</table>", x); R = []
        for l in re.split(r"<tr[^>]*>", t.group(0))[1:] if t else []:
            c = re.split(r"<td[^>]*>", l)[1:]
            if len(c) >= 3 and T(c[0]) == n:
                R.append([T(q) for q in c[:4]] + [""] * (4 - len(c[:4])))
        if R:
            v = [q for q in R if q[3]]; dates = sorted("-".join(reversed(q[2].split("-"))) for q in R if re.fullmatch(r"\d\d-\d\d-\d{4}", q[2])); cp = next((m for m in (re.search(r",\s*(\d{3})\s+([^,\d]{2,30}?)\.?$", q[3]) for q in v) if m), None)
            quoi = [re.sub(r"[^a-záðíóúýæø ]", "", q[3].split(":")[0].lower())[:90].strip() for q in v]   # type d'annonce seulement, sans nom
            L.e["vus"][n] = [R[0][1], quoi, dates[0] if dates else None, dates[-1] if dates else None, cp.group(1) if cp else None, cp.group(2).strip() if cp else None]
        L.e["file"].pop(0)
        if len(L.e["vus"]) == 200 and R:
            print(f"[fo] types d'annonce {pd.Series([q for v in L.e['vus'].values() for q in v[1]]).value_counts().head(15).to_dict()}", flush=True)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "quoi", "premiere", "derniere", "code_postal", "ville"]); q = pd.Series([z for v in d["quoi"] for z in v])
    print(f"[fo] {len(d)} sociétés ; types d'annonce {q.value_counts().head(40).to_dict()} ; dernières {d['quoi'].str[0].value_counts().head(25).to_dict()} ; dates {d['derniere'].str[:4].value_counts().head(8).to_dict()} ; villes {d['ville'].value_counts().head(8).to_dict()}", flush=True)
    if len(d) < 5000:
        L.stop("récolte jugée incomplète")
    d["statut"] = "autre"; f = d["quoi"].map(lambda v: any(re.search("strika|avtik|avskrás|uppleys", z) for z in v)); d.loc[f, "statut"] = "radie"
    d["date_debut"] = d["premiere"].where(d["quoi"].str[-1].fillna("").str.contains("skrásett") & ~d["quoi"].str[-1].fillna("").str.contains("broyting")); d["forme_brute"] = d["nom"].str.extract(r"(?i)\b(sp/f|p/f|ívf|íverksetarafelag|smba|lp/f|k/f|s/f|v/f)\b")[0].str.lower()
    d["individuelle"] = False; d["pays"] = "fo"; d["id"] = "fo:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Skráseting Føroya (recherche publique)"; d["licence"] = "consultation publique, aucune licence écrite"
    d.loc[~f & d["date_debut"].fillna("").ge("2025-07-01"), "statut"] = "actif"   # la page ne dit pas si une société est radiée : en vie seulement si elle vient d'être inscrite
    print(f"[fo] statuts {d['statut'].value_counts().to_dict()} (4 403 sociétés en vie annoncées au 31.12.2025)", flush=True); ecrire("fo", avec_gleif("fo", d.reset_index(drop=True))); L.fini()


def sondes148():   # 23.12 (10h) : Costa Rica (ministère des Finances) et Nigeria (CAC) : robots.txt et conditions d'utilisation, avant toute récolte
    T = lambda x: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for cc, us in (("cr", ["https://api.hacienda.go.cr/", "https://api.hacienda.go.cr/docs/", "https://www.hacienda.go.cr/"]), ("ng", ["https://www.cac.gov.ng/", "https://icrp.cac.gov.ng/public-search", "https://search.cac.gov.ng/"])):
        file = list(us); vus = set(); hotes = set()
        while file and len(vus) < 9:
            u = file.pop(0); h = urllib.parse.urlsplit(u).netloc
            if u in vus:
                continue
            vus.add(u)
            try:
                if h not in hotes:
                    hotes.add(h); time.sleep(2)
                    try:
                        print(f"[{cc}] robots {h} : {get(f'https://{h}/robots.txt', 40).decode('utf-8', 'replace')[:500]!r}", flush=True)
                    except Exception as e:
                        print(f"[{cc}] robots {h} : {type(e).__name__} {str(e)[:120]}", flush=True)
                if not permis(u):
                    print(f"[{cc}] {u} interdit par robots.txt", flush=True); continue
                time.sleep(2); x = get(u, 40).decode("utf-8", "replace"); t = T(x)
                L = [(urllib.parse.urljoin(u, l), T(n).strip()[:60]) for l, n in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', x)]
                L = [q for q in L if re.search(r"(?i)t[eé]rmin|condicion|terms|legal|privac|aviso|api\b|desarroll|developer|docs", q[0] + q[1])]
                print(f"[{cc}] {u} {len(x)} car. ; captcha {bool(re.search(r'(?i)captcha|turnstile', x))} ; liens {L[:15]} ; règles {[t[max(0, m.start() - 150):m.start() + 250] for m in re.finditer(r'(?i)l[ií]mite de|por segundo|rate limit|automated|automatizad|scrap|robot|reproduc|masiv', t)][:6]} ; texte {t[:400]!r}", flush=True)
                file += [q[0] for q in L if urllib.parse.urlsplit(q[0]).netloc.endswith(("hacienda.go.cr", "cac.gov.ng")) and not re.search(r"(?i)[.](pdf|zip|docx?)$", q[0])]
            except Exception as e:
                print(f"[{cc}] {u} {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes149():   # 23.12 (10h) : Costa Rica, texte complet des règles d'usage de l'API du ministère des Finances
    x = get("https://api.hacienda.go.cr/", 40).decode("utf-8", "replace"); t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
    for k in range(0, min(len(t), 16000), 1500):
        print(f"[cr] {t[k:k + 1500]}", flush=True)


def sondes150():   # 23.12 (10h) : Costa Rica, combien de numéros de personne morale existent ? Règles de l'API lues (10 demandes par seconde au plus) ; ici une par seconde, environ 150 demandes. Comptes et formes seulement.
    import collections
    der = 0.0; ex = collections.Counter(); vus = 0
    def un(n):
        nonlocal der
        time.sleep(max(0, 1.0 - (time.time() - der))); der = time.time()
        try:
            return json.loads(get(f"https://api.hacienda.go.cr/fe/ae?identificacion={n}", 40))
        except urllib.error.HTTPError as e:
            if e.code != 404:
                raise RuntimeError(f"cr : HTTP {e.code}, arrêt")
    x = un("3101005744"); print(f"[cr] forme {forme_json(x)[:900] if x else None}", flush=True)
    for cl, M in (("101", [1000, 50000, 100000, 200000, 300000, 400000, 500000, 600000, 700000, 800000, 850000, 900000, 930000, 960000, 990000]), ("102", [1000, 50000, 200000, 400000, 600000, 700000, 800000, 850000, 900000, 930000, 960000, 990000]), ("002", [50000, 300000, 700000, 800000, 900000]), ("004", [45000, 700000]), ("006", [100000, 600000]), ("012", [200000, 600000]), ("103", [100000]), ("105", [100000, 600000]), ("106", [10000]), ("109", [200000, 700000]), ("110", [600000])):
        o = []
        for b in M:
            k = 0
            for j in range(4):
                r = un(f"3{cl}{b + 37 * j:06d}"); vus += 1
                if r:
                    k += 1; ex[f"{cl} type {r.get('tipoIdentificacion')} {(r.get('situacion') or {}).get('estado')} activités {len(r.get('actividades') or [])}"] += 1
            o.append(f"{b}:{k}/4")
        print(f"[cr] 3-{cl} {' '.join(o)}", flush=True)
    print(f"[cr] {vus} essais ; {dict(ex)}", flush=True)


CR_CLASSES = {"101": 990000, "102": 990000, "004": 990000, "006": 990000, "002": 990000}   # classe -> dernier numéro à essayer (sonde 150 : environ un numéro sur deux répond de 1 000 à 850 000 pour 3-101, de 600 000 à 960 000 pour 3-102 ; les autres classes sont presque vides)


def costa_rica():
    """23.12 : Costa Rica, interface publique du ministère des Finances (api.hacienda.go.cr/fe/ae), sans compte ni captcha ; pas de robots.txt (404).
    Règles d'usage lues le 23.12 : 10 demandes par seconde au plus ; ne pas répéter la même demande ; éviter les numéros inexistants. Ici une par seconde, chaque numéro une seule fois, et on saute les plages vides.
    Personnes morales seulement (numéros commençant par 3, jamais les particuliers). Dettes et omissions fiscales ne sont pas gardées. Les lots lus restent dans R2 (cr-avance/)."""
    if (r2_json("cr/stats.json") or {}).get("origine") == "hacienda" and recent("cr", 25):
        return
    import http.client
    B = "openfirm-site"; L = Lente("cr", [[c, 1, 0] for c in CR_CLASSES], 1.0); E = L.e; E.setdefault("lots", 0); E.setdefault("lus", 0); E.setdefault("absents", 0)
    CLE = lambda k: f"_state/europe/cr-avance/lot-{k:04d}.parquet"; C = ["numero", "nom", "etat", "activite"]
    def verser():   # les entités lues partent dans un lot, l'état reste petit ; le lot est écrit avant l'état, donc une coupure ne perd rien (doublons ôtés à la fin)
        pd.DataFrame([(k, *v) for k, v in E["vus"].items()], columns=C).to_parquet("/tmp/lot.parquet", index=False); r2().upload_file("/tmp/lot.parquet", B, CLE(E["lots"]))
        E["lots"] += 1; E["lus"] += len(E["vus"]); E["vus"] = {}; L.garder(); print(f"[cr] {E['lus']} sociétés lues, {E['absents']} numéros absents, en cours {E['file'][0][:2] if E['file'] else 'fin'}", flush=True)
    def un(n):
        for essai in range(6):
            try:
                L.attendre(); x = json.loads(get(f"https://api.hacienda.go.cr/fe/ae?identificacion={n}", 60))
                if x.get("nombre"):
                    return x
                err = "réponse sans nom"
            except urllib.error.HTTPError as e:
                if e.code == 404:
                    return None
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt ; {E['lus']} sociétés déjà dans les lots")
                err = f"HTTP {e.code}"
            except (OSError, ValueError, http.client.HTTPException) as e:
                err = f"{type(e).__name__} {str(e)[:80]}"
            print(f"[cr] {err}", flush=True); time.sleep(20 * (essai + 1))
        L.stop(f"le site ne répond plus ; {E['lus']} sociétés déjà dans les lots")
    while L.tour():
        q = E["file"][0]; c, n, vides = q; fin = CR_CLASSES[c]
        if n > fin:
            E["file"].pop(0); continue
        x = un(f"3{c}{n:06d}")
        if x:
            s = x.get("situacion") or {}; a = [y for y in x.get("actividades") or [] if y.get("estado") == "A"] or (x.get("actividades") or [])
            E["vus"][f"3{c}{n:06d}"] = [re.sub(r"\s+", " ", x["nombre"]).strip(), s.get("estado"), a[0].get("descripcion") if a else None]; q[1:] = [n - 9, 0] if vides > 60 else [n + 1, 0]   # après un saut, on revient sur les neuf numéros sautés
        else:   # après 60 absents de suite, on avance par pas de 10 : la plage est sans doute vide
            E["absents"] += 1; q[1:] = [n + (1 if vides < 60 else 10), vides + 1]
            if vides == 400:
                print(f"[cr] classe 3-{c} : 400 numéros absents de suite avant {n}", flush=True)
        if len(E["vus"]) >= 5000:
            verser()
    if E["vus"]:
        verser()
    T = []
    for k in range(E["lots"]):
        r2().download_file(B, CLE(k), "/tmp/lot.parquet"); T.append(pd.read_parquet("/tmp/lot.parquet"))
    d = pd.concat(T, ignore_index=True).drop_duplicates("numero", keep="last").reset_index(drop=True); print(f"[cr] {len(d)} entités ; situations {d['etat'].value_counts(dropna=False).to_dict()} ; classes {d['numero'].str[1:4].value_counts().to_dict()}", flush=True)
    e = d["etat"].fillna("").str.lower(); d["statut"] = "autre"; d.loc[e.str.startswith("inscrito"), "statut"] = "actif"   # « desinscrito » = sorti du fichier fiscal, pas forcément dissous : « autre »
    d["forme_brute"] = "3-" + d["numero"].str[1:4]; d["activite_brute"] = d["activite"]; d["numero_registre"] = d["numero"]; d["pays"] = "cr"; d["id"] = "cr:" + d["numero"]
    d["source"] = "Ministerio de Hacienda de Costa Rica (API pública)"; d["licence"] = "interface publique, aucune licence écrite"
    ecrire("cr", avec_gleif("cr", d), {"origine": "hacienda", "note": "personnes morales connues de l'administration fiscale ; adresse non fournie"}); L.fini()


def sondes155():   # 23.12 (12h50) : Fidji, de quoi dépend le nombre de réponses ? (comptes seulement)
    import http.cookiejar
    U = "https://roc.digital.gov.fj/BuyInformation/"
    def neuf():
        o = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); return lambda u, p=None, h={}: o.open(urllib.request.Request(u, data=urllib.parse.urlencode(p).encode() if p else None, headers={**UA, **h}), timeout=90).read().decode("utf-8", "replace")
    def poser(d, q):
        x = d(U + "Search"); t = re.search(r'__RequestVerificationToken[^>]*value="([^"]+)"', x); time.sleep(1); return d(U + "Search", {"SearchNumber": "", "SearchName": q, "__RequestVerificationToken": t.group(1) if t else ""})
    def lire(d, q, n=100, k=0):
        time.sleep(1.5); j = json.loads(d(U + f"GetSearchResults?take={n}&skip={k}&page={k // n + 1}&pageSize={n}&inputFilter={urllib.parse.quote(q)}", h={"X-Requested-With": "XMLHttpRequest"})); l = j.get("Data") or []; return j.get("TotalRecords"), len(l), pd.Series([r["Status"] for r in l]).value_counts().to_dict() if l else {}, pd.Series([r["Type"] for r in l]).value_counts().to_dict() if l else {}
    for suite in ([("TRADING", "TRADING"), ("ENT", "ENT"), ("A", "A")], [("A", "A"), ("A", ""), ("A", "TRADING")], [("a", "a"), ("a", "")], [("LIMITED", "LIMITED"), ("LIMITED", ""), ("LIMITED", "A")], [("E", "E")], [("trading", "trading"), ("Trading", "Trading"), ("TRADING", "TRADING")]):
        d = neuf()
        for p, f in suite:
            try:
                y = poser(d, p); print(f"[fj] session {suite[0][0]} : posé {p!r} (réponse {y[:12]!r}), filtre {f!r} : {lire(d, f)}", flush=True)
            except Exception as e:
                print(f"[fj] {p} {f} {type(e).__name__} {str(e)[:100]}", flush=True)
    d = neuf(); x = d(U + "Search")
    for m in list(re.finditer("GetSearchResults|inputFilter", x))[:3]:
        print(f"[fj] page {re.sub(r'\s+', ' ', x[max(0, m.start() - 900):m.end() + 900])}", flush=True)


def sondes160():   # 23.12 (14h) : fichiers complets annoncés : État de Washington (extraction complète), Delaware, New Jersey, Indiana, Montana ; registres publics de zones : AIFC (Kazakhstan), DIFC (Dubaï) ; Palaos, Micronésie, Mariannes du Nord
    s = lambda b, q: f"https://{b}/api/catalog/v1?search_context={b}&domains={b}&limit=8&q={urllib.parse.quote(q)}"
    grouper([("us-wa", ["https://apps.sos.wa.gov/corps/AllData.aspx", "https://www.sos.wa.gov/corporations-charities/business-entities/corporations-data-extract-download", "https://ccfs.sos.wa.gov/"]), ("us-wa2", [s("data.wa.gov", "corporations"), "https://catalog.data.gov/dataset/corporations-search-washington-state"]),
             ("us-de", [s("data.delaware.gov", "business licenses")]), ("us-in", ["https://inbiz.in.gov/Inbiz/BulkDataServices/Index"]), ("us-mt", ["https://sosmt.gov/business-services/"]), ("us-ut", [s("opendata.utah.gov", "business")]), ("us-mo", [s("data.mo.gov", "corporations")]), ("us-va", ["https://www.scc.virginia.gov/robots.txt"]),
             ("kz-aifc", ["https://publicreg.myafsa.com/"]), ("ae-difc", ["https://www.difc.com/business/public-register", "https://www.difc.ae/public-register"]), ("pw", ["https://www.palauregistries.pw/", "https://palauregistries.pw/"]), ("fm", ["https://www.roc.doj.gov.fm/", "https://roc.doj.gov.fm/"]), ("mp", ["https://commerce.gov.mp/"]), ("gd", ["https://www.caipo.gov.gd/"])], 14)


def sondes161():   # 23.12 (14h15) : catalogues Socrata d'États américains (noms des jeux), AIFC (liens, pagination, forme des tableaux, conditions). Textes de sociétés masqués
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); T = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", c)).strip()
    for b in ("data.wa.gov", "data.delaware.gov", "data.mo.gov", "data.nj.gov", "data.michigan.gov", "data.illinois.gov", "opendata.maryland.gov", "data.ok.gov", "data.vermont.gov", "data.hawaii.gov", "data.nashville.gov", "data.ri.gov"):
        vus = set()
        for q in ("corporations", "registered business entities", "business license"):
            try:
                time.sleep(1.2); j = json.loads(get(f"https://{b}/api/catalog/v1?search_context={b}&domains={b}&limit=6&q={urllib.parse.quote(q)}", 40))
                for r in j["results"]:
                    o = r["resource"]
                    if o["id"] not in vus and re.search(r"(?i)business|corpor|entit|compan|licen", o["name"]):
                        vus.add(o["id"]); print(f"[{b}] {o['id']} {o['type']} {o['name'][:80]} ; maj {str(o.get('data_updated_at'))[:10]} ; {(o.get('columns_name') or [])[:14]}", flush=True)
            except Exception as e:
                print(f"[{b}] {type(e).__name__} {str(e)[:80]}", flush=True); break
    x = get("https://publicreg.myafsa.com/", 40).decode("utf-8", "replace"); L = [(l, T(n)[:50]) for l, n in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x)]
    print(f"[aifc] liens {[q for q in L if not q[0].startswith('http') or 'publicreg' in q[0]][:70]} ; externes {[q for q in L if re.search('(?i)term|polic|legal', q[0] + q[1])][:8]}", flush=True)
    for l, n in [q for q in L if re.search(r"(?i)^(all registered|private companies|recognised companies|liquidated.*|struck.*|companies)$", q[1])][:3]:
        try:
            time.sleep(2); u = urllib.parse.urljoin("https://publicreg.myafsa.com/", l); y = get(u, 60).decode("utf-8", "replace"); R = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)
            print(f"[aifc] {n} {u} {len(y)} car. ; {len(R)} lignes ; en-têtes {[T(h) for h in re.findall(r'(?s)<th[^>]*>(.*?)</th>', y)][:12]} ; exemples {[M(re.sub(r'\s+', ' ', r))[:400] for r in R[1:3]]} ; pages {sorted(set(re.findall(r'href=\"(\?[^\"]+)', y)))[:8]}", flush=True)
        except Exception as e:
            print(f"[aifc] {l} {type(e).__name__} {str(e)[:100]}", flush=True)


def kazakhstan_aifc():   # 23.12 : registre public des sociétés du centre financier d'Astana (publicreg.myafsa.com/roc/), 25 par page, sans compte ni captcha, pas de robots.txt (404). Partiel : une zone, pas tout le Kazakhstan
    import html as H
    T = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip(); V = {}; n = 1; fin = 1; lues = 0
    while n <= fin:
        for essai in range(5):
            time.sleep(1.5 + 20 * essai)
            try:
                x = get(f"https://publicreg.myafsa.com/roc/?page={n}", 60).decode("utf-8", "replace"); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    raise RuntimeError(f"kz-aifc : le site répond {e.code}, arrêt")
            except OSError:
                pass
        else:
            raise RuntimeError("kz-aifc : le site ne répond plus")
        fin = max([fin] + [int(q) for q in re.findall(r"[?&;]page=(\d+)", x)])
        for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x):
            t = [T(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)]
            if len(t) >= 6:
                lues += 1; V[t[2] if re.fullmatch(r"\d{12}", t[2]) else t[1]] = [None if c in ("—", "-", "") else c for c in t[:6]]
        n += 1
    d = pd.DataFrame(V.values(), columns=["forme_brute", "nom", "numero", "adresse", "debut", "etat"]); print(f"[kz-aifc] {fin} pages, {lues} lignes, {len(d)} sociétés ; formes {d['forme_brute'].value_counts().to_dict()} ; situations {d['etat'].value_counts(dropna=False).to_dict()} ; sans numéro {int(d['numero'].isna().sum())} ; dates {d['debut'].dropna().str.replace(chr(92) + 'd', '9', regex=True).value_counts().head(3).to_dict()}", flush=True)
    if lues < 0.97 * 25 * (fin - 1) or len(d) < 6000:
        raise RuntimeError("kz-aifc : lecture incomplète, rien n'est écrit")
    e = d["etat"].fillna("").str.lower(); d["statut"] = "autre"; d.loc[e.str.fullmatch(r"active|registered"), "statut"] = "actif"; d.loc[e.str.contains("struck|dissol|liquidated|deregist|ceased|withdrawn"), "statut"] = "radie"
    a = d["adresse"].fillna(""); d["ville"] = None
    for r, v in ((r"(?i)almaty", "Almaty"), (r"(?i)astana|nur-?sultan|mangilik|m[aä]ng[iı]lik", "Astana")):
        d.loc[a.str.contains(r), "ville"] = v
    d["date_debut"] = pd.to_datetime(d["debut"], dayfirst=True, errors="coerce", format="mixed").dt.strftime("%Y-%m-%d"); d["numero"] = d["numero"].fillna(d["nom"]); d["numero_registre"] = d["numero"]; d["pays"] = "kz"; d["id"] = "kz:" + d["numero"]
    d["source"] = "AIFC, Public Register (Astana Financial Services Authority)"; d["licence"] = "registre public, aucune licence écrite"
    ecrire("kz", avec_gleif("kz", d), {"note": "partiel : zone du centre financier d'Astana et sociétés à identifiant LEI"})


def us_de():   # 23.12 : Delaware, licences d'exploitation en cours (Division of Revenue, data.delaware.gov, mis à jour chaque jour). Partiel : ce n'est pas le registre des sociétés, qui est payant
    def prep(d):
        d.columns = [c.strip().lower() for c in d.columns]; print(f"[us-de] {len(d)} licences ; {d['business name'].nunique()} noms ; États {d['state'].value_counts().head(5).to_dict()} ; activités {d['business activity'].value_counts().head(8).to_dict()}", flush=True)
        d = d[d["business name"].notna()].sort_values("license number"); d["cle"] = d["business name"].str.upper().str.replace(r"[^A-Z0-9]", "", regex=True); d = d.drop_duplicates("cle").copy()
        m = d["business name"].str.upper(); d["forme"] = None
        for r, f in ((r"\bL\.? ?L\.? ?C\b", "LLC"), (r"\bL\.? ?L\.? ?P\b", "LLP"), (r"\bL\.? ?P\.?$", "LP"), (r"\bP\.? ?A\.?$|\bP\.? ?C\.?$", "PC"), (r"\bINC\b|\bCORP\b|CORPORATION|INCORPORATED|\bCO\.?$|\bLTD\b", "INC")):
            d.loc[d["forme"].isna() & m.str.contains(r, regex=True), "forme"] = f
        ici = d["state"].eq("DE"); d["lieu"] = d["city"].where(ici); d["cp"] = d["zip"].where(ici); return d[["license number", "business name", "forme", "lieu", "cp", "business activity"]]
    socrata("us-de", "data.delaware.gov", "5zy2-grhr", prep=prep, source="Delaware Division of Revenue (Business Licenses, data.delaware.gov)", licence="données publiques de l'État du Delaware", num=("license number",), nom=("business name",), forme=("forme",), cp=("cp",), ville=("lieu",), act=("business activity",))


def fo_statut():   # 23.12 : Féroé, statuts corrigés dans la base écrite : la page ne montre pas les radiations, donc « autre » sauf inscription récente et LEI
    r2().download_file("openfirm-site", "_state/europe/fo/entreprises.parquet", "/tmp/fo.parquet"); d = pd.read_parquet("/tmp/fo.parquet"); s = d["source"].fillna("").str.contains("Skráseting")
    d.loc[s, "statut"] = "autre"; d.loc[s & d["date_debut"].fillna("").astype(str).ge("2025-07-01"), "statut"] = "actif"; print(f"[fo] {len(d)} ; {d['statut'].value_counts().to_dict()} ; début connu {int(d['date_debut'].notna().sum())}, ville {int(d['ville'].notna().sum())} {d['ville'].value_counts().head(8).to_dict()}", flush=True)
    ecrire("fo", d, {"note": "sociétés du registre, en vie et radiées ; la situation n'est pas donnée par la page publique"})


def sondes156():   # 23.12 (14h45) : OrgBook BC, temps de réponse et erreurs
    O = "https://orgbook.gov.bc.ca/api/v4/search/topic?page_size={}&page={}&q={}"
    for q, n, z in (("BC0461", 1, 100), ("BC0461", 2, 100), ("BC0461", 5, 100), ("BC0461", 9, 100), ("BC04615", 1, 100), ("BC0461", 1, 10), ("BC0461", 1, 100), ("BC0462", 1, 100), ("FM0461", 1, 100)):
        time.sleep(1); t0 = time.time()
        try:
            j = json.loads(get(O.format(z, n, q), 60)); print(f"[bc] {q} page {n} de {z} : {j.get('total')}, {len(j['results'])} lignes, {time.time() - t0:.1f}s", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[bc] {q} page {n} de {z} : HTTP {e.code} {dict(e.headers).get('Retry-After')} {time.time() - t0:.1f}s", flush=True)
        except Exception as e:
            print(f"[bc] {q} page {n} de {z} : {type(e).__name__} {time.time() - t0:.1f}s", flush=True)


def sondes162():   # 23.12 (18h) : sites en panne ou injoignables aux passages précédents, une nouvelle demande chacun ; Autriche (jeux de données à forte valeur, après la maintenance)
    grouper([("rs", ["https://openapi.apr.gov.rs/api/opendata/companies"]), ("pt", ["https://publicacoes.mj.pt/"]), ("np", ["https://ocr.gov.np/", "https://application.ocr.gov.np/faces/CompanyDetails.jsp"]), ("ba-rs", ["https://bizreg.esrpska.com/"]), ("fm", ["https://roc.doj.gov.fm/"]), ("sl", ["https://oarg.gov.sl/Name_SEARCH/search.php"]),
             ("sh", ["https://cr.gov.sh/"]), ("sc", ["https://www.registrargeneral.gov.sc/"]), ("tj", ["https://andoz.tj/"]), ("at", ["https://justizonline.gv.at/jop/web/iwg"]), ("do", ["https://dgii.gov.do/app/WebApps/Consultas/RNC/RNC_CONTRIBUYENTES.zip"]), ("jo", ["https://portal.ccd.gov.jo/"]), ("kz", ["https://stat.gov.kz/"]), ("by", ["https://egr.gov.by/"]), ("pk", ["https://download.fbr.gov.pk/robots.txt"])], 15)


def sondes163():   # 23.12 (18h) : Sierra Leone (recherche de noms, forme des réponses) et Népal (liens du registre). Valeurs masquées
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); T = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    U = "https://oarg.gov.sl/Name_SEARCH/check.php"
    if permis(U):
        for q in ("trading", "tra", "a", "enterprises", "zz"):
            time.sleep(4)
            try:
                t0 = time.time(); x = urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode({"name": q}).encode(), headers=UA), timeout=90).read().decode("utf-8", "replace")
                R = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); print(f"[sl] {q} : {len(x)} car. en {time.time() - t0:.1f}s ; {len(R)} lignes ; en-têtes {[T(h) for h in re.findall(r'(?s)<th[^>]*>(.*?)</th>', x)][:10]} ; exemples {[M(' | '.join(T(c) for c in re.findall(r'(?s)<td[^>]*>(.*?)</td>', r)))[:160] for r in R[1:4]]} ; texte {M(T(x))[:260]!r} ; captcha {bool(re.search('(?i)captcha', x))}", flush=True)
            except Exception as e:
                print(f"[sl] {q} {type(e).__name__} {str(e)[:120]}", flush=True)
    try:
        x = get("https://ocr.gov.np/", 60).decode("utf-8", "replace"); L = [(T(n)[:50], urllib.parse.urljoin("https://ocr.gov.np/", l)) for l, n in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x)]
        print(f"[np] {len(L)} liens ; externes {sorted(set(u for _, u in L if 'ocr.gov.np' not in u or '//ocr.gov.np' not in u))[:25]} ; listes {[q for q in L if re.search('(?i)compan|कम्पनी|list|सूची|विवरण|search|data', q[0] + q[1])][:25]}", flush=True)
    except Exception as e:
        print(f"[np] {type(e).__name__} {str(e)[:120]}", flush=True)


def sondes164():   # 23.12 (18h15) : Népal, site company.ocr.gov.np (page et adresses appelées)
    grouper([("np", ["https://company.ocr.gov.np/"]), ("np2", ["https://camis.ocr.gov.np/"])], 2)
    x = get("https://company.ocr.gov.np/", 60).decode("utf-8", "replace"); s = re.findall(r'src=["\']([^"\']+?[.]js[^"\']*)', x); print(f"[np] scripts {s[:12]} ; liens {re.findall(r'href=.([^ >]+)', x)[:30]}", flush=True)
    for q in s[:6]:
        u = urllib.parse.urljoin("https://company.ocr.gov.np/", q)
        if "ocr.gov.np" in u and permis(u):
            try:
                time.sleep(10); y = get(u, 60).decode("utf-8", "replace"); print(f"[np] {q[:60]} {len(y)} ; {sorted(set(re.findall(r'[\"\'`](/?(?:api|company|search|public)[^\"\'`\s]{2,90})', y)))[:40]} ; captcha {bool(re.search('(?i)captcha', y))}", flush=True)
            except Exception as e:
                print(f"[np] {q[:60]} {type(e).__name__} {str(e)[:100]}", flush=True)


def sondes165():   # 23.12 (22h) : Albanie : choix du formulaire (situation, forme), effet des filtres sur une journée chargée, et jours chargés de la base. Comptes seulement
    import collections
    U = "https://format.qkb.gov.al/kerko-per-subjekt/"; CH = ("orderColumn", "orderDir", "nipt", "emriISubjektit", "emriTregtar", "statusiIBiznesit", "formeLigjore", "pronesia", "dataNga", "dataNe", "numriId", "administrator", "aksionerOrtak", "sektoriIVeprimtarise", "qarku", "qyteti", "adresa")
    x = get(U, 120).decode("utf-8", "replace")
    for n in ("statusiIBiznesit", "formeLigjore", "pronesia", "qarku", "sektoriIVeprimtarise", "qyteti"):
        m = re.search(r'(?s)<select[^>]*name="%s"[^>]*>(.*?)</select>' % n, x); print(f"[al] {n} : {[(v, re.sub(r'<[^>]+>', '', t).strip()[:40]) for v, t in re.findall(r'(?s)<option[^>]*value=.([^\"]*).[^>]*>(.*?)</option>', m.group(1))][:45] if m else 'pas de liste'}", flush=True)
    try:
        r2().download_file("openfirm-site", "_state/europe/al/entreprises.parquet", "/tmp/al.parquet"); d = pd.read_parquet("/tmp/al.parquet", columns=["date_debut", "ville", "forme_brute"]); c = d["date_debut"].value_counts()
        print(f"[al] {len(d)} lignes ; jours avec 100 sujets et plus : {int((c >= 100).sum())} ({int(c[c >= 100].sum())} sujets) ; 300 et plus : {int((c >= 300).sum())} ; plus chargés {c.head(12).to_dict()} ; par année {d['date_debut'].str[:4].value_counts().sort_index().to_dict()}", flush=True)
    except Exception as e:
        print(f"[al] base : {type(e).__name__} {str(e)[:120]}", flush=True)
    def lire(**k):
        time.sleep(2.5); q = dict.fromkeys(CH, ""); q.update(orderColumn="0", orderDir="asc"); q.update(k)
        y = urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode(q).encode(), headers=UA), timeout=180).read().decode("utf-8", "replace"); m = re.search(r"response\s*=\s*JSON\.parse\(\s*(?=\")", y)
        if not m:
            return []
        j, _ = js_json(re.match(r'"(?:[^"\\]|\\.)*"', y[m.end():], re.S).group(0)); return j if isinstance(j, list) else list(j.values())
    J = dict(dataNga="02/03/2015", dataNe="02/03/2015"); b = lire(**J); print(f"[al] jour témoin : {len(b)} ; champs {list(b[0]) if b else ''}", flush=True)
    m = re.search(r'(?s)<select[^>]*name="statusiIBiznesit"[^>]*>(.*?)</select>', x)
    for v in [v for v in re.findall(r'<option[^>]*value="([^"]+)"', m.group(1))][:8] if m else []:
        l = lire(statusiIBiznesit=v, **J); print(f"[al] situation {v} : {len(l)} ; valeurs {dict(collections.Counter(str(o.get('statusiISubjektit')) for o in l))}", flush=True)
    for k, v in (("nipt", "L5"), ("nipt", "A"), ("emriISubjektit", "a"), ("emriISubjektit", "z"), ("orderColumn", "1"), ("orderColumn", "3")):
        l = lire(**{**J, k: v}); print(f"[al] {k}={v} : {len(l)} ; communs avec le témoin {len({o.get('nipti') for o in l} & {o.get('nipti') for o in b})} ; fin par A {sum(str(o.get('nipti')).endswith('A') for o in l)}", flush=True)


def albanie_suite():
    """23.12 : la base du QKB est lue en entier ; ensuite on ajoute seulement. 1) une fois, les journées trop chargées (100 sujets et plus) relues par ville, puis par forme, puis par lettre du nom ;
    2) chaque semaine, les jours récents. Le site ne dit pas si un sujet est encore actif (« Aprovuar » pour tous) : situation inconnue. Jamais les administrateurs ni les associés."""
    r2().download_file("openfirm-site", "_state/europe/al/entreprises.parquet", "/tmp/al.parquet"); base = pd.read_parquet("/tmp/al.parquet"); base = base[base["source"].fillna("").str.contains("QKB")].copy(); D = pd.Timestamp; st = r2_json("al/stats.json") or {}
    if len(base) < 300000:
        raise RuntimeError(f"al : base de {len(base)} sujets seulement, rien n'est fait")
    U = "https://format.qkb.gov.al/kerko-per-subjekt/"; CH = ("orderColumn", "orderDir", "nipt", "emriISubjektit", "emriTregtar", "statusiIBiznesit", "formeLigjore", "pronesia", "dataNga", "dataNe", "numriId", "administrator", "aksionerOrtak", "sektoriIVeprimtarise", "qarku", "qyteti", "adresa")
    L = Lente("al-suite", [], 2.0); E = L.e
    if not permis(U):
        L.stop("interdit par robots.txt")
    if "v" not in E:
        n = base.groupby(["date_debut", base["ville"].fillna("").str.strip().str.lower()]).size(); jour = base["date_debut"].value_counts(); F = []
        if not st.get("jours_charges_relus"):
            F = [f"{j}|{v}" for (j, v), k in n.items() if v and k >= 35 and jour[j] >= 95]
        fin = min(D(base["date_debut"].dropna().loc[lambda x: x <= time.strftime("%Y-%m-%d")].max()), D.now()); recents = [f"{x:%Y-%m-%d}|" for x in pd.date_range(fin - pd.Timedelta(days=21), D.now())]
        E.update({"v": 1, "file": recents + F, "pleins": 0, "relire": bool(F) or bool(st.get("jours_charges_relus"))}); L.garder(); print(f"[al] {len(recents)} jours récents, {len(F)} journées chargées à relire par ville", flush=True)
    def lire(sens="asc", **k):
        q = dict.fromkeys(CH, ""); q.update(orderColumn="0", orderDir=sens, **k)
        for essai in range(5):
            L.attendre()
            try:
                x = urllib.request.urlopen(urllib.request.Request(U, data=urllib.parse.urlencode(q).encode(), headers=UA), timeout=180).read().decode("utf-8", "replace"); m = re.search(r"response\s*=\s*JSON\.parse\(\s*(?=\")", x)
                if m:
                    j, _ = js_json(re.match(r'"(?:[^"\\]|\\.)*"', x[m.end():], re.S).group(0)); l = j if isinstance(j, list) else list(j.values())
                    for o in l:
                        n = str(o.get("nipti") or "").strip()
                        if n:
                            E["vus"][n] = [o.get("emriISubjektit") or o.get("emriTregtar"), o.get("formaLigjore"), o.get("dataERegjistrimit"), o.get("qyteti")]
                    return {str(o.get("nipti")) for o in l}
                if "var response = null" in x:
                    return set()
                err = "page sans résultat lisible"
            except urllib.error.HTTPError as e:
                if e.code in (403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                err = f"HTTP {e.code}"
            except Exception as e:
                err = type(e).__name__
            print(f"[al] {err}", flush=True); time.sleep(20 * (essai + 1))
        L.stop("le site ne répond plus")
    def tout(**k):   # vrai si la liste est complète : moins de 50, ou les deux ordres se recouvrent
        a = lire(**k)
        return len(a) < 50 or bool(a & lire("desc", **k))
    while L.tour():
        j, v = E["file"][0].split("|"); k = dict(dataNga=f"{D(j):%d/%m/%Y}", dataNe=f"{D(j):%d/%m/%Y}")
        if v:
            k["qyteti"] = v
        if not tout(**k):
            if not v:   # jour récent chargé : ville par ville
                E["file"][1:1] = [f"{j}|{x}" for x in ("tirane", "durres", "vlore", "fier", "elbasan", "shkoder", "korce", "lezhe", "berat", "gjirokaster", "sarande", "lushnje", "kavaje", "pogradec", "kruje", "kurbin", "diber", "kukes", "mat", "librazhd")]
            else:
                for g in ("Person Fizik", "Shoqeri me pergjegjesi te kufizuar"):
                    if not tout(**k, formeLigjore=g):
                        r = [tout(**k, formeLigjore=g, emriISubjektit=c) for c in "aeiou"]; E["pleins"] += not all(r)
        E["file"].pop(0)
    d = pd.DataFrame([(n, *v) for n, v in E["vus"].items()], columns=["numero", "nom", "forme_brute", "date_debut", "ville"]); neufs = int((~d["numero"].isin(set(base["numero"]))).sum())
    print(f"[al] {len(d)} sujets relus, dont {neufs} absents de la base ; {E['pleins']} listes encore pleines", flush=True)
    d["date_debut"] = pd.to_datetime(d["date_debut"], errors="coerce", dayfirst=True).dt.strftime("%Y-%m-%d"); d["individuelle"] = d["forme_brute"].fillna("").str.contains("Person Fizik", case=False); d["statut"] = "autre"; d["pays"] = "al"; d["id"] = "al:" + d["numero"]
    d["numero_registre"] = d["numero"]; d["source"] = "Qendra Kombëtare e Biznesit (QKB), recherche publique"; d["licence"] = "consultation publique"; base["numero_registre"] = base["numero"]
    d = pd.concat([d, base], ignore_index=True).drop_duplicates("numero").reset_index(drop=True); d["lei"] = None
    ecrire("al", avec_gleif("al", d), {"note": "situation actuelle non fournie par le site", "jours_charges_relus": E["relire"], "listes_pleines": E["pleins"] or st.get("listes_pleines", 0)}); L.fini()


def sondes166():   # 24.12 (2h) : Monténégro : registre public IRMS (page, puis une recherche) et liste officielle de 2021 (forme du fichier). Valeurs masquées
    M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(t))); U = "https://irms.tax.gov.me/public/search-register/business-entities"
    navigateur2([("me", U)])
    if permis(U):
        p, n, g = _chrome(); g.on("response", lambda r: r.request.resource_type in ("xhr", "fetch") and print(f"[me] {r.request.method} {r.url[:200]} {str(r.request.post_data)[:400]} : {r.status} {forme_json(json.loads(r.text()))[:900] if 'json' in (r.headers.get('content-type') or '') else r.headers.get('content-type')}", flush=True))
        try:
            g.goto(U, timeout=60000); g.wait_for_timeout(6000); i = g.locator("input:visible"); print(f"[me] {i.count()} champs ; boutons {g.locator('button:visible').all_inner_texts()[:12]} ; libellés {g.locator('label:visible').all_inner_texts()[:14]}", flush=True)
            i.first.fill("montenegro"); g.keyboard.press("Enter"); g.wait_for_timeout(3000); b = g.locator("button:visible").filter(has_text=re.compile("(?i)pretra|search|traži")); print(f"[me] {b.count()} boutons de recherche", flush=True)
            if b.count():
                b.first.click(); g.wait_for_timeout(9000)
            print(f"[me] lignes {g.locator('tr').count()} ; captcha {bool(re.search('(?i)captcha|turnstile', g.content()))} ; {M(g.evaluate('document.body.innerText'))[:900]!r}", flush=True)
        except Exception as e:
            print(f"[me] {type(e).__name__} {str(e)[:250]}", flush=True)
        n.close(); p.stop()
    W = "https://wapi.gov.me/download/7fe40a12-8f40-4780-95e1-3044b2f7e25f?version=1.0"
    try:
        if permis(W):
            telecharger(W, "/tmp/me.xlsx")
            for k, d in pd.read_excel("/tmp/me.xlsx", sheet_name=None, header=None, dtype=str).items():
                print(f"[me] feuille {k} : {d.shape} ; premières lignes {[[M(c)[:40] for c in r] for r in d.head(4).values.tolist()]} ; en-tête {d.iloc[0].tolist()} ; valeurs distinctes {d.nunique().tolist()}", flush=True)
        else:
            print("[me] wapi.gov.me interdit par robots.txt", flush=True)
    except Exception as e:
        print(f"[me] liste : {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes167():   # 24.12 (2h15) : Monténégro : annonces publiques de l'administration fiscale (types de titres seulement)
    B = "https://irms.tax.gov.me"; T = {}
    for u in ("/public/content/landing.json", "/public/api/public-announcements/landing-content"):
        if permis(B + u):
            time.sleep(2); j = json.loads(get(B + u, 90)); P = j["posts"]; t = pd.Series([" ".join(re.sub(r"\d+", "9", str(o.get("titleKey"))).split()[:3]) for o in P]); a = pd.Series([str(o.get("date"))[-5:] for o in P])
            print(f"[me] {u} : {len(P)} ; débuts de titres {t.value_counts().head(25).to_dict()} ; années {a.value_counts().head(8).to_dict()} ; fichiers {pd.Series([str(o.get('download'))[-5:] for o in j['attachmentDocuments']]).value_counts().head(6).to_dict()} ; adresses {sorted(set(re.sub(r'[^/]+$', '…', str(o.get('linkPath'))) for o in j['attachmentDocuments']))[:6]}", flush=True)


def montenegro():
    """24.12 : liste officielle des entreprises (administration fiscale, gov.me, fichier publié le 3.11.2021). PÉRIMÉ : situation actuelle inconnue. Le registre lui-même (irms.tax.gov.me) demande un captcha à chaque recherche : non lu."""
    W = "https://wapi.gov.me/download/7fe40a12-8f40-4780-95e1-3044b2f7e25f?version=1.0"
    if not permis(W):
        raise RuntimeError("me : interdit par robots.txt")
    telecharger(W, "/tmp/me.xlsx"); d = pd.read_excel("/tmp/me.xlsx", sheet_name=0, dtype=str); d.columns = ["nom", "numero", "secteur", "activite_brute", "ville", "date_debut"]; n0 = len(d)
    d["numero"] = d["numero"].fillna("").str.strip(); print(f"[me] {n0} lignes ; longueur des numéros {d['numero'].str.len().value_counts().head(6).to_dict()} ; numéros en double {int(d['numero'].duplicated().sum())} ; mêmes nom et numéro {int(d.duplicated(['nom', 'numero']).sum())} ; années {d['date_debut'].str[:4].value_counts().sort_index().tail(8).to_dict()} ; communes {d['ville'].value_counts().head(26).to_dict()}", flush=True)
    bon = d["numero"].str.fullmatch(r"\d{8}"); d["numero"] = d["numero"].where(bon)   # un numéro plus long serait un numéro de personne : jamais gardé
    d = d[d["nom"].notna()].copy(); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip(); d = d.drop_duplicates(["nom", "numero", "ville"]).reset_index(drop=True); m = d["nom"].str.upper().str.replace(r"[.,\"„“”]", " ", regex=True).str.replace(r"\s+", " ", regex=True).str.strip()
    d["forme_brute"] = None
    for r, f in ((r"\bD ?O ?O\b|OGRANIČENOM ODGOVORNOŠĆU|OGRANICENOM ODGOVORNOSCU", "DOO"), (r"AKCIONARSKO|\bA ?D\b", "AD"), (r"DIO STRANOG|DIO DRUŠTVA|PREDSTAVNIŠTVO|PREDSTAVNISTVO|FILIJALA", "DIO STRANOG DRUSTVA"), (r"ORTAČKO|ORTACKO|\bO ?D\b|KOMANDITNO|\bK ?D\b", "OD"), (r"UDRUŽENJE|UDRUZENJE|\bNVO\b|NVU|SAVEZ|KLUB|FONDACIJA", "UDRUZENJE"),
                 (r"\bJ ?U\b|JAVNA USTANOVA|JAVNO PREDUZEĆE|\bJ ?P\b|OPŠTINA|MINISTARSTVO", "JAVNO"), (r"PREDUZETNI|\bPR\b|\bSTR\b|\bSZR\b|\bSUR\b|S ?T ?R\b|RADNJA", "PREDUZETNIK")):
        d.loc[d["forme_brute"].isna() & m.str.contains(r, regex=True), "forme_brute"] = f
    print(f"[me] {len(d)} entités ; sans numéro {int(d['numero'].isna().sum())} ; formes lues dans le nom {d['forme_brute'].value_counts(dropna=False).to_dict()}", flush=True)
    k = d["numero"].fillna("s") + "-" + d.groupby(d["numero"].fillna("s")).cumcount().astype(str); d["id"] = "me:" + k.str.replace(r"^(\d{8})-0$", r"\1", regex=True); d["numero"] = d["id"].str[3:]
    d["date_debut"] = pd.to_datetime(d["date_debut"], errors="coerce").dt.strftime("%Y-%m-%d"); d["individuelle"] = d["forme_brute"].eq("PREDUZETNIK"); d["statut"] = "autre"; d["pays"] = "me"; d["source"] = "Poreska uprava Crne Gore, spisak privrednih subjekata (novembre 2021)"; d["licence"] = "document public du gouvernement, aucune licence écrite"
    ecrire("me", avec_gleif("me", d), {"etat": "2021-11-03", "note": "PÉRIMÉ : liste officielle de novembre 2021 ; situation actuelle inconnue"})


def sondes168():   # 24.12 (6h30) : Macédoine du Nord : la recherche par début de numéro rend-elle tout ? Comptes seulement
    import html as H
    U = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice="; r2().download_file("openfirm-site", "_state/europe/mk/entreprises.parquet", "/tmp/mk.parquet"); b = pd.read_parquet("/tmp/mk.parquet", columns=["numero"])["numero"].astype(str); b = b[b.str.fullmatch(r"[45]\d{12}")]
    for k in (7, 8, 9, 10, 11):
        v = b.str[:k].value_counts(); print(f"[mk] débuts de {k} chiffres : {len(v)} ; plus gros {v.head(6).tolist()}", flush=True)
    q4 = b[b.str[0].eq("4")]; print(f"[mk] en 4, par bureau {q4.str[1:4].value_counts().head(20).to_dict()} ; par année {q4.str[4:7].value_counts().sort_index().loc[lambda x: x > 50].to_dict()} ; rang {q4.str[7:9].value_counts().sort_index().head(30).to_dict()}", flush=True)
    def lire(q):
        time.sleep(3.2); x = urllib.request.urlopen(urllib.request.Request(U + urllib.parse.quote(q), headers=UA), timeout=60).read().decode("utf-8", "replace"); n = set(re.findall(r"prikazi[?]edb=((?:MK)?[0-9]+)", x))
        return n, "премногу" in x, x
    n, t, x = lire("4080012"); print(f"[mk] texte de la page {re.sub(r'[0-9]', '9', re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', re.sub(r'(?s)<(script|style)[ >].*?</\1>', '', x))))[:100]!r} ; pages {re.findall(r'href=.([^ >]*(?:page|strana)[^ >]*)', x)[:5]}", flush=True)
    for q in ("4080012", "40800125", "4030005", "40300055", "403000550", "4080020", "40800205", "400201", "4057015", "40570155", "МК4080", "MK40800205"):
        n, t, x = lire(q); d = q.replace("MK", ""); print(f"[mk] {q} : {len(n)} réponses ; trop {t} ; dans la base {int(b.str.startswith(d).sum())} ; hors base {len({z.replace('MK', '') for z in n} - set(b))} ; ne commencent pas ainsi {sum(not z.replace('MK', '').startswith(d) for z in n)}", flush=True)
    for q in ("ДООЕЛ Скопје", "Макстил", "Алкалоид", "Комерцијална банка", "Тиквеш"):
        n, t, x = lire(q); print(f"[mk] nom {q} : {len(n)} ; trop {t} ; hors base {len({z.replace('MK', '') for z in n} - set(b))}", flush=True)


def sondes169():   # 24.12 (6h40) : Macédoine du Nord : quels numéros manquent ? Débuts de numéro de sociétés (nom contenant un mot de société) ; rang et clé masqués
    import collections
    U = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice="; r2().download_file("openfirm-site", "_state/europe/mk/entreprises.parquet", "/tmp/mk.parquet"); b = set(pd.read_parquet("/tmp/mk.parquet", columns=["numero"])["numero"].astype(str))
    M, K, tot = collections.Counter(), collections.Counter(), collections.Counter()
    for q in ("Алкалоид", "Макпетрол", "Витаминка", "Цементарница", "Гранит АД", "Техномаркет", "Макпромет", "Сигма ДОО", "Алфа ДОО", "Интер ДОО", "Про ДОО Скопје", "Транспорт ДОО", "Инженеринг ДОО Скопје", "Консалтинг ДООЕЛ Скопје", "Фарма ДООЕЛ", "Градба ДООЕЛ", "Аптека ДОО", "Софтвер ДООЕЛ"):
        time.sleep(3.2); x = urllib.request.urlopen(urllib.request.Request(U + urllib.parse.quote(q), headers=UA), timeout=60).read().decode("utf-8", "replace"); n = {z.replace("MK", "") for z in re.findall(r"prikazi[?]edb=((?:MK)?[0-9]+)", x)}; h = n - b
        print(f"[mk] {q} : {len(n)} ; trop {'премногу' in x} ; hors base {len(h)}", flush=True)
        for z in n:
            c = (z[:4], z[4:7], z[7:9], len(z)); (M if z in h else K)[c] += 1
    for nom, C in (("manquent", M), ("présents", K)):
        print(f"[mk] {nom} : {sum(C.values())} ; bureaux {collections.Counter({}) if not C else pd.Series([k[0] for k in C.elements()]).value_counts().head(15).to_dict()} ; années {pd.Series([k[1] for k in C.elements()]).value_counts().head(20).to_dict()} ; rangs {pd.Series([k[2] for k in C.elements()]).value_counts().head(15).to_dict()} ; longueurs {pd.Series([k[3] for k in C.elements()]).value_counts().to_dict()}", flush=True)
    for (d, n) in list(collections.Counter(k[0] + k[1] + k[2] for k in M.elements()).most_common(5)):
        time.sleep(3.2); x = urllib.request.urlopen(urllib.request.Request(U + d, headers=UA), timeout=60).read().decode("utf-8", "replace"); print(f"[mk] recherche {d} : trop {'премногу' in x} ; {len(set(re.findall(r'prikazi[?]edb=', x)))} ; {len(re.findall(r'prikazi[?]edb=', x))} liens ; non trouvé {'Не е пронајден' in x} ; base {sum(z.startswith(d) for z in b)}", flush=True)


def sondes170():   # 24.12 (6h50) : Macédoine du Nord : la page de résultats a-t-elle une suite ? Liens et formulaires, noms masqués
    U = "https://ujp.gov.mk/mk/prebaruvanje_pravni_lica/prebaruvaj?pravno_lice="; M = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    x = get(U + "403099734", 60).decode("utf-8", "replace"); i = x.find("prikazi?edb="); j = x.rfind("prikazi?edb="); T = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x[j:j + 2500]))
    print(f"[mk] liens de la zone {sorted(set(re.sub(r'edb=[A-Z0-9]+', 'edb=…', l) for l in re.findall(r'href=[\"\']([^\"\']+)', x[max(0, i - 3000):j + 2500])))[:30]} ; après la liste {M(T)[:300]!r} ; avant {re.sub(r'\s+', ' ', re.sub(r'<[^>]+>', ' ', x[max(0, i - 2500):i]))[-400:]!r}", flush=True)
    for q in ("4030997340", "4030997341", "4030997342", "4030997343"):
        time.sleep(3.2); y = get(U + q, 60).decode("utf-8", "replace"); print(f"[mk] {q} : {len(re.findall(r'prikazi[?]edb=', y))} ; trop {'премногу' in y}", flush=True)


def sondes171():   # 24.12 (7h) : Macédoine du Nord : essai de la lecture page par page, sur quelques débuts de numéro, sans rien écrire
    global Lente
    class Essai:
        def __init__(self, cc, file, pause):
            self.e = {"vus": {}, "file": ["403099734", "408002557", "4030005", "4080012"], "req": 0}; self.pause = pause; self.t0 = time.time()
        def attendre(self): time.sleep(self.pause); self.e["req"] += 1
        def tour(self):
            print(f"[mk] {self.e['req']} requêtes, {len(self.e['vus'])} lues, reste {len(self.e['file'])}", flush=True); return bool(self.e["file"]) and self.e["req"] < 70
        def stop(self, m): raise RuntimeError(m)
    garde = Lente; Lente = Essai
    try:
        macedoine()
    except RuntimeError as e:
        print(f"[mk] fin de l'essai : {e}", flush=True)
    finally:
        Lente = garde


def sondes157():   # 24.12 : Islande, le site répond-il encore ? Une demande par page, rien d'autre
    for u in ("https://www.skatturinn.is/", "https://www.skatturinn.is/fyrirtaekjaskra/", "https://www.skatturinn.is/fyrirtaekjaskra/leit?kt=440822", "https://www.rsk.is/", "https://www.althingi.is/"):
        t = time.time()
        try:
            b = get(u, 40); print(f"[is] {u} : {len(b)} octets, {time.time() - t:.1f} s", flush=True)
        except Exception as e:
            print(f"[is] {u} : {type(e).__name__} {str(e)[:100]}, {time.time() - t:.1f} s", flush=True)
        time.sleep(12)


def fj_controle():   # 24.12 : Fidji, la liste lue est-elle entière et ses états sont-ils à jour ? Comptes seulement
    V = r2_json("fj-avance/etat.json")["vus"]; d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["numero", "nom", "type", "etat"]); N = d["nom"].str.upper()
    print(f"[fj] noms avec E {N.str.contains('E').sum()} (236760 rendues), I {N.str.contains('I').sum()} (234814 rendues), A {N.str.contains('A').sum()} (246747 annoncées)", flush=True)
    n = pd.to_numeric(d["numero"], errors="coerce"); print(f"[fj] numéros par type et état {n.groupby([d['type'], d['etat']]).describe(percentiles=[.5])[['count', 'min', '50%', 'max']].round().to_dict('index')}", flush=True)
    g = avec_gleif("fj", pd.DataFrame(columns=COLS)); cle = lambda x: x.fillna("").str.upper().str.replace(r"\b(PTE|LTD|LIMITED|PRIVATE|PTY|INC|COMPANY|CO)\b|[^A-Z0-9]", "", regex=True)
    print(f"[fj] {len(g)} à LEI ; statuts {g['statut'].value_counts().to_dict()}", flush=True); e = pd.Series(d["etat"].values, index=cle(d["nom"])); c = cle(g["nom"])
    for st in ("actif", "radie", "autre"):
        k = c[g["statut"].eq(st)]; k = k[k.ne("")]; t = [("ACTIVE" if "ACTIVE" in set(e.loc[[x]]) else e.loc[[x]].iloc[0]) if x in e.index else "absente" for x in k]; print(f"[fj] LEI {st} : {pd.Series(t, dtype=object).value_counts().to_dict()}", flush=True)


def sondes172():   # 24.12 (6h50) : formes brutes les plus fréquentes, comptes seulement
    for cc in ("fj", "td", "cg", "cm", "ga", "ao"):
        r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/f.parquet"); d = pd.read_parquet("/tmp/f.parquet", columns=["forme_brute", "statut", "individuelle"])
        print(f"[{cc}] {len(d)} ; statuts {d['statut'].value_counts().to_dict()} ; individuelles {int(d['individuelle'].fillna(False).astype(bool).sum())} ; formes {d['forme_brute'].fillna('(vide)').value_counts().head(45).to_dict()}", flush=True)


def sondes173():   # 24.12 (10h) : États américains jamais regardés : catalogues de données ouvertes (Socrata), jeux qui portent le registre des sociétés
    vus = set()
    for q in ("business entities", "registered business entities", "corporations secretary of state", "corporation division entities", "active corporations", "business registry", "LLC registrations", "business entity search"):
        u = "https://api.us.socrata.com/api/catalog/v1?only=datasets&limit=100&q=" + urllib.parse.quote(q)
        if not permis(u):
            print("[us] catalogue Socrata : interdit par robots.txt", flush=True); return
        time.sleep(2)
        try:
            for r in json.loads(get(u, 60))["results"]:
                o, dom = r["resource"], r["metadata"]["domain"]; col = " ".join(o.get("columns_name") or []).lower()
                if o["id"] in vus or not re.search(r"entity|corporation|business", (o["name"] + col).lower()) or not re.search(r"name", col) or o.get("updatedAt", "") < "2025-06":
                    continue
                vus.add(o["id"])
                if re.search(r"state|\.gov", dom) and re.search(r"(?i)entit|corporat|registr|llc|incorporat", o["name"]):
                    print(f"[us] {dom} {o['id']} « {o['name'][:90]} » màj {o.get('data_updated_at', o['updatedAt'])[:10]} ; colonnes {(o.get('columns_name') or [])[:14]}"[:520], flush=True)
        except Exception as e:
            print(f"[us] {q} : {type(e).__name__} {str(e)[:100]}", flush=True)


def sondes174():   # 24.12 (10h) : États américains jamais regardés : recherche publique de chaque registre, une page chacun
    navigateur([("us-nv", "https://esos.nv.gov/EntitySearch/OnlineEntitySearch"), ("us-nm", "https://enterprise.sos.nm.gov/search"), ("us-ut", "https://businessregistration.utah.gov/EntitySearch/OnlineEntitySearch"), ("us-vt", "https://bizfilings.vermont.gov/business/businesssearch"), ("us-sd", "https://sosenterprise.sd.gov/BusinessServices/Business/FilingSearch.aspx"),
                ("us-ks", "https://www.sos.ks.gov/eforms/BusinessEntity/Search.aspx"), ("us-az", "https://ecorp.azcc.gov/EntitySearch/Index"), ("us-ms", "https://corp.sos.ms.gov/corp/portal/c/page/corpBusinessIdSearch/portal.aspx"), ("us-nh", "https://quickstart.sos.nh.gov/online/BusinessInquire"), ("us-la", "https://coraweb.sos.la.gov/commercialsearch/commercialsearch.aspx"),
                ("us-al", "https://arc-sos.state.al.us/CGI/CORPNAME.MBR/INPUT"), ("us-mi", "https://mibusinessregistry.lara.state.mi.us/search/business"), ("us-wi", "https://apps.dfi.wi.gov/apps/corpsearch/Search.aspx"), ("us-ma", "https://corp.sec.state.ma.us/corpweb/CorpSearch/CorpSearch.aspx"), ("us-nj", "https://www.njportal.com/DOR/BusinessNameSearch/Search/BusinessName"),
                ("us-nd", "https://firststop.sos.nd.gov/search/business"), ("us-sc", "https://businessfilings.sc.gov/BusinessFiling/Entity/Search"), ("us-gu", "https://www.guamtax.com/"), ("us-ne", "https://www.nebraska.gov/sos/corp/corpsearch.cgi?nav=search")])


def sondes175():   # 24.12 (10h30) : Dakota du Sud (base entière à télécharger ?), Vermont, Nouveau-Mexique, New Jersey : conditions et forme des réponses. Textes des réponses jamais affichés, seulement noms de champs et comptes
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip(); p, n, g = _chrome(); vu = []
    def forme(j, k=0):
        return {a: forme(b, k + 1) for a, b in list(j.items())[:45]} if isinstance(j, dict) and k < 4 else [len(j), forme(j[0], k + 1)] if isinstance(j, list) and j else j if isinstance(j, (int, bool)) and k < 3 else type(j).__name__
    def rep(r):
        if r.request.resource_type in ("xhr", "fetch") and "json" in (r.headers.get("content-type") or "") and re.search(r"vermont|nm\.gov|sd\.gov", r.url):
            try:
                vu.append(f"{r.request.method} {r.status} {r.url[:160]} corps {str(r.request.post_data)[:500]} -> {json.dumps(forme(r.json()))[:1300]}")
            except Exception as e:
                vu.append(f"{r.url[:120]} {type(e).__name__}")
    g.on("response", rep)
    try:
        u = "https://sosenterprise.sd.gov/BusinessServices/Business/FilingSearch.aspx"
        if permis(u):
            g.goto(u, timeout=60000); g.wait_for_timeout(3000); c = g.content(); t = txt(c); i = t.find("full database"); print(f"[us-sd] {t[max(0, i - 300):i + 900]!r} ; liens {[l for l in re.findall(r'href=.([^ >]+)', c) if re.search('(?i)download|data|bulk|fee', l)][:15]}", flush=True)
        for u in ("https://sosenterprise.sd.gov/robots.txt", "https://enterprise.sos.nm.gov/robots.txt", "https://bizfilings.vermont.gov/robots.txt", "https://api.bizfilings.vermont.gov/robots.txt", "https://www.njportal.com/robots.txt", "https://corp.sec.state.ma.us/robots.txt"):
            try:
                time.sleep(1); b = get(u, 30).decode("utf-8", "replace"); print(f"[us] {u} : {re.sub(chr(10), ' | ', b)[:300]!r}", flush=True)
            except Exception as e:
                print(f"[us] {u} : {type(e).__name__} {str(e)[:60]}", flush=True)
        if permis("https://bizfilings.vermont.gov/business/businesssearch") and permis("https://api.bizfilings.vermont.gov/api/"):
            g.goto("https://bizfilings.vermont.gov/business/businesssearch", timeout=60000); g.wait_for_timeout(5000); vu.clear(); g.locator("[id=businessName], [formcontrolname=businessName]").first.fill("maple"); g.locator("button:has-text('Search'):visible").last.click(); g.wait_for_timeout(8000)
            print(f"[us-vt] appels {vu}"[:4500], flush=True); t = txt(g.content()); print(f"[us-vt] {[m for m in re.findall(r'[0-9,]+ ?(?:of|results|records) ?[0-9,]*', t)][:8]} ; captcha {bool(re.search('captcha', g.content(), re.I))} ; liens {[l for l in re.findall(r'href=.([^ >]+)', g.content()) if re.search('(?i)term|polic|legal|disclaim', l)][:6]}", flush=True)
        if permis("https://enterprise.sos.nm.gov/search/business") and permis("https://enterprise.sos.nm.gov/api/Records/businesssearch"):
            g.goto("https://enterprise.sos.nm.gov/search/business", timeout=60000); g.wait_for_timeout(6000); vu.clear(); q = g.locator("input[placeholder*='file number'], input[aria-label*='file number']").first; q.fill("mesa"); q.press("Enter"); g.wait_for_timeout(8000)
            print(f"[us-nm] appels {vu}"[:4000], flush=True); c = g.content(); print(f"[us-nm] {re.findall(r'(?i)[^.]{0,120}(?:results|maximum|limit)[^.]{0,100}', txt(c))[:4]} ; captcha {bool(re.search('captcha', c, re.I))} ; liens {[l for l in re.findall(r'href=.([^ >]+)', c) if re.search('(?i)term|polic|legal|disclaim|bulk|data', l)][:8]}", flush=True)
    except Exception as e:
        print(f"[us] {type(e).__name__} {str(e)[:300]}", flush=True)
    n.close(); p.stop()


def sondes176():   # 24.12 (10h45) : Nouveau-Mexique : recherche par numéro, plafond, conditions. Comptes seulement
    U = "https://enterprise.sos.nm.gov/api/businessEntitySearch/webSearch?"; E = {}
    def lire(q, t=2, st=0):
        time.sleep(2); j = json.loads(get(U + urllib.parse.urlencode({"SEARCH_VALUE": q, "QueryTypeId": t, "BusinessRecordTypeId": 0, "BusinessStatusTypeId": st, "FROM_MAIN_SEARCH": ""}), 60)); return j
    vus = {}
    for q, t in (("6028586", 2), ("602858", 2), ("602858", 1), ("602858", 3), ("60285", 2), ("6028", 2), ("60", 2), ("0008105412", 2), ("8105412", 2), ("000810541", 2), ("00081054", 2), ("mesa", 1), ("mesa", 3), ("mesa", 4), ("aa", 1), ("zz", 1)):
        try:
            j = lire(q, t); r = list(j["rows"].values()) if isinstance(j["rows"], dict) else j["rows"]; no = [x["RECORD_NUM"] for x in r]; vus.update({x["ID"]: x for x in r})
            print(f"[us-nm] {q} type {t} : {len(r)} réponses ; autres champs {({k: v for k, v in j.items() if k not in ('rows', 'template')})} ; numéro commence ainsi {sum(z.startswith(q) for z in no)}, contient {sum(q in z for z in no)} ; nom commence ainsi {sum(x['TITLE'][0].lower().startswith(q) for x in r)}, contient {sum(q in x['TITLE'][0].lower() for x in r)} ; longueurs {pd.Series([len(z) for z in no], dtype=object).value_counts().to_dict()}"[:700], flush=True)
        except Exception as e:
            print(f"[us-nm] {q} type {t} : {type(e).__name__} {str(e)[:120]}", flush=True)
    d = pd.DataFrame(vus.values())
    for c in ("BusinessStatusId", "BusinessRecordTypeId", "BusinessRecordSubTypeId", "FormationLocale"):
        print(f"[us-nm] {c} {d[c].value_counts().head(25).to_dict()}", flush=True)
    print(f"[us-nm] identifiants {d['ID'].min()} à {d['ID'].max()} ; dates {d['RegistrationDate'].str.replace(r'[0-9]', '9', regex=True).value_counts().head(3).to_dict()} ; débuts de numéro {d['RECORD_NUM'].str[:4].value_counts().head(30).to_dict()}", flush=True)
    for u in ("https://www.sos.nm.gov/robots.txt", "https://www.sos.nm.gov/terms-of-use/", "https://www.sos.nm.gov/business-services/", "https://www.sos.nm.gov/business-services/business-search/", "https://www.sos.nm.gov/business-services/corporations/"):
        try:
            time.sleep(2)
            if u.endswith("robots.txt") or permis(u):
                x = get(u, 40).decode("utf-8", "replace"); t = x if u.endswith("txt") else re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))
                print(f"[us-nm] {u} : {t[:400] if u.endswith('txt') else [m for m in re.findall(r'(?i)[^.]{0,150}(?:bulk|data request|scrap|automated|commercial purpose|terms of use)[^.]{0,150}', t)][:5]!r} ; liens {[l for l in re.findall(r'href=.([^ >]+)', x) if re.search('(?i)term|polic|bulk|data', l)][:8]}"[:1200], flush=True)
        except Exception as e:
            print(f"[us-nm] {u} : {type(e).__name__} {str(e)[:60]}", flush=True)


def essai_public(S, attente=7000):   # 24.12 (12h27) : Louis a autorisé la lecture malgré les règles des sites (« Oui, tous »), sans captcha ni contrôle anti-robot. La page, puis une recherche. Textes de réponse masqués
    import html as H
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    p, n, g = _chrome(); vu = []
    def rep(r):
        if r.request.resource_type in ("xhr", "fetch", "document") and not re.search("google|facebook|youtube|analytics|clarity", r.url):
            try:
                b = r.text() if "json" in (r.headers.get("content-type") or "") else ""
                vu.append(f"{r.request.method} {r.status} {r.url[:200]} {str(r.request.post_data or '')[:250]} {forme_json(json.loads(b))[:500] if b[:1] in '[{' and b else ''}")
            except Exception:
                vu.append(f"{r.request.method} {r.status} {r.url[:200]}")
    g.on("response", rep)
    for nom, u, mot in S:
        vu.clear(); time.sleep(2)
        try:
            r = g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(attente); c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
            cap = sorted(set(re.findall(r"(?i)recaptcha|hcaptcha|turnstile|challenge-platform|captcha", c)))
            print(f"[{nom}] {r.status if r else None} {g.url[:150]} ; captcha {cap} ; champs {[(i.nth(k).evaluate('e => e.tagName'), i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '', (i.nth(k).get_attribute('placeholder') or i.nth(k).inner_text() or '')[:30]) for k in range(min(20, i.count()))]} ; texte {propre(c)[:700]!r} ; appels {vu[-8:]}"[:3500], flush=True)
            L = [(propre(b)[:40], a[:130]) for a, b in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', c) if re.search(r"(?i)search|recherch|busc|zoek|find|compan|entrepr|societ|empres|regist|annuaire|annonce", a + b)]
            print(f"[{nom}] liens {L[:20]}", flush=True)
            t = g.locator("input[type=text]:visible, input[type=search]:visible, input:not([type]):visible")
            if mot and t.count() and not (r and r.status in (401, 403, 429)):
                vu.clear(); t.first.fill(mot); t.first.press("Enter"); g.wait_for_timeout(attente); c = g.content(); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)
                print(f"[{nom}] recherche « {mot} » : {g.url[:200]} ; captcha {sorted(set(re.findall(r'(?i)recaptcha|hcaptcha|turnstile|captcha', c)))} ; en-têtes {[propre(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', c)][:14]} ; {len(T)} lignes ; ligne {masque(propre(T[-1]))[:250] if T else ''} ; nombres {re.findall(r'(?i)[0-9][0-9 .,]* (?:results?|résultats?|resultados?|entries|records?|of|sur|de) *[0-9]*', propre(c))[:8]} ; page {masque(propre(c))[:300]} ; appels {vu[:10]}"[:4000], flush=True)
        except Exception as e:
            print(f"[{nom}] {u} {type(e).__name__} {str(e)[:150]}", flush=True)
    n.close(); p.stop()


def sondes201():
    essai_public([("mc", "https://www.rci.gouv.mc/", "hotel"), ("bf", "https://www.fichiernationalrccm.bf/", "hotel"), ("ci", "https://www.cepici.gouv.ci/", ""), ("bj", "https://monentreprise.bj/page/annuaire", "hotel"), ("bj2", "https://archive.monentreprise.bj/page/annonces", ""), ("ng", "https://icrp.cac.gov.ng/public-search", "cement"), ("ls", "https://www.companies.org.ls/", "hotel")])


def sondes202():
    essai_public([("bm", "https://www.registrarofcompanies.gov.bm/", "hotel"), ("gg", "https://portal.guernseyregistry.com/e-commerce/companySearch", "hotel"), ("im", "https://services.gov.im/ded/services/companiesregistry/companysearch.iom", "hotel"), ("je", "https://www.jerseyfsc.org/registry/registry-entities/", ""), ("tc", "https://kregistry.tcifsc.tc/kregistry/fweb/admin/requestSearchController.jsp", "hotel"), ("ag", "https://abipco.gov.ag/searchtheregister/", ""), ("gu", "https://www.guamtax.com/", "")])


def sondes203():
    essai_public([("np", "https://company.ocr.gov.np/", ""), ("np2", "https://application.ocr.gov.np/faces/CompanyDetails.jsp", ""), ("om", "https://www.business.gov.om/portal/searchEstablishments", "hotel"), ("sv", "https://www.cnr.gob.sv/", ""), ("sr", "https://www.kkf.sr/", ""), ("sr2", "https://www.surinamechamber.com/", ""), ("at", "https://justizonline.gv.at/jop/web/firmenbuchabfrage", "hotel"), ("uz", "https://registr.stat.uz/", "")])


def sondes204():   # 24.12 : Guernesey (recherche rapide) et Autriche (Firmenbuch public) : plafond, profondeur, forme des termes. Comptes et valeurs de statut seulement
    G = "https://portal.guernseyregistry.com/api/entity/quick-search"
    for q in ("a", "aa", "ab", "the", "limited", "1", "10", "100", "CMP1", "CMP10", " ", "%", "_"):
        try:
            j = json.loads(urllib.request.urlopen(urllib.request.Request(G, data=json.dumps({"searchText": q}).encode(), headers={**UA, "Content-Type": "application/json"}), timeout=90).read()); D = j.get("data") or []
            print(f"[gg] {q!r} : {len(D)} ; numéros {pd.Series([re.sub('[0-9]', '9', str(r['registeredNumber'])) for r in D], dtype=object).value_counts().head(6).to_dict()} ; statuts {pd.Series([r['entityStatusDesc'] for r in D], dtype=object).value_counts().head(8).to_dict()} ; types {pd.Series([r['entityTypeDesc'] for r in D], dtype=object).value_counts().head(8).to_dict()} ; débute par le terme {sum(str(r['registeredName']).lower().startswith(q.lower()) for r in D)}, le contient {sum(q.lower() in str(r['registeredName']).lower() for r in D)}, dans le numéro {sum(q.lower() in str(r['registeredNumber']).lower() for r in D)}", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[gg] {q!r} : HTTP {e.code} {e.read()[:200]!r}", flush=True)
        except Exception as e:
            print(f"[gg] {q!r} : {type(e).__name__} {str(e)[:100]}", flush=True)
        time.sleep(2)
    A = "https://justizonline.gv.at/jop/service/fba/search?"
    for q, n, k in (("hotel", 100, 0), ("hotel", 1000, 0), ("hotel", 100, 35), ("gmbh", 100, 0), ("gmbh", 100, 99), ("gmbh", 100, 100), ("gmbh", 100, 1500), ("a", 100, 0), ("aa*", 100, 0), ("123", 100, 0), ("1234", 100, 0), ("123456", 100, 0), ("*", 100, 0), ("wien", 100, 0)):
        t = time.time()
        try:
            j = json.loads(get(A + urllib.parse.urlencode({"term": q, "size": n, "page": k}), 60)); D = j.get("companies") or []
            print(f"[at] {q!r} taille {n} page {k} : {len(D)} sur {j.get('numResults')}, état {j.get('state')}, {time.time() - t:.1f} s ; statuts {pd.Series([r.get('status') for r in D], dtype=object).value_counts().to_dict()} ; dates {sum(bool(r.get('date')) for r in D)} ; siège {sum(bool(r.get('domicile')) for r in D)} ; contient {sum(q.lower().strip('*') in str(r.get('name')).lower() for r in D)} ; fnr commence {sum(str(r.get('fnr')).startswith(q) for r in D)} ; clés {list(D[0]) if D else ''}", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[at] {q!r} taille {n} page {k} : HTTP {e.code} {e.read()[:200]!r}", flush=True)
        except Exception as e:
            print(f"[at] {q!r} : {type(e).__name__} {str(e)[:100]}", flush=True)
        time.sleep(3)


def sondes205():   # 24.12 : Monaco, Burkina Faso, portée de la recherche publique. Comptes et catégories seulement
    M = "https://teleservice.gouv.mc/rci/recherche/page?"
    for q, n, k in (("", 15, 1), ("a", 15, 1), ("a", 100, 1), ("a", 1000, 1), ("e", 1000, 1), ("e", 1000, 2), ("s", 100, 1), ("%", 15, 1), ("0", 100, 1), ("99S", 100, 1), ("18S", 100, 1), ("hotel", 15, 14)):
        t = time.time()
        try:
            j = json.loads(get(M + urllib.parse.urlencode({"value": q, "size": n, "page": k}), 60)); D = j.get("data") or []; f = lambda c: pd.Series([str(r.get(c)) for r in D], dtype=object).value_counts().head(10).to_dict()
            print(f"[mc] {q!r} taille {n} page {k} : {len(D)} sur {j.get('total')}, {time.time() - t:.1f} s ; numéros {pd.Series([re.sub('[0-9]', '9', str(r.get('numeroRci'))) for r in D], dtype=object).value_counts().head(5).to_dict()} ; états {f('etat')} ; libellés {f('etatLibelle')} ; formes {f('formeJuridique') if D and 'formeJuridique' in D[0] else f('formJuridique')} ; commerçants {f('commercant')} ; avec nom de personne {sum(bool(r.get('nom')) for r in D)}", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[mc] {q!r} taille {n} page {k} : HTTP {e.code} {e.read()[:150]!r}", flush=True)
        except Exception as e:
            print(f"[mc] {q!r} : {type(e).__name__} {str(e)[:100]}", flush=True)
        time.sleep(3)
    import http.cookiejar, html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://www.fichiernationalrccm.bf"
    def lire(u, d=None):
        time.sleep(4)
        with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=B + "/")), timeout=90) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    try:
        x, _ = lire(B + "/registres/search/advanced/1"); print(f"[bf] formulaires {[masque_html(f)[:900] for f in re.findall(r'(?s)<form.*?</form>', x)][:3]}", flush=True)
        x, _ = lire(B + "/"); c = {n: H.unescape(v) for n, v in re.findall(r'<input[^>]*type="hidden"[^>]*name="([^"]+)"[^>]*value="([^"]*)"', x)}; a = re.search(r'<form[^>]*id="searchRegistres"[^>]*action="([^"]+)"', x); print(f"[bf] action {a.group(1) if a else None} ; cachés {list(c)}", flush=True)
        for mot in ("SARL", "BF OUA"):
            y, f = lire(urllib.parse.urljoin(B, a.group(1) if a else "/registres/search/reset/1"), {**c, "searchQ": mot}); t = txt(y); lg = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)
            print(f"[bf] « {mot} » {f} : {len(y)} car., {len(lg)} lignes ; captcha={'captcha' in y.lower()} ; comptes {re.findall(r'(?i)[^.]{0,40}[0-9][0-9 ]* (?:r[ée]sultats?|entreprises?|registres?|enregistrements?)[^.]{0,30}', t)[:4]} ; pages {sorted(set(re.findall(r'href=.([^ >]*(?:page|/p/|limit|show|detail|infos)[^ >]*)', y)))[:12]} ; {[masque(txt(q))[:200] for q in lg[:3]]} ; texte {masque(t)[700:1900]}", flush=True)
    except Exception as e:
        print(f"[bf] {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes206():   # 24.12 : Côte d'Ivoire, Bénin, Nigeria : la page de recherche publique
    essai_public([("ci", "https://annuaireidu.ci/", "hotel"), ("bj", "https://monentreprise.bj/annuaire", "hotel"), ("ng", "https://icrp.cac.gov.ng/public-search", ""), ("ng2", "https://cac.gov.ng/public-search", "cement")], 12000)
    import html as H
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); p, n, g = _chrome(); vu = []
    g.on("response", lambda r: vu.append(f"{r.request.method} {r.status} {r.url[:200]} {str(r.request.post_data or '')[:300]}") if r.request.resource_type in ("xhr", "fetch", "document") else None)
    try:   # Lesotho : bouton « Company Search »
        g.goto("https://www.companies.org.ls/", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000); g.get_by_text("Company Search", exact=False).locator("visible=true").first.click(); g.wait_for_timeout(9000); c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
        print(f"[ls] {g.url[:200]} ; captcha {'captcha' in c.lower()} ; champs {[(i.nth(k).get_attribute('id'), i.nth(k).get_attribute('name'), (i.nth(k).inner_text() or '')[:60]) for k in range(min(25, i.count()))]} ; texte {propre(c)[:900]!r} ; appels {vu[-5:]}", flush=True); vu.clear()
        g.locator("input[type=text]:visible").first.fill("hotel"); g.locator("input[type=text]:visible").first.press("Enter"); g.wait_for_timeout(9000); t = propre(g.content()); print(f"[ls] recherche : {g.url[:200]} ; {re.findall(r'(?i)[^.]{0,30}[0-9]+[^.]{0,12}(?:results?|of|entries|records?)[^.]{0,20}', t)[:5]} ; {re.sub(r'[^W0-9_ ]', 'x', '')}{re.sub(r'[A-Za-z]', 'x', t)[:300]} ; appels {vu[:6]}", flush=True)
    except Exception as e:
        print(f"[ls] {type(e).__name__} {str(e)[:200]}", flush=True)
    n.close(); p.stop()


def monaco():   # 24.12 : Répertoire du commerce et de l'industrie de Monaco (teleservice.gouv.mc/rci, consultation gratuite sans compte ni captcha ; conditions qui interdisent l'extraction, lecture autorisée par Louis le 24.12, 12 h 27). Par début de numéro (année et lettre) ; nom et prénom des personnes jamais gardés
    L = Lente("mc", [f"{a:02d}{c}|1" for a in range(100) for c in "SCPAEG"], 2.0); U = "https://teleservice.gouv.mc/rci/recherche/page?"
    while L.tour():
        q, k = L.e["file"][0].split("|"); k = int(k)
        for essai in range(5):
            L.attendre()
            try:
                j = json.loads(get(U + urllib.parse.urlencode({"value": q, "size": 100, "page": k}), 60)); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                print(f"[mc] {q} page {k} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[mc] {q} page {k} : {type(e).__name__}", flush=True)
            time.sleep(20 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        D = j.get("data") or []; n = j.get("total") or 0; L.e.setdefault("totaux", {})[q] = n
        for r in D:
            if str(r.get("numeroRci") or "").upper().startswith(q):
                L.e["vus"][r["numeroRci"]] = [(r.get("titre") or r.get("sigle") or "").strip(), r.get("etatLibelle"), r.get("formJuridique"), (r.get("dateImmatriculationRci") or "")[:10], bool(r.get("commercant")), " ".join(x for x in (r.get("nom"), r.get("prenom")) if x).strip().upper() == (r.get("titre") or "").strip().upper()]
        L.e["file"][0] = f"{q}|{k + 1}"
        if not D or k * 100 >= n:
            L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "etat", "forme_brute", "date_debut", "commercant", "nom_propre"]); f = d["numero"].str.extract(r"^\d\d([A-Z]+)")[0]
    print(f"[mc] {len(d)} lues sur {sum(L.e['totaux'].values())} annoncées ; lettres {f.value_counts().to_dict()} ; états {d['etat'].value_counts().head(20).to_dict()} ; formes {d['forme_brute'].value_counts().head(25).to_dict()} ; personnes {int(d['commercant'].sum())}, dont sous leur seul nom {int((d['commercant'] & d['nom_propre']).sum())} ; sans nom {int(d['nom'].eq('').sum())} ; années {d['numero'].str[:2].value_counts().head(12).to_dict()}", flush=True)
    if len(d) < 8000:
        L.stop("récolte jugée incomplète")
    e = d["etat"].fillna("").str.lower(); d["statut"] = "autre"; d.loc[e.str.startswith("active") | e.str.contains("liquidation|dissolution"), "statut"] = "actif"; d.loc[e.str.contains("radiation|radié|révocation"), "statut"] = "radie"
    d["individuelle"] = d["commercant"]; d = d[~(d["commercant"] & d["nom_propre"]) & d["nom"].ne("")]   # une personne inscrite sous son seul nom n'est pas gardée
    d["pays"] = "mc"; d["id"] = "mc:" + d["numero"]; d["numero_registre"] = d["numero"]; d["ville"] = "Monaco"; d["date_debut"] = d["date_debut"].replace("", None); d["source"] = "Répertoire du commerce et de l'industrie de Monaco"; d["licence"] = "consultation publique (zone grise acceptée)"
    ecrire("mc", avec_gleif("mc", d.reset_index(drop=True))); L.fini()


def guernesey():   # 24.12 : Guernsey Registry (portal.guernseyregistry.com, recherche rapide publique, sans compte ni captcha ; conditions restrictives, lecture autorisée par Louis le 24.12, 12 h 27). Par début de numéro, 500 réponses au plus. Sociétés, sociétés de personnes et fondations ; ni marques, ni brevets, ni associations
    P = ("CMP", "LP", "LLP", "FND"); L = Lente("gg", [f"{p}{c}" for p in P for c in "0123456789"], 2.0); U = "https://portal.guernseyregistry.com/api/entity/quick-search"
    while L.tour():
        q = L.e["file"][0]
        for essai in range(5):
            L.attendre()
            try:
                D = json.loads(urllib.request.urlopen(urllib.request.Request(U, data=json.dumps({"searchText": q}).encode(), headers={**UA, "Content-Type": "application/json"}), timeout=90).read()).get("data") or []; break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                print(f"[gg] {q} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[gg] {q} : {type(e).__name__}", flush=True)
            time.sleep(20 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        for r in D:
            if re.match(r"(?:CMP|LP|LLP|FND)\d", str(r.get("registeredNumber"))):
                L.e["vus"][r["registeredNumber"]] = [(r.get("registeredName") or "").strip(), r.get("entityStatusDesc"), r.get("entityTypeDesc")]
        L.e["file"].pop(0)
        if len(D) >= 500 and len(q) < 10:   # liste coupée : on précise d'un chiffre
            L.e["file"][:0] = [q + c for c in "0123456789"]
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "etat", "forme_brute"]); n = d["numero"].str.extract(r"^([A-Z]+)(\d+)$")
    print(f"[gg] {len(d)} entités ; débuts {n[0].value_counts().to_dict()} ; plus grands numéros {n[1].astype(float).groupby(n[0]).max().to_dict()} ; états {d['etat'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(25).to_dict()}", flush=True)
    if len(d) < 30000:
        L.stop("récolte jugée incomplète")
    e = d["etat"].fillna("").str.lower(); d["statut"] = "autre"; d.loc[e.str.contains(r"^normal|^current|^registered|strike off listed|winding up part|liquidat"), "statut"] = "actif"; d.loc[e.str.contains(r"dissolved|wound up|migrated|ceased|struck|removed|amalgamated|converted|expired"), "statut"] = "radie"
    d["individuelle"] = False; d["pays"] = "gg"; d["id"] = "gg:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Guernsey Registry (recherche publique)"; d["licence"] = "consultation publique (zone grise acceptée)"
    ecrire("gg", avec_gleif("gg", d[d["nom"].ne("")].reset_index(drop=True))); L.fini()


def sondes207():   # 24.12 : Autriche (taille des pages, profondeur, terme) et Burkina Faso (forme d'une réponse, taille des pages). Comptes et formes masquées
    A = "https://justizonline.gv.at/jop/service/fba/search?"
    for q, n, k in (("hotel", 10, 0), ("hotel", 20, 0), ("hotel", 25, 0), ("hotel", 50, 0), ("hotel", 5, 700), ("gmbh", 5, 0), ("gmbh", 5, 1999), ("gmbh", 5, 2000), ("ab", 5, 0), ("aba", 5, 0), ("123", 5, 0), ("1234", 5, 0), ("12345", 5, 0), ("123456", 5, 0), ("123456a", 5, 0), ("wien", 5, 0)):
        t = time.time()
        try:
            j = json.loads(get(A + urllib.parse.urlencode({"term": q, "size": n, "page": k}), 60)); D = j.get("companies") or []
            print(f"[at] {q!r} taille {n} page {k} : {len(D)} sur {j.get('numResults')}, état {j.get('state')}, {time.time() - t:.1f} s ; statuts {pd.Series([r.get('status') for r in D], dtype=object).value_counts().to_dict()} ; dates {sum(bool(r.get('date')) for r in D)} ; siège {sum(bool(r.get('domicile')) for r in D)} ; contient {sum(q in str(r.get('name')).lower() for r in D)} ; numéros {[str(r.get('fnr')).startswith(q) for r in D]}", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[at] {q!r} taille {n} page {k} : HTTP {e.code} {e.read()[:80]!r}", flush=True)
        except Exception as e:
            print(f"[at] {q!r} : {type(e).__name__} {str(e)[:100]}", flush=True)
        time.sleep(3)
    import http.cookiejar, html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://www.fichiernationalrccm.bf"
    def lire(u, d=None):
        time.sleep(4)
        with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=B + "/")), timeout=90) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    try:
        x, _ = lire(B + "/registres/search/advanced/1"); jet = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', x).group(1)
        for mot, n, pg in (("BF OUA", 10, ""), ("BF OUA", 100, "2"), ("BF OUA 2015", 100, ""), ("OUA2015A1", 100, ""), ("BF BBD", 10, "")):
            t0 = time.time(); y, f = lire(B + "/registres/search/reset/1/advanced/0", {"searchQ": mot, "type": "0", "domaineid": "0", "localiteid": "0", "csrf_token": jet, "maxitems": n, "page": pg, "search": "1"}); j2 = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', y); jet = j2.group(1) if j2 else jet; i = y.find("trouvée"); z = y[i:]
            print(f"[bf] {mot!r} {n} p{pg} : {time.time() - t0:.0f} s, {len(y)} car. ; {re.findall(r'[0-9][0-9 ]* entreprises? trouvées?', txt(y))} ; numéros {len(set(re.findall(r'BF ?[A-Z]{3} ?[0-9]{4} ?[A-Z] ?[0-9]+|BF-[A-Z]{3}-[0-9-]+[A-Z0-9-]+', y)))} ; classes {pd.Series(re.findall(r'class=.([^\"]+)', z), dtype=object).value_counts().head(20).to_dict()}", flush=True)
            if n == 10 and mot == "BF OUA":
                print(f"[bf] forme {masque_html(z[:6000])[:3500] if False else re.sub(r'>([^<]+)<', lambda m: '>' + masque(m.group(1).strip())[:60] + '<', re.sub(r'(?s)<script.*?</script>', '', z[:9000]))[:4500]}".replace("\n", " "), flush=True)
    except Exception as e:
        print(f"[bf] {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes208():   # 24.12 : Côte d'Ivoire (annuaireidu.ci, après le communiqué), Bénin (registre des sociétés de l'APIEx), Nigeria. Textes de réponse masqués ; cookies facultatifs refusés
    import html as H
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, n, g = _chrome(); vu = []
    def rep(r):
        if r.request.resource_type in ("xhr", "fetch", "document") and not re.search("google|facebook|analytics|_rsc", r.url):
            try:
                b = r.text() if "json" in (r.headers.get("content-type") or "") else ""
            except Exception:
                b = ""
            try:
                vu.append(f"{r.request.method} {r.status} {r.url[:260]} {str(r.request.post_data or '')[:300]} {forme_json(json.loads(b))[:700] if b[:1] in ('[', '{') else ''}")
            except Exception:
                vu.append(f"{r.request.method} {r.status} {r.url[:260]}")
    g.on("response", rep)
    def etat(nom, m=1200):
        c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
        print(f"[{nom}] {g.url[:200]} ; captcha {sorted(set(re.findall(r'(?i)recaptcha|hcaptcha|turnstile|captcha', c)))} ; champs {[(i.nth(k).evaluate('e => e.tagName'), i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '', (i.nth(k).get_attribute('placeholder') or i.nth(k).inner_text() or '')[:30]) for k in range(min(18, i.count()))]} ; {len(re.findall('<tr', c))} lignes ; nombres {re.findall(r'(?i)[0-9][0-9 .,]* *(?:results?|résultats?|entreprises?|entries|records?|sociétés?)', propre(c))[:8]} ; texte {propre(c)[:500]!r} ; liens {[a for a in re.findall(r'href=.([^ >]+?)[^a-zA-Z0-9/_?=&.%-]', c) if re.search('(?i)search|recherch|entrepr|page|liste|annuaire|secteur|commune', a)][:15]} ; appels {vu[-6:]}"[:4500], flush=True); vu.clear()
    try:
        g.goto("https://annuaireidu.ci/", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(4000)
        for b in ("#idu-consent-reject", "text=Continuer vers le site"):
            if g.locator(b).locator("visible=true").count():
                g.locator(b).locator("visible=true").first.click(); g.wait_for_timeout(4000)
        etat("ci"); t = g.locator("input[type=text]:visible, input[type=search]:visible")
        if t.count():
            t.first.fill("hotel"); t.first.press("Enter"); g.wait_for_timeout(8000); etat("ci-rech")
    except Exception as e:
        print(f"[ci] {type(e).__name__} {str(e)[:200]}", flush=True)
    for nom, u in (("bj", "https://gdb.guichet.investbenin.bj/#/app/data/pm/latest/view/3/latest"), ("ng", "https://icrp.cac.gov.ng/public-search")):
        try:
            g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(15000); etat(nom)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:200]}", flush=True)
    try:
        g.goto("https://cac.gov.ng/", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(5000); a = g.locator("a[href*='public-search']"); print(f"[ng] cible {a.first.get_attribute('target')}", flush=True)
        r = urllib.request.build_opener(type('N', (urllib.request.HTTPRedirectHandler,), {"redirect_request": lambda *a: None})()).open(urllib.request.Request("https://icrp.cac.gov.ng/public-search", headers=UA), timeout=60); print(f"[ng] direct {r.status} {r.headers.get('Location')}", flush=True)
    except urllib.error.HTTPError as e:
        print(f"[ng] direct {e.code} vers {e.headers.get('Location')}", flush=True)
    except Exception as e:
        print(f"[ng] {type(e).__name__} {str(e)[:200]}", flush=True)
    n.close(); p.stop()


def lesotho():   # 24.12 : registre des sociétés du Lesotho (companies.org.ls, recherche gratuite sans compte ni captcha ; robots.txt interdit tout, lecture autorisée par Louis le 24.12, 12 h 27)
    d = catalyst("ls", "https://www.companies.org.ls/", "Company Search", ["Companies"], "Lesotho Companies Registry (companies.org.ls)", 5000)
    print(f"[ls] villes {d['ville'].value_counts().head(8).to_dict()}", flush=True); ecrire("ls", avec_gleif("ls", d), {"note": "sociétés du registre, recherche publique"})


def sondes209():   # 24.12 : Autriche (profondeur, radiées, deux mots) et Burkina Faso (toute la base d'un mot, 500 par page). Comptes et étiquettes seulement
    A = "https://justizonline.gv.at/jop/service/fba/search?"; vus = {}
    for q, k, plus in (("gmbh", 0, {}), ("gmbh", 1, {}), ("gmbh", 1, {}), ("gmbh", 5000, {}), ("gmbh", 20767, {}), ("gmbh wien", 0, {}), ("gmbh ab", 0, {}), ("og", 0, {}), ("kg", 0, {}), ("ag", 0, {}), ("e.u.", 0, {}), ("eu", 0, {}), ("privatstiftung", 0, {}), ("genossenschaft", 0, {}), ("aktiengesellschaft", 0, {}), ("gesellschaft", 0, {}), ("hotel", 0, {"state": "INACTIVE"}), ("hotel", 0, {"state": "ALL"}), ("hotel", 0, {"state": "HISTORIC"}), ("hotel", 0, {"state": "DELETED"}), ("hotel", 0, {"includeInactive": "true"}), ("aa", 0, {}), ("a a", 0, {}), ("00", 0, {}), ("fn", 0, {})):
        t = time.time()
        try:
            j = json.loads(get(A + urllib.parse.urlencode({"term": q, "size": 10, "page": k, **plus}), 60)); D = j.get("companies") or []; F = {r["fnr"] for r in D}
            print(f"[at] {q!r} page {k} {plus} : {len(D)} sur {j.get('numResults')}, état {j.get('state')}, {time.time() - t:.1f} s ; déjà vus {len(F & set(vus))} ; contient {sum(q in str(r.get('name')).lower() for r in D)} ; statuts {pd.Series([r.get('status') for r in D], dtype=object).value_counts().to_dict()}", flush=True); vus.update(dict.fromkeys(F))
        except urllib.error.HTTPError as e:
            print(f"[at] {q!r} page {k} {plus} : HTTP {e.code} {e.read()[:120]!r}", flush=True)
        except Exception as e:
            print(f"[at] {q!r} : {type(e).__name__} {str(e)[:100]}", flush=True)
        time.sleep(1.5)
    import http.cookiejar, html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://www.fichiernationalrccm.bf"
    def lire(u, d=None):
        time.sleep(3)
        with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=B + "/")), timeout=120) as r:
            return r.read().decode("utf-8", "replace")
    try:
        x = lire(B + "/registres/search/advanced/1"); jet = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', x).group(1)
        for mot, n, pg in (("BF", 500, ""), ("BF", 1000, "2"), ("", 500, ""), ("BF", 500, "250"), ("BF-OUA-01-2025-B", 100, ""), ("BF OUA 2015 B", 100, "")):
            t0 = time.time(); y = lire(B + "/registres/search/reset/1/advanced/0", {"searchQ": mot, "type": "0", "domaineid": "0", "localiteid": "0", "csrf_token": jet, "maxitems": n, "page": pg, "search": "1"}); j2 = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', y); jet = j2.group(1) if j2 else jet
            R = re.findall(r'(?s)<div title="Consulter[^>]*href="/registre/(\d+)-([a-z]+)-([^"]+?)\.html"(.*?)(?=<div title="Consulter|panel-footer|</section>)', y); S = [[txt(q) for q in re.findall(r'(?s)<span class="text-muted">(.*?)</span>', r[3])] for r in R]
            print(f"[bf] {mot!r} {n} p{pg} : {time.time() - t0:.0f} s ; {re.findall(r'[0-9][0-9 ]* entreprises? trouvées?', txt(y))} ; {len(R)} lignes ; genres {pd.Series([r[1] for r in R], dtype=object).value_counts().to_dict()} ; débuts {pd.Series([re.sub(r'-(19|20)..-.*', '', r[2]) for r in R], dtype=object).value_counts().head(8).to_dict()} ; étiquettes {pd.Series([q.split(':')[0].strip() for s in S for q in s], dtype=object).value_counts().to_dict()} ; types {pd.Series([q.split(':', 1)[1].strip(' ,') for s in S for q in s if q.lower().startswith('type') and ':' in q], dtype=object).value_counts().head(10).to_dict()}", flush=True)
    except Exception as e:
        print(f"[bf] {type(e).__name__} {str(e)[:150]}", flush=True)


def sondes210():   # 24.12 : Côte d'Ivoire (annuaireidu.ci) : portée et forme d'une page de résultats. Textes masqués
    import http.cookiejar, html as H
    masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://annuaireidu.ci/"
    def lire(u):
        time.sleep(3)
        with op.open(urllib.request.Request(urllib.parse.urljoin(B, u), headers=dict(UA, Referer=B)), timeout=90) as r:
            return r.read().decode("utf-8", "replace"), r.geturl()
    x, _ = lire("?entree=1"); se = re.search(r'(?s)<select[^>]*name="secteur".*?</select>', x); S = re.findall(r'<option[^>]*value="([^"]+)"[^>]*>([^<]+)', se.group(0)) if se else []; print(f"[ci] {len(S)} secteurs {S[:60]}", flush=True)
    R = "corporate/rechercher_entreprises?"
    for i, q in enumerate(({"nom_sigle": "hotel"}, {"nom_sigle": ""}, {"nom_sigle": "a"}, {"nom_sigle": "sarl"}, {"numero_idu": "CI-2025"}, {"numero_idu": "CI"}, *({"secteur": s[0]} for s in S[:4]))):
        t0 = time.time()
        try:
            y, f = lire(R + urllib.parse.urlencode({"nom_sigle": "", "numero_idu": "", "secteur": "", **q})); t = txt(y); k = t.find("trouvée")
            print(f"[ci] {q} : {time.time() - t0:.0f} s, {len(y)} car. ; {re.findall(r'[0-9][0-9 .,]* (?:entreprise|résultat)[^ ]*', t)[:3]} ; fin d'adresse {f[-60:]} ; pages {sorted(set(H.unescape(a) for a in re.findall(r'(?:href|data-url|onclick)=.([^>]*?(?:page|offset|per_page|rechercher_entreprises/)[^>]*?)[\" ]', y)))[:8]} ; numéros {len(set(re.findall(r'CI-[0-9]{4}-[0-9A-Z -]+', y)))} ; identifiants {sorted(set(re.sub('[0-9]', '9', a) for a in re.findall(r'CI-[A-Z0-9-]{6,30}', y)))[:4]}", flush=True)
            if i == 0:
                j = y.find("trouvée"); z = re.sub(r"(?s)<(script|style).*?</\1>|<!--.*?-->|<svg.*?</svg>", "", y[j:]); m = re.search(r"CI-\d{4}|(?i:idu\s*:)", z); a = max(0, m.start() - 2500) if m else 0
                print("[ci] forme " + re.sub(r"\s+", " ", re.sub(r">([^<]+)<", lambda m: ">" + (masque(m.group(1).strip())[:50] if len(m.group(1).strip()) > 14 else m.group(1).strip()) + "<", z[a:a + 6000]))[:5000], flush=True)
                print(f"[ci] scripts {[a for a in re.findall(r'(?:url|fetch|ajax)[^;]{0,120}', ' '.join(re.findall(r'(?s)<script[^>]*>(.*?)</script>', y))) if 'corporate' in a or 'page' in a][:12]}", flush=True)
        except Exception as e:
            print(f"[ci] {q} : {type(e).__name__} {str(e)[:120]}", flush=True)


def autriche_fb():   # 24.12 : Autriche, registre du commerce (Firmenbuch, recherche publique de justizonline.gv.at, sans compte ni captcha ; réutilisation soumise à licence, lecture autorisée par Louis le 24.12, 12 h 27). Sociétés inscrites en vigueur, par forme juridique dans le nom, 10 par page
    M = ["gmbh", "e.u.", "kg", "og", "ag", "gesellschaft", "mbh", "eu", "privatstiftung", "stiftung", "genossenschaft", "aktiengesellschaft", "limited", "ltd", "kommanditgesellschaft", "offene", "keg", "oeg", "ohg", "verein", "sparkasse", "bank", "sagl", "s.r.o.", "zweigniederlassung", "niederlassung", "flexco", "flexkapg", "se", "registrierte", "inhaber", "inh.", "apotheke", "e.gen."]
    L = Lente("at-fb", [f"{m}|0" for m in M], 1.5); U = "https://justizonline.gv.at/jop/service/fba/search?"
    while L.tour():
        q, k = L.e["file"][0].rsplit("|", 1); k = int(k)
        for essai in range(6):
            L.attendre()
            try:
                j = json.loads(get(U + urllib.parse.urlencode({"term": q, "size": 10, "page": k}), 60)); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                print(f"[at] {q} page {k} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[at] {q} page {k} : {type(e).__name__}", flush=True)
            time.sleep(15 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        D = j.get("companies") or []; n = j.get("numResults") or 0
        if k == 0:
            print(f"[at] « {q} » : {n} annoncées, {len(L.e['vus'])} déjà lues", flush=True)
        for r in D:
            if r.get("fnr") and r.get("name"):
                L.e["vus"][r["fnr"]] = [r["name"], r.get("domicile"), r.get("status")]
        L.e["file"][0] = f"{q}|{k + 1}"
        if not D or (k + 1) * 10 >= n:
            L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "ville", "etat"]); N = d["nom"].str.strip()
    print(f"[at] {len(d)} sociétés ; états {d['etat'].value_counts().to_dict()} ; sans siège {int(d['ville'].fillna('').eq('').sum())}", flush=True)
    if len(d) < 250000:
        L.stop("récolte jugée incomplète")
    d["forme_brute"] = None
    for f, m in (("Gesellschaft mit beschränkter Haftung", r"g\.?m\.?b\.?h\.?|mbh|beschränkter haftung"), ("Flexible Kapitalgesellschaft", r"flexco|flexkapg"), ("Aktiengesellschaft", r"\bag\b|aktiengesellschaft"), ("Privatstiftung", r"privatstiftung"), ("Genossenschaft", r"genossenschaft|e\.? ?gen"), ("Kommanditgesellschaft", r"\bkg\b|kommanditgesellschaft|\bkeg\b"), ("Offene Gesellschaft", r"\bog\b|\bohg\b|\boeg\b|offene gesellschaft"), ("Eingetragener Unternehmer", r"\be\.? ?u\.?(?:\s|$)|eingetragene[rn]? unternehmer")):
        d.loc[d["forme_brute"].isna() & N.str.contains(f"(?i){m}"), "forme_brute"] = f
    d.loc[N.str.contains(r"(?i)\bkg$|& co\.? kg"), "forme_brute"] = "Kommanditgesellschaft"
    d["statut"] = "actif"; d["individuelle"] = d["forme_brute"].eq("Eingetragener Unternehmer"); d["pays"] = "at"; d["id"] = "at:" + d["numero"]; d["numero_registre"] = "FN " + d["numero"]; d["source"] = "Firmenbuch (JustizOnline, recherche publique)"; d["licence"] = "consultation publique (zone grise acceptée)"
    ecrire("at", avec_gleif("at", d.reset_index(drop=True)), {"note": "sociétés en vigueur seulement"}); L.fini()


def burkina():   # 24.12 : Burkina Faso, fichier national du RCCM (fichiernationalrccm.bf, recherche gratuite sans compte ni captcha ; conditions qui interdisent l'extraction, lecture autorisée par Louis le 24.12, 12 h 27). Par début de numéro, 100 par page. Le promoteur n'est jamais gardé
    O = "OUA BBD KDG OHG FDG TNK BNF BFR DDG KYA GAO ZNR MNG KBR YKO NNA LEO DBG DRI BGD DPG TGN TGD BRM ORD HND BLS KGS DJB GRM KAY KDO FAD TEN BAN DED KUD ZIN MAN YAK NOU DIE DOR BOG DIA TOU BOR HOU BOU KON DJI".split()
    L = Lente("bf", [f"BF {o}|1" for o in O], 3.0); B = "https://www.fichiernationalrccm.bf"
    import http.cookiejar, html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c))).strip(); s = {}
    def session():
        s["op"] = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); jeton(s["op"].open(urllib.request.Request(B + "/registres/search/advanced/1", headers=UA), timeout=120).read().decode("utf-8", "replace")); L.attendre()
    def jeton(y):
        m = re.search(r'name="csrf_token"[^>]*value="([^"]+)"', y); s["jet"] = m.group(1) if m else s.get("jet")
    while L.tour():
        q, k = L.e["file"][0].rsplit("|", 1); k = int(k)
        for essai in range(6):
            L.attendre()
            try:
                if "op" not in s:
                    session()
                y = s["op"].open(urllib.request.Request(B + "/registres/search/reset/1/advanced/0", data=urllib.parse.urlencode({"searchQ": q, "type": "0", "domaineid": "0", "localiteid": "0", "csrf_token": s["jet"], "maxitems": 100, "page": k, "search": "1"}).encode(), headers=dict(UA, Referer=B + "/")), timeout=120).read().decode("utf-8", "replace"); jeton(y); m = re.search(r"([0-9][0-9 ]*) entreprises? trouvées?", txt(y).replace("\xa0", " "))
                if m:
                    break
                print(f"[bf] {q} page {k} : page sans compte", flush=True)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code}, arrêt")
                print(f"[bf] {q} page {k} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[bf] {q} page {k} : {type(e).__name__}", flush=True)
            s.pop("op", None); time.sleep(20 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        n = int(m.group(1).replace(" ", "")); R = re.findall(r'(?s)<div title="Consulter[^>]*href="/registre/(\d+)-[a-z]+-([^"]+?)\.html"(.*?)(?=<div title="Consulter|panel-footer|</section>)', y); av = len(L.e["vus"])
        for i, num, z in R:
            t = re.search(r"(?s)<h5[^>]*>(.*?)</h5>", z); S = {a.strip(): b.strip(" ,") for a, b in (txt(x).split(":", 1) for x in re.findall(r'(?s)<span class="text-muted">(.*?)</span>', z) if ":" in x)}; e = re.search(r"\d\d/\d\d/\d{4}", txt(re.search(r"(?s)<small.*?</small>", z).group(0)) if "<small" in z else "")
            ge = S.get("Type") or ""; nom = txt(t.group(1)) if t else ""; par = re.search(r"\(\s*([^()]*?)\s*\)\s*$", nom)
            if "Modification" not in ge:
                L.e["vus"][num] = [par.group(1) if "Physique" in ge and par and len(par.group(1)) > 1 else nom, ge, S.get("Juridiction"), S.get("Année de création"), e.group(0) if e else None, bool("Physique" in ge and not par)]
        if k == 1 and n or k % 50 == 0:
            print(f"[bf] « {q} » page {k} : {n} annoncées, {len(R)} sur la page, {len(L.e['vus'])} gardées", flush=True)
        L.e["file"][0] = f"{q}|{k + 1}"
        if not R or k * 100 >= n:
            L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "genre", "ville", "annee", "vu", "seul"])
    print(f"[bf] {len(d)} entreprises ; genres {d['genre'].value_counts().head(8).to_dict()} ; juridictions {d['ville'].value_counts().head(30).to_dict()} ; débuts {d['numero'].str[:6].value_counts().head(30).to_dict()} ; années {d['annee'].value_counts().head(8).to_dict()} ; personnes sans nom commercial {int(d['seul'].sum())}", flush=True)
    if len(d) < 80000:
        L.stop("récolte jugée incomplète")
    d["individuelle"] = d["genre"].fillna("").str.contains("Physique"); d["statut"] = "autre"; d["forme_brute"] = d["genre"]; fin = d["nom"].str.extract(r"(?i)\b(SARL|SARLU|SA|SAS|SASU|GIE|SCI|SNC|SCS|SURL|SCOOPS?)\b\.?\s*$")[0].str.upper(); d.loc[~d["individuelle"] & fin.notna(), "forme_brute"] = fin
    d["pays"] = "bf"; d["id"] = "bf:" + d["numero"]; d["numero_registre"] = d["numero"]; d["source"] = "Burkina Faso, fichier national du RCCM (recherche publique)"; d["licence"] = "consultation publique (zone grise acceptée)"
    ecrire("bf", avec_gleif("bf", d[d["nom"].ne("")].reset_index(drop=True)), {"note": "situation actuelle non donnée par la liste"}); L.fini()


def cote_ivoire():   # 24.12 : Côte d'Ivoire, annuaire officiel des entreprises à identifiant unique (annuaireidu.ci, CEPICI ; recherche publique sans compte ni captcha ; conditions qui interdisent l'extraction, lecture autorisée par Louis le 24.12, 12 h 27). Par secteur, 12 par page. L'e-mail n'est jamais gardé
    S = "assainissement administration assurance securite culture_loisirs communication banque sante education_et_formation mode_beaute h_tellerie_restauration_et_tourisme transport_logistique agriculture industrie services_aux_entreprises b_timent_et_travaux_publiques_btp commerce".split()
    L = Lente("ci-idu", [f"s:{x}|1" for x in S] + [f"n:{x}|1" for x in ("sarl", "sarlu", "sas", "sasu", "ets", "entreprise", "societe", "groupe", "services", "ivoire", "cabinet", "gie", "sci", "cooperative", "international", "holding")], 9.0); B = "https://annuaireidu.ci/"
    import http.cookiejar, html as H
    txt = lambda c: re.sub(r"\s+", " ", H.unescape(H.unescape(re.sub(r"<[^>]+>", " ", c)))).strip(); op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); op.open(urllib.request.Request(B + "?entree=1", headers=UA), timeout=90).read()
    while L.tour():
        q, k = L.e["file"][0].rsplit("|", 1); k = int(k); g, v = q.split(":", 1)
        for essai in range(5):
            L.attendre()
            try:
                y = op.open(urllib.request.Request(B + "corporate/rechercher_entreprises?" + urllib.parse.urlencode({"nom_sigle": v if g == "n" else "", "numero_idu": "", "secteur": v if g == "s" else "", "sous_secteur": "", "page": k}), headers=dict(UA, Referer=B)), timeout=90).read().decode("utf-8", "replace"); m = re.search(r"([0-9][0-9  .,]*)\s*entreprise\(s\)", txt(y))
                if m:
                    break
                print(f"[ci] {q} page {k} : page sans compte", flush=True)
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429):
                    L.stop(f"le site répond {e.code} (attente demandée : {e.headers.get('Retry-After')} ; {L.e['req']} demandes), arrêt")
                print(f"[ci] {q} page {k} : HTTP {e.code}", flush=True)
            except Exception as e:
                print(f"[ci] {q} page {k} : {type(e).__name__}", flush=True)
            time.sleep(20 * (essai + 1))
        else:
            L.stop("le site ne répond plus")
        n = int(re.sub(r"\D", "", m.group(1))); C = y.split('<div class="entreprise-card">')[1:]; av = len(L.e["vus"])
        for c in C:
            nom = re.search(r'(?s)class="entreprise-name">(.*?)</h3>', c); si = re.search(r'(?s)class="entreprise-sigle">(.*?)</p>', c); st = re.search(r'(?s)class="status-badge[^>]*>(.*?)</span>', c); P = {a: txt(b) for a, b in re.findall(r'(?s)class="detail-chip" title="([^"]+)">(.*?</span>.*?)</span>', c)}; idu = P.get("Identifiant Unique") or ""
            f = re.search(r"/corporate/([a-z_]+/[^\"?#]+)", c.split('card-footer')[-1])   # une partie des fiches n'affiche pas le numéro : l'adresse de la fiche sert de clé
            if nom and (idu or f):
                L.e["vus"][idu or "f:" + f.group(1).split("/", 1)[1]] = [txt(nom.group(1)), txt(si.group(1)) if si else None, txt(st.group(1)) if st else None, P.get("Secteur d'activité"), P.get("Adresse")]
        if k == 1 or k % 100 == 0:
            print(f"[ci] « {q} » page {k} : {n} annoncées, {len(C)} sur la page, {len(L.e['vus'])} lues", flush=True)
        L.e["file"][0] = f"{q}|{k + 1}"
        if not C or k * 12 >= n:
            L.e["file"].pop(0)
    d = pd.DataFrame([(k, *v) for k, v in L.e["vus"].items()], columns=["numero", "nom", "sigle", "etat", "secteur", "adr"])
    print(f"[ci] {len(d)} entreprises, dont {int(d['numero'].str.startswith('f:').sum())} sans numéro ; états {d['etat'].value_counts().to_dict()} ; secteurs {d['secteur'].value_counts().head(20).to_dict()} ; années {d['numero'].str.extract(r'CI-(....)')[0].value_counts().head(12).to_dict()} ; adresses {int(d['adr'].fillna('NEANT').ne('NEANT').sum())}", flush=True)
    if len(d) < 60000:
        L.stop("récolte jugée incomplète")
    e = d["etat"].fillna("").str.lower(); d["statut"] = "autre"; d.loc[e.eq("actif"), "statut"] = "actif"; d.loc[e.str.contains("radi|inactif|ferm|cess"), "statut"] = "radie"; d["individuelle"] = False; d["forme_brute"] = d["nom"].str.extract(r"(?i)\b(SARL|SARLU|SA|SAS|SASU|GIE|SCI|SNC|SCS|SURL|SCOOPS?|COOP-?CA)\b\.?\s*$")[0].str.upper()
    d["pays"] = "ci"; d["id"] = "ci:" + d["numero"]; d["numero_registre"] = d["numero"].where(~d["numero"].str.startswith("f:")); d["source"] = "Côte d'Ivoire, annuaire IDU (CEPICI)"; d["licence"] = "consultation publique (zone grise acceptée)"
    ecrire("ci", avec_gleif("ci", d[d["nom"].ne("")].reset_index(drop=True))); L.fini()


def sondes211():   # 24.12 : Monaco : pourquoi 61 425 annoncées pour 46 983 lues ? Comptes seulement
    U = "https://teleservice.gouv.mc/rci/recherche/page?"
    for q in ("99S", "56C", "56S", "18P", "21C", "18A", "18E", "00S"):
        V = []; k = 1; n = 1
        while (k - 1) * 100 < n:
            j = json.loads(get(U + urllib.parse.urlencode({"value": q, "size": 100, "page": k}), 60)); n = j.get("total") or 0; V += [str(r.get("numeroRci")) for r in j.get("data") or []]; k += 1; time.sleep(2)
        A = [v for v in V if not v.upper().startswith(q)]
        print(f"[mc] {q} : {n} annoncées, {len(V)} rendues, {len(set(V))} différentes, {len(set(V) - set(A))} au bon début ; autres {pd.Series([re.sub('[0-9]', '9', v) for v in A], dtype=object).value_counts().head(5).to_dict()}, dont contiennent {sum(q in v.upper() for v in A)}", flush=True)


def sondes177():   # 24.12 (14h) : New Jersey, Terre-Neuve, Nunavut, Territoires du Nord-Ouest, Saskatchewan, Manitoba : recherche publique, conditions, une recherche. Lignes masquées
    import html as H
    propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t)); p, n, g = _chrome()
    for nom, u, champ, mot in (("us-nj", "https://www.njportal.com/DOR/BusinessNameSearch/Search/BusinessName", "#BusinessName", "maple"), ("us-nj", "https://www.njportal.com/DOR/BusinessNameSearch/Search/BusinessName", "#BusinessName", "ma"), ("ca-nl", "https://cado.eservices.gov.nl.ca/Company/CompanyNameNumberSearch.aspx", "", "maple"), ("ca-nu", "https://nunavutlegalregistries.ca/cr_index_en.shtml", "", ""), ("ca-nt", "https://www.justice.gov.nt.ca/app/cros-rsel/search", "", "maple"), ("ca-sk", "https://corporateregistry.isc.ca/", "", ""), ("ca-mb", "https://companiesoffice.gov.mb.ca/", "", "")):
        if not permis(u):
            print(f"[{nom}] {u} : interdit par robots.txt (ou illisible)", flush=True); continue
        time.sleep(3)
        try:
            r = g.goto(u, wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(4000); c = g.content(); i = g.locator("input:visible, select:visible, button:visible")
            print(f"[{nom}] {r.status if r else None} {g.url[:120]} ; captcha {sorted(set(re.findall(r'(?i)recaptcha|hcaptcha|turnstile|challenge-platform|captcha', c)))} ; champs {[i.nth(k).get_attribute('id') or i.nth(k).get_attribute('name') or '' for k in range(min(15, i.count()))]} ; texte {propre(c)[:400]!r} ; règles {[m for m in re.findall(r'(?i)[^.]{0,120}(?:automated|scrap|robot|bulk|reproduc|commercial use)[^.]{0,120}', propre(c))][:3]}"[:1500], flush=True)
            t = g.locator(champ or "input[type=text]:visible")
            if mot and t.count():
                t.first.fill(mot); t.first.press("Enter"); g.wait_for_timeout(9000); c = g.content(); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c)
                print(f"[{nom}] « {mot} » : {g.url[:140]} ; captcha {'captcha' in c.lower()} ; en-têtes {[propre(q)[:30] for q in re.findall(r'(?s)<th[^>]*>(.*?)</th>', c)][:12]} ; {len(T)} lignes ; dernière {masque(propre(T[-1]))[:200] if T else ''} ; comptes {re.findall(r'(?i)[^.]{0,30}[0-9][0-9,]* (?:results?|entries|records?|of|matches)[^.]{0,30}', propre(c))[:5]} ; pages {sorted(set(re.findall(r'(?i)href=.([^ >]*page[^ >]*)', c)))[:5]}"[:1300], flush=True)
        except Exception as e:
            print(f"[{nom}] {type(e).__name__} {str(e)[:150]}", flush=True)
    n.close(); p.stop()


def sondes178():   # 24.12 (14h15) : New Jersey et Terre-Neuve : conditions écrites, forme d'une demande sans navigateur, ordre et plafond des réponses. Comptes et formes masquées
    import http.cookiejar, html as H
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); propre = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip(); masque = lambda t: re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", t))
    def lire(u, d=None):
        time.sleep(2.5)
        with op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers=dict(UA, Referer=u)), timeout=90) as r:
            return r.read().decode("utf-8", "replace")
    caches = lambda x: {n: H.unescape(v) for t in re.findall(r"<input[^>]*>", x) if re.search(r'type="hidden"', t) for n, v in [((re.search(r'name="([^"]+)"', t) or [0, ""])[1], (re.search(r'value="([^"]*)"', t) or [0, ""])[1])] if n}
    U = "https://www.njportal.com/DOR/BusinessNameSearch/Search/BusinessName"
    try:
        x = lire(U); L = sorted(set(l for l in re.findall(r'href="([^"]+)"', x) if re.search("(?i)polic|legal|term|help|privacy|secur", l))); print(f"[us-nj] liens {L} ; cachés {list(caches(x))} ; formulaire {re.findall(r'<form[^>]*>', x)}", flush=True)
        for l in L[:6]:
            u = urllib.parse.urljoin(U, l)
            if permis(u):
                t = propre(lire(u)); print(f"[us-nj] {u} : {len(t)} car. ; {[m for m in re.findall(r'(?i)[^.]{0,200}(?:automated|scrap|robot|bulk|reproduc|commercial|download|prohibit)[^.]{0,200}', t)][:4]}", flush=True)
        for q in ("maple", "ma", "mab", "maple%", "zz", "1", "a%b", "maple tree"):
            c = caches(x); y = lire(U, {**c, "BusinessName": q}); T = [[propre(v) for v in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y)]; T = [r for r in T if len(r) >= 5]; N = [r[0].upper() for r in T]
            print(f"[us-nj] {q!r} : {len(T)} lignes ; trop {'More than 500' in y} ; commencent ainsi {sum(n.startswith(q.upper()) for n in N)} ; triées {N == sorted(N)} ; types {pd.Series([r[3] for r in T], dtype=object).value_counts().head(12).to_dict()} ; numéro {masque(T[0][1]) if T else ''} ; {len(y)} octets ; message {re.findall(r'(?i)[^.>]{0,60}(?:no results|not found|no record|at least)[^.<]{0,60}', y)[:2]}", flush=True)
    except Exception as e:
        print(f"[us-nj] {type(e).__name__} {str(e)[:200]}", flush=True)
    U = "https://cado.eservices.gov.nl.ca/Company/CompanyNameNumberSearch.aspx"
    try:
        x = lire(U); L = sorted(set(l for l in re.findall(r'href="([^"]+)"', x) if re.search("(?i)disclaim|privacy|hint|term", l))); print(f"[ca-nl] liens {L} ; cachés {list(caches(x))}", flush=True)
        for l in L[:4]:
            u = urllib.parse.urljoin(U, l)
            if u.startswith("http") and permis(u):
                t = propre(lire(u)); print(f"[ca-nl] {u} : {[m for m in re.findall(r'(?i)[^.]{0,200}(?:automated|scrap|robot|bulk|reproduc|commercial|copyright|permission|prohibit)[^.]{0,200}', t)][:5]}", flush=True)
        for a, b in (("maple", ""), ("a", ""), ("", "1000"), ("", "50000"), ("", "90000"), ("", "100000"), ("", "105000"), ("", "5")):
            x = lire(U); y = lire(U, {**caches(x), "txtNameKeywords1": a, "txtNameKeywords2": "", "txtCompanyNumber": b, "btnSearch.x": "5", "btnSearch.y": "5", "btnSearch": "Search"}); T = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", y); t = propre(y); i = t.find("Results")
            print(f"[ca-nl] {a!r} {b!r} : {len(T)} lignes, {len(y)} octets ; titres {[propre(h)[:40] for h in re.findall(r'(?s)<(?:th|h[1-4]|title)[^>]*>(.*?)</', y)][:8]} ; pages {re.findall(r'(?i)page [0-9]+ of [0-9]+|[0-9]+ (?:companies|records|matches|results)', t)[:3]} ; mots {sorted(set(re.findall(r'(?:Active|Dissolved|Struck|Cancelled|In Good Standing|Name|Number|Status|Category|Type|Incorporation|Address|Director|Registered)[A-Za-z ]{0,18}', t)))[:20]} ; ligne {masque(propre(T[len(T) // 2]))[:160] if T else ''}", flush=True)
    except Exception as e:
        print(f"[ca-nl] {type(e).__name__} {str(e)[:200]}", flush=True)


def recent(cc, jours):
    """Récolte longue déjà terminée depuis moins de n jours et aucun parcours en cours : rien à refaire."""
    from botocore.exceptions import ClientError
    try:
        r2().head_object(Bucket="openfirm-site", Key=f"_state/europe/{cc}-avance/etat.json"); return False
    except ClientError:
        pass
    s = r2_json(f"{cc}/stats.json") or {}; ok = "GLEIF" not in (s.get("source") or "") and bool(s.get("lu_le")) and (pd.Timestamp.now() - pd.Timestamp(s["lu_le"])).days < jours
    if cc == "mk" and "toutes les pages" not in (s.get("note") or ""):   # base du 24.12 lue sans les pages suivantes : à refaire
        ok = False
    if ok:
        print(f"[{cc}] base complète du {s['lu_le']} : prochain parcours après {jours} jours", flush=True)
    return ok


PAYS = {
    "za": afrique_du_sud, "jo": jordanie,
    "sondes134": sondes134,
    "my": malaisie, "ted-hr": lambda: ted("hr"),
    "sondes133": sondes133,
    "etat": etat_monde,
    "ohada": ohada,"mw": malawi, "in-idp": inde_idp, "sondes132": sondes132, "banque-mondiale": banque_mondiale, "ph": philippines_ouvert, "sondes131": sondes131, "bt": bhoutan, "mz": mozambique, "uy": uruguay, "bi": burundi, "ao": angola, "fk": malouines, "ted-1": lambda: ted("at", "dk", "hu", "bg", "hr"), "ted-2": lambda: ted("gr", "nl", "pt", "it"), "ocds-0": lambda: ocds_groupe("ke", "gh", "ng"), "ocds-5": lambda: ocds_groupe("tz", "zm", "bo", "cr", "gt", "hn", "pa"), "ocds-6": lambda: ocds_groupe("id", "in", "th"), "ocds-1": lambda: ocds_groupe("lr"), "ocds-2": lambda: ocds_groupe("bo", "cr", "gt", "hn", "pa"), "ocds-3": lambda: ocds_groupe("kg", "id", "in", "th", "bg", "hr", "gr"), "ocds-4": lambda: ocds_groupe("pt", "nl", "it"), "jm": jamaique,  "zw": zimbabwe, "sondes130": sondes130, "sondes129": sondes129, "ug-ura": ouganda, "ug": lambda: ocds_groupe("ug"),   # 23.12 : ura.go.ug coupe la connexion de GitHub
         "cr": costa_rica, "sondes128": sondes128, "sondes127": sondes127, "ga": gabon, "ml": mali, "lk": srilanka, "fj": fidji, "to": tonga, "sondes126": sondes126, "sondes125": sondes125, "sondes124": sondes124, "mu": maurice, "sondes123": sondes123, "zw-noms": zimbabwe_noms, "sondes135": sondes135, "sondes136": sondes136, "sondes137": sondes137, "ao-gue": angola_gue, "sondes138": sondes138, "sondes139": sondes139, "tl": timor, "sondes140": sondes140, "sondes141": sondes141, "sondes142": sondes142, "sondes143": sondes143, "sondes144": sondes144, "sondes145": sondes145, "sondes146": sondes146, "sondes147": sondes147, "sondes148": sondes148, "sondes149": sondes149, "aw": aruba, "nc-ridet": ridet, "fj-roc": fidji_registre, "sondes150": sondes150, "sondes160": sondes160, "sondes161": sondes161, "sondes162": sondes162, "sondes163": sondes163, "sondes164": sondes164, "sondes165": sondes165, "sondes166": sondes166, "sondes167": sondes167, "sondes168": sondes168, "sondes169": sondes169, "sondes170": sondes170, "sondes171": sondes171, "sondes172": sondes172, "sondes173": sondes173, "sondes174": sondes174, "sondes175": sondes175, "sondes176": sondes176, "sondes177": sondes177, "sondes178": sondes178, "mk-corrige": macedoine_corrige, "me": montenegro, "kz-aifc": kazakhstan_aifc, "us-de": us_de, "sondes151": sondes151, "sondes152": sondes152, "sondes153": sondes153, "sondes154": sondes154, "fo": feroe, "sondes155": sondes155, "fo-statut": fo_statut, "sondes156": sondes156, "sondes157": sondes157, "fj_controle": fj_controle, "sondes201": sondes201, "sondes202": sondes202, "sondes203": sondes203, "sondes204": sondes204, "sondes205": sondes205, "sondes206": sondes206, "sondes207": sondes207, "mc": monaco, "gg": guernesey, "sondes208": sondes208, "ls": lesotho, "sondes209": sondes209, "sondes210": sondes210, "at-fb": autriche_fb, "bf": burkina, "ci": cote_ivoire, "sondes211": sondes211, "mo-2024": lambda: macao_annee(2024), **{f"mo-lot{k}": (lambda k=k: [macao_annee(a) for a in range(2023, 1998, -1) if a % 10 == k]) for k in range(10)}, "sondes122": sondes122, "mo": macao, "sondes121": sondes121, **{f"mo-{a}": (lambda a=a: macao_annee(a)) for a in range(1999, 2025)}, "sondes120": sondes120, "sondes119": sondes119, "sondes118": sondes118, "sondes117": sondes117, "bz": lambda: recent("bz", 25) or belize(), "sondes116": sondes116, "territoires": territoires, "outremer": outremer, "vc": lambda: recent("vc", 25) or saint_vincent(), "sondes115": sondes115, "sondes114": sondes114, "la-corrige": laos_corrige, "sondes113": sondes113, "sondes112": sondes112, "sondes111": sondes111, "sondes110": sondes110, "lc": lambda: recent("lc", 25) or sainte_lucie(), "dm": lambda: recent("dm", 25) or dominique(), "sondes109": sondes109, "sondes108": sondes108, "vi": iles_vierges_us, "sondes107": sondes107, "sondes106": sondes106, "sondes105": sondes105, "cw": lambda: recent("cw", 25) or curacao(), "sondes104": sondes104, "sondes103": sondes103, "bb": barbade, "la": laos, "sondes102": sondes102, "sondes101": sondes101, "sondes100": sondes100, "na": lambda: recent("na", 25) or namibie(), "iq": lambda: recent("iq", 25) or irak(), "iq-refaire": irak, "sondes99": sondes99, "sondes98": sondes98, "sondes97": sondes97, "sondes96": sondes96, "sondes95": sondes95, "sondes94": sondes94, "sondes93": sondes93, "sondes92": sondes92, "ai": anguilla, "it": italie, "sondes90": sondes90, "nu": niue, "sondes89": sondes89, "mk": lambda: recent("mk", 25) or macedoine(), "sondes88": sondes88, "sondes87": sondes87, "pr": lambda: recent("pr", 25) or porto_rico(), "bs": bahamas, "sondes86": sondes86, "sondes85": sondes85, "sondes84": sondes84, "sondes83": sondes83, "sondes82": sondes82, "sondes81": sondes81, "sondes80": sondes80, "sondes79": sondes79, "sondes78": sondes78, "sondes77": sondes77, "sondes76": sondes76, "ge": georgie, "sondes75": sondes75, "sondes74": sondes74, "sondes73": sondes73, "sondes72": sondes72, "be": belgique, "sondes71": sondes71, "sondes70": sondes70, "cm-statuts": cm_statuts, "sondes69": sondes69, "sondes68": sondes68, "kr": coree, "sondes67": sondes67, "sondes66": sondes66, "sondes65": sondes65, "cu": cuba, "us-dc": us_dc, "sondes64": sondes64, "sondes63": sondes63, "sondes62": sondes62, "sondes61": sondes61, "ne": niger, "sondes60": sondes60, "pf": polynesie, "sondes59": sondes59, "sondes58": sondes58, "sondes57": sondes57, "tg-corrige": togo_corrige, "uz": ouzbekistan, "sondes56": sondes56, "sondes55": sondes55, "sondes54": sondes54, "ws": samoa, "sb": salomon, "sondes53": sondes53, "sondes52": sondes52, "sondes51": sondes51, "sondes50": sondes50, "am": lambda: recent("am", 25) or armenie(), "sondes49": sondes49, "sondes48": sondes48, "sondes47": sondes47, "sondes46": sondes46, "sondes45": sondes45, "sondes44": sondes44, "so": somalie, "gn": guinee, "sondes43": sondes43, "sondes42": sondes42, "sondes41": sondes41, "sondes40": sondes40, "sondes39": sondes39, "sondes38": sondes38, "sondes37": sondes37, "cm": cameroun, "sondes36": sondes36, "sondes35": sondes35, "sondes34": sondes34, "sondes33": sondes33, "sondes32": sondes32, "li": liechtenstein, "sondes31": sondes31, "sondes30": sondes30, "sondes29": sondes29, "sondes28": sondes28, "sondes27": sondes27, "sondes26": sondes26, "sondes25": sondes25, "sondes24": sondes24, "tg": togo, "hk": hong_kong, "sondes23": sondes23, "sondes22": sondes22, "sondes21": sondes21, "sondes20": sondes20, "sondes19": sondes19, "sondes18": sondes18, "sondes17": sondes17, "sondes16": sondes16, "al": lambda: albanie_suite() if (r2_json("al/stats.json") or {}).get("total", 0) > 300000 else albanie(), "sondes15": sondes15, "sondes14": sondes14, "sondes13": sondes13, "lu": luxembourg, "sondes12": sondes12, "sondes11": sondes11, "sondes10": sondes10, "mn": mongolie, "ba": bosnie, "sondes8": sondes8, "sondes7": sondes7, "us-tx": us_tx, "us-pa": us_pa, "us-ak": us_ak, "sondes6": sondes6, "gb": royaume_uni, "no": norvege, "ie": irlande, "fr": france,
        "ee": estonie, "lv": lettonie, "lt": lituanie, "fi": finlande, "cz": tchequie, "monde": gleif, "se": suede, "sk": slovaquie,
        "ro": roumanie, "si": slovenie, "md": moldavie, "ua": ukraine,
        "sg": singapour, "ca": canada, "lts": lituanie_sonde,
        "brs": bresil_sonde, "aus": australie_sonde, "au": australie, "br": bresil,
        "us-ny": us_ny, "us-co": us_co, "us-or": us_or, "us-ct": us_ct,
        "pe": perou, "ar": argentine, "il": israel, "cl": chili,
        "tw": taiwan, "ec": equateur, "jp": japon, "cy": chypre,
        "py": paraguay, "mx": mexique, "in": inde,
        "co": colombie, "us-ia": us_ia, "ca-bc": ca_bc, "do": rep_dominicaine, "mt": malte, "md": moldavie2, "jo": jordanie, "sondes": sondes_monde, "th": thailande, "de": allemagne_lei, "de-socle": allemagne, "es": espagne, "pl": pologne, "sondes5": sondes5, "sondes2": sondes2, "sondes3": sondes3, "is": islande, "sondes4": sondes4}

if __name__ == "__main__":
    choix = (sys.argv[1] if len(sys.argv) > 1 else "gb,no,ie,fr").split(",")
    echecs = 0
    for cc in choix:
        t0 = time.time()
        try:
            PAYS[cc]()
            print(f"[{cc}] ok en {int(time.time() - t0)} s", flush=True)
        except Exception as e:
            echecs += 1
            print(f"[{cc}] ÉCHEC : {type(e).__name__}: {str(e)[:200]}", flush=True)
    sys.exit(1 if echecs == len(choix) else 0)

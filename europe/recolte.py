"""OpenFirm Europe — récolte des registres ouverts (19.12.2026).

Chaque pays : téléchargement officiel complet, lecture, mise au modèle commun, fichier Parquet par pays.
Sortie : sortie/<cc>/entreprises.parquet + sortie/<cc>/stats.json. Le journal (dépôt public) ne montre que des comptes.
Modèle commun : id (pays:numéro), pays, numero, nom, forme_brute, statut (actif|radie|autre), date_debut, date_fin,
code_postal, ville, activite_brute, source, licence.
"""
import gzip, io, json, os, re, sys, time, zipfile, urllib.request
import pandas as pd

SORTIE = os.environ.get("OF_EU_SORTIE", "sortie")
UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}
COLS = ["id", "pays", "numero", "nom", "forme_brute", "statut", "date_debut", "date_fin", "code_postal", "ville",
        "activite_brute", "source", "licence"]


def get(url, timeout=600):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=timeout) as r:
        return r.read()


def telecharger(url, chemin):
    req = urllib.request.Request(url, headers=UA)
    with urllib.request.urlopen(req, timeout=1800) as r, open(chemin, "wb") as f:
        while True:
            b = r.read(1 << 22)
            if not b:
                break
            f.write(b)
    return os.path.getsize(chemin)


def ecrire(cc, df, extra=None):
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
    cols = {c.lower().strip(): c for c in d.columns}
    print("[ie] colonnes :", list(cols), flush=True)
    for k in cols:
        if "status" in k or "type" in k:
            print(f"[ie] valeurs de {k} :", d[cols[k]].fillna("").str.lower().value_counts().head(12).to_dict(), flush=True)
    def col(*noms):
        for n in noms:
            for k, v in cols.items():
                if n in k:
                    return d[v]
        return pd.Series([None] * len(d))
    st = col("company_status", "status").fillna("").str.lower()
    out = pd.DataFrame({"pays": "ie", "numero": col("company_num", "number"), "nom": col("company_name", "name"),
                        "forme_brute": col("company_type", "type"),
                        "statut": st.map(lambda s: "actif" if "normal" in s or "active" in s else ("radie" if "dissolved" in s or "struck" in s else "autre")),
                        "date_debut": col("company_reg_date", "reg_date"), "date_fin": col("dissolved_date", "comp_dissolved"),
                        "code_postal": col("eircode"), "ville": col("address_3", "address_line_3", "county"),
                        "activite_brute": col("nace"), "source": "Companies Registration Office (data.gov.ie)",
                        "licence": "CC BY 4.0"})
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
    cols = ["siren", "denominationUniteLegale", "nomUniteLegale", "prenomUsuelUniteLegale", "categorieJuridiqueUniteLegale",
            "etatAdministratifUniteLegale", "dateCreationUniteLegale", "dateDernierTraitementUniteLegale",
            "activitePrincipaleUniteLegale", "statutDiffusionUniteLegale"]
    t = pq.read_table(z, columns=[c for c in cols if c in pq.ParquetFile(z).schema.names])
    d = t.to_pandas()
    # entreprises individuelles (personnes) : on garde l'entrée mais sans nom de personne tant que la règle n'est pas posée
    personne = d["denominationUniteLegale"].isna()
    out = pd.DataFrame({"pays": "fr", "numero": d["siren"],
                        "nom": d["denominationUniteLegale"].where(~personne, None),
                        "forme_brute": d["categorieJuridiqueUniteLegale"],
                        "statut": d["etatAdministratifUniteLegale"].map({"A": "actif", "C": "radie"}).fillna("autre"),
                        "date_debut": d["dateCreationUniteLegale"], "date_fin": None, "code_postal": None, "ville": None,
                        "activite_brute": d["activitePrincipaleUniteLegale"], "source": "INSEE, base Sirene (stock unités légales)",
                        "licence": "Licence Ouverte 2.0"})
    out["id"] = "fr:" + out["numero"].astype(str)
    os.remove(z)
    ecrire("fr", out, {"entreprises_individuelles_sans_nom": int(personne.sum())})


PAYS = {"gb": royaume_uni, "no": norvege, "ie": irlande, "fr": france}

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

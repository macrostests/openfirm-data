"""Islande. Base provisoire : lecture du registre déjà faite et gardée dans R2, sources ouvertes de l'État. skatturinn.is n'est plus jamais demandé."""
import collections, io, json, re, urllib.parse


def sonde(R):
    pd = R.pd
    e = R.r2_json("is-avance/etat.json") or {}; V = e.get("vus") or {}
    print("avancement", {k: (len(v) if hasattr(v, "__len__") else v) for k, v in e.items()}, e.get("debut"))
    d = pd.DataFrame([(k, *v) for k, v in V.items()], columns=["numero", "nom", "statut", "adresse"])
    print(len(d), "statuts", d["statut"].value_counts().to_dict(), "noms vides", (d["nom"].str.strip() == "").sum())
    print("kennitala société", d["numero"].str.fullmatch(r"[4-7]\d{9}").sum(), "mois", d["numero"].str[2:4].value_counts().sort_index().to_dict(), "siècle", d["numero"].str[9].value_counts().to_dict())
    print("file", e.get("file", [])[:3], e.get("file", [])[-3:], "attente", e.get("attente"))
    print("parenthèses", d["nom"].str.extract(r"\(([^)]*)\)\s*$")[0].value_counts().head(15).to_dict())
    print("fins de nom", d["nom"].str.lower().str.extract(r"\s(\S+)$")[0].value_counts().head(30).to_dict())
    print(d.sample(12, random_state=1)[d["numero"].str[0].between("4", "7")].to_string())
    R.r2().download_file("openfirm-site", "_state/europe/is/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet")
    print("base", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), "kennitala", a["numero"].str.fullmatch(r"[4-7]\d{9}").sum(), "communs", a["numero"].isin(d["numero"]).sum())
    print(a.groupby("source")["numero"].apply(lambda s: s.str.replace(r"\d", "9", regex=True).str.replace(r"[A-Z]", "A", regex=True).value_counts().head(4).to_dict()).to_string())
    c = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    h = a[~a["numero"].isin(d["numero"])]; print("hors lecture", len(h), "même nom", c(h["nom"]).isin(set(c(d["nom"]))).sum())
    P = R.Poli()
    for u in ("https://island.is/opnir-reikningar-rikisins", "https://island.is/listi-farthegaflutningar", "https://www.ferdamalastofa.is/is/leyfi-og-loggjof/leyfi", "https://www.ferdamalastofa.is/", "https://gogn.island.is/api/3/action/package_list", "https://opingogn.is/api/3/action/package_list", "https://gogn.ferdamalastofa.is/",
              "https://hagstofa.is/", "https://px.hagstofa.is/pxis/api/v1/is/", "https://www.utbodsvefur.is/", "https://www.fiskistofa.is/", "https://hms.is/", "https://www.mast.is/", "https://www.logbirtingablad.is/", "https://www.fme.is/", "https://www.jafnretti.is/", "https://api.fiskistofa.is/"):
        try:
            k, en, b = P.lire(u, timeout=40); t = b.decode("utf-8", "replace")
            print("==", k, len(b), en.get("Content-Type"), u, re.findall(r"<title[^>]*>([^<]*)", t)[:1])
            if "json" in (en.get("Content-Type") or ""): print("   ", t[:3000])
            else: print("   ", sorted({x for x in re.findall(r'href="([^"]+)"', t) if re.search(r"(?i)leyf|list|skr[aá]|gogn|xls|csv|fyrirt|vott", x)})[:40])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:120])

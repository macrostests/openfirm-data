"""Congo-Brazzaville. Pas de registre complet en ligne. Sources officielles :
- ACPCE (acpce.cg/liste-des-entreprises) : 992 sociétés, liste arrêtée en janvier 2024 ; les fichiers par département de la page voisine répondent 404 au 01.01.2027.
- ARMP (armp.cg, entreprises certifiées) : 291 entreprises, mises en ligne en novembre 2026.
Les dirigeants, téléphones et nationalités des deux pages ne sont pas gardés."""
import hashlib, html, json, re

ACPCE = "https://acpce.cg/liste-des-entreprises/"
ARMP = "https://www.armp.cg/services-companies.php?lang=fr"
S1 = "ACPCE (Agence congolaise pour la création des entreprises), liste des entreprises enregistrées, janvier 2024"
S2 = "ARMP Congo (Autorité de régulation des marchés publics), entreprises certifiées"
LIC = "publication officielle, licence non précisée"
VILLES = ["Pointe-Noire", "Brazzaville", "Dolisie", "Nkayi", "Ouesso", "Owando", "Oyo", "Impfondo", "Sibiti", "Djambala", "Madingou", "Kinkala", "Kintélé", "Ewo", "Mossendjo", "Makoua", "Gamboma", "Loango"]
SOCIETE = r"(?i)\b(?:soci[eé]t[eé]|ste|sarlu?|s\.a\.r\.l|sasu?|sau?|s\.a|sci|ltd|limited|company|compagnie|corporation|group|groupe|telecom|succursale|coop[eé]rative)\b"
GREFFE = {"BZV": "Brazzaville", "PNR": "Pointe-Noire", "DOL": "Dolisie", "OUE": "Ouesso", "OWA": "Owando"}


def txt(c):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()


def cle(s):
    return re.sub(r"[\W_]", "", str(s or "").upper())


def ville(a):
    a = re.sub(r"[\s-]+", "", str(a or "").lower())
    return next((v for v in VILLES if re.sub(r"[\s-]+", "", v.lower()) in a or v == "Kintélé" and "kintele" in a), None)


def rccm(s):
    s = re.sub(r"-+", "-", re.sub(r"\s+", "", str(s).upper())); s = "CG-" + s if re.match(r"(?:BZV|PNR|DOL|OUE|OWA)-", s) else s
    return s if re.fullmatch(r"CG-[A-Z]{3}-\d\d-(?:19|20)\d\d-[A-Z]\d\d-\d{4,5}", s) else None


def jour(s):
    m = re.fullmatch(r"(\d\d)/(\d\d)/(\d{4})", str(s).strip())
    return f"{m[3]}-{m[2]}-{m[1]}" if m and "1900" < m[3] < "2025" and 0 < int(m[2]) < 13 and 0 < int(m[1]) < 32 else None


def lire_acpce(R, P):
    c, e, b = P.lire(ACPCE); L = [[txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", b.decode("utf8", "replace"))]
    if c != 200 or len(L) < 900 or "RCCM" not in L[0]:
        raise RuntimeError(f"cg : ACPCE HTTP {c}, {len(L)} lignes, forme inattendue")
    d = R.pd.DataFrame([l for l in L[1:] if len(l) == len(L[0])], columns=L[0])[["Code de l'entreprise", "Forme juridique", "Dénomination", "Capital", "Adresse", "Activité", "Code activité", "RCCM", "Date d'établissement du RCCM"]]
    d = d[d["Dénomination"].map(cle).str.len() > 1]; r = d["RCCM"].map(rccm); r = r.where(~r.duplicated(keep=False))   # même numéro pour deux noms : le code de l'agence le remplace
    k = d["Capital"].str.replace(r"\D", "", regex=True)
    return R.pd.DataFrame({"numero": r.fillna("ACPCE-" + d["Code de l'entreprise"].str[:12]), "numero_registre": d["RCCM"].where(d["RCCM"].str.len() > 3), "nom": d["Dénomination"], "forme_brute": d["Forme juridique"], "date_debut": d["Date d'établissement du RCCM"].map(jour), "ville": d["Adresse"].map(ville),
                           "activite_brute": d["Activité"].replace("", None), "individuelle": False, "source": S1, "x_adresse": d["Adresse"].replace("", None), "x_capital": (k + " XAF").where(k.str.len() > 3), "x_code_activite": d["Code activité"].replace("", None),
                           "x_greffe": d["RCCM"].str.upper().str.extract(r"\b(BZV|PNR|DOL|OUE|OWA)\b", expand=False).map(GREFFE)}).drop_duplicates("numero")


def lire_armp(R, P):
    c, e, b = P.lire(ARMP); L = [json.loads(html.unescape(q)) for q in re.findall(r"(?s)data-company='(\{.*?\})'\s+title", b.decode("utf8", "replace"))]
    if c != 200 or len(L) < 200:
        raise RuntimeError(f"cg : ARMP HTTP {c}, {len(L)} entreprises, forme inattendue")
    d = R.pd.DataFrame([{k: q.get(k) for k in ("name", "address", "registration_number", "status")} for q in L]); d = d[d["status"].eq("active")]; d["nom"] = d["name"].map(txt); d["k"] = d["nom"].map(cle); d = d[d["k"].str.len() > 1].drop_duplicates("k")
    return R.pd.DataFrame({"numero": d["k"].map(lambda q: "ARMP-" + hashlib.sha1(q.encode()).hexdigest()[:12]), "nom": d["nom"], "ville": d["address"].map(ville), "individuelle": [False if re.search(SOCIETE, q) else None for q in d["nom"]], "source": S2, "x_adresse": d["address"].map(lambda q: txt(q or "") or None), "x_certificat_armp": d["registration_number"]})


def sonde(R):
    P = R.Poli(); print(len(lire_acpce(R, P)), len(lire_armp(R, P)))


def recolte(R):
    P = R.Poli(); a = lire_acpce(R, P); b = lire_armp(R, P); b = b[~b["nom"].map(cle).isin(set(a["nom"].map(cle)))]
    o = R.pd.concat([a, b], ignore_index=True); o["pays"] = "cg"; o["statut"] = "autre"; o["licence"] = LIC; o["id"] = "cg:" + o["numero"]
    print(f"[cg] ACPCE {len(a)} (numéro RCCM {int(a['numero'].str.startswith('CG-').sum())}, date {int(a['date_debut'].notna().sum())}, ville {int(a['ville'].notna().sum())}), ARMP {len(b)} en plus (ville {int(b['ville'].notna().sum())}, sociétés {int(b['individuelle'].eq(False).sum())})", flush=True)
    o = R.avec_ancienne("cg", R.avec_gleif("cg", o))
    R.ecrire("cg", o, {"source": "OHADA (fichier régional du RCCM), ACPCE, ARMP, Banque mondiale, GLEIF", "licence": LIC, "partiel": True, "note": "réunion de listes officielles partielles ; la liste de l'ACPCE est arrêtée en janvier 2024"})

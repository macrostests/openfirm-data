"""République démocratique du Congo : annuaire des entreprises du ministère de l'Économie nationale (registre des immatriculations du Guichet unique, RCCM)."""
import json, re, time

API = "https://economie.gouv.cd/api/annuaire/entreprises?"
SOURCE = "Ministère de l'Économie nationale (RDC), annuaire des entreprises : registre des immatriculations du Guichet unique de création d'entreprise (RCCM)"
LICENCE = "licence non précisée (annuaire officiel public)"
CHAMPS = ["denomination", "nomCommercial", "sigle", "rccm", "numeroIdNat", "nif", "typeFiche", "secteurActivite", "activitePrincipale", "formeJuridique", "categorieJuridique", "typePersonne",
          "capitalSocial", "adresseSiege", "ville", "province", "etat", "dateImmatriculation", "dateCreation", "antenne", "siteWeb"]   # ni téléphone, ni courriel
SOCIETE = {"numeroIdNat", "nif", "adresseSiege", "siteWeb"}   # jamais gardés pour une personne physique


def sonde(R):
    """L'ordre des pages est-il stable ? Deux lectures des mêmes pages voisines (comptes seulement)."""
    P = R.Poli(); V = []
    for k in (3000, 3001, 3002, 3000, 3001):
        c, e, b = P.lire(API + f"page={k}&tri=immatriculation", entetes={"Accept": "application/json"}); j = json.loads(b); V.append([d["slug"] for d in j["data"]]); print(k, c, len(V[-1]), j["meta"]["pagination"])
    print("pages relues identiques", V[0] == V[3], V[1] == V[4], "; fiches distinctes sur trois pages", len(set(V[0] + V[1] + V[2])))


def lignes(R, V):
    pd = R.pd; d = pd.DataFrame.from_dict(V, orient="index", columns=CHAMPS, dtype="string"); d["uid"] = d.index; d = d.replace(r"^\s*$", pd.NA, regex=True)
    d["ordre"] = pd.to_numeric(d["uid"].str.extract(r"(\d+)$")[0]); d = d.sort_values("ordre").reset_index(drop=True)
    cle = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    d["rccm"] = d["rccm"].str.upper().str.replace(r"\s+", "", regex=True); d["nom"] = d["denomination"].fillna(d["nomCommercial"]).fillna(d["sigle"])
    n = len(d); sans = int(d["rccm"].isna().sum())
    d["_n"] = cle(d["nom"]); d["_a"] = d["etat"].ne("ACTIF"); m = d["rccm"].notna()
    d = pd.concat([d[m].sort_values(["_a", "ordre"]).drop_duplicates(["rccm", "_n"]), d[~m]]).sort_values("ordre").reset_index(drop=True)
    double = d["rccm"].notna() & d.duplicated("rccm"); d["numero"] = d["rccm"].fillna(d["uid"]).mask(double, d["rccm"] + " " + d["uid"])
    print(f"[cd] {n} fiches lues ; {sans} sans numéro RCCM ; {n - len(d)} fiches doubles (même numéro, même nom) ; {int(double.sum())} numéros partagés par des noms différents", flush=True)
    jour = lambda s: s.str.extract(r"^(\d{4}-\d\d-\d\d)")[0]
    o = pd.DataFrame({"id": "cd:" + d["numero"], "pays": "cd", "numero": d["numero"], "nom": d["nom"], "forme_brute": d["formeJuridique"], "statut": d["etat"].map({"ACTIF": "actif", "RADIE": "radie"}).fillna("autre"),
                      "date_debut": jour(d["dateImmatriculation"]).fillna(jour(d["dateCreation"])), "date_fin": None, "code_postal": None, "ville": d["ville"], "activite_brute": d["activitePrincipale"].fillna(d["secteurActivite"]),
                      "source": SOURCE, "licence": LICENCE, "individuelle": d["typePersonne"].map(lambda t: None if pd.isna(t) else "physique" in t.lower())})
    for a, b in (("adresse", "adresseSiege"), ("region", "province"), ("capital", "capitalSocial"), ("secteur", "secteurActivite"), ("nom_commercial", "nomCommercial"), ("sigle", "sigle"), ("id_national", "numeroIdNat"), ("nif", "nif"),
                 ("categorie", "categorieJuridique"), ("etat_source", "etat"), ("date_creation", "dateCreation"), ("greffe", "antenne"), ("site", "siteWeb"), ("rccm", "rccm")):
        o["x_" + a] = d[b]
    return o


def ecrit(R, L, complet):
    V, n = L.e["vus"], L.e["annonce"]; d = lignes(R, V); print("[cd] statuts", d["statut"].value_counts().to_dict(), "; individuelles", d["individuelle"].value_counts(dropna=False).to_dict(), "; sans nom", int(d["nom"].isna().sum()), "; sans date", int(d["date_debut"].isna().sum()), flush=True)
    R.ecrire("cd", R.avec_ancienne("cd", d), {"source": SOURCE, "licence": LICENCE, "lu_le": time.strftime("%Y-%m-%d"), "registre": complet, "partiel": not complet, **({} if complet else {"provisoire": True}),
                                              "note": f"{len(V)} fiches lues sur {n} annoncées par l'annuaire ; plus les titulaires de contrats de la Banque mondiale et les LEI déjà connus, absents du registre"})


def recolte(R):
    """20 fiches par page, de la plus ancienne immatriculation à la plus récente ; une demande à la fois ; état gardé d'un passage à l'autre."""
    P = R.Poli(); L = R.Lente("cd", [["immatriculation", 1]], 0); V = L.e["vus"]; faits = 0
    while L.e["file"]:
        if time.time() - L.t0 > L.budget - 900:   # fin du passage : base provisoire, la suite au passage suivant
            L.garder(); ecrit(R, L, False); print(f"[cd] passage terminé, reprise à la page {L.e['file'][0][1]} sur {L.e.get('pages')}", flush=True); return
        L.tour(); tri, page = L.e["file"][0]; j = None; motif = ""
        for attente in (60, 300, 600, 0):
            try:
                c, e, b = P.lire(API + f"page={page}&tri={tri}", entetes={"Accept": "application/json"}, timeout=120); L.e["req"] += 1
                if c == 200 and b[:1] == b"{":
                    j = json.loads(b)
                    if j.get("success") and j.get("data"):
                        break
                    j = None
                motif = f"HTTP {c}, {len(b)} octets"
            except R.Refus as x:
                L.stop(str(x))
            except Exception as x:
                motif = type(x).__name__
            print(f"[cd] page {page} : {motif}", flush=True); time.sleep(attente)
        if j is None:
            L.stop(f"page {page} sans réponse ({motif})")
        q = j["meta"]["pagination"]
        if q["page"] != page or not {"slug", "denomination", "rccm", "etat"} <= set(j["data"][0]):
            L.stop("la forme de la réponse a changé")
        L.e["annonce"], L.e["pages"] = q["count"], q["total_pages"]
        for f in j["data"]:
            m = re.search(r"ent-([a-z0-9]+-[a-z0-9]+-\d+)$", f["slug"] or ""); u = m.group(1).upper() if m else f["slug"]; phys = "physique" in str(f.get("typePersonne")).lower()
            V[u] = [None if phys and k in SOCIETE else (f.get(k) or None) for k in CHAMPS]
        faits += 1
        if faits % 500 == 0:
            print(f"[cd] {tri}, page {page} sur {q['total_pages']} : {len(V)} fiches, {time.time() - L.t0:.0f} s", flush=True)
        if page < q["total_pages"]:
            L.e["file"][0] = [tri, page + 1]
        else:
            L.e["file"].pop(0); print(f"[cd] tri {tri} terminé : {len(V)} fiches sur {q['count']}", flush=True)
            if tri == "immatriculation" and len(V) < 0.995 * q["count"]:   # fiches manquées aux limites de pages : second parcours dans un autre ordre
                L.e["file"].append(["nom", 1])
    ecrit(R, L, len(V) >= 0.99 * L.e["annonce"]); L.fini()

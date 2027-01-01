"""Malawi : le registre (mbrs.gov.mw) n'a pas de liste ouverte. Base PARTIELLE : deux listes officielles des fournisseurs inscrits auprès de l'État (PPDA, PDF de juillet et de novembre 2024).
Noms sans mot d'entreprise écartés ; adresse, téléphone et représentants jamais gardés."""
import re, hashlib, time

B = "https://ppda.mw/storage/documents/resources/"
LISTES = (("List%20of%20Registered%20Suppliers.pdf", "juillet 2024"), ("List%20of%20Registered%20Suppliers-October.pdf", "novembre 2024"))
V = "Lilongwe|Blantyre|Mzuzu|Zomba|Limbe|Mangochi|Kasungu|Salima|Karonga|Balaka|Dedza|Mchinji|Ntcheu|Liwonde|Nkhotakota|Mulanje|Thyolo|Rumphi|Mzimba|Chikwawa|Nsanje|Dowa|Ntchisi|Machinga|Phalombe|Chiradzulu|Mwanza|Neno|Luchenza|Nkhata Bay|Chitipa|Likoma"
MOT = re.compile(r"(?i)\b(?:builders?|works|shop|house|furniture|products?|distributors?|dealers?|centre|center|workshop|electrical\w*|electronics?|hardware|agro\w*|farm\w*|studios?|press|print\w*|designs?|architects?|tours|travels?|media|mart|sales|hire|machinery|bakery|restaurant|catering|lodge|civil|plumb\w*|garage|auto\w*|motors?|computers?|digital|tech\w*|network\w*|academy|institute|school|college|foods?|medicals?|equipments?|books\w*|stationer\w*|garments?|tailor\w*|textiles?|clean\w*|security|energy|solar|water|drilling|events?|graphics|commodities|merch\w*|general|cars?|spares|fashions?|wear|creations?|properties|estates?|logistics|vision|global|africa|malawi)\b")


def construire(R):
    pd = R.pd; T = []
    for f, quand in LISTES:
        L, _ = R.pdf_tables(B + f, "/tmp/mw.pdf"); time.sleep(2)
        l = [(re.sub(r"\s+", " ", q[0]).strip(), re.sub(r"\s+", " ", q[1] or ""), re.search(r"\d+/\d+/20\d\d", q[2] or "").group(0), quand) for q in L if len(q) >= 3 and q[0] and re.search(r"\d+/\d+/20\d\d", q[2] or "")]
        l = [q for q in l if len(q[0]) > 2]; print(f"[mw] {quand} : {len(L)} lignes de tableau, {len(l)} fournisseurs", flush=True)
        if len(l) < 3000:
            raise RuntimeError(f"mw : liste de {quand} jugée incomplète")
        T += l
    d = pd.DataFrame(T, columns=["nom", "lieu", "fin", "liste"]); d["numero"] = d["nom"].map(lambda n: "PPDA-" + hashlib.sha1(re.sub(r"\W+", "", n.upper()).encode()).hexdigest()[:12])
    mot = d["nom"].map(lambda n: bool(R.SOCIETE.search(n) or MOT.search(n))); print(f"[mw] noms sans mot d'entreprise écartés : {d.loc[~mot, 'numero'].nunique()}", flush=True)
    d = d[mot].copy(); d["ville"] = d["lieu"].str.extract(f"(?i)({V})", expand=False).str.title(); d["ville"] = d.groupby("numero")["ville"].transform("last")   # la liste la plus récente est lue en dernier
    d = d.drop_duplicates("numero", keep="last"); print(f"[mw] par liste : {d['liste'].value_counts().to_dict()}", flush=True)
    o = pd.DataFrame({"numero": d["numero"], "numero_registre": None, "nom": d["nom"], "forme_brute": "(entreprise, forme non précisée)", "statut": "autre", "ville": d["ville"], "individuelle": None, "pays": "mw"})
    lim = o["nom"].str.contains(r"(?i)\b(?:limited|ltd)\b"); o.loc[lim, "forme_brute"] = "Limited company"; o.loc[lim, "individuelle"] = False
    o["id"] = "mw:" + o["numero"]; o["source"] = "Malawi, PPDA, List of Registered Suppliers (" + d["liste"] + ")"; o["licence"] = "publication officielle, aucune licence écrite"
    return o.reset_index(drop=True)


def sonde(R):
    o = construire(R); print(len(o), o.notna().mean().round(2).to_dict(), o["nom"].str.len().describe().to_dict()); print(o["nom"].sample(25, random_state=3).tolist())


def recolte(R):
    o = R.avec_ancienne("mw", R.avec_gleif("mw", construire(R)))
    R.ecrire("mw", o, {"source": "Malawi, PPDA (autorité des marchés publics), listes des fournisseurs inscrits", "licence": "publication officielle, aucune licence écrite", "lu_le": "2027-01-01", "etat": "2024-11", "partiel": True,
                       "note": "fournisseurs de l'État inscrits en 2024 seulement ; situation actuelle et numéro au registre non connus"})

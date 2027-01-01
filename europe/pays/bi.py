"""Burundi. Pas de registre du commerce en ligne. Petites listes officielles :
- Agence de Développement du Burundi (investburundi.bi), répertoires des exportateurs ;
- Banque de la République du Burundi (brb.bi), établissements de paiement agréés.
Contacts et téléphones non gardés. La liste fiscale de l'OBR (quitus 2025-2026) répond 404 au 01.01.2027 ; l'Office des mines (obm.bi) a refusé la lecture : ne pas le relire."""
import hashlib, html, re

ADB = "https://investburundi.bi/repertoires-des-exportateurs-burundais/"
BRB = "https://www.brb.bi/node/2928"
S1 = "Agence de Développement du Burundi, répertoires des exportateurs"
S2 = "Banque de la République du Burundi, établissements de paiement agréés"


def txt(c):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()


def cle(s):
    return re.sub(r"[\W_]", "", str(s or "").upper())


def lignes(x):
    return [[txt(q) for q in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]


def lire(R):
    P = R.Poli(); T = []
    for _ in range(3):   # le site rend parfois un 503 passager
        c, e, b = P.lire(ADB); x = b.decode("utf8", "replace")
        if c == 200: break
        R.time.sleep(20)
    for t in re.findall(r"(?s)<table[^>]*>.*?</table>", x):
        L = lignes(t)
        if not L or L[0][:1] != ["Entreprise"]: continue
        for l in L[1:]:
            if len(l) == 4 and l[0] and cle(l[0]) != cle(l[3]) and not (cle(l[3]) and set(cle(q) for q in l[0].split()) == set(cle(q) for q in l[3].split())):   # un nom égal à celui du contact est une personne
                T.append({"nom": l[0], "activite_brute": "Exportation : " + l[2] if l[2] else "Exportation", "source": S1})
    n = len(T)
    try:
        c, e, b = P.lire(BRB)
    except R.Refus as q:
        print(f"[bi] {q}", flush=True); return T, n   # les lignes lues auparavant restent dans la base
    for l in lignes(b.decode("utf8", "replace")):
        if len(l) >= 4 and re.fullmatch(r"\d+", l[0]) and re.search(r"(?i)n\s*°?\s*\d", l[2]):
            T.append({"nom": l[1], "activite_brute": "Établissement de paiement", "source": S2, "x_adresse": l[3] or None, "x_permis_brb": l[2], "ville": "Bujumbura" if "bujumbura" in l[3].lower() else None, "statut": "actif"})
    return T, n


def sonde(R):
    T, n = lire(R); print(n, len(T) - n); print([t["nom"] for t in T])


def recolte(R):
    T, n = lire(R)
    if n < 25:
        raise RuntimeError(f"bi : {n} exportateurs, {len(T) - n} établissements, forme inattendue")
    d = R.pd.DataFrame(T); d["k"] = d["nom"].map(cle); d = d[d["k"].str.len() > 2].drop_duplicates("k", keep="last"); d["numero"] = d.pop("k").map(lambda q: "LISTE-" + hashlib.sha1(q.encode()).hexdigest()[:12])
    d["id"] = "bi:" + d["numero"]; d["pays"] = "bi"; d = d.reindex(columns=list(dict.fromkeys([*d.columns, "statut", "ville"]))); d["statut"] = d["statut"].fillna("autre"); d["licence"] = "publication officielle, licence non précisée"; d["individuelle"] = False
    print(f"[bi] {n} exportateurs, {len(T) - n} établissements de paiement, {len(d)} noms distincts", flush=True)
    R.ecrire("bi", R.avec_ancienne("bi", R.avec_gleif("bi", d.reset_index(drop=True))), {"source": "ADB, BRB, Banque mondiale, GLEIF", "licence": "publication officielle, licence non précisée", "partiel": True, "note": "petites listes officielles réunies ; aucun registre public"})

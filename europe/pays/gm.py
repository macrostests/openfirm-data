"""Gambie. Pas de registre du commerce en ligne (Companies Division, ministère de la Justice : aucune recherche publique au 01.01.2027).
Source : annuaire public des fournisseurs inscrits à la Gambia Public Procurement Authority (gppa.gm/suppliers/registered, 3 276 inscrits au 01.01.2027).
La réponse du service porte aussi des champs sur les personnes (propriétaire, âge, sexe, téléphone, e-mail) : ils ne sont ni gardés ni affichés."""
import hashlib, json, re

URL = "https://api.gppa.gm/api/v1/bussinessRegistration/getBusinessRegisteration/?filters%5BsupplierStatus%5D%5B%24eq%5D=registered"   # demande de la page publique
CHAMPS = ["nameOfBusiness", "address1", "city", "country", "typeOfBusiness", "natureOfBusiness", "experteAreaOfBusiness", "businessStatus", "createdAt"]
SOURCE = "Gambia Public Procurement Authority (GPPA), fournisseurs inscrits"
FORMES = {"sole proprietorship": "Sole proprietorship", "limited liability": "Limited liability company", "limited liability company": "Limited liability company", "partnership": "Partnership"}
REGION = r"(?i)^(?:west coast|central river|upper river|lower river|north bank|wcr|crr|urr|lrr|nbr|the gambia|gambia|ksmd|senegambia)\b"


def propre(s):
    return re.sub(r"\s+", " ", str(s or "")).strip(" .,;-") or None


def cle(s):
    return re.sub(r"[\W_]", "", str(s or "").upper())


def ville(s):
    s = propre(re.sub(r"(?i),.*$|\bmunic\w*|\b(?:west coast|region|city|town|council)\b.*", " ", s or ""))
    if not s or re.search(REGION, s) or len(s) < 3: return None
    s = s.title(); return {"Kanifng": "Kanifing", "Barikama": "Brikama", "Briakama": "Brikama", "Serekunda": "Serrekunda", "Janjangbureh": "Janjanbureh"}.get(s, s)


def nature(s):
    try: v = json.loads(s)
    except Exception: v = [s]
    return propre(", ".join(str(q).strip() for q in v if q)) if isinstance(v, list) else propre(v)


def lire(R):
    c, e, b = R.Poli().lire(URL, timeout=180)
    j = json.loads(b) if c == 200 else {}
    L = j.get("data") or []
    if len(L) < 2500 or j.get("numberOfBusinessRegistrations") != len(L):
        raise RuntimeError(f"gm : HTTP {c}, {len(L)} inscrits, réponse inattendue")
    return R.pd.DataFrame([{k: q.get(k) for k in CHAMPS} for q in L])


def sonde(R):   # conditions d'utilisation du site
    P = R.Poli(); x = P.lire("https://gppa.gm/suppliers/registered")[2].decode("utf8", "replace"); L = re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>\s*(Privacy Policy|Terms of Use|Accessibility)', x); print(L)
    for h in sorted({h for h, t in L if h.startswith("/")}):
        c, e, b = P.lire("https://gppa.gm" + h); print(h, c, re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", " ", b.decode("utf8", "replace")))[-3500:])


def recolte(R):
    d = lire(R); n = len(d); d = d[d["country"].fillna("The Gambia").str.contains("(?i)gambia") & d["businessStatus"].eq("registered")]; m = len(d)
    d["nom"] = d["nameOfBusiness"].map(propre); d["k"] = d["nom"].map(cle); d = d[d["k"].str.len() > 1].sort_values("createdAt", ascending=False).drop_duplicates("k")
    t = d["typeOfBusiness"].fillna("").str.strip().str.lower()
    o = R.pd.DataFrame({"pays": "gm", "numero": d["k"].map(lambda q: "GPPA-" + hashlib.sha1(q.encode()).hexdigest()[:12]), "nom": d["nom"], "forme_brute": t.map(FORMES), "statut": "autre", "ville": d["city"].map(ville),
                        "activite_brute": d["natureOfBusiness"].map(nature), "individuelle": t.map({"sole proprietorship": True, "limited liability": False, "limited liability company": False, "partnership": False}).astype(object),
                        "source": SOURCE, "licence": "publication officielle, licence non précisée", "x_adresse": d["address1"].map(propre), "x_activites": d["experteAreaOfBusiness"].map(propre), "x_inscrit_gppa_le": d["createdAt"].str[:10]}).reset_index(drop=True)
    o["id"] = "gm:" + o["numero"]; o["individuelle"] = o["individuelle"].where(o["individuelle"].notna(), None)
    print(f"[gm] {n} inscrits lus, {m} en Gambie, {len(o)} noms distincts ; formes {o['forme_brute'].fillna('(vide)').value_counts().to_dict()} ; villes vides {int(o['ville'].isna().sum())}, {o['ville'].nunique()} distinctes", flush=True)
    o = R.avec_ancienne("gm", R.avec_gleif("gm", o))
    R.ecrire("gm", o, {"source": SOURCE, "licence": "publication officielle, licence non précisée", "partiel": True, "note": "fournisseurs inscrits aux marchés publics depuis janvier 2024, surtout des entreprises individuelles ; l'inscription ne dit pas le statut légal"})

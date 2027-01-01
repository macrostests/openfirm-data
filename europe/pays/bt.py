"""Bhoutan : le registre des sociétés (cra.gov.bt) n'a pas de liste ouverte. Base PARTIELLE : entreprises inscrites aux marchés publics et attributaires de contrats (e-GP, ministère des Finances),
et sociétés visées par les avis de radiation du registre (Corporate Regulatory Authority, 2025). Aucune adresse électronique ni personne gardée ; noms sans mot d'entreprise écartés."""
import re, hashlib, html as H, time, urllib.parse
from collections import Counter

E = "https://www.egp.gov.bt/"
CRA = "https://www.cra.gov.bt/wp-content/uploads/2026/04/"
AVIS = (("Public-Notice-for-Defunct-Companies-4th-April2025-3.pdf", None), ("Updated-Public-Notice-for-Defunct-Companies-18th-April2025.pdf", None), ("Public-Notice-for-Defunct-Companies-May-9th-2025-1.pdf", None), ("Defunct-List-Final.pdf", "2025-06-25"))   # le dernier prononce la radiation
LIC = "publication officielle, aucune licence écrite"
DZ = ["Bumthang", "Chhukha", "Dagana", "Gasa", "Haa", "Lhuentse", "Monggar", "Paro", "Pemagatshel", "Punakha", "Samdrup Jongkhar", "Samtse", "Sarpang", "Thimphu", "Trashigang", "Trashi Yangtse", "Trongsa", "Tsirang", "Wangdue Phodrang", "Zhemgang"]
VAR = {"chukha": "Chhukha", "mongar": "Monggar", "lhuntse": "Lhuentse", "samdrupjongkhar": "Samdrup Jongkhar", "trashiyangtse": "Trashi Yangtse", "tashiyangtse": "Trashi Yangtse", "tashigang": "Trashigang", "wangdue": "Wangdue Phodrang", "wangduephodrang": "Wangdue Phodrang", "phuentsholing": "Phuentsholing", "phuntsholing": "Phuentsholing", "gelephu": "Gelephu", "pemagatsel": "Pemagatshel", "thimpu": "Thimphu", **{d.lower().replace(" ", ""): d for d in DZ}}
MOT = re.compile(r"(?i)\b(?:builders?|works?|shop|house|furniture|products?|distributors?|dealers?|enterpris\w*|entp|tshongkhang|zorig|unit|centre|center|workshop|automobiles?|electric\w*|hardware|agro|farm|studio|press|printing|designs?|architect\w*|tours|travels?|media|pvt|firm|mart|sales|hiring|machinery|dairy|bakery|restaurant|crafts?|nursery|green|power|infra\w*|developers?|venture|sawmill|timber|wood\w*|steel|computers?|digital|tech|network\w*|creations?|academy|institute|school|college|office|division|mills?|foods?|medicals?|equipments?|books?|stationer\w*|garments?|tailor\w*|textiles?)\b")
txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c or ""))).strip()
cle = lambda n: re.sub(r"\W+", "", re.sub(r"\bPVT\b", "PRIVATE", re.sub(r"\bLTD\b", "LIMITED", re.sub(r"^M/S\W*", "", n.upper()))))


def lieu(a):
    k = re.sub(r"[^a-z]", "", (a or "").lower()); return next((VAR[v] for v in sorted(VAR, key=len, reverse=True) if v in k and len(v) > 3), None)


def lent(R, P, u, d, ref, bon):   # serveur lent : trois essais au plus, une minute d'attente ; un refus arrête tout
    for k in range(3):
        try:
            c, _, b = P.lire(u, d, {"Referer": ref}, timeout=280); t = b.decode("utf-8", "replace")
            if c == 200 and bon(t):
                return c, t
            m = f"réponse incomplète, HTTP {c}, {len(b)} o"
        except R.Refus:
            raise
        except Exception as x:
            m = type(x).__name__
        print(f"[bt] {u[-25:]} : {m}", flush=True); time.sleep(60)
    raise RuntimeError("bt : e-GP ne répond pas")


def inscrits(R, P):
    d = urllib.parse.urlencode({"procurementCategory": "", "type": "", "workCategory": "", "registrationYear": "", "bidderType": "", "dzongkhag": "", "generate": "Generate"}).encode()
    c, t = lent(R, P, E + "BidderListPublic.jsp", d, E + "BidderListPublic.jsp", lambda t: len(t) > 2000000)
    L = [[l[1], l[3], l[4], l[5], l[6] if len(l) > 6 else None] for l in R._lignes_html(t) if len(l) >= 6 and l[0].isdigit()]
    d = R.pd.DataFrame(L, columns=["nom", "date", "etat", "district", "cat"]); print(f"[bt] inscrits e-GP : HTTP {c}, {len(d)} ; pays {d['etat'].value_counts().head(3).to_dict()}", flush=True)
    d = d[d["etat"].eq("Bhutan") & d["nom"].str.len().gt(3)].copy(); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip()
    d["k"] = d["nom"].str.upper().str.replace(r"\W+", "", regex=True) + "|" + d["district"]; return d.drop_duplicates("k", keep="last")   # même identifiant que les lectures précédentes


def contrats(R, P, maxi=None):
    N, pg, total = {}, 1, 1; lus = sans = 0
    while pg <= min(total, maxi or 999):
        c, t = lent(R, P, E + "SearchNoaServlet", urllib.parse.urlencode({"keyword": "", "pageNo": pg, "size": 500}).encode(), E + "resources/common/ContractListing.jsp", lambda t: 'id="totalPages"' in t)
        m = re.search(r'id="totalPages" value="(\d+)"', t); l = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)
        if c != 200 or not m or not l:
            raise RuntimeError(f"bt : page de contrats {pg} inattendue (HTTP {c}, {len(t)} car.)")
        total = int(m.group(1))
        for q in l:
            s = re.findall(r"(?is)<td[^>]*>(.*?)</td>", q)
            if len(s) < 7:
                sans += 1; continue
            lus += 1; p = [txt(x) for x in re.split(r"(?i)<br\s*/?>", s[5]) if txt(x)]
            if len(p) >= 1:
                n = re.sub(r"(?i)^M/s\W*", "", p[0]).strip(); N.setdefault(cle(n), (n, " ".join(p[1:]), len(p)))   # du plus récent au plus ancien
        pg += 1
    print(f"[bt] contrats e-GP : {lus} lus sur {total} pages, {sans} lignes écartées, {len(N)} attributaires, parties par case {Counter(v[2] for v in N.values())}", flush=True); return N


def avis(R):
    S = {}
    for f, fin in AVIS:
        L, _ = R.pdf_tables(CRA + f, "/tmp/bt.pdf"); time.sleep(2); n = 0
        for l in L:
            for x in l:
                x = re.sub(r"\s+", " ", x or "").strip(" .,")
                if re.search(r"(?i)\b(?:limited|ltd)$", x) and 8 < len(x) < 110 and len(re.findall(r"(?i)\blimited\b", x)) == 1:
                    n += 1; S[cle(x)] = (x, fin) if fin or cle(x) not in S else S[cle(x)]
        print(f"[bt] avis {f[:45]} : {len(L)} lignes de tableau, {n} sociétés", flush=True)
    gen = re.compile(r"(?i)^(?:(?:group|of|companies|company|construction|developers?|private|pvt|limited|ltd)\W*)+$"); ks = list(S)
    bout = {k for k in ks if gen.match(S[k][0]) or any(len(j) > len(k) and j.endswith(k) for j in ks)}   # fin d'un nom coupé sur deux lignes
    print(f"[bt] avis : {len(S)} noms, {len(bout)} bouts de nom écartés", flush=True); return {k: v for k, v in S.items() if k not in bout}


def construire(R, maxi=None):
    P = R.Poli(); d = inscrits(R, P); C = contrats(R, P, maxi); S = avis(R)
    bon = lambda n: bool(R.SOCIETE.search(n) or MOT.search(n))
    d = d[d["nom"].map(bon)]; print(f"[bt] inscrits gardés {len(d)}", flush=True)
    if len(d) < 5000:
        raise RuntimeError("bt : liste des inscrits jugée incomplète")
    s0 = "Bhoutan, ministère des Finances, e-GP, "
    L = [dict(numero="EGP-" + hashlib.sha1(k.encode()).hexdigest()[:12], nom=n, ville=v or None, x_categorie_marches=c or None, source=s0 + "Registered Bidder List") for k, n, v, c in zip(d["k"], d["nom"], d["district"], d["cat"])]
    vus = {cle(x["nom"]) for x in L}; n0 = len(L)
    L += [dict(numero="EGP-" + hashlib.sha1(k.encode()).hexdigest()[:12], nom=n, ville=lieu(a), source=s0 + "contrats attribués") for k, (n, a, _) in C.items() if k not in vus and len(n) > 3 and bon(n)]
    vus |= {cle(x["nom"]) for x in L}; n1 = len(L)
    L += [dict(numero="CRA-" + hashlib.sha1(k.encode()).hexdigest()[:12], nom=n, source="Bhoutan, Corporate Regulatory Authority, avis de radiation de 2025") for k, (n, _) in S.items() if k not in vus]
    o = R.pd.DataFrame(L); o["pays"] = "bt"; o["id"] = "bt:" + o["numero"]; o["licence"] = LIC; o["statut"] = "autre"; o["individuelle"] = None; o["numero_registre"] = None; o["forme_brute"] = "(entreprise, forme non précisée)"
    k = o["nom"].map(cle); r = k.map(lambda x: x in S and S[x][1] is not None); o["date_fin"] = k.map(lambda x: S[x][1] if x in S else None); o.loc[r, "statut"] = "radie"
    lim = o["nom"].str.contains(r"(?i)\b(?:pvt|private|limited|ltd)\b"); o.loc[lim, "forme_brute"] = "Private limited company (Pvt Ltd)"; o.loc[lim, "individuelle"] = False
    print(f"[bt] {n0} inscrits, {n1 - n0} attributaires en plus, {len(o) - n1} sociétés des avis en plus ; radiées {int(r.sum())} ; numéros en double {int(o['numero'].duplicated().sum())}", flush=True)
    return o.drop_duplicates("numero")


def sonde(R):
    o = construire(R, 3); print(o.notna().mean().round(2).to_dict()); print(o["ville"].value_counts().head(30).to_dict()); print(o["x_categorie_marches"].value_counts().head(8).to_dict())
    for s, g in o.groupby("source"):
        print(s, len(g), g[["nom", "ville", "statut"]].sample(min(22, len(g)), random_state=2).values.tolist())


def recolte(R):
    o = R.avec_ancienne("bt", R.avec_gleif("bt", construire(R)))
    R.ecrire("bt", o, {"source": "Bhoutan, e-GP (ministère des Finances) et Corporate Regulatory Authority", "licence": LIC, "lu_le": "2027-01-01", "partiel": True,
                       "note": "entreprises inscrites aux marchés publics ou attributaires d'un contrat, et sociétés visées par les avis de radiation de 2025 ; situation au registre non connue pour les autres"})

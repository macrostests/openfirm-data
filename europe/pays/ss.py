"""Soudan du Sud : banques et bureaux de change agréés (Bank of South Sudan), fournisseurs inscrits (PPDAA), base d'avant.
Les adresses électroniques de la liste des fournisseurs ne sont pas lues."""
import os, re, hashlib, html, importlib.util


def _td():   # fonctions communes avec le Tchad
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


B = "https://boss.gov.ss/"; U = "https://tenderportal.ppdaa.gov.ss/active-providers"
NOTE = "partiel : banques, bureaux de change, fournisseurs publics inscrits, contrats Banque mondiale et LEI ; registre du commerce sur compte"


def rangs(b):   # lignes d'un tableau de page
    x = b.decode("utf-8", "replace"); return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr\b.*?</tr>", x)]


num = lambda p, n: p + hashlib.sha1(re.sub(r"[^\w]|_", "", n).upper().encode()).hexdigest()[:10]


def lignes(R):
    P = R.Poli(); L = []; lic = "publication officielle, licence non précisée"
    for u, s, act, p in (("list-of-forex-bureaus/", "Bank of South Sudan, bureaux de change agréés", "Forex bureau", "FX-"), ("list-of-banks/", "Bank of South Sudan, banques", "Commercial bank", "BANK-")):
        n = 0
        for q in rangs(P.lire(B + u)[2]):
            if len(q) < 3 or not q[0].strip(".").isdigit() or not re.search("[A-Za-z]{2}", q[1]):
                continue
            n += 1; v = " ".join(q[2:]).lower(); ok = bool(re.search(r"\bvalid|operat|active|licen[sc]ed", v)) and not re.search(r"invalid|revok|expired|closed|suspend|not oper|non.oper|inactive|liquid", v)
            L.append({"numero": num(p, q[1]), "nom": q[1], "activite_brute": act, "individuelle": False, "statut": "actif" if ok else "autre", "source": s, "licence": lic, "x_licence": q[2] if p == "FX-" else None})
        print(f"[ss] {act} : {n}", flush=True)
    vus = set()
    for i in range(20):
        r = [q for q in rangs(P.lire(f"{U}?page={i}")[2]) if len(q) == 7 and q[0] and q[0] not in vus]
        if not r:
            break
        for q in r:
            vus.add(q[0])
            if q[5] not in ("", "South Sudan"):
                continue
            L.append({"numero": num("PPDAA-", q[0]), "nom": q[0], "individuelle": False, "statut": "actif", "source": "PPDAA, fournisseurs publics inscrits", "licence": lic, "x_numero_ppdaa": q[1] or None, "x_categorie_ppdaa": q[2] or None})
    print(f"[ss] fournisseurs : {len(vus)}", flush=True); return L


def sonde(R):
    _td().ecrire(R, "ss", lignes(R), NOTE, True)


def recolte(R):
    _td().ecrire(R, "ss", lignes(R), NOTE)

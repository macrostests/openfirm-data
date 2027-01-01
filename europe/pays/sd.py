"""Soudan : banques, bureaux de change et établissements financiers (Central Bank of Sudan), base d'avant."""
import os, re, hashlib, html, importlib.util


def _td():   # fonctions communes avec le Tchad
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


NOTE = "partiel : banques et bureaux de change agréés, contrats Banque mondiale et LEI ; registre du commerce non publié"


def rangs(b):   # lignes d'un tableau de page
    x = b.decode("utf-8", "replace"); return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr\b.*?</tr>", x)]


num = lambda p, n: p + hashlib.sha1(re.sub(r"[^\w]|_", "", n).upper().encode()).hexdigest()[:10]


def lignes(R):
    P = R.Poli(); L = []
    for u, act, p in (("operating-banks-sudan", "Bank", "BANK-"), ("authorized-exchange-bureaus", "Foreign exchange bureau", "FX-"), ("financial-institutions", "Financial institution", "FIN-")):
        x = P.lire("https://cbos.gov.sd/en/content/" + u)[2].decode("utf-8", "replace"); m = re.search(r'(?s)property="content:encoded">(.*?)</section>', x); z = m.group(1) if m else ""
        V = [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?s)<li\b[^>]*>(.*?)</li>", z)]; V = [q for q in V if 3 < len(q) < 120]; print(f"[sd] {act} : {len(V)}", flush=True)
        L += [{"numero": num(p, q), "nom": q, "activite_brute": act, "individuelle": False, "statut": "autre", "source": "Central Bank of Sudan, établissements agréés", "licence": "publication officielle, licence non précisée"} for q in V]
    return L


def sonde(R):
    _td().ecrire(R, "sd", lignes(R), NOTE, True)


def recolte(R):
    _td().ecrire(R, "sd", lignes(R), NOTE)

"""République centrafricaine : noms commerciaux et marques (OAPI), cadastre minier (rapport ITIE 2021, annexe 1), base d'avant."""
import os, re, hashlib, html, importlib.util


def _td():   # fonctions communes avec le Tchad
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


CAD = "https://api.eiti.org/sites/default/files/2024-03/Raport%20ITIE%20RCA%202021_Annexes%201.pdf"
S_CAD = "ITIE-RCA, cadastre minier (rapport 2021, annexe 1)"
VILLES = ["Bangui", "Bimbo", "Berbérati", "Bouar", "Carnot", "Bambari", "Bria", "Nola", "Bossangoa"]
NOTE = "partiel : contrats Banque mondiale, LEI, noms commerciaux et marques déposés à l'OAPI, titulaires de permis miniers ; registre national non publié"


def cadastre(R, P, T):   # sociétés et coopératives ; les artisans nommés sont écartés
    t = R._pdf_texte(P.lire(CAD, timeout=180)[2]); L = {}; n = e = 0
    for l in t.split("\n"):
        q = [c.strip() for c in re.split(r"\s{2,}", l.strip()) if c.strip()]; i = next((k for k, c in enumerate(q) if re.search(r"N°.*/", c)), None)
        if i is None or len(q) < i + 4:
            continue
        n += 1; r = [c for c in q[i + 1:] if not re.fullmatch(r"(?:NON DEFINI\s*)+|\d\d/\d\d/\d{4}|[?]+", c)]
        r = [c for c in r if not re.fullmatch(r"[\d\s;,+]*\s*(?:A|P)[A-Z]{1,6}(?:[;,/ ]+\d*\s*[A-Z]{2,6})*", c)]; nom = T.propre(r[0]) if r else ""
        if not re.search(T.SOC + r"|(?i:\bcoop|mining|\bmines?\b|mini[èe]re|\bgold|diam|resources|\bste\b)", nom) or re.match(r"(?i)artisan|or et|diamant|or$", nom):
            e += 1; continue
        o = L.setdefault(T.cle(nom), {"numero": num("MINE-", nom), "nom": nom, "forme_brute": "Coopérative" if re.search(r"(?i)\bcoop", nom) else None, "activite_brute": "Exploitation ou recherche minière", "individuelle": False, "source": S_CAD, "licence": T.LIC, "x_minerai": next((c for c in r[1:] if re.search(r"(?i)\bor\b|diamant|fer\b|cuivre|uranium|p[ée]trole", c)), None)})
    print(f"[cf] cadastre : {n} permis, {len(L)} titulaires, {e} lignes écartées (particuliers, noms illisibles)", flush=True); return list(L.values())


def rangs(b):   # lignes d'un tableau de page
    x = b.decode("utf-8", "replace"); return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?s)<td\b[^>]*>(.*?)</td>", l)] for l in re.findall(r"(?s)<tr\b.*?</tr>", x)]


num = lambda p, n: p + hashlib.sha1(re.sub(r"[^\w]|_", "", n).upper().encode()).hexdigest()[:10]


def lignes(R):
    T = _td(); P = R.Poli(); return cadastre(R, P, T) + T.oapi(R, P, "CF", VILLES) + T.marques(R, P, "CF", VILLES)


def sonde(R):
    _td().ecrire(R, "cf", lignes(R), NOTE, True)


def recolte(R):
    _td().ecrire(R, "cf", lignes(R), NOTE)

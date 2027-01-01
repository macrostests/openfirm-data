"""Turques-et-Caïques : avis du registre (TCI FSC) et listes officielles mondiales (voir ky.py). Registre KRegistry : compte."""
import importlib.util, os, re
_s = importlib.util.spec_from_file_location("pays_ky_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ky.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)

N = (("Registry-Notice-2-of-2022-20240517000540", "autre", None), ("Registry-Notice-1-of-2023-November-16-2023-20240517000519", "autre", None),
     ("Registry-Notice-2-of-2023-November-16-2023-Website-003-20240516235535", "autre", None), ("Registry-Notice-1-of-2024-20241106201808", "radie", "2024-09-16"))


def avis(P):
    L = {}
    for f, st, fin in N:
        c, e, b = P.lire(f"https://www.tcifsc.tc/assets/documents/{f}.pdf")
        if b[:4] != b"%PDF":
            print(f[:24], "réponse inattendue", c); continue
        k, t = K.pdf(b); n = 0; attendu = len(re.findall(r"\b(?:TC|BN)\.\d+", t))
        t = re.sub(r"(?m)^(?:Count|No\.|Registration|Number|Entity\s+Name|Business\s+Name|Date|Expiry Date|License|Page \d+ of \d+|Notice of .*|\d+ \w+ 20\d\d)\s*$", "", t)
        for num, nom, d in re.findall(r"(?s)\b((?:TC|BN)\.\d{1,7})\s+(.{2,160}?)\s+(\d{1,2}-[A-Z][a-z]{2}-\d{4})", t):
            nom = re.sub(r"\s+", " ", nom).strip()
            if re.search(r"\b(?:TC|BN)\.\d", nom):
                continue
            s = num.startswith("TC"); n += 1
            L[num] = {"nom": nom, "numero": num, "numero_registre": num, "forme_brute": "Company" if s else "Business name", "date_debut": K.date_iso(d), "statut": st, "date_fin": fin,
                      "source": "Turks and Caicos Islands FSC, avis du registre", "licence": "licence non précisée", "_type": "" if s else "nom"}
        print(f[:24], "pages", k, "numéros", attendu, "lues", n, flush=True)
    return list(L.values())


B = "https://busreg.gov.tc/busreg/SearchBusinessLicence.aspx"


def page(P, h=None, **k):   # recherche publique des licences : formulaire sans compte ni captcha
    import urllib.parse
    if h is None:
        return P.lire(B)[2].decode("utf-8", "replace")
    q = {x: re.search(rf'id="{x}" value="([^"]*)"', h)[1] for x in ("__VIEWSTATE", "__VIEWSTATEGENERATOR", "__EVENTVALIDATION")}
    return P.lire(B, data=urllib.parse.urlencode({**q, **k}).encode())[2].decode("utf-8", "replace")


FORME = re.compile(r"(?i)\b(ltd|limited|llc|inc|incorporated|corp|corporation|plc|company|l\.?p|partnership)\b")


def licences(R, budget=4.3 * 3600, maxi=None):
    """Registre public des licences commerciales (Revenue Department), lu page après page. Titulaires qui portent une forme de société seulement ; la licence la plus récente fait foi."""
    import html as H
    P = R.Poli(); L = R.Lente("tc", [["ltd", 1], ["limited", 1], ["inc", 1], ["llc", 1], ["corp", 1]], 0, budget); lues = 0
    aller = lambda h, n: page(P, h, TextBoxSearch=q, __EVENTTARGET="GridBusinessLicSearch", __EVENTARGUMENT=f"Page${n}")
    a = lambda h, n: f"Page${n}&#39;" in h
    while L.e["file"]:
        q, n = L.e["file"][0]
        try:
            h = page(P, page(P), TextBoxSearch=q, ButtonSearch="Search"); k = 1
            while k < n:   # reprise : la barre de pages avance de dix en dix
                k = k + 10 if (k - 1) // 10 < (n - 1) // 10 and a(h, (k - 1) // 10 * 10 + 11) else n
                k = (k - 1) // 10 * 10 + 1 if k < n else n; h = aller(h, k)
            while True:
                r = [[H.unescape(re.sub(r"<[^>]+>", "", c)).replace("\xa0", " ").strip() for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", t)] for t in re.findall(r"(?s)<tr.*?</tr>", h)]
                r = [c for c in r if len(c) >= 6 and re.fullmatch(r"\d{4}/\d{4}", c[0])]
                if not r:
                    L.stop(f"page sans ligne ({q}, page {n}, {len(h)} o)")
                for c in r:
                    nom = re.sub(r"\s+", " ", c[2]); an = int(c[0][5:])
                    if FORME.search(nom) and K.cle(nom):
                        v = L.e["vus"].setdefault(K.cle(nom), {"nom": nom, "fin": 0, "debut": an, "noms": []}); v["debut"] = min(v["debut"], an)
                        if an >= v["fin"]:
                            v.update(nom=nom, fin=an, act=re.sub(r"\s+", " ", c[4]), lic=c[1])
                        if c[3] and c[3] != nom and c[3] not in v["noms"] and len(v["noms"]) < 6:
                            v["noms"].append(c[3])
                lues += 1; L.e["req"] += 1
                if not a(h, n + 1):
                    print("recherche", q, "finie, pages", n, "; sociétés", len(L.e["vus"]), flush=True); L.e["file"].pop(0); break
                n += 1; L.e["file"][0][1] = n
                if maxi and lues >= maxi:
                    L.stop("essai limité")
                L.tour(); h = aller(h, n)
        except R.Refus as x:
            L.stop(str(x)[:120])
    return L


def avis_licences(L):
    import time
    an = int(time.strftime("%Y")) + (time.strftime("%m") > "03")
    return [{"nom": v["nom"], "numero": K.sans_numero(v["nom"]), "statut": "actif" if v["fin"] >= an else "autre", "forme_brute": "Company", "activite_brute": v.get("act") or None, "x_licence": v.get("lic"),
             "x_licence_fin": f"{v['fin']}-03-31", "x_noms_commerciaux": " | ".join(v["noms"]) or None, "source": "Turks and Caicos Islands Revenue Department, licences commerciales", "licence": "licence non précisée", "_type": ""} for v in L.e["vus"].values()]


def sonde(R):
    e = R.r2_json("tc-avance/etat.json"); print(e["file"], e["req"], list(e["vus"].values())[:4]); import collections; print(collections.Counter(v["fin"] for v in e["vus"].values()))


def recolte(R):
    class L:   # busreg.gov.tc a refusé (403) le 1.01.2027 : ne plus l'interroger sans décision ; les titulaires déjà lus restent utilisés
        e = R.r2_json("tc-avance/etat.json") or {"vus": {}}
    K.reunir(R, "tc", avis(R.Poli()) + avis_licences(L), "Pas de registre ouvert (compte). Sociétés titulaires d'une licence commerciale depuis 2015, avis du registre de 2022 à 2024 (noms commerciaux et sociétés), institutions financières (liste FATCA), sociétés connues de Companies House.",
             "Listes officielles réunies : Turks and Caicos Islands FSC et Revenue Department, IRS (FATCA), SEC (EDGAR), Companies House, identifiants LEI")

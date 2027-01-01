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


def sonde(R):
    for c in ("ky", "vg", "bm", "gi", "tc"):
        s = R.r2_json(f"{c}/stats.json"); print(c, s["total"], s["actives"], s["radiees"], s["lu_le"])
    P = R.Poli()
    for q in ("ltd", "limited", "", "a"):
        h = page(P, page(P), TextBoxSearch=q, ButtonSearch="Search"); t = K.texte(h.encode())
        r = re.findall(r"valid from[^<]*to the (\d+\w* day of \w+, \d{4})", h)
        print(repr(q), len(h), len(r), sorted(set(x[-4:] for x in r)), re.findall(r"__doPostBack\([^)]*\)", h)[-14:], t[-250:])


def recolte(R):
    K.reunir(R, "tc", avis(R.Poli()), "Pas de registre ouvert (compte). Avis du registre de 2022 à 2024 (noms commerciaux et sociétés), institutions financières (liste FATCA), sociétés connues de Companies House.",
             "Listes officielles réunies : Turks and Caicos Islands FSC, IRS (FATCA), SEC (EDGAR), Companies House, identifiants LEI")

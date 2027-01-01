"""Bermudes : avis de radiation de la Gazette officielle (gov.bm) et listes officielles mondiales (voir ky.py)."""
import importlib.util, os, re
_s = importlib.util.spec_from_file_location("pays_ky_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ky.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)

import html as H
G = "https://www.gov.bm"


def avis(P, montre=False):
    """Avis « Striking Off » depuis fin 2018 : une liste de sociétés par avis. Seules les lignes qui portent une forme de société sont gardées (jamais le signataire)."""
    U, n = [], 1
    while n < 60:
        h = P.lire(f"{G}/theofficialgazette?noticeType=Government&subType=Striking%20Off&page={n}")[2].decode("utf-8", "replace")
        x = [y for y in dict.fromkeys(re.findall(r'href="(/theofficialgazette/notices/[^"]+)"', h)) if y not in U]
        if not x:
            break
        U += x; n += 1
    print("pages", n - 1, "avis", len(U), flush=True); L, vides, erreurs = [], 0, []
    forme = re.compile(r"(?i)\b(ltd|limited|llc|l\.l\.c|inc|incorporated|corp|corporation|l\.?p|plc|partnership|company|foundation)\b\.?")
    for u in U:
        h = P.lire(G + u)[2].decode("utf-8", "replace"); m = re.search(r"(?s)<h1[^>]*>(.*?)</h1>", h); titre = K.texte(m[1].encode()) if m else ""
        t = re.sub(r"(?s)<(script|style).*?</\1>", "", h); t = H.unescape(re.sub(r"<[^>]+>", "", re.sub(r"(?i)<br[^>]*>|</(?:p|td|li|div|tr|h\d)>", "\n", re.sub(r"\s+", " ", t))))
        d = re.search(r"Publication date\s*(\d+ \w+, \d{4})", re.sub(r"\s+", " ", t)); d = K.date_iso(d[1]) if d else None
        c = re.split(r"(?i)\bschedule\b[^\n]*\n|(?:companies|llcs?|following)[^\n]{0,160}:\s*\n", t[t.find("Publication date"):], maxsplit=0); corps = "\n".join(c[1:]) if len(c) > 1 else ""
        # une société rétablie n'est pas radiée ; un premier avis n'est qu'une annonce
        final = bool(re.search(r"(?i)shall stand dissolved|has been struck|have been struck|were struck|final", titre + " " + t)) and not re.search(r"(?i)first|intention", titre)
        if u.endswith(("gn0290/2019", "gn0291/2019")):   # premiers avis de février 2019, avis définitifs en août 2019
            final = False
        k = 0
        for l in corps.split("\n"):
            l = re.sub(r"\s+", " ", l.replace("\xa0", " ")).strip(" •·-;,\t"); l = re.sub(r"(?i)\s*(?:dissolved|^\d+[.)]\s*)$", "", re.sub(r"^\d+[.)]\s+", "", l))
            if 4 < len(l) < 110 and forme.search(l) and not re.search(r"(?i)registrar|\bact\b|notice|hereby|whereas|section|register|specified|following|schedule|compan(y|ies) (will|has|have|may|is)|government", l):
                L.append({"nom": l, "numero": K.sans_numero(l), "statut": "radie" if final else "autre", "date_fin": d if final else None, "source": "Gazette officielle des Bermudes, avis de radiation", "licence": "licence non précisée",
                          "forme_brute": "LLC" if re.search(r"(?i)\bL\.?L\.?C\b", l) else "Partnership" if re.search(r"(?i)\bL\.?P\b|partnership", l) else "Company"}); k += 1
        vides += not k
        if not k and re.search(r"(?i)error|restor|reinstat|rescind|inadvertent|correct", t[t.find("Publication date"):]):
            erreurs.append((d or "9999", K.cle(titre + " " + corps + t[t.find("Publication date"):])))
        if montre:
            print(u[-11:], titre[:70], d, final, k, [x["nom"] for x in L[-k:][:2]] if k else len(t))
    n = 0
    for x in L:   # radiée par erreur ou rétablie : un avis postérieur le dit
        k = K.cle(x["nom"])
        if x["date_fin"] and len(k) > 6 and any(d >= x["date_fin"] and k in e for d, e in erreurs):
            x["statut"], x["date_fin"] = "autre", None; n += 1
    print("avis d'erreur ou de rétablissement", len(erreurs), "; radiations annulées", n)
    print("avis sans société lue", vides, "; lignes", len(L), "; radiées", sum(x["statut"] == "radie" for x in L), "; sans date", sum(x["statut"] == "radie" and not x["date_fin"] for x in L), flush=True)
    return L


def sonde(R):
    avis(R.Poli(), True)


def recolte(R):
    K.reunir(R, "bm", avis(R.Poli()), "Pas de registre ouvert (compte). Total officiel : 15 291 entités actives au 3e trimestre 2026. Avis de radiation depuis fin 2018, institutions financières (liste FATCA), déposants SEC, sociétés connues de Companies House.",
             "Listes officielles réunies : Gazette officielle des Bermudes, IRS (FATCA), SEC (EDGAR), Companies House, identifiants LEI")

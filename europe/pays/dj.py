"""Djibouti : établissements agréés par la Banque centrale, réunis à la base d'avant. Le registre (ODPIC) n'est pas en ligne, l'annuaire de la chambre de commerce demande un compte."""
import hashlib, importlib.util, os, re

U = "https://banque-centrale.dj/les-etablissements-agrees/"
GENRES = [("sigle", r"sigle"), ("cree", r"date de cr|agr[ée]ment"), ("capital", r"capital"), ("adresse", r"adresse|si[èe]ge"), ("nom", r"^nom$|raison")]


def voisin(n):
    s = importlib.util.spec_from_file_location("pays_" + n, os.path.join(os.path.dirname(os.path.abspath(__file__)), n + ".py")); o = importlib.util.module_from_spec(s); s.loader.exec_module(o); return o


def lignes(R, K):
    c, e, b = R.Poli().lire(U); t = b.decode("utf-8", "replace"); O = []; T = re.findall(r"(?is)<table.*?</table>", t); print(f"[dj] Banque centrale : HTTP {c}, {len(T)} tableaux", flush=True)
    for x in T:
        L = [[K.net(y) for y in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?is)<tr.*?</tr>", x)]; L = [l for l in L if any(l)]
        if not L:
            continue
        h = [next((g for g, r in GENRES if re.search(r, y, re.I)), None) for y in L[0]]; agrement = any(re.search(r"(?i)agr[ée]ment", y) for y in L[0]); print("[dj] tableau", h, len(L) - 1, "lignes", flush=True)
        for l in L[1:]:
            q = {g: v for g, v in zip(h, l) if g and v}; n = q.get("nom")
            if not n or re.search(r"(?i)^western union", n):   # service d'un établissement déjà listé
                continue
            a = q.get("adresse"); an = (re.search(r"\b(19|20)\d\d\b", q.get("cree") or "") or [None])[0]
            O.append(dict(numero="BCD-" + hashlib.sha1(re.sub(r"[^A-Z0-9]", "", n.upper()).encode()).hexdigest()[:10], nom=n, x_sigle=q.get("sigle"), x_annee_agrement=an if agrement else None, x_annee_creation=None if agrement else an, x_capital=(q["capital"] + " millions DJF") if q.get("capital") else None, x_adresse=a,
                          ville=next((v for v in ("Tadjourah", "Ali Sabieh", "Balbala") if v in (a or "")), "Djibouti"), forme_brute=K.forme(n), individuelle=False if K.SOC.search(n) or not agrement or "pargne" in n else None))
    return O


def recolte(R):
    K = voisin("km"); d = R.pd.DataFrame(lignes(R, K)).drop_duplicates("numero")
    if len(d) < 25:
        raise RuntimeError(f"{len(d)} établissements seulement, page changée")
    d["id"] = "dj:" + d["numero"]; d["pays"] = "dj"; d["statut"] = "actif"; d["activite_brute"] = "Établissement financier agréé"; d["source"] = "Banque centrale de Djibouti, établissements agréés"; d["licence"] = "licence non précisée"
    print(f"[dj] {len(d)} établissements agréés", flush=True); d = K.garder_lei(R, "dj", d)
    R.ecrire("dj", R.avec_ancienne("dj", d), {"source": "Banque centrale de Djibouti ; Banque mondiale ; GLEIF", "licence": "licence non précisée (Banque centrale) ; CC BY 4.0 ; CC0 1.0", "lu_le": "2027-01-01", "partiel": True, "note": "ce n'est pas le registre du commerce"})


def sonde(R):
    print(lignes(R, voisin("km")))

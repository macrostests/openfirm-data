"""Comores : annuaire public des entreprises de l'Union des chambres de commerce (UCCIA), réuni à la base d'avant. Le registre n'est pas en ligne."""
import html, re

A = "https://uccia.km/fr/services-aux-entreprises/services-annuaire-des-entreprises"
SOURCE, LICENCE = "UCCIA, annuaire des entreprises", "licence non précisée"
VILLES = ["Moroni", "Mutsamudu", "Fomboni", "Domoni", "Ouani", "Mitsamiouli", "Foumbouni", "Iconi", "Mbeni", "Itsandra", "Ntsoudjini", "Sima", "Mramani", "Mitsoudje", "Nioumachoi", "Wanani", "Mirontsi", "Hahaya", "Ntsaoueni", "Dembeni", "Vouvouni", "Mvouni", "Koimbani", "Tsembehou", "Bambao"]
SOC = re.compile(r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l\.?\s?u?|s\.?a\.?s?\.?u?|eurl|snc|gie|ltd|limited|soci[eé]t[eé]|ste|coop[eé]rative|association|ong|group\w*|compagnie|cie|company)\b\.?")
FORME = re.compile(r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l\.?\s?u?|s\.a\.?|sasu?|sau?|eurl|snc|gie|ltd|limited)(?![\w])")
net = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).strip(" .,;:|-")


def forme(x):
    m = FORME.findall(x)
    return re.sub(r"[.\s]", "", m[-1]).upper() if m else None


def ville(a):
    v = [(m.start(), n) for n in VILLES for m in [re.search(rf"(?i)\b{n}\b", a or "")] if m]
    return min(v)[1] if v else None


def lire_annuaire(R):
    P = R.Poli(); L = {}; n = total = None; p = 1
    while n is None or p <= n:
        c, e, b = P.lire(A if p == 1 else f"{A}?page={p}"); t = b.decode("utf-8", "replace"); C = re.findall(r'(?s)<article class="entreprise-card.*?</article>', t)
        if c != 200 or not C:
            raise RuntimeError(f"page {p} : HTTP {c}, {len(C)} fiches")
        n = max([int(x) for x in re.findall(r"annuaire-des-entreprises\?page=(\d+)", t)] + [p]); total = int(re.search(r"<strong>\s*(\d+)\s*</strong>\s*entreprise", t).group(1))
        for x in C:
            g = lambda r: net((re.search(r, x) or [None, ""])[1]) or None
            i = re.search(r"/directory/([\w-]{30,})", x); nom = g(r'(?s)entreprise-name">(.*?)</h3>')
            if i and nom:
                a = g(r'(?s)bi-geo-alt[^>]*></i>(.*?)</li>'); s = g(r'(?s)entreprise-desc[^>]*>(.*?)</p>')
                L[i[1]] = dict(numero="UCCIA-" + i[1], nom=nom, x_secteur=g(r'(?s)entreprise-sector">(.*?)</span>'), x_chambre=g(r'(?s)ccia-badge[^>]*>(.*?)</span>'), activite_brute=s, x_adresse=a)
        p += 1
    print(f"[km] annuaire UCCIA : {n} pages, {len(L)} fiches lues, {total} annoncées", flush=True)
    if len(L) < 0.97 * total:
        raise RuntimeError("lecture incomplète")
    return list(L.values())


def recolte(R):
    d = R.pd.DataFrame(lire_annuaire(R)); d["x_region"] = d["x_chambre"].str.replace("CCIA", "", regex=False).str.strip().str.capitalize()
    d["activite_brute"] = d["activite_brute"].fillna(d["x_secteur"]); d["id"] = "km:" + d["numero"]; d["pays"] = "km"; d["statut"] = "autre"; d["source"] = SOURCE; d["licence"] = LICENCE
    d["forme_brute"] = d["nom"].map(forme); d["ville"] = d["x_adresse"].map(ville); d["individuelle"] = d["nom"].map(lambda x: False if SOC.search(x) else None).astype(object)
    k = d["nom"].str.upper().str.replace(r"[^\w]", "", regex=True) + "|" + d["x_region"].fillna("") + "|" + d["x_adresse"].fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    print(f"[km] doublons exacts (nom, île, adresse) retirés : {k.duplicated().sum()} ; noms distincts {d['nom'].nunique()} ; avec forme {d['forme_brute'].notna().sum()} ; avec ville {d['ville'].notna().sum()}", flush=True)
    d = d[~k.duplicated()]
    R.ecrire("km", R.avec_ancienne("km", d), {"source": "UCCIA (annuaire des entreprises) ; Banque mondiale ; GLEIF", "licence": "licence non précisée (UCCIA) ; CC BY 4.0 ; CC0 1.0", "lu_le": "2027-01-01", "partiel": True, "note": "annuaire public des chambres de commerce, ce n'est pas le registre du commerce ; statut inconnu"})


def sonde(R):
    L = lire_annuaire(R); print({c: sum(1 for x in L if x.get(c)) for c in L[0]})

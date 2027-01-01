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
    v = [(m.start(), n) for n in VILLES for m in [re.search(rf"(?i)\b{n}\b", a if isinstance(a, str) else "")] if m]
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


def agrees(R):   # établissements agréés par la Banque centrale : noms vérifiés dans la page
    P = R.Poli(); O = []
    N = {"etablissements-de-credit": [("Banque de Développement des Comores", "Banque"), ("AFG Bank Comores", "Banque"), ("Exim Bank Comores", "Banque"), ("Banque Fédérale de Commerce", "Banque"), ("L'Union des Meck", "Institution financière décentralisée"), ("L'Union des Sanduk d'Anjouan", "Institution financière décentralisée"), ("L'Union des Sanduk de Mohéli", "Institution financière décentralisée")],
         "intermediaires-financiers": [("Société Comores Assistance International", "Intermédiaire financier"), ("Société Nationale des Postes et des Services Financiers", "Intermédiaire financier"), ("Maison Comorienne des Transferts et des Valeurs", "Intermédiaire financier")]}
    for p, l in N.items():
        try:
            c, e, b = P.lire("https://banque-comores.km/page/show/" + p)
        except Exception as x:
            print(f"[km] Banque centrale : {type(x).__name__}", flush=True); return []
        t = net(b.decode("utf-8", "replace")).replace("\u2019", "'")
        O += [dict(numero="BCC-" + re.sub(r"[^A-Z]", "", n.upper())[:24], nom=n.removeprefix("L'"), activite_brute=a, statut="actif", individuelle=False, source="Banque centrale des Comores, établissements agréés", licence=LICENCE) for n, a in l if n in t]
    print(f"[km] Banque centrale : {len(O)} établissements agréés", flush=True)
    return O


def garder_lei(R, cc, d):   # même nom dans la base d'avant : identifiant LEI, date et statut repris
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/av.parquet"); a = R.pd.read_parquet("/tmp/av.parquet")
    except Exception as x:
        if "404" in str(x):
            return d
        raise
    cle = lambda s: s.fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    a = a[a["lei"].notna()].assign(k=lambda x: cle(x["nom"])).drop_duplicates("k", keep=False).set_index("k"); k = cle(d["nom"]); seul = ~k.duplicated(keep=False)
    for c in ("lei", "date_debut", "code_postal", "ville", "statut"):
        v = k.map(a[c]).where(seul); d[c] = v.where(v.notna(), d[c] if c in d else None)
    print(f"[{cc}] LEI repris de la base d'avant : {d['lei'].notna().sum()}", flush=True)
    return d


def recolte(R):
    d = R.pd.DataFrame(lire_annuaire(R)); d["x_region"] = d["x_chambre"].str.replace("CCIA", "", regex=False).str.strip().str.capitalize()
    d["activite_brute"] = d["activite_brute"].fillna(d["x_secteur"]); d["id"] = "km:" + d["numero"]; d["pays"] = "km"; d["statut"] = "autre"; d["source"] = SOURCE; d["licence"] = LICENCE
    d["forme_brute"] = d["nom"].map(forme); d["ville"] = d["x_adresse"].map(ville); d["individuelle"] = d["nom"].map(lambda x: False if SOC.search(x) else None).astype(object)
    k = d["nom"].str.upper().str.replace(r"[^\w]", "", regex=True) + "|" + d["x_region"].fillna("") + "|" + d["x_adresse"].fillna("").str.upper().str.replace(r"[^\w]", "", regex=True)
    print(f"[km] doublons exacts (nom, île, adresse) retirés : {k.duplicated().sum()} ; noms distincts {d['nom'].nunique()} ; avec forme {d['forme_brute'].notna().sum()} ; avec ville {d['ville'].notna().sum()}", flush=True)
    d = d[~k.duplicated()]
    b = R.pd.DataFrame(agrees(R))
    if len(b):
        b["id"] = "km:" + b["numero"]; b["pays"] = "km"; cle = lambda s: s.str.upper().str.replace(r"[^\w]", "", regex=True); d = R.pd.concat([d[~cle(d["nom"]).isin(set(cle(b["nom"])))], b], ignore_index=True)
    d = garder_lei(R, "km", d)
    R.ecrire("km", R.avec_ancienne("km", d), {"source": "UCCIA (annuaire des entreprises) ; Banque centrale des Comores ; Banque mondiale ; GLEIF", "licence": "licence non précisée (UCCIA, Banque centrale) ; CC BY 4.0 ; CC0 1.0", "lu_le": "2027-01-01", "partiel": True, "note": "annuaire public des chambres de commerce, ce n'est pas le registre du commerce ; statut inconnu"})


def sonde(R):
    L = lire_annuaire(R); print({c: sum(1 for x in L if x.get(c)) for c in L[0]})

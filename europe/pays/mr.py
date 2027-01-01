import re, html, json, hashlib, subprocess, urllib.parse
from collections import Counter

FORME = [(r"\bSARL\s?U\b|\bSARLU\b|\bSURL\b|\bSARL UNIP", "SARL unipersonnelle"), (r"\bSARL\b", "SARL"), (r"\bSASU?\b", "SAS"), (r"\bSA\b", "SA"), (r"\bGIE\b|INTERET ECONOMIQUE", "GIE"), (r"\bSCI\b", "SCI"), (r"\bSNC\b", "SNC"), (r"\bCOOPERATIVE|\bCOOP\b|\bSCOOPS?\b", "Coopérative"), (r"\bASSOCIATION\b|\bASSO\b|\bONG\b", "Association")]
MOT = r"\b(?:SOCIETE|STE|COMPAGNIE|COMPANY|BANQUE|GROUPE?|AGENCE|OFFICE|CENTRE|CLINIQUE|HOTEL|CABINET|BUREAU|PROJET|MINISTERE|INSTITUT|ECOLE|LTD|LIMITED|INTERNATIONAL|CORPORATION|HOLDING|INDUSTRIES?|MINING|TRADING|SERVICES)\b"


def net(n):
    n = re.sub(r"\s+", " ", html.unescape(str(n or ""))).strip(' "\'«»<>*;:.,_')
    n = re.sub(r'(?<=\w)\s*"\s*(?=-?\s*S\.?A)', " ", n) if n.count('"') % 2 else n
    return n if len(re.findall(r"[^\W\d_]", n)) >= 2 and not re.fullmatch(r"\d{6,}[A-Z]?", n) else None


def forme(n):
    f = re.sub(r"\.", "", n.upper())
    return next((v for r, v in FORME if re.search(r, f)), None)


def sure(n):   # le nom dit lui-même qu'il s'agit d'une société ou d'un organisme
    return bool(forme(n) or re.search(MOT, n.upper().replace(".", "")))


class Tri:   # un contribuable inscrit « NOM, PRENOM » est un particulier ; les mots de ces noms servent à écarter les particuliers inscrits sans virgule
    def __init__(self, noms):
        self.T = Counter(w for n in noms if "," in n for w in set(re.findall(r"[^\W\d_]{2,}", n.upper())))

    def societe(self, n):
        if not isinstance(n, str) or not n:
            return False
        if forme(n) or (re.search(MOT, n.upper().replace(".", "")) and "," not in n):
            return True
        w = re.findall(r"[^\W\d_]{2,}", n.upper())
        return "," not in n and bool(w) and not all(self.T[a] >= 3 for a in w) and not re.match(r"(?i)(?:mr|mme|mlle|monsieur|madame|el ?hadji?)\b", n)


def bulletins(P):   # bulletins officiels des noms commerciaux de l'OAPI
    V = []
    for p in range(1, 9):
        b = P.lire(f"https://oapi.int/wp-json/wp/v2/media?per_page=100&page={p}&search=NC&mime_type=application/pdf&_fields=source_url")[2]
        j = json.loads(b)
        if not isinstance(j, list) or not j:
            break
        V += [z["source_url"] for z in j if re.search(r"(?i)(?:BOPI[_-]?\d\d_?NC|NC_?\d{2}_?)\d*_?20\d\d", z["source_url"])]
        if len(j) < 100:
            break
    return list(dict.fromkeys(V))


def noms_commerciaux(P, R, cc, T, muet=True):
    """OAPI, noms commerciaux déposés : la société déposante si elle est une société, sinon l'enseigne (commerçant) ; jamais le nom du commerçant."""
    o = []; B = bulletins(P); print(f"[{cc}] bulletins OAPI", len(B), flush=True); tot = 0
    for u in B:
        try:
            b = P.lire(u, timeout=180)[2]
        except R.Refus:
            raise
        except Exception as e:
            print(f"[{cc}] bulletin {type(e).__name__}", flush=True); continue
        open("/tmp/nc.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "/tmp/nc.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
        t = re.sub(r"(?:\d+\s+)?BOPI\s*0?\s*\d+\s*N\s*C\s*/\s*2\s*\d\s*\d\s*\d|NOMS COMMERCIAUX", " ", t.replace("\f", "\n")); M = list(re.finditer(r"D[ée]p\.?\s+le\s+(\d\d)/(\d\d)/(\d{4})\s+sous\s+le\s+n\s*°\s*(\d[\d ]{6,12})\s+par\s+", t)); tot += len(M)
        for k, m in enumerate(M):
            s = t[m.end():M[k + 1].start() if k + 1 < len(M) else m.end() + 1500]; z = re.search(r"\(\s*([A-Z]{2})\s*\)", s[:600])
            if not z or z.group(1) != cc.upper():
                continue
            av = [q.strip() for q in t[max(0, m.start() - 400):m.start()].split("\n")]; e = []
            for q in reversed(av):
                if not q and not e:
                    continue
                if not q or re.match(r"(?i)\(?\d{3}\)?$|genre|lieu|BOPI|OAPI", q):
                    break
                e.insert(0, q)
            w = re.sub(r"\s+", " ", s[:z.start()]).strip(" ,"); g = re.split(r",\s*", w); n = net(g[0]); ens = net(re.sub(r"(?i)^.*n\s*°\s*d.enregistrement\s*:?\s*\d*", "", " ".join(e[-3:])))
            if len(g) > 1 and re.fullmatch(r"(?i)s\.?a\.?(?:r\.?l\.?|s\.?)?u?\.?", g[1].strip()):
                n = net(g[0] + " " + g[1]); g.pop(1)
            a = re.search(r"(?is)genre\s+d.activit[ée]s\s*:?\s*(.+?)(?:\n\s*\n|$)", s); ville = g[-1].strip().title() if len(g) > 1 and re.fullmatch(r"[^\W\d_]+(?:[ '-][^\W\d_]+){0,2}", g[-1].strip()) and not re.match(r"(?i)rue|imm|bp|quartier|av|lot|face", g[-1].strip()) else None
            soc = T(n) and sure(n); nom = n if soc else ens if T(ens) else None
            if nom:
                o.append({"numero": "NC" + re.sub(r"\D", "", m.group(4)), "nom": nom, "ville": ville, "individuelle": False if sure(nom) else None, "activite_brute": re.split(r"(?i)\s*n\s*°\s*d.enreg", re.sub(r"\s+", " ", a.group(1)))[0].strip()[:300] if a else None, "x_adresse": ", ".join(g[1:]) or None, "x_enseigne": ens if soc and ens and ens.upper() != nom.upper() else None,
                          "x_depot_nom": f"{m.group(3)}-{m.group(2)}-{m.group(1)}", "source": "OAPI, bulletins officiels des noms commerciaux"})
    d = R.pd.DataFrame(o, columns=["numero", "nom", "ville", "individuelle", "activite_brute", "x_adresse", "x_enseigne", "x_depot_nom", "source"]).sort_values("numero")
    print(f"[{cc}] OAPI : {tot} dépôts tous pays, {len(d)} pour le pays, {d['numero'].nunique()} numéros, sociétés {int((d['individuelle'] == False).sum())}", flush=True)
    return d.drop_duplicates("numero")


def cle(s):
    return s.fillna("").str.upper().str.replace(r"[^\w]|_", "", regex=True)


def permis_miniers(P, R):   # rapport ITIE 2019, annexe 2 : titulaires des permis miniers
    t = R._pdf_texte(P.lire("https://eiti.org/sites/default/files/2022-04/rapport_itie_2019_mauritanie.pdf", timeout=200)[2]); i = t.rfind("Annexe 2 : Permis miniers"); j = t.rfind("Annexe 3"); o = {}
    for l in t[i:j].split("\n"):
        m = re.match(r"\s*\d+\s+\d{1,5}\s*[A-Z]{1,2}\d?\s+(\S.*?)\s{2,}", l); n = net(m.group(1)) if m else None
        if n:
            o.setdefault(re.sub(r"[^\w]", "", n.upper()), n)
    return list(o.values())


def recolte(R):
    P = R.Poli(); pd = R.pd; nu = lambda n: re.sub(r"(?:SARLU?|SAS?U?|SUARL|LTD|LIMITED)$", "", re.sub(r"[^\w]", "", n.upper()))
    L = {}
    for n in permis_miniers(P, R):
        if nu(n):
            L.setdefault(nu(n), n)
    if len(L) < 90:
        raise RuntimeError(f"mr : {len(L)} titulaires de permis, lecture incomplète")
    d = pd.DataFrame([{"numero": "PM-" + hashlib.md5(k.encode()).hexdigest()[:10], "nom": n, "activite_brute": "Titulaire d'un permis minier (31.12.2019)", "individuelle": False if sure(n) else None, "source": "ITIE Mauritanie, rapport 2019, permis miniers en vigueur", "licence": "publication officielle, licence non précisée"} for k, n in L.items()])
    try:
        q = noms_commerciaux(P, R, "mr", sure); q = q[~q["nom"].map(nu).isin(set(L))]; q = q[~q["nom"].map(nu).duplicated()]; q["licence"] = "publication officielle, licence non précisée"; d = pd.concat([d, q], ignore_index=True)
    except R.Refus as e:
        print("[mr]", e, flush=True)
    d["pays"] = "mr"; d["id"] = "mr:" + d["numero"]; d["statut"] = "autre"; d["forme_brute"] = d["nom"].map(forme)
    R.r2().download_file("openfirm-site", "_state/europe/mr/entreprises.parquet", "/tmp/mr0.parquet"); a = pd.read_parquet("/tmp/mr0.parquet", columns=["id", "nom"]); deja = set(a.loc[~a["id"].isin(set(d["id"])), "nom"].dropna().map(nu))
    n0 = len(d); d = d[~d["nom"].map(nu).isin(deja)]; print("[mr] lus", n0, "; déjà connus sous le même nom", n0 - len(d), flush=True)
    o = R.avec_ancienne("mr", d.reset_index(drop=True)).drop_duplicates("id").reset_index(drop=True); print("[mr] base d'avant", len(a), "; total", len(o), "; vides", int(o["nom"].isna().sum()), "; identifiants perdus", len(set(a["id"]) - set(o["id"])), flush=True)
    R.ecrire("mr", o, {"source": "Banque mondiale (contrats), ITIE Mauritanie (permis miniers 2019), noms commerciaux OAPI, GLEIF", "licence": "selon la ligne", "lu_le": "2027-01-01", "partiel": True, "note": "aucune liste publique du registre du commerce ; réunion de petites sources, situation actuelle non connue"})

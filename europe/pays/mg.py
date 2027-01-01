"""Madagascar : listes officielles (cadastre minier, transitaires en douane, rapports ITIE) réunies à la base d'avant ; le registre n'est pas lisible."""
import hashlib, re

SOC = re.compile(r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l\.?(?:\s?u\.?)?|s\.?a\.?(?:u\.?)?|soci[eé]t[eé]|soci[eé]dad|ste|ets|[eé]tablissements?|etabs?|entreprise|company|co|compagnie|cie|ltd|limited|inc|corp\w*|group\w*|holdings?|mining|mines?|mini[eè]re|min[eé]ra\w*|resources?|ressources?|international|madagascar|malagasy|madagasikara|exploitation|exploration|import|export|graphite|gold|gems?|stones?|trading|coop[eé]rative|association|gie|consult\w*|invest\w*|industr\w*|services?|travaux|construction|energy|petroleum|oil|uranium|nickel|cement|ciment\w*|sarl\w*|eurl|sas|snc|gmbh|plc|pty|projet|office|consortium|carri[eè]re\w*|transport\w*|d[eé]veloppement|metals?|[eé]nergie|bois|brique\w*|commune|ong)\b")
ITIE = ["https://eiti.org/sites/default/files/2025_12_31_RAPPORT-ITIE-2023.pdf", "https://eiti.org/sites/default/files/2024_12_30_RAPPORT-ITIE-2022.pdf", "https://api.eiti.org/sites/default/files/2024-02/Madagascar_rapport-ITIE-2021-0602_2024.pdf",
        "https://api.eiti.org/sites/default/files/2022-07/EITI_Annexes%20du%20rapport%20assoupli.pdf", "https://eiti.org/sites/default/files/attachments/eiti_2017_-_annexes_au_rapport_final_11112019.pdf",
        "https://eiti.org/sites/default/files/attachments/eiti_2018_-_rapport_final_du_13122019.pdf", "https://eiti.org/sites/default/files/attachments/2014_madagascar_eiti_report_fr_annex.pdf",
        "https://eiti.org/sites/default/files/attachments/2013_madagascar_eiti_report_annex_fr.pdf", "https://eiti.org/sites/default/files/attachments/2012_madagascar_eiti_report_annex_fr.pdf"]


def pdf(b):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/mg.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/mg.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


VILLES = ["Antananarivo", "Toamasina", "Antsiranana", "Mahajanga", "Toliara", "Fianarantsoa", "Antsirabe", "Ivato", "Sambava", "Antalaha", "Nosy Be", "Taolagnaro", "Morondava", "Manakara", "Vohemar"]
FORME = re.compile(r"(?i)\b(sarlu?|sau?|eurl|sas|snc|ltd|limited|gie)\b")


def net(x):
    return re.sub(r"\s+", " ", str(x)).strip(" .,;:|-'") if x == x and x is not None else ""


def cle(x):   # nom sans accent, sans forme juridique
    import unicodedata
    x = unicodedata.normalize("NFKD", str(x)).encode("ascii", "ignore").decode().upper().replace(".", "")
    x = re.sub(r"\bS\s?A\s?R\s?L\s?U?\b|\b(SAU?|SAS|EURL|LTD|LIMITED|STE|SOCIETE|ETS|ETABLISSEMENTS?)\b", " ", x)
    return re.sub(r"[^A-Z0-9]", "", x)


def forme(x):
    m = FORME.findall(re.sub(r"(?<=\b\w)\.\s?", "", x))
    return m[-1].upper() if m else None


def individu(x):   # None : établissement ou entreprise sans forme juridique, peut être individuel
    return None if not forme(x) and (not SOC.search(x) or re.search(r"(?i)\b(ets|[eé]tab\w*|entreprise)\b", x)) else False


def mines(R, P):
    import io
    c, e, b = P.lire("https://bcmm.mg/wp-content/uploads/2023/07/20230531154815-1.xls", timeout=300); d = R.pd.read_excel(io.BytesIO(b), dtype=str)
    d.columns = [str(x).strip().lower() for x in d.columns]; d["nom"] = d["titulaire"].map(net); d = d[d["nom"] != ""]
    S = d[d["nom"].map(lambda x: bool(SOC.search(x)))]; print(f"[mg] cadastre minier : {len(d)} permis, {d['nom'].nunique()} titulaires, {S['nom'].nunique()} sociétés gardées (les personnes physiques ne le sont pas)", flush=True)
    u = lambda g: " ; ".join(sorted({net(y) for x in g.dropna() for y in re.split(r"[,;/]", str(x)) if net(y)}))[:400] or None
    for k, g in S.groupby(S["nom"].map(cle)):
        if len(k) >= 3:
            n = g["nom"].value_counts().index[0]
            yield dict(k=k, nom=n, num="BCMM-" + hashlib.sha1(k.encode()).hexdigest()[:10], source="Bureau du cadastre minier de Madagascar", x_permis_miniers=str(len(g)), x_region=u(g["region"]), x_substances=u(g["substances"]), activite_brute="Titulaire de permis minier")


def transitaires(R, P):
    import io
    c, e, b = P.lire("https://www.douanes.gov.mg/srcs/uploads/2020/10/liste_transitaires_2019.xls"); d = R.pd.read_excel(io.BytesIO(b), dtype=str)
    d.columns = [str(x).strip().upper() for x in d.columns]; n = 0
    for q in d.to_dict("records"):
        m = re.match(r"\s*(\d+)\s*-?\s*CAD", str(q.get("N°CAD"))); nom = net(q.get("RAISON SOCIALE"))
        if not m or not nom:
            continue
        a = net(re.split(r"(?i)[\s/,;-]*(?:t[eé]l|ph\b|[\w.+-]+@|\+?\(?(?:261|0?3[2-8]|020)[\s\d.)]{6,})", net(q.get("ADRESSE")))[0]); v = [x for x in VILLES if x.lower() in a.lower()]; n += 1
        yield dict(k=cle(nom), nom=nom, num="CAD-" + m.group(1).zfill(3), source="Douanes de Madagascar, liste des transitaires", x_adresse=a or None, ville=v[-1] if v else None, x_bureaux_douane=net(q.get("BUREAUX DES DOUANES")) or None, activite_brute="Commissionnaire agréé en douane")
    print(f"[mg] transitaires : {n} sur {len(d)} lignes", flush=True)


def itie(R, P):   # rapports publics : nom et numéro d'identification fiscale sur une même ligne de tableau
    N = {}
    for u in ITIE[:6]:
        try:
            c, e, b = P.lire(u, timeout=300); t = pdf(b)
        except R.Refus as x:
            print("REFUS", x, flush=True); continue
        n = 0
        for l in t.splitlines():
            C = [net(x) for x in re.split(r"\s{2,}", l.strip())]; j = next((i for i, x in enumerate(C) if re.fullmatch(r"[1-9]\d{9}", x)), None)
            if not j:
                continue
            G = [x for x in C[:j] if not re.fullmatch(r"\d{1,3}", x) and not re.fullmatch(r"(?i)minier|p[eé]trolier", x)]
            if len(G) == 2 and not forme(G[0]) or len(G) not in (1, 2, 3):
                continue
            nom = re.sub(r"^\d{1,3}\s+", "", G[0])
            if len(G) > 1 and not forme(nom) or len(cle(nom)) < 4 or cle(nom) in ("MADAGASCAR", "MINING", "MINERALS", "RESOURCES", "RESSOURCES", "DEVELOPPEMENT", "DEVELOPMENT") or re.match(r"(?i)(lot|villa|immeuble|lgt|logt|bp|rue|route|lots?|appt|parcelle)\b", nom):
                continue
            N.setdefault(C[j], []).append(nom); n += 1
        print(f"[mg] rapport ITIE : {n} lignes lues", flush=True)
    for k, L in N.items():
        nom = L[0]   # rapport le plus récent d'abord
        yield dict(k=cle(nom), nom=nom, num=k, nif=k, source="ITIE Madagascar, rapports", activite_brute="Secteur extractif")


def assembler(R):
    P = R.Poli(); T = {}
    for f in (itie, mines, transitaires):   # le numéro fiscal d'abord, puis le cadastre, puis la douane
        try:
            L = list(f(R, P))
        except R.Refus as x:
            print("REFUS", x, flush=True); raise
        for r in L:
            a = T.get(r["k"])
            if a:
                a.update({c: v for c, v in r.items() if c.startswith("x_") or a.get(c) is None})
            else:
                T[r["k"]] = r
    d = R.pd.DataFrame(T.values()); n = len(d)   # un titulaire sans marque de société dans les rapports ITIE peut être une personne : écarté
    d = d[~((d["source"] == "ITIE Madagascar, rapports") & d["x_permis_miniers"].isna() & d["nom"].map(lambda x: individu(x) is None and len(x.split()) > 1 and cle(x) != "BASETOLIARA"))].reset_index(drop=True); print(f"[mg] personnes possibles écartées : {n - len(d)}", flush=True)
    d["x_nif"] = d.pop("nif")
    d["pays"] = "mg"; d["numero"] = d["num"]; d["id"] = "mg:" + d["num"]; d["statut"] = "autre"; d["licence"] = "licence non précisée"
    d["forme_brute"] = d["nom"].map(forme); d["individuelle"] = d["nom"].map(individu).astype(object)
    return d.reindex(columns=["k"] + R.COLS + [c for c in d.columns if c.startswith("x_")])


def reunir(R, d):   # base d'avant : une société déjà connue garde son LEI, son statut et ses dates
    n = len(d); t = R.avec_ancienne("mg", d.drop(columns="k")); A = R.pd.read_parquet("/tmp/anc.parquet"); A["k"] = A["nom"].map(cle); A = A[A["k"].str.len() >= 4]
    for c in ("lei", "numero_registre", "date_debut", "date_fin", "code_postal", "ville", "forme_brute"):
        if c in A.columns:
            m = A.dropna(subset=[c]).drop_duplicates("k").set_index("k")[c]; t[c] = t[c].astype(object).where(t[c].notna(), t["nom"].map(cle).map(m))
    S = A[A["statut"] != "autre"].drop_duplicates("k").set_index("k")["statut"]; h = t.index < n
    t.loc[h, "statut"] = t.loc[h, "nom"].map(cle).map(S).fillna(t.loc[h, "statut"])
    double = ~h & t["nom"].map(cle).isin({k for k in d["k"] if len(k) >= 4}); print(f"[mg] base d'avant : {len(A)} lignes lues, {int(double.sum())} doublons de nom écartés", flush=True)
    return t[~double].drop_duplicates("id").reset_index(drop=True)


def controle(t):
    print(f"[mg] total {len(t)}, actives {int((t['statut'] == 'actif').sum())}, noms vides {int(t['nom'].isna().sum())}, noms en double {int(t['nom'].map(cle).duplicated().sum())}, avec NIF {int(t['x_nif'].notna().sum())}, LEI {int(t['lei'].notna().sum())}, individuelle {t['individuelle'].map(str).value_counts().to_dict()}, sources {t['source'].value_counts().head(8).to_dict()}", flush=True)
    print("[mg] remplissage", {c: int(t[c].notna().sum()) for c in t.columns}, flush=True)


def sonde(R):
    d = assembler(R); controle(reunir(R, d)); g = d[d["x_nif"].notna()]; print("\n".join(g["nom"] + " | " + g["individuelle"].map(str)))


def recolte(R):
    t = reunir(R, assembler(R)); controle(t)
    R.ecrire("mg", t, {"source": "Bureau du cadastre minier, Douanes et rapports ITIE de Madagascar ; contrats financés par la Banque mondiale ; LEI", "licence": "licence non précisée (listes officielles) ; voir chaque ligne", "lu_le": "2027-01-01",
                       "registre": False, "partiel": True, "note": "très partiel : titulaires de permis miniers (mai 2023), transitaires (2019), entreprises extractives avec numéro fiscal (rapports ITIE 2017 à 2023) et base d'avant ; statut inconnu ; registre non lu"})

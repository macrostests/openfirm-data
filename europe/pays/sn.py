"""Sénégal : sources officielles (ANSD e-NINEA, BCE, marchés publics, ministères)."""
import json, re, urllib.parse


def texte(b):
    import html as H
    x = b.decode("utf-8", "replace"); x = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", x)
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", x))).strip()


def sonde(R):
    P = R.Poli()
    def v(u, n=500, l=40, motif="."):
        try:
            c, e, b = P.lire(u, timeout=60)
        except R.Refus as x:
            print("REFUS", u, x); return b""
        except Exception as x:
            print("ERR", u, type(x).__name__, str(x)[:150]); return b""
        print("==", c, u, len(b), e.get("Content-Type"))
        if "html" in (e.get("Content-Type") or ""):
            x = b.decode("utf-8", "replace"); print("  T:", texte(b)[:n])
            L = list(dict.fromkeys(re.findall(r'(?:href|action|src)=["\']([^"\']+)["\']', x))); print("  L:", len(L), [q[:130] for q in L if re.search(motif, q, re.I) and not re.search(r"\.(css|png|jpg|svg|ico|woff2?)", q)][:l])
            print("  F:", [re.sub(r"\s+", " ", q)[:160] for q in re.findall(r"<(?:form|input|select)\b[^>]*>", x)][:12])
        else:
            print("  B:", b[:n])
        return b
    # e-ninea.ansd.sn : recherche publique, mais la réponse change de forme après dix demandes (01.01) : site arrêté, à trancher avant toute nouvelle demande
    import collections, io
    chaines(R, ("itie.sn", "www.itie.sn", "artp.sn"))
    d = bce(P, R); print(len(d)); print(d.notna().mean().to_dict()); print(d.forme_brute.value_counts().head(25).to_dict()); print(d.x_capital.head(8).tolist(), d.numero_registre.str.replace(r"\d+", "9", regex=True).value_counts().head(12).to_dict()); print(d.date_debut.str[:4].value_counts().sort_index().to_dict(), d.activite_brute.value_counts().head(12).to_dict()); print(d.ville.value_counts().head(12).to_dict()); print(d[~d.numero_registre.fillna("").str.match(r"SN")].head(5).to_dict("records"))
    a = armp(P, R); print(len(a)); print(a.nom.sample(60, random_state=1).tolist()); print(a[a.individuelle.isna()].nom.sample(60, random_state=1).tolist())
    R.subprocess.run([R.sys.executable, "-m", "pip", "install", "-q", "openpyxl"], check=True) if hasattr(R, "subprocess") else __import__("subprocess").run([__import__("sys").executable, "-m", "pip", "install", "-q", "openpyxl"], check=True)
    try:
        c, e, b = P.lire("https://www.itie.sn/wp-content/uploads/2026/12/Rapport-Final_Annexe_ITIE_Senegal_2025-V071226.xlsx"); print(c, len(b))
        for n, t in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            k = [r for r in t.fillna("").values.tolist() if re.search("(?i)ninea|soci[ée]t|entreprise|titulaire|rccm", " ".join(r))][:2]; print("F", n, t.shape, [[q[:35] for q in r if q][:14] for r in k])
    except Exception as x: print("itie", type(x).__name__, str(x)[:200])
    for u in ("https://www.itie.sn/liste-des-permis-et-concessions/", "https://www.itie.sn/liste-des-permis/", "https://artp.sn/la-regulation/reseaux-et-services/installateurs-agrees", "https://artp.sn/la-regulation/reseaux-et-services/agrements"):
        b = v(u, 200, 40, "xls|csv|pdf|page="); x = b.decode("utf-8", "replace"); L = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); print("lignes", len(L), [[texte(k.encode())[:40] for k in re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in L[:3]])


def chaines(R, H):   # serveurs qui n'envoient pas leur certificat intermédiaire : vérification entière, intermédiaire pris à l'adresse écrite dans le certificat
    import urllib.request
    C = {}
    for h in H:
        try:
            C[h] = R.contexte_chaine(h)
        except Exception as x:
            print("chaîne", h, type(x).__name__, str(x)[:150])
    vrai = urllib.request.urlopen
    def ouvrir(q, *a, **k):
        u = q.full_url if hasattr(q, "full_url") else q; h = urllib.parse.urlsplit(u).netloc
        if h in C: k["context"] = C[h]
        try:
            return vrai(q, *a, **k)
        except Exception as x:
            print("   ", u[:120], type(x).__name__, str(x)[:140]); raise
    urllib.request.urlopen = ouvrir


MOT = r"(?i)\b(s\.?a\.?r\.?l|s\.?u\.?a\.?r\.?l|suarl|surl|s\.?a\.?s?|g\.?i\.?e|gmbh|ltd|inc|soci[ée]t[ée]|soc|ste|sté|ets|[ée]tablissements?|entreprises?|groupe(?:ment)?|group|cabinet|bureau|compagnie|cie|consulting|services?|s[ée]n[ée]gal|sen|africa|afrique|afric|international|btp|construction|b[âa]timent|travaux|transport|industries?|industrielle|technolog\w+|technique|syst[eè]m\w*|informatique|imprimerie|librairie|pharma\w*|h[ôo]tel|agence|assurances?|banque|garage|universit[ée]|centre|institut|laboratoire|coop[ée]rative|union|f[ée]d[ée]ration|association|fondation|office|equip\w*|équip\w*|electr\w+|électr\w+|distribution|commerc\w+|trading|negoce|négoce|import|export|motors?|auto\w*|engineering|ing[ée]nierie|[ée]tudes|conseils?|s[ée]curit[ée]|nettoyage|energ\w+|énerg\w+|solutions?|m[ée]dia\w*|communication|voyages?|tours|mat[ée]riel\w*|meubles?|mobilier|bureautique|computer|business|global|general\w*|générale?\w*|m[ée]dical\w*|agro\w*|d[ée]veloppement|design|audit|experts?|architect\w*|multi\w*|hydraul\w*|forage\w*|routes?|production|labo|diffusion|nationale?|presse|[ée]ditions?|sunu|quincaillerie|menuiserie|papeterie|restaurant|restauration|station|p[ée]trol\w*|oil|gaz|tp|sarl|plus|net|info\w*|tech\w*|pro|dakar)\b"
VILLES = ["Dakar", "Thiès", "Saint-Louis", "Kaolack", "Ziguinchor", "Mbour", "Rufisque", "Pikine", "Guédiawaye", "Touba", "Mbacké", "Diourbel", "Louga", "Tambacounda", "Kolda", "Fatick", "Matam", "Kaffrine", "Kédougou", "Sédhiou", "Saly", "Richard-Toll", "Tivaouane", "Keur Massar"]


def plat(s):
    import unicodedata
    return re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", str(s)).encode("ascii", "ignore").decode().upper())


def forme(nom, f=""):
    f = " " + re.sub(r"[.]", "", str(f)).upper() + " "; n = " " + re.sub(r"\s+", " ", re.sub(r"[^A-Z ]", " ", re.sub(r"[.]", "", str(nom)).upper())) + " "
    for t in (f, n):
        for m, r in ((r" (SUARL|SURL|SARLU|SARL U) |UNIPERSONNELLE", "SUARL"), (r" SARL |\(SARL\)|RESPONSABILITE LIMIT", "SARL"), (r" (SAS|SASU) |ACTIONS SIMPLIFI", "SAS"), (r" GIE |INTERET ECONOMIQUE", "GIE"), (r" SA |SOCIETE ANONYME|\(SA\)", "SA"), (r" SCI |CIVILE IMMOBILI", "SCI"), (r" SCP |CIVILE PROF", "SCP")):
            if re.search(m, t): return r
    return None


def bce(P, R):
    """Sociétés créées au guichet unique (BCE, creationdentreprise.sn, domaine aujourd'hui éteint), copie du 24.03.2014 versée au domaine public (PDDL)."""
    import html as H
    c, e, b = P.lire("https://raw.githubusercontent.com/aliounedia/bce-data/master/datas/data.csv")
    if c != 200 or len(b) < 1500000: raise RuntimeError(f"sn : fichier BCE inattendu, HTTP {c}, {len(b)} octets")
    pp = lambda s: re.sub(r"\s+", " ", H.unescape(s).replace("\xa0", " ")).strip(" ,")
    V = {plat(k): k for k in VILLES}; L = []; rate = 0
    for l in b.decode("utf-8", "replace").splitlines()[1:]:
        m = re.match(r"^(.*?),([^,]*),([^,]*),([^,]*),(https?://[^,]*),(.*)$", l)   # fin de ligne sûre : forme, secteur, adresse du site, RCCM, capital
        if not m: rate += bool(l.strip()); continue
        t = re.match(r"^(.*),(\d\d/\d\d/\d{4}),(.*)$", m.group(1) + "," + m.group(2))   # nom, date, siège
        if not t: rate += 1; continue
        q = m.group(6).split(",", 1); rc, cap = q[0], (q[1] if len(q) > 1 else ""); nom = t.group(1)
        if nom.startswith(m.group(6)): nom = nom[len(m.group(6)):]   # la ligne répète « RCCM, capital » devant le nom
        rc = pp(rc); num = re.sub(r"[^A-Z0-9]", "", rc.upper()); j = re.match(r"(\d\d)/(\d\d)/(\d{4})", t.group(2)); dt = f"{j.group(3)}-{j.group(2)}-{j.group(1)}"
        L.append({"nom": pp(nom), "date_debut": dt if 1950 <= int(j.group(3)) <= 2014 and "01" <= j.group(2) <= "12" and "01" <= j.group(1) <= "31" else None, "x_adresse": pp(t.group(3)) or None, "x_forme": pp(m.group(3)), "activite_brute": pp(m.group(4)) or None, "lien": m.group(5), "numero_registre": num if re.fullmatch(r"SN[A-Z]{2,4}\d{4}[A-Z]\d+", num) else None, "x_capital": pp(cap) or None})
    d = R.pd.DataFrame(L); print(f"[sn] BCE : {len(d)} lignes lues, {rate} illisibles", flush=True)
    d = d[d["nom"].str.contains(r"[^\W\d_]", regex=True)]; d["forme_brute"] = [forme(n, f) or (f or None) for n, f in zip(d["nom"], d.pop("x_forme"))]
    d["ville"] = [next((V[k] for k in sorted(V, key=len, reverse=True) if plat(a or "").startswith(k)), None) for a in d["x_adresse"]]
    d["individuelle"] = [True if re.search(r"^SN[A-Z]+\d{4}A", n or "") or re.search("(?i)individu", f or "") else False if f else None for n, f in zip(d["numero_registre"].fillna(""), d["forme_brute"].fillna(""))]
    d["numero"] = d["numero_registre"].fillna("BCE-" + d["lien"].str.rstrip("/").str.rsplit("/", n=1).str[-1].str.upper()); d = d.drop(columns="lien").drop_duplicates(["numero", "nom"])
    k = d.groupby("numero").cumcount(); d.loc[k > 0, "numero"] = d["numero"] + "-" + d["nom"].map(plat).str[:40]   # même RCCM saisi pour deux sociétés : les deux restent
    d = d.drop_duplicates("numero"); d["source"] = "BCE Sénégal (guichet unique de création), jeu bce-data (GitHub)"; d["licence"] = "PDDL 1.0"
    return d


def armp(P, R):
    """Titulaires de marchés publics 2010 à début 2013 (ARMP), copie ouverte ODbL (nosdonnees.fr, data.gouv.fr). Un nom sans mot de société est écarté : il peut s'agir d'une personne."""
    import io
    c, e, b = P.lire("http://www.nosdonnees.fr/storage/f/2013-05-24T071441/attribution_marche_armp_senegal_2010_a_trimestre12013.csv")
    if c != 200 or len(b) < 1000000: raise RuntimeError(f"sn : fichier ARMP inattendu, HTTP {c}, {len(b)} octets")
    d = R.pd.read_csv(io.BytesIO(b), dtype=str, on_bad_lines="skip"); n0 = len(d)
    d["nom"] = d["titulaire"].fillna("").str.replace(r"\s+", " ", regex=True).str.strip(" .,;-"); d = d[d["nom"].str.len().between(2, 120)]
    d["x_dernier_marche"] = d["date"]; d = d.sort_values("date", ascending=False); d["k"] = d["nom"].map(plat); g = d.groupby("k"); d["x_marches"] = g["k"].transform("size").astype(str); d = d[d["k"].str.len().ge(3)].drop_duplicates("k")
    d["individuelle"] = d["nom"].map(lambda n: False if re.search(MOT, n) else None); d["forme_brute"] = d["nom"].map(forme); d["numero"] = "ARMP-" + d["k"].str[:60]; d = d.drop_duplicates("numero")
    print(f"[sn] ARMP : {n0} marchés, {len(d)} titulaires, dont {int(d['individuelle'].isna().sum())} sans mot de société", flush=True)
    d["source"] = "ARMP Sénégal, attributions de marchés publics 2010-2013 (nosdonnees.fr, data.gouv.fr)"; d["licence"] = "ODbL"
    return d[["numero", "nom", "forme_brute", "individuelle", "x_dernier_marche", "x_marches", "source", "licence"]]

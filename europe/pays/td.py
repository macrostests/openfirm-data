"""Tchad : noms commerciaux et marques publiés par l'OAPI (bulletin officiel de la propriété industrielle), base d'avant.
Le titulaire n'est gardé que s'il s'agit d'une société ; sinon le nom commercial seul."""
import re, io, html, json, time, urllib.parse, collections

S_OAPI = "OAPI, bulletin officiel de la propriété industrielle (noms commerciaux et marques)"
LIC = "publication officielle, licence non précisée"
FORME = r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l\.?\s?u?|s\.?u\.?r\.?l|s\.?u\.?a\.?r\.?l|s\.?a\.?s\.?u?|s\.\s?a\.?|sa|gie|ltd|limited|llc|inc|plc|co)\b"
ORG = FORME + r"|(?i:soci[ée]t[ée]|compagnie|company|[ée]tablissements?\b|\bets\b|\bgroupe?\b|groupement|association|fondation|coop[ée]rative|coop\b|entreprise|universit|institut|banque|bank|assurance|minist|agence|office|ong\b|corporation|holding|industrie|international|services?\b|global|trading|consult|construction|transport|import|export|mining|mines\b|energ|hotel|pharma|clinique|[ée]cole|centre\b|center\b|cabinet|bureau|maison|boutique|restaurant|boulangerie|\bshop\b|store|march[ée]|garage|salon|agro|tech|digital|t[ée]l[ée]com|media|press|radio)"
SOC = FORME + r"|(?i:soci[ée]t[ée]|compagnie|company|corporation|association|fondation|coop[ée]rative|group\b|groupe\b|ministère|université)"
propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" ,;:-")
cle = lambda s: re.sub(r"[^\w]|_", "", str(s or "")).upper()


def brut(R, b):   # texte dans l'ordre de lecture (pages en deux colonnes)
    import subprocess
    if b[:4] != b"%PDF":
        return ""
    brut.pret = getattr(brut, "pret", None) or R._pdf_texte(b) or True
    open("/tmp/o.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-enc", "UTF-8", "/tmp/o.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def fichiers(P):   # bulletins de l'OAPI
    M = {}
    for q in ("NC", "MQ", "BOPI"):
        for p in range(1, 9):
            c, e, b = P.lire("https://oapi.int/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url,date&search=" + q + f"&page={p}")
            if c != 200:
                break
            j = json.loads(b); M.update({d["source_url"]: d["date"][:10] for d in j})
            if len(j) < 100:
                break
    V = {}
    for u in sorted(M):   # un même bulletin est parfois déposé deux fois
        m = re.search(r"(?i)(\d+)[ _-]*(NC|MQ)[ _-]*(20\d\d)", u.rsplit("/", 1)[1])
        if m:
            V[(m.group(2).upper(), m.group(3), int(m.group(1)))] = u
    return V


def noms(t, pays):   # demandes et enregistrements de noms commerciaux
    L = []; D = list(re.finditer(r"D[ée]p\.\s*le\s*(\d\d/\d\d/\d{4})\s*sous\s*le\s*n\s*[°ºo]\s*(\d{8,12})\s*par\b", t))
    for i, m in enumerate(D):
        s = t[m.end():D[i + 1].start() if i + 1 < len(D) else m.end() + 1500]; f = re.search(r"\(\s*([A-Z]{2})\s*\)", s[:600])
        if not f or f.group(1) != pays:
            continue
        av = t[D[i - 1].end() if i else max(0, m.start() - 400):m.start()].rstrip("\n").split("\n")[-4:]; q = []
        for l in reversed(av):
            l = l.strip()
            if not l or re.search(r"(?i)enregistrement\s*:|^BOPI|noms commerciaux|^\d{1,3}$|activit[ée]s\s*:|\([A-Z]{2}\)$", l) or (q and re.search(r"[.;,]$", l)):
                break
            q.insert(0, l)
        nom = propre(" ".join(q)); nom = "" if re.search(r";|\.\)|^[a-zà-ÿ]|^\d+\s|F\d{6}", nom) or len(nom) > 90 else nom; ti = propre(s[:f.start()]); tit = propre(re.split(r"(?i)\s(?:directeur|directrice|g[ée]rante?|repr[ée]sent[ée]|pdg)\b", ti.split(",")[0])[0]); adr = propre(",".join(ti.split(",")[1:])); ville = propre(re.sub(r"\d+|(?i:b\.?\s?p\.?)", "", adr.split(",")[-1]))
        g = re.search(r"(?s)Genre\s*d.activit[ée]s\s*:\s*(.*)", s); act = ""
        if g:
            for l in g.group(1).split("\n"):   # la fin de l'activité est un point en fin de ligne
                act += " " + l
                if re.search(r"\.$", l.strip()):
                    break
            act = propre(re.sub(r"(?i)N\s*[°º]\s*d.enregistrement.*", "", act)); act = re.split(r"\s\d{1,3}\s(?:BOPI|DEMANDES|ENREG|NOMS)|BOPI \d", act)[0][:400]
        L.append((m.group(2), m.group(1), nom, tit, adr, ville, act))
    return L


def oapi(R, P, pays, villes, dit=print):
    V = fichiers(P); E = {}; n = collections.Counter(); echecs = 0
    for (k, a, i), u in sorted(V.items(), key=lambda x: (x[0][1], x[0][2])):
        if k != "NC":
            continue
        try:
            t = brut(R, P.lire(u, timeout=300)[2])
        except R.Refus:
            raise
        except Exception as x:
            echecs += 1; continue
        n["bulletins"] += 1; n["depots"] += len(re.findall(r"D[ée]p\.\s*le", t))
        for no, d, nom, tit, adr, ville, act in noms(t, pays):
            o = E.setdefault(no, {"d": d, "nom": nom, "tit": tit, "adr": adr, "ville": ville, "act": act})
            for c, v in (("nom", nom), ("act", act)):   # le second passage (enregistrement) complète la demande
                if not o[c]:
                    o[c] = v
    dit(f"[{pays.lower()}] OAPI : {n['bulletins']} bulletins, {n['depots']} dépôts, {len(E)} pour ce pays, {echecs} bulletins illisibles", flush=True)
    L = []
    for no, o in E.items():
        soc = bool(re.search(ORG, o["tit"])); meme = bool(cle(o["tit"])) and cle(o["tit"]) == cle(o["nom"])
        nom = o["tit"] if (soc or meme) else o["nom"]
        if len(cle(nom)) < 2:
            continue
        f = re.search(r"(?i)\b(s\.?a\.?r\.?l\.?\s?u?|s\.?u\.?r\.?l|s\.?u\.?a\.?r\.?l|s\.?a\.?s\.?u?|s\.a|sa|gie)\b\.?", nom); ff = cle(f.group(1)) if f else None
        ets = bool(re.match(r"(?i)(ets|[ée]tablissements?)\b", nom))
        vi = next((v for v in villes if cle(v) in cle(o["adr"])), None)
        L.append({"numero": "OAPI-" + no, "nom": nom, "forme_brute": {"SURL": "SARL", "SUARL": "SARL"}.get(ff, ff) or ("Établissement" if ets else None), "ville": vi, "activite_brute": o["act"] or None, "individuelle": False if (ff or re.search(SOC, nom)) else (None if (meme or ets) else True),
                  "x_nom_commercial": o["nom"] if cle(o["nom"]) != cle(nom) else None, "x_adresse": o["adr"] or None, "x_depot_nom_commercial": "-".join(reversed(o["d"].split("/")))})
    return L


VILLES = ["N'Djamena", "Moundou", "Abéché", "Sarh", "Doba", "Kélo", "Bongor", "Mongo", "Ati", "Faya"]


def marques(R, P, pays, villes):   # titulaires de marques (731), sociétés seulement
    L = {}; n = 0
    for (k, a, i), u in sorted(fichiers(P).items()):
        if k != "MQ":
            continue
        t = brut(R, P.lire(u, timeout=300)[2]); n += 1
        for m in re.finditer(r"\(731\)\s*(.{3,400}?)\(\s*" + pays + r"\s*\)", t, re.S):
            if "(7" in m.group(1) or re.search(r"\([A-Z]{2}\)", m.group(1)):
                continue
            x = propre(m.group(1)); nom = propre(x.split(",")[0]); adr = propre(",".join(x.split(",")[1:])); d = re.findall(r"\(210\)\s*(\d+)", t[max(0, m.start() - 9000):m.start()])
            if not d or not re.search(SOC, nom) or len(nom) > 150:
                continue
            L.setdefault(cle(nom), {"numero": "OAPI-M" + d[-1], "nom": nom, "ville": next((v for v in villes if cle(v) in cle(adr)), None), "individuelle": False, "x_adresse": adr or None})
    print(f"[{pays.lower()}] OAPI : {n} bulletins de marques, {len(L)} sociétés titulaires", flush=True); return list(L.values())


def ecrire(R, cc, L, note, dit=False):   # lignes nouvelles seulement : une société déjà connue garde sa ligne et ses détails
    pd = R.pd; d = pd.DataFrame(L); d["pays"] = cc; d["id"] = cc + ":" + d["numero"]; d["_k"] = d["nom"].map(cle)
    for c in ("statut", "source", "licence", "individuelle"):
        if c not in d:
            d[c] = None
    d["statut"] = d["statut"].fillna("autre"); d["source"] = d["source"].fillna(S_OAPI); d["licence"] = d["licence"].fillna(LIC); n = len(d)
    d = d[d["_k"].str.len() > 1].drop_duplicates("_k").drop_duplicates("id"); S = set(d["source"])
    B = f"_state/europe/{cc}/"; R.r2().download_file("openfirm-site", B + "entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet"); v = a[~a["source"].isin(S)]
    d = d[~d["_k"].isin(set(v["nom"].map(cle)))].drop(columns="_k"); print(f"[{cc}] {n} lignes lues, {len(d)} sociétés nouvelles, base d'avant {len(a)}", flush=True)
    if dit:
        print(d["source"].value_counts().to_dict(), d["individuelle"].value_counts(dropna=False).to_dict(), d["statut"].value_counts().to_dict(), d["nom"].iloc[::max(1, len(d) // 40)].tolist()); return
    f = R.avec_ancienne(cc, d)
    try:
        R.r2().download_file("openfirm-site", B + "details.parquet", "/tmp/dt.parquet"); x = pd.read_parquet("/tmp/dt.parquet"); x = x[~x["id"].isin(set(d["id"]))].drop_duplicates("id").set_index("id")
        for c in x.columns:
            w = f["id"].map(x[c]); f["x_" + c] = f["x_" + c].where(f["x_" + c].notna(), w) if "x_" + c in f else w
        print(f"[{cc}] détails d'avant repris : {len(x)}", flush=True)
    except Exception as e:
        print(f"[{cc}] pas de détails d'avant ({type(e).__name__})", flush=True)
    R.ecrire(cc, f, {"source": " ; ".join(f["source"].dropna().unique()), "licence": "selon la source, colonne licence", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "note": note})


def lignes(R):
    P = R.Poli(); return oapi(R, P, "TD", VILLES) + marques(R, P, "TD", VILLES)


NOTE = "partiel : fichier régional OHADA, contrats Banque mondiale, LEI, noms commerciaux et marques déposés à l'OAPI ; registre national non publié"


def sonde(R):
    ecrire(R, "td", lignes(R), NOTE, True)


def recolte(R):
    ecrire(R, "td", lignes(R), NOTE)

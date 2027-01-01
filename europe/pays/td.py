"""Tchad : noms commerciaux et marques publiés par l'OAPI (bulletin officiel de la propriété industrielle), base d'avant.
Le titulaire n'est gardé que s'il s'agit d'une société ; sinon le nom commercial seul."""
import re, io, html, json, time, urllib.parse, collections

S_OAPI = "OAPI, bulletin officiel de la propriété industrielle (noms commerciaux et marques)"
LIC = "publication officielle, licence non précisée"
FORME = r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l\.?\s?u?|s\.?u\.?r\.?l|s\.?u\.?a\.?r\.?l|s\.?a\.?s\.?u?|s\.\s?a\.?|sa|gie|ltd|limited|llc|inc|plc|co)\b"
ORG = FORME + r"|(?i:soci[ée]t[ée]|compagnie|company|[ée]tablissements?\b|\bets\b|\bgroupe?\b|groupement|association|fondation|coop[ée]rative|coop\b|entreprise|universit|institut|banque|bank|assurance|minist|agence|office|ong\b|corporation|holding|industrie|international|services?\b|global|trading|consult|construction|transport|import|export|mining|mines\b|energ|hotel|pharma|clinique|[ée]cole|centre\b|center\b|cabinet|bureau|maison|boutique|restaurant|boulangerie|\bshop\b|store|march[ée]|garage|salon|agro|tech|digital|t[ée]l[ée]com|media|press|radio)"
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
        nom = propre(" ".join(q)); ti = propre(s[:f.start()]); tit = propre(ti.split(",")[0]); adr = propre(",".join(ti.split(",")[1:])); ville = propre(re.sub(r"\d+|(?i:b\.?\s?p\.?)", "", adr.split(",")[-1]))
        g = re.search(r"(?s)Genre\s*d.activit[ée]s\s*:\s*(.*)", s); act = ""
        if g:
            for l in g.group(1).split("\n"):   # la fin de l'activité est un point en fin de ligne
                act += " " + l
                if re.search(r"\.$", l.strip()):
                    break
            act = propre(re.sub(r"(?i)N\s*[°º]\s*d.enregistrement.*", "", act))[:400]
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
        L.append({"numero": "OAPI-" + no, "nom": nom, "forme_brute": {"SURL": "SARL", "SUARL": "SARL"}.get(ff, ff) or ("Établissement" if ets else None), "ville": vi, "activite_brute": o["act"] or None, "individuelle": False if (ff or (soc and not ets)) else (None if (meme or ets) else True),
                  "x_nom_commercial": o["nom"] if cle(o["nom"]) != cle(nom) else None, "x_adresse": o["adr"] or None, "x_depot_nom_commercial": "-".join(reversed(o["d"].split("/")))})
    return L


VILLES = ["N'Djamena", "Moundou", "Abéché", "Sarh", "Doba", "Kélo", "Bongor", "Mongo", "Ati", "Faya"]


def base(R, cc, L, source):
    d = R.pd.DataFrame(L); d["pays"] = cc; d["id"] = cc + ":" + d["numero"]; d["statut"] = "autre"; d["source"] = source; d["licence"] = LIC
    d["_k"] = d["nom"].map(cle); n = len(d); d = d.sort_values("numero").drop_duplicates("_k").drop_duplicates("id").drop(columns="_k"); print(f"[{cc}] {n} lignes, {len(d)} sans doublon de nom", flush=True); return d


def sonde(R):
    P = R.Poli(); V = fichiers(P); print(len(V), collections.Counter((k, a) for k, a, i in V))
    for cc, vi in (("TD", VILLES), ("CF", ["Bangui", "Bimbo", "Berbérati"])):
        L = oapi(R, P, cc, vi); d = R.pd.DataFrame(L); print(cc, len(d), d["nom"].map(cle).nunique(), d["ville"].value_counts(dropna=False).to_dict(), d["individuelle"].value_counts(dropna=False).to_dict(), d["forme_brute"].value_counts(dropna=False).to_dict())
        for _, q in d.iloc[::max(1, len(d) // 45)].iterrows():
            print("  ", q["numero"], "|", q["nom"], "|", q["x_nom_commercial"], "|", q["ville"], "|", q["individuelle"], "|", (q["activite_brute"] or "")[:50])
    T = collections.Counter(); k = 0
    for c, u in sorted(V.items()):
        if c[0] != "MQ":
            continue
        t = brut(R, P.lire(u, timeout=300)[2]); z = collections.Counter(re.findall(r"\((TD|CF)\)", t)); T.update(z)
        if z and k < 2:
            k += 1; m = re.search(r"\((TD|CF)\)", t); print("MARQUES", c, t[max(0, m.start() - 600):m.end() + 200])
    print("marques", T)

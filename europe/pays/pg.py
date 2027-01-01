"""Papouasie-Nouvelle-Guinée : listes officielles d'entreprises (avis publics de l'IPA, Gazette, agences)."""
import re, io, subprocess


def outil():
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def texte(b, mise=True):
    open("/tmp/pg.pdf", "wb").write(b)
    return subprocess.run(["pdftotext"] + (["-layout"] if mise else []) + ["/tmp/pg.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")


BASE = "https://www.ipa.gov.pg/Documentation/PG/PublicNotices/"
FIN = re.compile(r"^(.*?)\s*(Companies)?\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\w+)\s+(\w+)\s+(\d{1,2}/\d{1,2}/\d{4})?\s*$")
NUM = re.compile(r"^\s*(\d+-\d+)\s+(.*?)\s{2,}(Companies|Overseas Companies)?\s*(\w+)\s+(\d\d-\d\d-\d{4})?\s*$")


NUM2 = re.compile(r"^\s*(\d+-\d+)?\s+(.*?)\s*\b(Overseas Companies|Companies)\s+(\w+)\s+(\d\d-\d\d-\d{4})?\s*$")
DEBUT = re.compile(r"^\s*(\d+-\d+)\s+(\S.*?)\s*$")
FIN2 = re.compile(r"^(.*?)\s*\bCompanies\s+(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d\d-\d\d)?\s+(\w+)\s+(\w+)\s+(\d{1,2}/\d{1,2}/\d{4}|\d{4}-\d\d-\d\d)?\s*$")
net = lambda v: re.sub(r"\s+", " ", v).strip()


def jour(v, lu):   # jj/mm/aaaa ; les dates fausses de la liste (1111, 2037...) sont écartées
    m = re.match(r"(\d{1,2})[/-](\d{1,2})[/-](\d{4})$", v or "")
    d = f"{m[3]}-{int(m[2]):02d}-{int(m[1]):02d}" if m and int(m[2]) < 13 else ""
    return d if "1850" < d <= lu else None


def radiees(P):
    c, e, b = P.lire(BASE + "PG.EntitiesRemovedForLateAR.PDF", timeout=900)
    if c != 200 or b[:4] != b"%PDF" or len(b) < 5e6:
        raise RuntimeError(f"liste des sociétés radiées : HTTP {c}, {len(b)} octets")
    S, avant, etr, perdues = [], "", False, 0
    for l in texte(b).replace("\f", "").split("\n"):
        if not l.strip() or "InactiveDate" in l:
            continue
        m = FIN2.match(l)
        if m:
            S.append([net(avant + " " + m[1]), "Overseas Companies" if etr or m[1].endswith("Overseas") else "Companies", m[2], m[3], m[4], m[5]]); avant, etr = "", False; continue
        if re.search(r"(^|\s)Overseas\s*$", l):
            etr = True; l = re.sub(r"Overseas\s*$", "", l)
        if l.strip():
            perdues += bool(avant); avant = net(avant + " " + l)
    print("radiées :", len(S), "lignes ; noms sur trois lignes ou plus :", perdues, "; reste non rattaché :", bool(avant), "; modifié le", e.get("Last-Modified"), flush=True)
    return S


def a_radier(P):
    c, e, b = P.lire(BASE + "EntitiesToBeStruckOff.pdf")
    if c != 200 or b[:4] != b"%PDF":
        raise RuntimeError(f"liste des sociétés à radier : HTTP {c}, {len(b)} octets")
    S, att = [], None
    for l in texte(b).replace("\f", "").split("\n"):
        m = NUM2.match(l)
        if m and (m[1] or att):
            n, nom = (m[1], m[2]) if m[1] else (att[0], att[1] + " " + m[2]); S.append([n, net(nom), m[3], m[4]]); att = None; continue
        q = DEBUT.match(l); att = (q[1], q[2]) if q else att
    print("à radier :", len(S), "; numéros", len({x[0] for x in S}), flush=True)
    return S


def recolte(R):
    import hashlib, time
    outil(); P = R.Poli(); pd = R.pd; lu = time.strftime("%Y-%m-%d"); cle = lambda v: re.sub(r"\W", "", v.upper())
    d = pd.DataFrame(radiees(P), columns=["nom", "forme_brute", "fin", "motif", "etat", "debut"]); q = pd.DataFrame(a_radier(P), columns=["num", "nom", "forme_brute", "etat"]).drop_duplicates("num")
    if len(d) < 50000:
        raise RuntimeError("liste des sociétés radiées incomplète")
    d["statut"] = "radie"; d["date_debut"] = d["debut"].map(lambda v: jour(v, lu)); d["date_fin"] = d["fin"].map(lambda v: jour(v, lu)); d = d.drop_duplicates(["nom", "debut"])
    d["numero"] = ["R-" + hashlib.sha1(f"{cle(n)}|{b}".encode()).hexdigest()[:12] for n, b in zip(d["nom"], d["debut"])]; d = d.drop_duplicates("numero")
    k, h = d["nom"].map(cle), q["nom"].map(cle); un = q[~h.duplicated(keep=False)]; d["numero_registre"] = k.map(dict(zip(un["nom"].map(cle), un["num"]))).where(~k.duplicated(keep=False))
    o = q[~h.isin(set(k))].copy(); o["numero"] = o["numero_registre"] = o["num"]; o["statut"] = "autre"; o["motif"] = "AnnualReturnLate (avis avant radiation)"
    d["source"] = "Investment Promotion Authority (PNG), liste des sociétés radiées"; o["source"] = "Investment Promotion Authority (PNG), liste des sociétés à radier"
    print("numéros du registre retrouvés :", int(d["numero_registre"].notna().sum()), "; à radier absentes des radiées :", len(o), "; fin sans date", int(d["date_fin"].isna().sum()), "; début sans date", int(d["date_debut"].isna().sum()), flush=True)
    d = pd.concat([d, o], ignore_index=True); d["pays"] = "pg"; d["id"] = "pg:" + d["numero"]; d["individuelle"] = False; d["licence"] = "licence non précisée (avis public officiel)"
    d = d.rename(columns={"motif": "x_motif", "etat": "x_etat"}); d = d[[c for c in d.columns if c in R.COLS or c.startswith("x_")]]
    print("formes", d["forme_brute"].value_counts().to_dict(), "; noms vides", int(d["nom"].eq("").sum()), "; longueur max", int(d["nom"].str.len().max()), flush=True)
    n = len(d); d = R.avec_ancienne("pg", d); print("gardées de la base d'avant", len(d) - n, flush=True)
    R.ecrire("pg", d, {"source": "Investment Promotion Authority (PNG), avis publics", "licence": "licence non précisée (avis public officiel)", "lu_le": lu, "registre": False, "partiel": True,
                       "note": "sociétés radiées depuis décembre 2023 (liste officielle de 2026) et sociétés à radier ; les sociétés en activité sont derrière un captcha"})


def sonde(R):
    outil(); P = R.Poli()
    for u in ["https://eiti.org/sites/default/files/Final%20PNGEITI%20FY2024%20Report_compressed.pdf", "https://sia.gov.pg/", "https://customs.gov.pg/trade/brokers/list", "https://mra.gov.pg/regulatory/map-portal-registration/", "https://portal.mra.gov.pg/Map/", "https://morph.io/andylolz/papua_new_guinea_ipa"]:
        try:
            c, e, b = P.lire(u, timeout=300)
        except R.Refus as x:
            print("REFUS", u, x); continue
        except Exception as x:
            print("ERREUR", u, type(x).__name__, x); continue
        print("==", u, c, e.get("Content-Type"), len(b))
        if b[:4] == b"%PDF":
            pg = texte(b).split("\f"); print(len(pg), "pages"); n = [(i, len(re.findall(r"(?i)\b(?:limited|ltd)\b", p))) for i, p in enumerate(pg)]; g = [x for x in n if x[1] > 12]; print(g)
            for i, _ in sorted(g, key=lambda x: -x[1])[:3]:
                print("-- page", i); print("\n".join(l for l in pg[i].split("\n") if l.strip())[:1300])
        else:
            x = b.decode("utf8", "replace"); print(re.findall(r"(?i)<th[^>]*>(.*?)</th>", x)[:20], x.count("<tr")); print([h for h in re.findall(r"""(?:href|src)=["']([^"']+)""", x) if re.search(r"(?i)compan|map|arcgis|cadast|landfolio|licen|data", h)][:40])

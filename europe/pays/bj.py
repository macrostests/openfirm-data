"""Bénin : noms commerciaux publiés par l'OAPI (BOPI NC, déposants au Bénin) et attributions du portail des marchés publics. Le registre (monentreprise.bj) reste fermé."""
import json, re, time, unicodedata, urllib.parse

OAPI, MP = "OAPI, Bulletin officiel de la propriété industrielle (noms commerciaux)", "Portail des marchés publics du Bénin (attributions)"
MOT = r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l|s\.?u\.?a\.?r\.?l|suarl|s\.?a\.?s?\.?u?|g\.?i\.?e|sci|snc|gmbh|ltd|limited|inc|llc|corp|soci[ée]t[ée]s?|soc|ste|sté|ets?|[ée]ts|[ée]tablissements?|entreprises?|group|groupe|groupement|cabinet|bureau|agence|compagnie|company|cie|consult\w*|services?|b[ée]nin\w*|africa\w*|africain\w*|afrique|afric|international\w*|btp|construct\w*|technolog\w*|tech|solutions?|industr\w*|trading|global|general\w*|général\w*|assurances?|banque|bank|association|ong|fondation|[ée]glise|minist[èe]re|[ée]cole|institut\w*|universit[ée]\w*|facult[ée]|centre|center|coop[ée]rati\w*|f[ée]d[ée]ration|union|mutuelle|clinique|pharmacie|laboratoire\w*|h[ôo]tel|restaurant|imprimerie|librairie|boulangerie|garage|ferme|energ\w*|[ée]nergie\w*|agro\w*|distribution|transport\w*|logisti\w*|import\w*|export\w*|media|digital|design|studio|academy|acad[ée]mie|multi\w*|holding|invest\w*|immobili\w*|engineering|ing[ée]nierie|g[ée]nie|travaux|[ée]quipements?|securit[ey]|s[ée]curit[ée]|food|fils|fr[èe]res)\b"


def cle(s):
    s = unicodedata.normalize("NFD", s or "").encode("ascii", "ignore").decode().upper()
    return re.sub(r"[^A-Z0-9]", "", re.sub(r"\b(S\.?A\.?R\.?L\.?U?|S\.?U\.?A\.?R\.?L|S\.?A\.?S?U?)\.?$", "", s.strip()))


def net(s):
    return re.sub(r"\s+", " ", re.sub(r"<<|>>|[«»“”\"*]|\(?\b\d{9,}\b\)?|''", " ", s or "")).strip(" \"'«»“”,;:-")


def lignes(t):   # une entrée : titre (nom commercial), « Dép. le … sous le n° … par déposant, adresse (pays) », lieu et genre d'activités
    R = []; avant = 0
    for m in re.finditer(r"Dép\.?\s+le\s+(\d\d/\d\d/\d{4})\s+sous\s+le\s+n°\s*(\d{8,12})\s+par\s+(.{3,500}?)Lieu\s+d['’]activités\s*:\s*(.{0,80}?)\s*Genre\s+d['’]activités\s*:\s*(.{0,600}?)(?=N°\s+d.enregistrement|\n\s*\n|Dép\.?\s+le|$)", t, re.S):
        x = net(m.group(3))
        if re.search(r"\(\s*BJ\s*\)|\bb[ée]nin\)?\s*$", x, re.I) or re.fullmatch(r"(?i)(r[ée]publique du )?b[ée]nin.?", net(m.group(4))) and not re.search(r"\(\s*[A-Z]{2}\s*\)", x):
            d = t[max(avant, m.start() - 260):m.start()]; d = re.split(r"N°\s+d.enregistrement\s*:?\s*\d+|BOPI\s+\d+\s*NC/\d{4}|NOMS COMMERCIAUX|(?<=[.;])\s*\n", d)[-1]; d = re.split(r"\n\s*\n", d.strip())[-1]
            R.append((m.group(2), m.group(1), net(d), x, net(re.sub(r"(?s)(.*[.])[^.]*$", r"\1", m.group(5)))))
        avant = m.end()
    return R


def texte_page(b):
    import html as H
    x = b.decode("utf-8", "replace"); i = x.find("<body"); x = re.sub(r"(?s)<(script|style|nav|title)\b.*?</\1>", " ", x[max(i, 0):])
    return H.unescape(re.sub(r"[ \t]+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br[^>]*>|</(?:p|div|h\d|li)>", "\n", x))))


def oapi(P, R, essai=False):
    import subprocess
    T = []; vus = set()
    for a in ("2025", "2026", "2027"):
        c, e, b = P.lire(f"https://oapi.int/wp-json/wp/v2/media?per_page=100&_fields=source_url,mime_type&search=NC{a}")
        vus |= {z["source_url"] for z in json.loads(b) if re.search(r"/(?:BOPI_)?\d\dNC20\d\d[^/]*\.pdf$", z["source_url"])}
    U = sorted(vus); print("BOPI en PDF :", len(U))
    for u in U[-1:] if essai else U:
        c, e, b = P.lire(u, timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            print("  sans PDF", c, u[-20:]); continue
        open("/tmp/oapi.pdf", "wb").write(b); R._pdf_texte(b)   # installe pdftotext au besoin
        t = subprocess.run(["pdftotext", "/tmp/oapi.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace"); L = lignes(t); T += [(*l, u) for l in L]; print("  ", u[-16:], len(re.findall(r"sous\s+le\s+n°", t)), "noms,", len(L), "au Bénin")
    B = "http://siege.oapi.int/oapibopi/"; c, e, b = P.lire(B); N = list(dict.fromkeys(re.findall(r'href="(publication/nc/[^"]+)"', b.decode("utf-8", "replace")))); print("BOPI en pages :", len(N))
    for l in N[8:9] if essai else N:
        u = B + l.strip("/") + "/"; c, e, b = P.lire(u); s = b.decode("utf-8", "replace"); n = max([int(q) for q in re.findall(r'href="\./(\d+)/"', s)] + [0]); t = ""
        c, e, b = P.lire(u + f"{min(n, 2)}/") if n else (0, 0, b""); n = max([n] + [int(q) for q in re.findall(r'href="\.\./(\d+)/"', b.decode("utf-8", "replace"))]); k = 0
        for i in range(40 if essai else 2, 60 if essai else n + 1):
            c, e, b = P.lire(u + f"{i}/")
            if c == 200: k += 1; t += texte_page(b) + "\n"
        t = re.sub(r"Table of Contents|Bulletin Officiel de la Propri[ée]t[ée] Industrielle \(BOPI\) des Noms commerciaux|BOPI\s+\d+\s*NC/\d{4}\s+(?:DEMANDES DES )?NOMS COMMERCIAUX(?:\s+\d{1,3}\b)?", "\n", t)
        t = re.sub(r"Made with FlippingBook\s+\S+\s+\S+==|(?m:^[ \t]*\d{1,3}[ \t]*$)", "\n", t); t = re.sub(r"(?<=[a-zéèç)][.])[ \t]+(?=[A-ZÉÈ0-9«\"][^.]{2,90}Dép)", "\n\n", t)
        L = lignes(t); T += [(*q, u) for q in L]; print("  ", l, k, "pages sur", n, ";", len(re.findall(r"sous\s+le\s+n°", t)), "noms,", len(L), "au Bénin", flush=True)
        if essai: print(repr(t[2500:5500])); print([(q[0], q[2]) for q in L if re.search(MOT, q[3].split(',')[0])][:25])
    return T


def marches(P):
    L = []
    for t in ("provisoire", "definitive"):
        p = 0
        while True:
            c, e, b = P.lire(f"https://api.marches-publics.bj/v2/api/portail/avisattributions?page={p}&size=100&search=&type={t}&startedAt=1230768000000&endedAt={int(time.time() * 1000)}")
            j = json.loads(b); L += [(z.get("attriRaisonsocial"), z.get("attriDatepub")) for z in j["content"]]; p += 1
            if j["last"] or p > 200:
                break
        print("attributions", t, j["totalElements"])
    return L


def tout(P, R, essai=False):
    S = {}
    for n, d, titre, x, act, u in oapi(P, R, essai):
        q = net(re.split(r",", x)[0]); org = bool(re.search(MOT, q)) or cle(q) == cle(titre)
        if not org and (not titre or len(titre) > 120 or set(cle(w) for w in titre.split()) <= set(cle(w) for w in q.split())):
            continue   # le nom commercial n'est que le nom d'une personne : écarté
        nom = q if org else titre; v = re.search(r"([A-ZÉÈÀÔÎÇa-zéèàôîç' -]{3,40})\s*\(\s*BJ\s*\)", x); v = net(re.sub(r"(?i)\bB\.?P\.?\b.*", "", v.group(1))) if v else None
        S.setdefault(cle(nom), dict(numero="NC-" + n, nom=nom, ville=v.title() if v else None, activite_brute=act[:300] or None, source=OAPI, licence="licence non précisée (« All rights reserved by OAPI »)", individuelle=not org, x_nom_commercial=titre if org and titre and len(titre) < 120 and cle(titre) != cle(nom) else None, x_date_depot_nom="-".join(d.split("/")[::-1])))
    for nom, d in marches(P):
        nom = net(nom)
        if not 2 < len(nom) < 90 or not re.search(MOT, nom) or re.search(r"(?i)infructueu|sans suite|n[ée]ant|\blots?\b|attribu", nom):
            continue
        import hashlib
        S.setdefault(cle(nom), dict(numero="MP-" + hashlib.sha1(cle(nom).encode()).hexdigest()[:12], nom=nom, ville=None, source=MP, licence="licence non précisée", individuelle=False))
    S.pop("", None); d = R.pd.DataFrame(list(S.values()))
    d["pays"] = "bj"; d["id"] = "bj:" + d["numero"]; d["statut"] = "autre"
    for c in ("date_debut", "date_fin", "code_postal"): d[c] = None
    f = d["nom"].str.extract(r"(?i)\b(S\.?A\.?R\.?L\.?U?|S\.?A\.?S\.?U?|S\.?A|G\.?I\.?E|S\.?C\.?I|ONG)\.?\s*$")[0]; d["forme_brute"] = f.str.replace(".", "", regex=False).str.upper().replace({"SARL": "SARL", "SARLU": "SARL unipersonnelle"})
    d = d.drop_duplicates("id"); print(len(d), "sociétés ;", d["source"].value_counts().to_dict(), d["individuelle"].value_counts(dropna=False).to_dict(), "villes", int(d["ville"].notna().sum()))
    return d


def recolte(R):
    d = tout(R.Poli(), R)
    if (d["source"] == OAPI).sum() < 60:
        raise RuntimeError("bj : lecture de l'OAPI trop courte, rien n'est écrit")
    R.ecrire("bj", R.avec_ancienne("bj", d), {"source": "OAPI (bulletins des noms commerciaux), portail des marchés publics du Bénin et sources ouvertes déjà lues", "licence": "licence non précisée (pied de page de l'OAPI : « All rights reserved by OAPI ») ; Banque mondiale : CC BY 4.0", "lu_le": "2027-01-01", "partiel": True,
                            "note": "PARTIEL : déposants de noms commerciaux établis au Bénin (bulletins 2021 à 2026), attributaires de marchés publics. Ce n'est pas le registre. Statut actuel non fourni."})

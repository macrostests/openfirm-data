"""Kenya : le registre des sociétés (BRS) est derrière un compte. Base PARTIELLE tirée de listes officielles publiées :
 - Kenya Rural Roads Authority : entreprises inscrites ou présélectionnées, région par région (numéro national de fournisseur) ;
 - fournisseurs de l'État inscrits, mars 2019, avec numéro au registre et date d'immatriculation (openAFRICA, CC BY) ;
 - Kenya Medical Practitioners and Dentists Council : établissements de santé privés ; comté de Kisumu : fournisseurs ;
 - Communications Authority, Kenya Revenue Authority (agents en douane, opérateurs agréés), SASRA (coopératives de crédit), entreprises de forage et de travaux d'eau.
Ni dirigeant, ni téléphone, ni adresse électronique."""
import hashlib, io, re, json, subprocess, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, m=6000000, t=90, muet=False, **h):
    if not R.permis(u):
        print(f"[ke] {u} : robots.txt interdit", flush=True); return None, ""
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **h}), timeout=t) as r:
            b = r.read(m); muet or print(f"[ke] {u} : {r.status} {r.headers.get('Content-Type')} {len(b)} o ; {r.geturl() if r.geturl() != u else ''}", flush=True)
            return b, r.headers.get("Content-Type") or ""
    except urllib.error.HTTPError as e:
        print(f"[ke] {u} : HTTP {e.code} {e.headers.get('server')} {e.headers.get('cf-mitigated')}", flush=True)
    except Exception as e:
        print(f"[ke] {u} : {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, ""


def masque(t):
    return re.sub(r"[a-z]", "x", re.sub(r"[A-Z]", "X", re.sub(r"\d", "9", t)))


def pdf(b, nom):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt; pdftotext /tmp/g.pdf /tmp/h.txt", shell=True)
    t = open("/tmp/g.txt", encoding="utf8", errors="replace").read(); h = open("/tmp/h.txt", encoding="utf8", errors="replace").read()
    print(f"   {nom} : texte {len(t)} ; Companies Act {len(re.findall('COMPANIES ACT', t))} ; dissol {len(re.findall('(?i)dissol', t))} ; struck {len(re.findall('(?i)struck off', t))}", flush=True)
    return t, h


METIER = re.compile(r"(?i)\b(?:works?|builders?|building|roads?|civils?|hardware|general|logistics|kenya|e\.?a|east|africa|merchants?|dealers?|designs?|designers?|developers?|development|propert\w+|estates?|farms?|farmers|tours?|travels?|safaris?|garage|autos?|automobiles?|spares?|electric\w*|plumb\w+|media|communications?|telecom\w*|networks?|print\w+|graphics?|cater\w+|clean\w+|security|guards?|energy|power|solar|water|drill\w+|survey\w*|architects?|partners?|partnership|advocates|self help|youths?|women|sons|bro(?:ther)?s|global|links?|world|worldwide|cent(?:re|er)|shop|mart|supermarkets?|outlets?|co|ent|est|corporate|products?|machiner\w+|equipments?|infra\w*|homes?|quarr\w+|mining|minerals?|steel|metals?|timber|furniture|textiles?|fashions?|foods?|bakery|dairy|butchery|restaurant|cafe|resort|lodge|medical|health\w*|dispensary|nursing|dental|optic\w*|imaging|diagnostic\w*|maternity|care|chemists?|school|college|academy|institute|society|sacco|co-?op\w*|ltd\.?|limitted|limted|limi?t?|tech|technical\w*|computers?|softwares?|data|digital|online|express|courier|freight\w*|forward\w*|clearing|cargo|shipping|haul\w+|movers?|ways?|management|marketing|advert\w*|events?|creations?|concepts?|innovations?|projects?|maintenance|landscap\w+|gardens?|greens?|agro\w*|agri\w*|vet\w*|feeds?|seeds?|chemicals?|paints?|glass|tiles|plant|hire|rentals?|leasing|finance|capital|credit|microfinance|books?|bookshop|stationer\w*|office|electronics?|gas|oil|petrol\w*|petro|fuels?|station|tyres?|assoc\w*|firm|agencies|crafts?|art|studio|sound|entertainment|sports?|wholesalers?|retailers?|distribut\w+|manufactur\w+|fabricat\w+|weld\w+|metal|joinery|carpentry|interiors?|exteriors?|roofing|paving|asphalt|earthmov\w+|mechanical|commercial|industr\w*|prime|elite|super|royal|star|united|universal|national|continental)(?=\W|$)|&")
TITRE = re.compile(r"(?i)kenya rural roads|procurement category|vendor n|list of|registered (?:supplier|contractor)|supplier lists?|page \d|s/no|category|county government|^kra\b|iso 9001|region$")
cle = lambda n: re.sub(r"\W+", " ", re.sub(r"(?i)\blimited\b", "LTD", n).upper()).strip()
propre = lambda n: re.sub(r"\s+", " ", n).strip(" .,-_;:|")
interne = lambda n, v="": "LISTE-" + hashlib.sha1((cle(n) + "|" + v.upper()).encode()).hexdigest()[:12]


def nettoie(n):
    """Retire l'adresse postale, le téléphone et les en-têtes collés au nom ; rend une chaîne vide si ce n'est pas un nom."""
    n = n.replace("\\'", "'").replace("\\", " ")
    n = re.sub(r"(?i)\bP\s?[.,]?\s?O?\s?[.,]?\s*BOX\b[\s.:]*[\d,-]*\s*-?\s*(?=(?:ltd|limited|co|company)\b)", " ", n)
    n = re.sub(r"(?i)[\s,]*\b(?:P\s?[.,]?\s?O?\s?[.,]?\s*)?BOX\b.*$", "", n); n = re.sub(r"(?i)[\s,]+P\s?\.\s?O\.?\s*$", "", n)
    n = re.sub(r"(?i)(\b(?:ltd|limited)\b\.?)\s+\d{4,6}\b.*$", r"\1", n); n = propre(re.sub(r"[\s,/(-]*\+?\d[\d /-]{6,}\)?$", "", n))
    n = re.sub(r"(?i)[\s-]+(?:non[\s-]*wdt|bosa|dt|wdt)[\s-]*(?:sacco|based|\w{5})?$", "", n) if re.search(r"(?i)sacco|society", n) else n
    if "@" in n or re.search(r"\d{4}\s?-\s?\d{4}|\d{7}", n) or re.match(r"(?i)(?:limited|ltd|company|co)\b", n) or re.match(r"[A-Z]{2,5}/[A-Z]{2,5}/", n):
        return ""
    return n


def segments(l):
    return [(m.start(), m.group(0)) for m in re.finditer(r"\S+(?: \S+)*", l)]


def lit_kerra(t):
    """Une ligne par entreprise et par catégorie : type, numéro de fournisseur, nom, adresse, région, dates. Noms et adresses peuvent continuer sur les lignes suivantes."""
    R, c = [], None
    for l in t.replace("\f", "\n\f").splitlines():
        if l.startswith("\f"):
            c = None; l = l[1:]
        m = re.search(r"\b((?:RFR|VEND)\d{2,8})\b", l)
        if m:
            g = segments(l[m.end():]); g = [(a + m.end(), x) for a, x in g]
            if not g:
                c = None; continue
            d = re.findall(r"\b(\d{2})/(\d{2})/(\d{2,4})\b", l); y = [f"{('20' + a)[-4:]}-{b}-{j}" for j, b, a in d]
            ty = segments(l[:m.start()]); w = [x for a, x in g[1:] if not re.fullmatch(r"[\d/ ]{8,}", x)]
            c = {"num": m.group(1), "nom": g[0][1], "adr": w[0] if w else "", "type": ty[-1][1].split()[-1] if ty else "", "fin": y[-1] if y else None, "n0": g[0][0], "a0": g[1][0] if len(g) > 1 else g[0][0] + 45, "nl": 0, "region": w[-1] if len(w) > 1 else ""}
            c["a1"] = g[2][0] if len(g) > 2 else 999
            if "BOX" not in c["adr"].upper() and not re.search(r"\d", c["adr"]):
                c["adr"] = ""
            R.append(c); continue
        if c is None or not l.strip():
            continue
        c["nl"] += 1
        if c["nl"] > 5 or TITRE.search(l.strip()):
            c = None; continue
        for a, x in segments(l):
            if c["n0"] - 2 <= a < c["a0"] - 2 and len(x) < 45 and not re.match(r"\d{5}\b", x):
                c["nom"] += " " + x
            elif c["n0"] <= a < c["a1"] - 1 and len(x) < 40:
                c["adr"] += " " + x
    return R


def lit_numerotee(t):
    """Listes « 1. NOM   suite des colonnes » ; le nom peut continuer sur la ligne d'après."""
    R, c = [], None
    for l in t.replace("\f", "\n\f").splitlines():
        if l.startswith("\f"):
            c = None; l = l[1:]
        m = re.match(r"\s*(\d{1,5})[.)]?\s+(?=\S)", l)
        if m and re.search(r"[A-Za-z]{2}", l[m.end():]) and "...." not in l:
            g = segments(l[m.end():]); x = g[0][1]; p = re.split(r"(?i)[ ,]+P\s?\.?\s?O\s?\.?\s*,?BOX\b", x, maxsplit=1)
            c = {"nom": p[0], "reste": ([p[1]] if len(p) > 1 else []) + [y for _, y in g[1:]], "n0": m.end(), "nl": 0, "coupe": len(p) > 1}; R.append(c); continue
        if c is None or not l.strip():
            continue
        c["nl"] += 1; g = segments(l)
        if c["nl"] > 1 or TITRE.search(l.strip()) or c["coupe"] or re.search(r"(?i)\b(?:ltd|limited|enterprises?|agencies)\W*$", c["nom"]) or abs(g[0][0] - c["n0"]) > 3 or len(g[0][1]) > 40 or "...." in l or re.search(r"(?i)P\s?\.?\s?O\s?\.?\s*BOX", g[0][1]):
            c = None; continue
        c["nom"] += " " + g[0][1]
    return R


def lieu(a):
    m = re.search(r"\b(\d{5})\b[\s,.-]*([A-Za-z][A-Za-z' ]{2,30})?", a or "")
    return (m.group(1), propre(m.group(2) or "").upper() or None) if m else (None, None)


def fichiers_kerra(R):
    n = {}
    for q in ("Report", "registered", "prequalified", "suppliers", "supplies"):
        for p in range(1, 8):
            b, _ = lire(R, f"https://kerra.go.ke/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,date&search={q}")
            j = json.loads(b) if b else []
            n.update({x["source_url"]: x["date"] for x in j if x["source_url"].lower().endswith(".pdf") and re.search(r"(?i)report7013|regist|preq|supplie", x["source_url"].split("/")[-1])})
            if len(j) < 90:
                break
    G = {}
    for u, d in sorted(n.items(), key=lambda x: x[1], reverse=True):
        G.setdefault(re.sub(r"(?i)report|register\w*|contrac\w*|suppl\w*|preq\w*|region|list|version|compressed|cont|supp?|preq|reg|and|for|of|[\W\d_]+|\bpdf$", "", u.split("/")[-1].lower())[:6], []).append(u)
    F = [u for v in G.values() for u in dict.fromkeys(v[:1] + v[-2:])]
    print(f"[ke] KeRRA : {len(n)} fichiers, {len(G)} régions ou libellés, {len(F)} fichiers à lire", flush=True)
    return F


COMTES = "Baringo Bomet Bungoma Busia Marakwet Embu Garissa Homa Isiolo Kajiado Kakamega Kericho Kiambu Kilifi Kirinyaga Kisii Kisumu Kitui Kwale Laikipia Lamu Machakos Makueni Mandera Marsabit Meru Migori Mombasa Muranga Nairobi Nakuru Nandi Narok Nyamira Nyandarua Nyeri Samburu Siaya Taita Tana Tharaka Nzoia Turkana Uasin Vihiga Wajir Pokot".split()


def pharmacies(R, ajoute, LP):
    """Pharmacy and Poisons Board : registre public des établissements (page LicenseStatus). La liste sans recherche s'arrête à environ 240 lignes : on cherche comté par comté."""
    for f in ("retail", "wholesale", "manufacturer"):
        vus = set(); total = 0
        for q in [""] + (COMTES if f != "manufacturer" else []):
            for i in range(0, 1000, 100):
                b, _ = lire(R, f"https://practice.pharmacyboardkenya.org/ajax/public?fetch=facilities&ftype={f}&draw=1&start={i}&length=100&search%5Bvalue%5D={q}&search%5Bregex%5D=false", muet=True)
                try:
                    j = json.loads(b)
                except Exception:
                    print("   PPB : réponse illisible, arrêt", flush=True); return
                D = j.get("data") or []; total = max(total, int(j.get("recordsTotal") or 0))
                for r in D:
                    v = [propre(re.sub("<[^>]+>", " ", str(x or ""))) for x in r]
                    if v[0] in vus:
                        continue
                    vus.add(v[0]); m = re.match(r"(.*?)\s*\(([A-Za-z' /-]{3,25})\)?$", v[0]); n, c = (m.group(1), m.group(2)) if m else (v[0], ""); n = re.sub(r"\s*\d{5,}.*$", "", n)
                    ajoute("Pharmacy and Poisons Board, établissements pharmaceutiques", LP, n, interne(n, c), activite_brute="Pharmacy (" + f + ")", x_region=c.upper() or None, x_situation_licence=next((x.split(":")[-1].replace("&nbsp;", "").replace("&nbsp", "").strip() for x in v if "tatus" in x), None))
                if len(D) < 100:
                    break
        print(f"[ke] PPB {f} : {len(vus)} lus, total annoncé {total}", flush=True)


def lignes(R, limite=None):
    P = R.pd; L = []; S = lambda n: bool(R.SOCIETE.search(n) or METIER.search(n))
    def ajoute(source, licence, nom, numero=None, **k):
        nom = nettoie(nom)
        if len(nom) < 3 or not re.search(r"[^\W\d_]{2}", nom):
            return
        L.append({"numero": numero or interne(nom), "nom": nom, "source": source, "licence": licence, **k})
    # 1. fournisseurs de l'État 2019 (numéro au registre)
    b, _ = lire(R, "https://open.africa/dataset/c73fc0c9-2deb-42d9-92ed-65928c683ac7/resource/882cbae3-6547-4039-9f83-4970a4224d58/download/ke_registered_suppliers-03-2019.csv", 60000000)
    d = P.read_csv(io.BytesIO(b), dtype=str, encoding_errors="replace"); print("[ke] types", d["Business Type"].value_counts().to_dict(), "numéros", d["Business No."].map(lambda x: masque(str(x))[:18]).value_counts().head(12).to_dict(), flush=True)
    for r in d.to_dict("records"):
        n, t = str(r["Business No."]).strip(), str(r["Business Type"] or "")
        ajoute("Public Procurement Information Portal, fournisseurs inscrits, mars 2019 (openAFRICA)", "Creative Commons Attribution", str(r["Name"]), n if re.search(r"\d{3}", n) else None, numero_registre=n, forme_brute="Business name" if n.upper().startswith("BN") else "Limited liability partnership" if n.upper().startswith("LLP") else "Company" if re.match(r"(?i)(PVT|CPR|C\.|CPF|PRV|PLC)", n) else None, date_debut=r["Reg. Date"] if re.fullmatch(r"(?:19|20)\d\d-\d\d-\d\d", str(r["Reg. Date"])) else None, x_region=r["County"], individuelle=n.upper().startswith("BN"))
    # 2. eau et forages 2018
    A = "https://open.africa/dataset/e49facbd-cd90-4997-805d-47a7be2b65a6/resource/"
    for u, act in (("6f53da3e-d89a-419b-8a0a-fdd03356ade4/download/borehole_drilling_contractors_2018.csv", "Borehole drilling contractor"), ("dd76cee5-7bd8-4899-a985-74409a717000/download/licenced_dam_contractors_2018.csv", "Dam construction contractor"), ("08aa2285-c208-4f72-b286-688caed10594/download/water_supply_sewerage_irigation_contractors_2018.csv", "Water supply, sewerage and irrigation contractor")):
        b, _ = lire(R, A + u)
        if b:
            d = P.read_csv(io.BytesIO(b), dtype=str, encoding_errors="replace"); a = next(c for c in d.columns if c.startswith("Postal"))
            for r in d.to_dict("records"):
                if S(str(r["Name"])):
                    p = lieu(str(r[a])); ajoute("Ministry of Water, entreprises autorisées, 2018 (openAFRICA)", "Creative Commons Attribution", str(r["Name"]), activite_brute=act, code_postal=p[0], ville=p[1], x_adresse="P.O. Box " + str(r[a]) if isinstance(r[a], str) else None)
    LP = "licence non précisée (liste officielle publiée)"
    # 3. établissements de santé privés
    for u in ("getLicensedPrivateHealthFacilities", "getLicensedFaithBasedHealthFacilities", "getClosedHealthFacilities"):
        b, _ = lire(R, f"https://registers.kmpdc.go.ke/healthFacilities/{u}/", 60000000); c = (b or b"").decode("utf-8", "replace"); k = 0
        for l in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", c):
            import html as H
            v = [propre(H.unescape(re.sub("<[^>]+>", " ", x))) for x in re.findall(r"(?s)<td[^>]*>(.*?)</td>", l)]
            if len(v) >= 9 and v[0].isdigit() and "PUBLIC" not in v[4].upper():
                p = lieu(v[3]); k += 1; ajoute("Kenya Medical Practitioners and Dentists Council, établissements de santé", LP, v[1], interne(v[1], v[7]), activite_brute=v[5], code_postal=p[0], ville=p[1], x_region=v[7], x_niveau=v[6], x_situation_licence=v[8], individuelle=bool(re.match(r"(?i)(dr|prof)\b", v[1])))
        print(f"[ke] KMPDC {u} : {k}", flush=True)
    pharmacies(R, ajoute, LP)
    # 4. listes numérotées
    b, _ = lire(R, "https://www.kisumu.go.ke/wp-json/wp/v2/media?per_page=100&_fields=source_url,date&search=suppliers"); K = [x["source_url"] for x in json.loads(b or b"[]")]
    b, _ = lire(R, "https://www.kisumu.go.ke/wp-json/wp/v2/media?per_page=100&_fields=source_url,date&search=registration-list"); K += [x["source_url"] for x in json.loads(b or b"[]")]
    kis = [u for u in K if "UPDATED-KISUMU-LIST" in u][:1] + [u for u in K if "UPDATED-KISUMU-LIST" not in u and re.search(r"(?i)20[12]\d-20[12]\d", u)][:1] + [u for u in K if "COUNTY-LIST" in u][:2] + [u for u in K if "AGPO" in u][:2] + [u for u in K if "KCRB" in u][:1]
    b, _ = lire(R, "https://www.sasra.go.ke/licensed-dt-saccos/"); sas = []
    for u in list(dict.fromkeys(re.findall(r"https?://[^\"' ]*wpdmdl=[^\"' ]+", (b or b"").decode("utf-8", "replace"))))[:2]:
        sas.append(u.replace("&#038;", "&").replace("&amp;", "&"))
    b, _ = lire(R, "https://www.ca.go.ke/licensee-register"); ca = [urllib.parse.urljoin("https://www.ca.go.ke/", x) for x in re.findall(r'href="([^"]+\.pdf)"', (b or b"").decode("utf-8", "replace")) if re.search(r"(?i)register%20for%20telecom|licensed%20postal|broadcasting%20service%20providers", x) and "evoked" not in x]
    k = "https://www.kra.go.ke/images/publications/"
    for us, src, act in ((kis, "Comté de Kisumu, fournisseurs inscrits", None), (ca, "Communications Authority of Kenya, registre des titulaires de licences", "Communications (licensee)"), ([k + "Customs-Agents-2024.pdf"], "Kenya Revenue Authority, agents en douane", "Customs agent"), ([k + "AEO-List-2026.pdf"], "Kenya Revenue Authority, opérateurs économiques agréés", None), (sas, "SASRA, coopératives d'épargne et de crédit autorisées", "SACCO society")):
        for u in us:
            b, _ = lire(R, u, 120000000)
            if not b or b[:4] != b"%PDF":
                continue
            t, h = pdf(b, u[-50:]); Q = lit_numerotee(t); k0 = len(L)
            for r in Q:
                if S(r["nom"]) and len(r["nom"]) < 110 and not TITRE.search(r["nom"]):
                    a = " ".join(r["reste"]); z = lieu(a); v = z[1]
                    if "ca.go.ke" in u and len(r["reste"]) >= 3:
                        z = (r["reste"][2] if re.fullmatch(r"\d{5}", r["reste"][2]) else None, r["reste"][1].upper()); v = z[1]
                    ajoute(src, LP, r["nom"], activite_brute=act, code_postal=z[0], ville=v)
            print(f"   lues {len(Q)}, gardées {len(L) - k0}", flush=True)
    # 5. KeRRA
    V = {}; F = fichiers_kerra(R)
    for u in F[:limite]:
        b, _ = lire(R, u, 120000000)
        if not b or b[:4] != b"%PDF":
            continue
        open("/tmp/g.pdf", "wb").write(b); subprocess.run(["pdftotext", "-layout", "/tmp/g.pdf", "/tmp/g.txt"]); Q = lit_kerra(open("/tmp/g.txt", encoding="utf8", errors="replace").read()); a0 = len(V)
        for r in Q:
            v = V.setdefault(r["num"], {"noms": {}, "types": set(), "adr": "", "fin": None, "regions": set()}); n = re.sub(r"(?i)(\b(?:ltd|limited)\b\.?)\s+(?!\(|t/a|ta\b).*$", r"\1", nettoie(re.sub(r"\s\d{2,6}(?=\s|$)", " ", r["nom"]))); n = re.sub(r"(?i)\s(?:general post office|general|registered|supplier)\b.*\bkenya$", "", n); v["noms"][n] = v["noms"].get(n, 0) + 1
            v["types"] |= {r["type"].capitalize()} if r["type"].upper() in ("WORKS", "GOODS", "SERVICES", "SERVICE", "CONSULTANCY") else set(); v["fin"] = max(filter(None, (v["fin"], r["fin"])), default=None)
            if re.search(r"\d{5}", r["adr"]) and len(r["adr"]) < 90:
                v["adr"] = v["adr"] or propre(r["adr"])
            if re.fullmatch(r"[A-Z][A-Z ]{3,18}", r["region"]):
                v["regions"].add(r["region"])
        print(f"   {len(Q)} lignes, {len(V) - a0} nouvelles entreprises, cumul {len(V)}", flush=True)
    ecartes = 0
    for n, v in V.items():
        nom = max(v["noms"], key=lambda x: (v["noms"][x], len(x)))
        if not nom or not S(nom):
            ecartes += 1; continue
        z = lieu(v["adr"]); ajoute("Kenya Rural Roads Authority, entreprises inscrites ou présélectionnées", LP, nom, n, activite_brute=" ; ".join(sorted(v["types"])) or None, code_postal=z[0], ville=z[1], x_adresse=v["adr"] or None, x_regions_inscription=" ; ".join(sorted(v["regions"])) or None, x_inscription_valable_jusqu=v["fin"])
    print(f"[ke] KeRRA : {len(V)} numéros, {ecartes} noms sans mot de société écartés", flush=True)
    d = P.DataFrame(L); d["_k"] = d["nom"].map(cle) + d["numero"].map(lambda x: "") + d.apply(lambda r: "|" + str(r["x_region"]).upper() if str(r["source"]).startswith(("Kenya Medical", "Pharmacy")) else "", axis=1); print("[ke] lignes par source", d["source"].value_counts().to_dict(), flush=True)
    d = d.groupby("_k", sort=False, as_index=False).first(); d = d.drop_duplicates("numero")   # champs manquants pris dans les autres listes ; la première source l'emporte
    return d


def controle(d):
    mots = re.compile(r"(?i)^(?:ltd|limited|company|co|contractors?|construction|enterprises?|general|services?|supplies|suppliers|investments?|kenya|and|&|of|the|works|clinic|medical|centre|p\.?o\.?|box|region|agencies|group|building|page|list|category|road|roads|supply|hospital|t/a|ta|holdings|solutions)$")
    m = lambda n: " ".join(w if mots.match(w) else masque(w) for w in n.split())
    print("[ke] uniques", len(d), "par source", d["source"].value_counts().to_dict(), flush=True)
    print("   longueurs", d["nom"].str.len().describe().round(1).to_dict(), "avec chiffres", int(d["nom"].str.contains(r"\d").sum()), "ltd", int(d["nom"].str.contains(r"(?i)\b(?:ltd|limited)\b").sum()), "remplis", d.notna().mean().round(2).to_dict(), flush=True)
    for s, g in d.groupby("source"):
        print("   ", s[:50], "| finissent par", g["nom"].str.split().str[-1].map(m).value_counts().head(14).to_dict(), "| longs", [m(x)[:150] for x in g["nom"].sort_values(key=lambda x: -x.str.len()).head(5)], "| hasard", [m(x) for x in g["nom"].sample(min(8, len(g)), random_state=1)], "| villes", g["ville"].nunique() if "ville" in g else 0, flush=True)


def sonde(R):
    B = "https://practice.pharmacyboardkenya.org/ajax/public?fetch=facilities&ftype=retail&draw=1" + "".join(f"&columns%5B{k}%5D%5Bdata%5D={k}&columns%5B{k}%5D%5Bname%5D=&columns%5B{k}%5D%5Bsearchable%5D=true&columns%5B{k}%5D%5Borderable%5D=true&columns%5B{k}%5D%5Bsearch%5D%5Bvalue%5D=&columns%5B{k}%5D%5Bsearch%5D%5Bregex%5D=false" for k in range(4)) + "&search%5Bvalue%5D=&search%5Bregex%5D=false"
    vus = set()
    for o in ("&order%5B0%5D%5Bcolumn%5D=0&order%5B0%5D%5Bdir%5D=asc", ""):
        for st, n in ((0, 100), (100, 100), (200, 100), (300, 100), (5000, 100), (8300, 100), (100, 25)):
            b, _ = lire(R, B + o + f"&start={st}&length={n}", muet=True)
            try:
                D = json.loads(b)["data"]; N = {str(x[0]) for x in D}; print("   ", bool(o), st, n, "lignes", len(D), "nouvelles", len(N - vus), "ordre", [str(x[0]).strip()[:2] for x in (D[:1] + D[-1:])], flush=True); vus |= N
            except Exception as e:
                print("   ", st, type(e).__name__, len(b or b""))


def recolte(R):
    P = R.pd; d = lignes(R); controle(d); d["pays"] = "ke"; d["statut"] = "autre"
    d["individuelle"] = d["individuelle"].fillna(False).astype(bool) if "individuelle" in d else False
    R.r2().download_file("openfirm-site", "_state/europe/ke/entreprises.parquet", "/tmp/a.parquet"); a = P.read_parquet("/tmp/a.parquet"); a["_n"] = a["nom"].fillna("").map(cle); d["_n"] = d["nom"].map(cle)
    miennes = a["source"].fillna("").isin(set(d["source"])); u = a[~miennes].drop_duplicates("_n").set_index("_n"); prem = ~d["_n"].duplicated(); com = d["_n"].isin(u.index) & prem   # une entreprise déjà connue par une autre source garde son identifiant (LEI, Banque mondiale)
    print(f"[ke] base d'avant {len(a)} ; {int(com.sum())} entreprises retrouvées par le nom", flush=True)
    for c in ("lei", "numero_registre", "date_debut", "date_fin", "ville", "code_postal", "forme_brute"):
        if c not in d:
            d[c] = None
        d[c] = d[c].astype(object).where(d[c].notna(), d["_n"].where(com).map(u[c]) if c in u else None)
    d.loc[com, "numero"] = d.loc[com, "_n"].map(u["numero"]); s = d["_n"].where(com).map(u["statut"]); d["statut"] = s.where(s.notna(), d["statut"])
    f = d["_n"].where(com).map(u["source"]); d["_s"] = d["source"]; d["source"] = d["source"].where(f.isna(), f + " + " + d["source"]); f = d["_n"].where(com).map(u["licence"]); d["licence"] = d["licence"].where(f.isna(), f + " ; " + d["licence"])
    d["id"] = "ke:" + d["numero"].astype(str); d = d.drop_duplicates("id"); reste = a[~a["id"].isin(set(d["id"])) & ~a["_n"].isin(set(d["_n"]))]
    d = P.concat([d.drop(columns=["_k", "_n", "_s"]), reste.reindex(columns=[c for c in a.columns if c in R.COLS])], ignore_index=True); d["individuelle"] = d["individuelle"].fillna(False).astype(bool)
    print(f"[ke] ensemble {len(d)}, dont {len(reste)} lignes d'avant gardées telles quelles ; doublons de numéro {int(d['id'].duplicated().sum())} ; noms vides {int(d['nom'].isna().sum())}", flush=True)
    R.ecrire("ke", d, {"source": "KeRRA, KMPDC, PPIP 2019 (openAFRICA), Communications Authority, KRA, SASRA, comté de Kisumu, Banque mondiale, GLEIF", "licence": "CC BY pour openAFRICA ; CC0 pour GLEIF ; licence non précisée pour les listes officielles", "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                      "note": "listes officielles d'entreprises inscrites, autorisées ou titulaires de contrats ; registre des sociétés (BRS) non lu ; situation au registre non connue"})

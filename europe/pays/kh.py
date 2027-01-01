"""Cambodge : le registre du ministère du Commerce demande un compte. Base PARTIELLE réunie à partir de publications officielles ou libres :
bulletin officiel des marques (ministère du Commerce, département de la propriété intellectuelle, hebdomadaire depuis 2022 : titulaires et agents domiciliés au Cambodge),
usines actives de Better Factories Cambodia (OIT et IFC), jeux d'Open Development Cambodia sous CC BY ou CC BY-SA.
Seuls les noms portant une marque de société sont gardés : les personnes physiques, téléphones, courriels et dirigeants ne le sont jamais."""
import re, io, json, hashlib, html as H, urllib.parse
from collections import Counter

IP = "https://www.cambodiaip.gov.kh/"
ODC = "https://data.opendevelopmentcambodia.net/"
S_IP = "Ministry of Commerce du Cambodge, Department of Intellectual Property, DIP Weekly Official Gazette"
USINES = "https://betterwork.org/wp-content/uploads/BFC-Active-factory-list-16Jul2026.pdf"
S_BFC = "Better Factories Cambodia (OIT et IFC), usines actives enregistrées"
SOC = re.compile(r"(?i)\b(co|company|ltd|limited|lt|ltc|pte|pty|plc|llc|inc|corporation|corp|group|enterprises?|cooperative|co-operative|trading|industr\w+|import|export|bank|factory|hotel|restaurant|association|organization|institute|university|school|hospital|clinic|pharmacy|holdings?|investments?|services?|developments?|international|manufactur\w+|laborator\w+|agency|consult\w+|solutions?|technolog\w+|products?|logistics|construction|garment|apparel|ministry|department|partners(?:hip)?|centre|center|foundation|microfinance|insurance|media|studio|hypermarket|supermarket|mart)\b|\bG\.?I\.?E\b")
PERS = re.compile(r"(?i)^\W*(mr|mrs|ms|miss|mister|madame|dr|oknha|lok|neak oknha|h\.?e)\b[. ]")
DUR = re.compile(r"(?i)\b(co|company|ltd|limited|pte|pty|plc|llc|inc|corporation|corp|cooperative|bank|association|organization|ministry|university)\b")
PROV = ["Phnom Penh", "Banteay Meanchey", "Battambang", "Kampong Cham", "Kampong Chhnang", "Kampong Speu", "Kampong Thom", "Kampot", "Kandal", "Kep", "Koh Kong", "Kratie", "Mondulkiri", "Oddar Meanchey", "Pailin", "Preah Vihear", "Prey Veng", "Pursat", "Ratanakiri", "Siem Reap", "Preah Sihanouk", "Stung Treng", "Svay Rieng", "Takeo", "Tboung Khmum"]
VAR = {"sihanoukville": "Preah Sihanouk", "preahsihanoukville": "Preah Sihanouk", "kohkong": "Koh Kong", "siemreab": "Siem Reap", "mondolkiri": "Mondulkiri", "mondulkiri": "Mondulkiri", "rattanakiri": "Ratanakiri", "ratanakkiri": "Ratanakiri", "tbongkhmum": "Tboung Khmum", "tboungkhmum": "Tboung Khmum", "oddormeanchey": "Oddar Meanchey", "otdarmeanchey": "Oddar Meanchey", "kampongspueu": "Kampong Speu", "kampongspeu": "Kampong Speu", "kohkongprovince": "Koh Kong", "banteaymeancheay": "Banteay Meanchey", "takeov": "Takeo", "kompongcham": "Kampong Cham", "kompongspeu": "Kampong Speu", "kompongthom": "Kampong Thom", "kompongchhnang": "Kampong Chhnang", "kompot": "Kampot", "kracheh": "Kratie", "pursat": "Pursat", "pousat": "Pursat", "phnompenhcapital": "Phnom Penh", "phnompenhcity": "Phnom Penh", "phnumpenh": "Phnom Penh"}
VAR.update({v.lower().replace(" ", ""): v for v in PROV})

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def liens(b, base):
    x = b.decode("utf-8", "replace"); return [(urllib.parse.urljoin(base, H.unescape(u).strip()), txt(t)[:80]) for u, t in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", x)]


def voir(P, R, u, n=60, mot=None):
    try:
        c, e, b = P.lire(u, timeout=40)
    except R.Refus as x:
        print("##", u, "REFUS", x); return None
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:100]); return None
    t = b.decode("utf-8", "replace"); m = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    L = list(dict.fromkeys(liens(b, u))); L = [l for l in L if not mot or re.search(mot, l[0] + " " + l[1])]
    print("##", u, c, len(b), e.get("Content-Type"), "|", (m.group(1).strip()[:90] if m else ""), "|", len(L), "liens")
    if "html" in (e.get("Content-Type") or "") and len(L) < 8:
        print("  texte", txt(t)[:200], "scripts", re.findall(r'src="([^"]+\.js[^"]*)"', t)[:6])
    for l in L[:n]:
        print("  ", l[0][:170], "|", l[1])
    return b



def pdf(b):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    open("/tmp/kh.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/kh.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")



def net(c):
    return re.sub(r"\s+", " ", str(c or "").replace("\u200b", "")).strip(" ,;")


def cle(n):
    n = re.sub(r"\bPRIVATE\b", "PTE", re.sub(r"\bLIMITED\b", "LTD", re.sub(r"\bCOMPANY\b", "CO", n.upper().replace("&", " AND ")))); c = re.sub(r"[^A-Z0-9]", "", n)
    return c if len(c) >= 3 else hashlib.md5(n.encode()).hexdigest()[:16].upper()


def forme(n):
    u = n.upper()
    return "Public Limited Company" if re.search(r"\bPLC\b|\bPUBLIC\b", u) else "Private Limited Company" if re.search(r"\b(LTD|LIMITED|PTE)\b", u) else None


def region(a):   # province : le dernier nom reconnu de l'adresse
    m = re.search(r"(?i)phn[ou]m\s*penh(?!\s*(?:thm|tower|sez|special))", a or ""); r = None
    for c in re.split(r"[,.;]", a or ""):
        k = re.sub(r"[^a-z]", "", re.sub(r"(?i)\b(province|city|capital|municipality|krong|khet|cambodia|kingdom of)\b", "", c).lower()); r = VAR.get(k, r)
    return r or ("Phnom Penh" if m else None)


def ville(a, r):
    if r == "Phnom Penh":
        return r
    m = re.findall(r"(?i)([A-Z][\w' ]{2,25}?)\s+(?:City|Municipality|Town)\b|\bKrong\s+([A-Z][\w' ]{2,25}?)(?=\s*[,.]|$)", a or "")
    return net(next(x for x in m[-1] if x)).title() if m else None


def jour(v):
    m = re.fullmatch(r"\s*(\d{1,2})/(\d{1,2})/(\d{4})\s*", v or ""); return f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m and int(m.group(2)) < 13 and 0 < int(m.group(1)) < 32 else None


def colonnes(t):   # changements et cessions : ancienne fiche à gauche, nouvelle à droite ; on les remet l'une sous l'autre
    out = []; g = []; d = []; x = None
    def vider():
        out.extend(g); out.extend(d); g.clear(); d.clear()
    for l in t.split("\n"):
        m = re.match(r"^(\s{0,6}1\s?-\s.*?\S\s{4,})(1\s?-\s.*)$", l)
        if m:
            vider(); x = len(m.group(1))
        elif re.match(r"^\s{0,6}1\s?-\s|^\s*_{5,}", l):
            vider(); x = None
        if x is None:
            out.append(l); continue
        k = next((y for y in (x, x - 1, x + 1, x - 2, x + 2) if 0 < y <= len(l) and l[y - 1] == " "), None) if len(l) > x - 3 else len(l)
        if k is None:   # la colonne ne se coupe pas nettement : fiche double abandonnée
            g.clear(); d.clear(); x = None; continue
        g.append(l[:k]); d.append(l[k:])
    vider(); return "\n".join(out)


def fiches(t):   # une fiche du bulletin : lignes numérotées de 1 à 14
    t = re.sub(r"(?m)^.*DIP Weekly Official Gazette.*$|^\s*\d{1,4}\s*$|\f", "", t); t = re.sub(r"[“\"][^“”\"\n]{0,60}[”\"]", " ", colonnes(t)); out = []; f = None; k = None
    for l in t.split("\n"):
        m = re.match(r"^\s{0,6}(\d{1,2})\s?-\s*(.*)$", l)
        if re.match(r"^\s*_{5,}", l):
            f = None
        elif m and 1 <= int(m.group(1)) <= 14 and (int(m.group(1)) == 1 or f is not None and int(m.group(1)) > (k or 0)):
            k = int(m.group(1))
            if k == 1:
                f = {}; out.append(f)
            f[k] = m.group(2).strip()
        elif f is not None and k in (3, 4, 5, 6, 7) and l.strip():
            f[k] += " " + l.strip()
    return [x for x in out if 3 in x]


def societe(n):
    return bool(SOC.search(n) and not PERS.search(n))


def bulletin(t):
    """(nom, adresse, date, rôle) des sociétés domiciliées au Cambodge ; compteurs des fiches écartées."""
    out = []; c = Counter()
    for f in fiches(t):
        c["fiches"] += 1
        for n, a, p, role in ((f[3], f.get(4, ""), f.get(5, ""), "titulaire"), (f.get(6, ""), f.get(7, ""), "", "agent")):
            n, a = net(re.sub(r"(?i)(ltd\.?|plc\.?)\s+cambodia$", r"\1", net(n))), net(a)
            kh = re.search(r"(?i)cambodia", p) if role == "titulaire" else re.search(r"(?i)cambodia\W*$", a)
            if not n or not kh:
                c[role + " hors pays"] += 1; continue
            if re.search(r"(?i)cambodia", p) and not re.search(r"(?i)cambodia|phnom\s*penh|province", a):
                c["adresse étrangère"] += 1; continue
            if re.search(r"\b\d{1,2}- |(?i:\bministry\b)", n) or re.search(r"\b[3-9]- ", a):
                c["forme douteuse ou ministère"] += 1; continue
            if not societe(n) or len(n) > 130 or not re.search(r"[A-Za-z]{2}", n):
                c[role + " personne ou nom sans marque de société"] += 1; continue
            out.append((n, a, jour(f.get(9)), role))
    return out, c


def usines(t):   # deux colonnes par page, nom parfois sur deux lignes (la première sans numéro)
    out = []; sec = None; reste = []
    for l in t.split("\n"):
        m = re.search(r"(?i)(garment|footwear|travel goods?|bag)[\w &/,-]*factor\w+ list", l)
        if m:
            sec = m.group(1).title(); reste = []; continue
        if re.search(r"(?i)factory name|updated on", l):
            reste = []; continue
        nv = []; lus = []
        for m in re.finditer(r"(?:(?<=\s\s\s)|^|(?<=\s)(?=\d{1,4} {3}))(\d{1,4})\s+(\S+(?: {1,2}(?!\d{1,4} {3})\S+)*)", l):
            av = " ".join(c0 for x0, c0 in reste if abs(x0 - m.start(2)) < 9); out.append((sec, net(av + " " + m.group(2)), int(m.group(1)))); lus.append(m.span())
        pos = lus; v = "".join(" " if any(i <= k < j for i, j in lus) else c for k, c in enumerate(l))
        nv = [(m.start(), m.group(0)) for m in re.finditer(r"\S+(?: {1,2}\S+)*", v)]
        reste = nv if nv else ([] if pos else reste)
    return out


def odc(P, R, jeu, mot):   # un jeu d'Open Development Cambodia, fichier choisi par son nom
    j = json.loads(P.lire(ODC + "api/3/action/package_show?id=" + jeu)[2])["result"]
    u = next(r["url"] for r in j["resources"] if re.search(mot, r["url"])); return R.pd.read_csv(io.BytesIO(P.lire(u)[2]), dtype=str, encoding_errors="replace"), j.get("license_id")


def libres(P, R):
    out = []; vide = re.compile(r"(?i)^(not found|unknown|n/?a|nan|none|-)?$")
    def v(l, c):
        x = net(l.get(c)) if isinstance(l.get(c), str) else ""; return None if vide.match(x) else x
    S = "Open Development Cambodia, "
    for jeu, mot, nom, adr, prov, act, lib, lic in (
            ("company-registration", r"companyname\.csv", "name", ("address_1", "address_2", "address_3", "province"), "province", None, "sociétés étudiées (2017)", "CC BY 4.0"),
            ("sme-dataset", r"odc_sme_yeac\.csv", "Company's name", ("Address",), "Province", "Services/Products", "petites et moyennes entreprises (2024)", "CC BY-SA 4.0"),
            ("operators-operating-telecommunication-services", r"telecom_operator_eng\.csv", "com_name", ("address",), "province", "license_cl", "opérateurs de télécommunications (2025)", "CC BY-SA 4.0"),
            ("environmental-impacts-assessments-", r"english_revised_eia", "company_name", ("address_of_company",), None, "sector", "études d'impact (2025)", "CC BY-SA 4.0"),
            ("mining-license-in-cambodia-1995-2014-type-dataset", r"clean_eng\.csv", "min_name_EN", (), None, "commodity", "sociétés minières (2025)", "CC BY 4.0"),
            ("list-of-corporate-social-responsibility-csr-companies-in-cambodia", r"csr_en\.csv", "com_name", (), None, "in_sector", "sociétés ayant une politique de responsabilité sociale (2024)", "CC BY-SA 4.0")):
        d, l0 = odc(P, R, jeu, mot); n = 0
        for l in d.to_dict("records"):
            x = v(l, nom)
            if not x or PERS.search(x) or (jeu == "sme-dataset" and not societe(x)):
                continue
            x = re.sub(r"\s*\((?:previously|formerly)[^)]*\)?\s*$", "", x); a = ", ".join(q for q in (v(l, c) for c in adr) if q) or None
            r = region(v(l, prov) or "") if prov else region(a or ""); dd = None; num = None; cap = None
            if jeu.startswith("environmental"):
                t = R.pd.to_datetime(v(l, "moc_registration_date"), errors="coerce", format="%d-%b-%y"); dd = t.strftime("%Y-%m-%d") if R.pd.notna(t) and t.year < 2027 else None; num = v(l, "moc_registration_code"); cap = v(l, "registrated_investment_capital")
            if jeu == "company-registration":
                num = v(l, "comp_reg_no")
            n += 1; out.append({"nom": x, "x_adresse": a, "x_region": r, "ville": ville(a, r), "activite_brute": v(l, act) if act else None, "date_debut": dd, "numero_registre": num, "x_capital": cap, "source": S + lib, "licence": lic, "statut": "autre"})
        print(f"[kh] {jeu} : {len(d)} lignes, {n} gardées, licence du portail {l0}", flush=True)
    return out


def vitrine(P):   # CambodiaTrade, place de marché du ministère du Commerce : fournisseurs approuvés (jamais la personne, le téléphone ni le courriel)
    out = []; p = fin = 1; vus = 0
    while p <= fin:
        c, e, b = P.lire(f"https://cambodiatrade.com/supplier?page={p}"); m = re.search(r'data-page="([^"]+)"', b.decode("utf-8", "replace"))
        if c != 200 or not m:
            raise RuntimeError(f"vitrine, page {p} : HTTP {c}")
        L = json.loads(H.unescape(m.group(1)))["props"]["data"]["listSupplier"]; fin = L["last_page"]; p += 1
        for o in L["data"]:
            x = net(o.get("name")); vus += 1
            if len(x) < 3 or x.lower() == net(o.get("fullname")).lower() or not societe(x) or o.get("deleted_at"):
                continue
            a = net(o.get("full_address")) or None; r = region(f"{o.get('city') or ''}") or region(a)
            out.append({"nom": x, "x_adresse": a, "x_region": r, "ville": ville(a, r), "code_postal": net(o.get("postcode")) or None, "x_annee_creation": net(o.get("establishment_year")) or None, "source": "CambodiaTrade (ministère du Commerce du Cambodge), fournisseurs", "licence": "licence non précisée", "statut": "autre"})
    print(f"[kh] vitrine : {vus} fournisseurs, {len(out)} gardés", flush=True); return out


def bulletins(P):
    L = {}
    for an in range(2022, 2036):
        c, e, b = P.lire(IP + f"en/official-gazette-{an}/")
        if c == 404:
            break
        if c != 200:
            raise RuntimeError(f"bulletin {an} : HTTP {c}")
        n0 = len(L)
        for u, t in liens(b, IP):
            if u.lower().endswith(".pdf") and re.search(r"(?i)gazette|week|ព្រឹត្តិ", u + t):
                L.setdefault(u.replace("http://cambodiaip", "https://cambodiaip"), an)
        print(f"[kh] bulletin {an} : {len(L) - n0} numéros", flush=True)
    return L


def q(u):
    p = urllib.parse.urlsplit(u); return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(urllib.parse.unquote(p.path)), p.query, ""))


def sonde(R):
    P = R.Poli(); t = pdf(P.lire(USINES)[2]); F = usines(t); print("BFC", len(F), Counter(f[0] for f in F), len({cle(f[1]) for f in F}))
    for k in {f[0] for f in F}:
        N = Counter(f[2] for f in F if f[0] == k); print(k, max(N), "manquent", [x for x in range(1, max(N) + 1) if x not in N][:60], "doubles", [x for x in N if N[x] > 1][:30])
    print([l for l in t.split("\n") if re.search(r"(?i)factor\w* list|total", l)][:20]); print(t[9000:11500]); print([f for f in F if len(f[1]) < 8 or len(f[1]) > 95])
    V = vitrine(P); print(V[:3], V[-2:])


def recolte(R):
    P = R.Poli(); L = bulletins(P); V = {}; C = Counter()
    if len(L) < 100:
        raise RuntimeError(f"kh : {len(L)} bulletins seulement")
    for i, u in enumerate(L):
        for k in (0, 1, 2):
            try:
                c, e, b = P.lire(q(u), timeout=400)
                if c == 200 and b[:4] == b"%PDF":
                    break
            except R.Refus:
                raise
            except OSError:
                c = 0
        else:
            print(f"[kh] bulletin n° {i} illisible (HTTP {c})", flush=True); C["bulletins illisibles"] += 1; continue
        S, n = bulletin(pdf(b)); C.update(n); n0 = len(V)
        for x, a, d, role in S:
            k = cle(x); r = region(a); o = V.setdefault(k, {"nom": x, "statut": "autre", "source": S_IP, "licence": "licence non précisée", "_d": "", "x_marques_publiees": 0})
            o["x_marques_publiees"] += role == "titulaire"
            if (L[u], d or "") >= (o.get("_a", 0), o["_d"]) or not o.get("x_region"):
                o.update(x_adresse=a or o.get("x_adresse"), x_region=r or o.get("x_region"), ville=ville(a, r) or o.get("ville"), _a=L[u])
            if role == "titulaire" and d and d > o["_d"]:
                o["_d"] = d; o["x_derniere_marque"] = d
        if i % 10 == 0 or not S:
            print(f"[kh] bulletin n° {i} ({L[u]}) : {n['fiches']} fiches, {len(S)} gardées, {len(V) - n0} nouvelles, total {len(V)}", flush=True)
    print(f"[kh] bulletins : {len(V)} sociétés ; {dict(C)}", flush=True)
    if len(V) < 1500:
        raise RuntimeError("kh : trop peu de sociétés dans les bulletins")
    c, e, b = P.lire(USINES); n = 0; F = usines(pdf(b)) if c == 200 else []   # l'adresse du fichier porte sa date : à changer quand la liste est renouvelée
    print(f"[kh] liste des usines : HTTP {c}, {len(F)} lignes ; plus grand numéro par partie { {k: max(f[2] for f in F if f[0] == k) for k in {f[0] for f in F}} }", flush=True)
    for sec, x, _ in F:
        m = re.search(r"\((?:formerly|previously)\s*(.*?)\)?$", x, re.I); anc = m and net(m.group(1)); x = net(x[:m.start()]) if m else x; k = cle(x); n += k not in V
        o = V.setdefault(k, {"nom": x, "source": S_BFC, "licence": "licence non précisée"}); o.update(statut="actif", activite_brute=f"Usine, {sec}"); anc and o.update(x_ancien_nom=anc)
    print(f"[kh] usines : {n} nouvelles, total {len(V)}", flush=True)
    for o in vitrine(P) + libres(P, R):
        k = cle(o["nom"])
        if k not in V:
            V[k] = o
        else:
            V[k].update({c: v for c, v in o.items() if v and not V[k].get(c)})
    d = R.pd.DataFrame([{**{c: v for c, v in o.items() if c[0] != "_"}, "numero": k, "id": "kh:" + k, "pays": "kh", "forme_brute": forme(o["nom"]), "individuelle": False if DUR.search(o["nom"]) or o["source"] != S_IP and not re.search("moyennes|CambodiaTrade", o["source"]) else None} for k, o in V.items()])
    d["x_marques_publiees"] = d["x_marques_publiees"].where(d["x_marques_publiees"] > 0).astype("Int64").astype("string")
    for c in R.COLS:
        if c not in d:
            d[c] = None
    d = R.avec_ancienne("kh", d)
    print(f"[kh] {len(d)} sociétés ; statut {d['statut'].value_counts().to_dict()} ; sources {d['source'].value_counts().to_dict()} ; remplissage " + str({c: round(float(d[c].notna().mean()), 2) for c in d.columns}), flush=True)
    R.ecrire("kh", d, {"source": "Bulletin officiel des marques (ministère du Commerce du Cambodge), Better Factories Cambodia, Open Development Cambodia", "licence": "licence non précisée ; Open Development Cambodia : CC BY 4.0 et CC BY-SA 4.0", "lu_le": __import__("datetime").date.today().isoformat(), "registre": False, "partiel": True,
                       "note": "sociétés domiciliées au Cambodge citées au bulletin des marques depuis 2022, usines textiles actives et jeux ouverts ; statut connu pour les seules usines"})

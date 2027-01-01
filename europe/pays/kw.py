"""Koweït : listes officielles réunies. Guide des usines de l'autorité de l'industrie (PAI, éditions 2022 et 2023), sociétés agréées par la CMA et l'IRU, usines de recyclage (EPA), bureaux de conseil (PAI, KDIPA).
Le registre du commerce (moci.gov.kw), les marchés publics (capt.gov.kw), la bourse et la banque centrale ne sont pas lisibles (robots.txt). Ni personne, ni téléphone, ni adresse électronique."""
import hashlib, html as H, re, subprocess, sys

sans = lambda s: re.sub(r"data:[^\"')]{50,}", "data:", re.sub(r"(?s)<!--.*?-->|<(script|style)[ >].*?</\1>", " ", s or ""))
txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", sans(s)))).replace("\u200f", "").strip(" .\u200b")
CLE = lambda n: re.sub(r"[^\w]", "", re.sub(r"\(.*?\)", " ", str(n)).upper())
NUM = lambda p, n: f"{p}-{hashlib.md5(CLE(n).encode()).hexdigest()[:10].upper()}"
AR = re.compile(r"[\u0600-\u06ff\ufb50-\ufdff\ufe70-\ufeff�]")
PAI = [("2023", "https://pai.gov.kw/documents/d/guest/dalil2023"),
       ("2022", "https://pai.gov.kw/documents/20121/42328/Industrial_Guide_2022_Part_1.pdf/9caf8f9f-1b76-f22e-8d10-a63cfeeec28e?t=1664363561488"),
       ("2022", "https://pai.gov.kw/documents/20121/42328/Industrial_Guide_2022_Part_2.pdf/1cf2c1e5-bab4-eb91-19f3-1b2aedf8139f?t=1664363622721")]


def morceaux(l):   # partie latine d'une ligne, coupée aux grands blancs
    l = AR.split(l)[0].replace("ﬁ", "fi").replace("ﬂ", "fl"); l = re.sub(r"[|{}ùz§ß�\u200f\u200e]+\s*$", "", l)
    return [re.sub(r"\s+", " ", c).strip(" -:") for c in re.split(r"\s{2,}", l.strip()) if c.strip(" -:")]


CERT = (("x_certificat_qualite_koweit", r"Kuwait Quality Certi\w*"), ("x_usine_exportatrice", r"Exporting Factory"), ("x_certificat_qualite_international", r"International Qua\w+ Certi\w*"))
paren = lambda s: re.sub(r"(^|\s)\)(?=\w)", r"\1(", s)


def ville(v):
    v = re.sub(r"(?i)\W*\b(bloc|block|scheme|plot)$", "", paren(v)); v = re.sub(r"(?i)\s*\(?\b(kabd|ship repair)\)?$", "", v) if "(" in v or ")" in v else v
    for a, b in ((r"(?i)\bam[gh]+a?rah?\b", "Amghara"), (r"(?i)\bsh(?:uai|uia|uaib|uie)ba\b|\bShuiaba\b", "Shuaiba"), (r"(?i)\bsubhan\b", "Sabhan"), (r"(?i)\bsulaibia\b|\bsulabia\b", "Sulaibiya"), (r"(?i)\b(east|west)r?[er]+n\b", lambda m: m.group(1).title() + "ern"), (r"(?i)\bal[ -]?rai\b", "Al Rai"), (r"(?i)\bextention\b", "Extension"), (r"(?i)\bindustr?ial\b", "Industrial")):
        v = re.sub(a, b, v)
    return v[:1].upper() + v[1:] if 2 < len(v) < 40 else None


def latin(ls):
    o = []
    for l in ls:
        for c in morceaux(l):
            if re.search(r"(?i)www\.|@|http|P\.? ?O\.? ?Box|P\.? ?C\b|^(Address|Website|Products|Tel|Fax|E-?mail)\W*$|\.com|^com$", c):
                continue
            c = re.sub(r"(?i)^(Address|Products)\s*:\s*", "", c)
            if re.search(r"[A-Za-z]{2}", c) or (o and re.search(r"(?i)(plot|block|scheme|no\.?|street|-)$", o[-1])) or re.fullmatch(r"\d+ ?-? ?[A-Z]", c):
                o.append(c)
    return re.sub(r"\s+", " ", " ".join(o)).strip(" -.,:")


def lire_pai(R, P):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    L = []
    for an, u in PAI:
        b = P.lire(u, timeout=400)[2]; n0 = len(L); ann = 0
        if b[:4] != b"%PDF":
            raise RuntimeError("guide : pas un PDF")
        for p in pymupdf.open(stream=b, filetype="pdf"):
            ls = p.get_text(sort=True).split("\n"); ix = [i for i, l in enumerate(ls) if re.search(r"Licen[sc]e\s*No\b", l)]; ann += len(ix); deb = 0
            for k, i in enumerate(ix):
                fin = ix[k + 1] if k + 1 < len(ix) else len(ls); bloc = ls[i:fin]; lab = next((j for j, l in enumerate(bloc) if "Labor" in l), None)
                num = re.search(r"Licen[sc]e\s*No\W*(\d{3,})", ls[i]) or re.search(r"\b(\d{4,6})\b", " ".join(ls[i:i + 3]))
                tete = [c for l in ls[deb:i] for c in morceaux(l)]; act = None; nom = []
                for c in tete:
                    if re.search(r"\W\d{4}\W*$", " " + c):
                        act = re.sub(r"\W*\d{4}\W*$", "", c); nom = []
                    elif re.search(r"[A-Za-z]{2}", c):
                        nom.append(c)
                deb = i + (lab + 1 if lab is not None else len(bloc))
                if len(nom) > 1 and nom[0][0].islower():   # fin du titre de section
                    nom = nom[1:]
                nom = " ".join(nom); ce = {}
                for c, x in CERT:
                    if re.search(x, nom):
                        ce[c] = "oui"; nom = re.sub(r"[^A-Za-z]*" + x, " ", nom)
                nom = re.sub(r"^[^A-Za-z0-9(]+", "", paren(nom))
                if not num:
                    continue
                c1 = next((j for j, l in enumerate(bloc) if j and re.search(r"(?i)P\.? ?O\.? ?Box|Website|Tel\b|www|فتاه|سكاف|Products", l)), len(bloc))
                tf = next((j for j, l in enumerate(bloc) if "Total Fin" in l), lab or len(bloc)); t = " ".join(bloc)
                inv = re.search(r"Total Fin\w*\W*([\d,.]{4,})", t); eff = re.search(r"Labor\s*Force\W*(\d[\d,]*)", t); sd = re.search(r"Start\s*Date\W*((?:19|20)\d\d)", t)
                adr = latin(bloc[1:c1]); v = re.split(r"(?i)\W*(?:\bblock\b|\bplot\b|\bB ?\d|\bstreet\b|\d|,| - )", adr)[0].strip(" -.()")
                L.append({"numero": "PAI-" + num.group(1).lstrip("0"), "nom": re.sub(r"\s+", " ", nom).strip(" -:."), "activite_brute": re.sub(r"^\d[\d -]*\s*-?\s*(?:Al[ -]?)?[A-Z]\w+\s*-?\s*(?:P\.\s?\w\.?:?\s*\d+)?\s*", "", paren(latin(bloc[c1:tf])))[:300] or None, "ville": ville(v), "x_adresse": paren(adr) or None, **ce,
                          "x_investissement_kwd": inv.group(1).replace(",", "").rstrip(".") if inv else None, "x_effectif": eff.group(1).replace(",", "") if eff else None, "x_debut_production": sd.group(1) if sd else None, "x_edition_guide": an, "x_licence_industrielle": num.group(1),
                          "source": "Public Authority for Industry (Koweït), guide des usines"})
        print("[kw] guide", an, ":", ann, "fiches annoncées,", len(L) - n0, "lues", flush=True)
    return L


def page(P, u):
    return sans(P.lire(u, timeout=300)[2].decode("utf-8", "replace"))


LIG = lambda x: [[txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
U = "https://www.cma.gov.kw/ar/web/cma/"


def lire_cma(R, P):
    L = []
    for u, s in (("licensed-companies", "sociétés agréées"), ("232", "registre des services fintech")):
        r = LIG(page(P, U + u)); i = next(k for k, l in enumerate(r) if l and l[0] == "اسم الشركة")
        L += [{"numero": NUM("CMA", l[0]), "nom": l[0], "statut": "actif", "activite_brute": l[1].replace(". ", " ; ")[:300] or None, "source": f"Capital Markets Authority (Koweït), {s}"} for l in r[i + 1:] if len(l) == 2 and len(l[0]) > 3]
        print("[kw] cma", s, ":", len(L), flush=True)
    return L


def lire_iru(R, P):
    x = page(P, "https://www.iru.gov.kw/CertifiedEntities"); L = []; ec = 0
    for m in re.finditer(r'(?s)<h4[^>]*>(.*?)</h4>(.*?)(?=<h4|$)', x):
        av = [k for k in re.findall(r'id="(\w+)"[^>]*class="tab-pane', x[:m.start()])]; t = txt(m.group(2)[:3000]); n = txt(m.group(1))
        if "auditor" in av or not re.match(r"ال(?:شركة|مجموعة)|شركة|مجموعة", n):   # personnes : écartées
            if "auditor" in av or "ip" in av:
                ec += 1; continue
        d = re.findall(r"(\d\d)/(\d\d)/(\d{4})", t); g = "Assurance" if "broker" not in av else "Courtage d'assurance" if "ip" not in av else "Profession de l'assurance"
        L.append({"numero": NUM("IRU", n), "nom": n, "statut": "actif" if "ترخيص قائم" in t else "autre", "activite_brute": g, "x_statut_agrement": "en cours" if "ترخيص قائم" in t else "expiré" if "منتهي" in t else None,
                  "x_date_agrement": "-".join(d[0][::-1]) if d else None, "x_fin_agrement": "-".join(d[1][::-1]) if len(d) > 1 else None, "source": "Insurance Regulatory Unit (Koweït), entités agréées"})
    print("[kw] iru :", len(L), "écartées (personnes)", ec, flush=True); return L


def lire_epa(R, P):
    r = LIG(page(P, "https://epa.gov.kw/RecycleFactory")); L = []
    for l in r:
        q = l[1:] if l and re.fullmatch(r"\d{1,3}", l[0]) else None
        if q and len(q[0]) > 3:
            q = [q[0]] + [c for c in q[1:] if "@" not in c and re.search(r"[^\W\d]{3}", c)]; lieu = re.compile("قطعة|قسيمة|قسائم|صناعية|[أا]مغرة|الشعيبة|ميناء|صبحان|كبد|السالمي")
            a = next((c for c in q[1:] if lieu.search(c)), None); m = next((c for c in q[1:] if c != a), None)
            L.append({"numero": NUM("EPA", q[0]), "nom": q[0], "activite_brute": ("إعادة تدوير : " + m)[:300] if m else "إعادة تدوير", "x_adresse": a, "source": "Environment Public Authority (Koweït), usines de recyclage agréées"})
    print("[kw] epa :", len(r), "lignes", len(L), flush=True); return L


def lire_conseil(R, P):
    L = [{"numero": NUM("PAIC", l[1]), "nom": l[1], "activite_brute": "Bureau de conseil agréé", "source": "Public Authority for Industry (Koweït), bureaux de conseil enregistrés"} for l in LIG(page(P, "https://pai.gov.kw/en/web/guest/registered-consultant-directory")) if len(l) > 1 and l[0].isdigit()]
    print("[kw] conseil pai :", len(L), flush=True); return L


def lire_kdipa(R, P):
    L = [{"numero": NUM("KDIPA", n), "nom": n, "activite_brute": "Cabinet ou bureau de conseil référencé", "source": "Kuwait Direct Investment Promotion Authority, cabinets de conseil référencés"} for n in map(txt, re.findall(r'(?s)<div class="text">\s*<h5[^>]*>(.*?)</h5>', page(P, "https://kdipa.gov.kw/investors-service-center/listed-companies-offices/"))) if len(n) > 3]
    print("[kw] kdipa :", len(L), flush=True); return L


def assembler(R):
    P = R.Poli(); T = []
    for f in (lire_pai, lire_cma, lire_iru, lire_epa, lire_conseil, lire_kdipa):
        try:
            T += f(R, P)
        except Exception as z:
            print(f"[kw] {f.__name__} : {type(z).__name__} {str(z)[:160]}", flush=True)
    vus, S = {}, []
    for q in T:   # même numéro, ou même nom entre deux listes : une seule ligne, la première source prime
        k = CLE(q["nom"])
        if len(k) < 3:
            continue
        a = vus.get(q["numero"]) or vus.get(k)
        if a is not None:
            for c, v in q.items():
                if v and not a.get(c):
                    a[c] = v
            if q.get("statut") == "actif":
                a["statut"] = "actif"
        else:
            a = q; S.append(q)
        vus[q["numero"]] = a; vus.setdefault(k, a)
    d = R.pd.DataFrame(S); d["pays"] = "kw"; d["id"] = "kw:" + d["numero"]; d["statut"] = d["statut"].fillna("autre"); d["licence"] = "licence non précisée"
    d["individuelle"] = R.pd.Series([False if re.search(r"(?i)\bco\b|compan|corporation|W\.?L\.?L|K\.?S\.?C|group|شركة|مجموعة", n) else None for n in d["nom"]], index=d.index, dtype=object)
    d["ville"] = d["ville"].where(~d["ville"].fillna("").str.contains(r"(?i)address|factory"))
    print("[kw] réunion :", len(T), "lignes lues,", len(d), "entreprises", d["source"].value_counts().to_dict(), "| part remplie", {c: int(d[c].notna().sum()) for c in d.columns}, "| numéros doubles", int(d["numero"].duplicated().sum()), flush=True)
    return d


def sonde(R):
    d = assembler(R); g = d[d["numero"].str.match(r"PAI-")]; print("VILLES", g["ville"].value_counts(dropna=False).head(50).to_dict())
    for q in list(g.iloc[5::30].itertuples()) + list(g[g["x_usine_exportatrice"].notna()].iloc[::12].itertuples()) + list(g[(g["nom"].str.len() > 75) | ~g["nom"].str.match("[A-Z0-9]")].head(40).itertuples()):
        print(q.numero, "|", q.nom, "|", str(q.activite_brute)[:50], "|", q.ville, "|", q.x_adresse, "|", q.x_edition_guide)
    for s, h in d[~d["numero"].str.match(r"PAI-")].groupby("source"):
        if "Env" in s or "Invest" in s:
            print(s); [print(a[:50], "|", str(b)[:50], "|", c) for a, b, c in zip(h["nom"], h["activite_brute"], h["x_adresse"])][:30]


def recolte(R):
    d = assembler(R); n = d["source"].value_counts()
    if sum(n[k] for k in n.index if "guide" in k) < 800 or n.size < 6 or len(d) < 1100:
        raise RuntimeError("lecture incomplète, rien n'est écrit")
    R.ecrire("kw", R.avec_ancienne("kw", d), {"source": "Public Authority for Industry, Capital Markets Authority, Insurance Regulatory Unit, Environment Public Authority, KDIPA (Koweït) ; GLEIF ; Banque mondiale", "licence": "licence non précisée (GLEIF : CC0)", "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "listes officielles réunies ; guide des usines de 2023 (et 2022) ; le registre du commerce n'est pas lisible"})

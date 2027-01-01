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


def latin(ls):
    o = []
    for l in ls:
        for c in morceaux(l):
            if re.search(r"(?i)www\.|@|http|P\.? ?O\.? ?Box|P\.? ?C\b|^(Address|Website|Products|Tel|Fax|E-?mail)\W*$|\.com", c):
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
                if not num:
                    continue
                c1 = next((j for j, l in enumerate(bloc) if j and re.search(r"(?i)P\.? ?O\.? ?Box|Website|Tel\b|www|فتاه|سكاف|Products", l)), len(bloc))
                tf = next((j for j, l in enumerate(bloc) if "Total Fin" in l), lab or len(bloc)); t = " ".join(bloc)
                inv = re.search(r"Total Fin\w*\W*([\d,.]{4,})", t); eff = re.search(r"Labor\s*Force\W*(\d[\d,]*)", t); sd = re.search(r"Start\s*Date\W*((?:19|20)\d\d)", t)
                adr = latin(bloc[1:c1]); v = re.split(r"(?i)\W*(?:\bblock\b|\bplot\b|\bB ?\d|\bstreet\b|\d|,| - )", adr)[0].strip(" -.()")
                L.append({"numero": "PAI-" + num.group(1).lstrip("0"), "nom": re.sub(r"\s+", " ", " ".join(nom)).strip(" -:."), "act": act, "activite_brute": latin(bloc[c1:tf])[:300] or None, "ville": v if 2 < len(v) < 40 else None, "x_adresse": adr or None,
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
            a = next((c for c in q[2:] if "@" not in c and re.search(r"[^\W\d]{3}", c)), None)
            L.append({"numero": NUM("EPA", q[0]), "nom": q[0], "activite_brute": ("إعادة تدوير : " + q[1])[:300] if len(q) > 1 else None, "x_adresse": a, "source": "Environment Public Authority (Koweït), usines de recyclage agréées"})
    print("[kw] epa :", len(r), "lignes", len(L), flush=True); return L


def lire_conseil(R, P):
    L = [{"numero": NUM("PAIC", l[1]), "nom": l[1], "activite_brute": "Bureau de conseil agréé", "source": "Public Authority for Industry (Koweït), bureaux de conseil enregistrés"} for l in LIG(page(P, "https://pai.gov.kw/en/web/guest/registered-consultant-directory")) if len(l) > 1 and l[0].isdigit()]
    print("[kw] conseil pai :", len(L), flush=True); return L


def assembler(R):
    P = R.Poli(); T = []
    for f in (lire_pai, lire_cma, lire_iru, lire_epa, lire_conseil):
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
    d["x_classe_activite"] = d.pop("act"); d["individuelle"] = R.pd.Series([False if re.search(r"(?i)\bco\b|compan|corporation|W\.?L\.?L|K\.?S\.?C|group|شركة|مجموعة", n) else None for n in d["nom"]], index=d.index, dtype=object)
    d["ville"] = d["ville"].where(~d["ville"].fillna("").str.contains(r"(?i)address|factory"))
    print("[kw] réunion :", len(T), "lignes lues,", len(d), "entreprises", d["source"].value_counts().to_dict(), "| part remplie", {c: int(d[c].notna().sum()) for c in d.columns}, "| numéros doubles", int(d["numero"].duplicated().sum()), flush=True)
    return d


def sonde(R):
    d = assembler(R); R.pd.set_option("display.width", 1000)
    g = d[d["numero"].str.match(r"PAI-")]
    print("longueur nom", g["nom"].str.len().describe().to_dict()); print("VILLES", g["ville"].value_counts().head(70).to_dict())
    for q in list(g.iloc[::23].itertuples()) + list(g[g["nom"].str.len() > 65].head(25).itertuples()) + list(g[g["nom"].str.len() < 9].itertuples()):
        print(q.numero, "|", q.nom, "|", q.x_classe_activite, "|", str(q.activite_brute)[:60], "|", q.ville, "|", q.x_adresse, "|", q.x_investissement_kwd, q.x_effectif, q.x_debut_production, q.x_edition_guide)
    for s, h in d[~d["numero"].str.match(r"PAI-")].groupby("source"):
        print(s, h["statut"].value_counts().to_dict(), h["activite_brute"].str[:25].value_counts().head(4).to_dict()); print(h["nom"].iloc[::9].tolist()[:14])
    x = page(R.Poli(), "https://kdipa.gov.kw/investors-service-center/listed-companies-offices/"); i = x.find("Ahkam Law"); print(re.sub(r"\s+", " ", x[i - 500:i + 900]))

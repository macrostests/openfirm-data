"""Turkménistan : aucun registre ouvert. Petite base PARTIELLE : entreprises présentées par la Chambre de commerce et d'industrie (marques locales, partenaires, offres de producteurs) et établissements de crédit listés par la Banque centrale.
Téléphones, courriels et entrepreneurs individuels jamais gardés."""
import re, hashlib, html as H

C = "https://cci.gov.tm/biz-info/"
S_CCI = "Türkmenistanyň Söwda-senagat edarasy (Chambre de commerce et d'industrie du Turkménistan), entreprises présentées"
S_CBT = "Türkmenistanyň Merkezi banky (Banque centrale du Turkménistan), établissements de crédit"
LIC = "publication officielle, licence non précisée"
VILLES = {"aşgabat": "Aşgabat", "ashgabat": "Aşgabat", "ашхабад": "Aşgabat", "türkmenabat": "Türkmenabat", "turkmenabat": "Türkmenabat", "daşoguz": "Daşoguz", "dashoguz": "Daşoguz", "balkanabat": "Balkanabat", "türkmenbaşy ş": "Türkmenbaşy", "mary ş": "Mary", "arkadag ş": "Arkadag", "tejen": "Tejen", "baýramaly": "Baýramaly"}
txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", c or ""))).strip()
SIGLE = re.compile(r"(?i)\b(?:hojalyk jemgyýeti(?:niň)?|hususy kärhanasy|hususy kärhana|paýdarlar jemgyýeti|HJ|HK|ХО|ИП|хозяйственное общество|индивидуальное предприятие)\b")
cle = lambda n: re.sub(r"\W+", "", SIGLE.sub(" ", n).lower())


def forme(t):
    t = t.lower()
    return "Hojalyk jemgyýeti" if re.search(r"hojalyk jemgyýet|\bhj\b|хозяйственн\w+ обществ", t) else "Hususy kärhana" if re.search(r"hususy kärhana|\bhk\b", t) else "Paýdarlar jemgyýeti" if "paýdarlar" in t else None


def construire(R):
    P = R.Poli(); L = []
    for quoi in ("partners", "local-brands", "tm-offers"):
        pg = fin = 1; n = 0
        while pg <= fin and pg < 40:
            c, _, b = P.lire(f"{C}{quoi}?page={pg}", timeout=90); x = b.decode("utf-8", "replace")
            if c != 200:
                raise RuntimeError(f"tm : {quoi}, page {pg}, HTTP {c}")
            fin = max([fin] + [int(q) for q in re.findall(quoi + r"\?page=(\d+)", x)])
            if quoi == "partners":
                for bloc in x.split('<div class="adv')[1:]:
                    m = re.search(r"(?is)<h3[^>]*>(.*?)</h3>", bloc); d = re.search(r'(?is)<p class="p1">(.*?)</p>', bloc); a = re.search(r'(?is)<p class="p3">(.*?)</p>', bloc)
                    if m:
                        n += 1; L.append((txt(m.group(1)), txt(d and d.group(1)), txt(a and a.group(1))))
            elif quoi == "local-brands":
                for m in re.finditer(r'(?is)<h4 class="card-title[^>]*>(.*?)</h4>\s*(?:<p class="card-text[^>]*>(.*?)</p>)?', x):
                    n += 1; L.append((txt(m.group(1)), txt(m.group(2)), ""))
            else:
                for i, m in re.findall(r'(?is)<a\b[^>]*href="[^"]*/tm-offers/(\d+)"[^>]*>(.*?)</a>', x):
                    h = re.search(r"(?is)<h\d[^>]*>(.*?)</h\d>", m); m = txt(h.group(1) if h else m)
                    if m:
                        n += 1; L.append((m, "", ""))
            pg += 1
        print(f"[tm] {quoi} : {fin} pages, {n} fiches", flush=True)
    D, pers = {}, 0
    for n, d, a in L:
        if re.search(r"(?i)\btelekeçi|предприниматель|entrepreneur", n) or (not forme(n) and re.search(r"(?i)\w(?:ow|owa|ew|ewa|ов|ова|ев|ева)\W*$", n)):
            pers += 1; continue
        k = cle(n)
        if len(k) < 2:
            continue
        nom = re.sub(r"\s+", " ", re.sub(r"[“”„«»\"]|''", "", n)).strip(" -,."); v = next((w for q, w in VILLES.items() if q in a.lower()), None)
        o = D.setdefault(k, {"numero": "CCI-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": nom, "forme_brute": None, "ville": None, "source": S_CCI, "statut": "autre", "individuelle": None})
        o["forme_brute"] = o["forme_brute"] or forme(n) or forme(d[:160]); o["ville"] = o["ville"] or v
    c, _, b = P.lire("https://cbt.tm/tm/banklar.html"); x = b.decode("utf-8", "replace"); i = [m.start() for m in re.finditer("karz edaralary", x)]; t = txt(x[i[-1]:] if i else "").replace("karz edaralary", "", 1); nb = 0
    for m in re.finditer(r"((?:Türkmenistanyň|Türkmen|«)[^()]{3,90}?)\s*BAB\s*(\d{9})", t):
        nom = re.sub(r"\s+", " ", re.sub(r"[«»]", " ", m.group(1))).strip(); nb += 1; D["bab" + m.group(2)] = {"numero": "BAB-" + m.group(2), "nom": nom, "forme_brute": "Paýdarlar jemgyýeti" if "paýdarlar" in nom else None, "ville": "Aşgabat", "source": S_CBT, "statut": "actif", "individuelle": False, "activite_brute": "Bank"}
    o = R.pd.DataFrame(D.values()); o.loc[o["forme_brute"].isin(["Hojalyk jemgyýeti", "Paýdarlar jemgyýeti"]), "individuelle"] = False; o["pays"] = "tm"; o["id"] = "tm:" + o["numero"]; o["licence"] = LIC; o["numero_registre"] = None
    print(f"[tm] {len(L)} fiches lues, {pers} entrepreneurs individuels écartés, {len(o)} entreprises dont {nb} banques", flush=True)
    return o


def sonde(R):
    o = construire(R); print(o.notna().mean().round(2).to_dict()); print(o["forme_brute"].value_counts().to_dict(), o["ville"].value_counts().to_dict())
    for s, g in o.groupby("source"):
        print(s, g["nom"].tolist())


def recolte(R):
    o = construire(R)
    if len(o) < 100:
        raise RuntimeError(f"tm : {len(o)}, trop peu")
    o = R.avec_ancienne("tm", R.avec_gleif("tm", o))
    R.ecrire("tm", o, {"source": "Chambre de commerce et d'industrie et Banque centrale du Turkménistan", "licence": LIC, "lu_le": "2027-01-01", "partiel": True,
                       "note": "petite liste d'entreprises présentées par la Chambre de commerce, banques et titulaires d'un LEI ; aucun registre ouvert ; situation au registre non connue"})

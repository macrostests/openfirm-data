"""Palestine : annuaires des chambres de commerce (Gaza, Naplouse, Bethléem), de PITA et de PalTrade. Sociétés seulement ; ni dirigeant, ni téléphone, ni adresse électronique."""
import hashlib, html, json, re, urllib.parse

# Société certaine : le mot « société » ou une forme juridique dans le nom. Le reste (commerçants, ateliers, noms de personnes) est écarté.
SOCIETE = re.compile(r"(?i)(?<!\w)(?:ال|لل)?شرك(?:ة|ه|ات)(?!\w)|(?<!\w)(?:ال)?مساهم[ةه](?!\w)|(?<!\w)(?:ال)?محدود[ةه](?!\w)|\b(?:company|co|ltd|limited|llc|plc|corp|corporation|inc)\b")
propre = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(x or "")))).strip(" -،,.")
cle = lambda n: re.sub(r"[\W_]|ـ", "", re.sub("[أإآ]", "ا", n.replace("ة", "ه").replace("ى", "ي"))).upper()
court = lambda n: hashlib.sha1(cle(n).encode()).hexdigest()[:12]
lignes = lambda t: [[propre(x) for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)] for r in re.split(r"(?i)<tr\b", t)[1:]]


def texte(P, u, data=None):
    c, e, b = P.lire(u, data=data, timeout=120)
    if c != 200:
        raise RuntimeError(f"HTTP {c}")
    return b.decode("utf-8", "replace")


def finir(R, cc, L, extra):
    d = R.pd.DataFrame(L); n = len(d); d = d[d["nom"].str.len() > 3]; d = d[~d["nom"].map(cle).duplicated() & ~d["numero"].duplicated()]
    d["pays"] = cc; d["id"] = cc + ":" + d["numero"]; d["individuelle"] = False; d["licence"] = "non précisée"
    print(f"[{cc}] {n} lignes de sociétés, {len(d)} sans doublon ; {d['source'].value_counts().to_dict()} ; statuts {d['statut'].value_counts().to_dict()}", flush=True)
    d = R.avec_ancienne(cc, d)
    R.ecrire(cc, d, {"licence": "non précisée", "lu_le": R.time.strftime("%Y-%m-%d"), "registre": False, "partiel": True, **extra})


def gaza(P):   # filtre « sociétés » de l'annuaire ; numéro d'opérateur 56... = société
    L = []
    for p in range(1, 200):
        T = [x for x in lignes(texte(P, f"https://www.gazacham.ps/MembersDirectory/index?page={p}&typeCompany=" + urllib.parse.quote("شركة_مساهمة_عامة"))) if len(x) == 8 and re.fullmatch(r"\d{6,12}", x[0])]
        if not T:
            break
        for x in T:
            if re.fullmatch(r"56\d{7}", x[0]) and SOCIETE.search(x[1]):
                L.append({"numero": x[0], "nom": x[1], "statut": "actif" if x[6] == "نشط" else "autre", "ville": "غزة", "activite_brute": x[3] or x[2], "x_secteur": x[2], "x_annee_fondation": x[4] if re.fullmatch(r"(?:19|20)\d\d", x[4]) else None, "x_quartier": x[5], "x_membre_chambre": x[6], "source": "Chambre de commerce et d'industrie de Gaza (annuaire des membres)"})
    print("Gaza : pages", p - 1); return L


def naplouse(P):   # recherche publique de l'annuaire, sur le mot « société »
    t = texte(P, "https://www.nablus-chamber.org/member.php?lang=0", urllib.parse.urlencode({"searchm": "شركة", "activ": "-1", "JOB": "-1", "c_type": "-1", "class_can": "-1", "submit": ""}).encode())
    return [{"numero": "NB-" + court(x[1]), "nom": x[1], "statut": "autre", "ville": "نابلس", "x_adresse": x[2], "source": "Chambre de commerce et d'industrie de Naplouse (annuaire des membres)"} for x in lignes(t[max(0, t.find("الأسم التجاري")):]) if len(x) == 7 and x[0].isdigit() and SOCIETE.search(x[1])]


def bethleem(P):
    L = []
    for c, a in (("commercial", "تجاري"), ("industrial-sector", "صناعي"), ("agricultural", "زراعي"), ("construction", "مقاولات"), ("crafts", "حرف"), ("services", "خدمات")):
        vus = set()
        for p in range(1, 80):
            T = [(i, propre(n)) for i, n in re.findall(r'members-directory/(\d+)\.html"[^>]*?title="([^"]*)"', texte(P, f"https://www.bethlehem-chamber.org/members-directory/{c}?page={p}"))]; T = [x for x in T if x[0] not in vus]
            if not T:
                break
            vus |= {x[0] for x in T}
            L += [{"numero": "BL-" + i, "nom": n, "statut": "autre", "ville": "بيت لحم", "activite_brute": a, "source": "Chambre de commerce et d'industrie de Bethléem (annuaire des membres)"} for i, n in T if SOCIETE.search(n)]
        print("Bethléem :", c, "pages", p - 1, "fiches", len(vus))
    return L


GENERIQUE = re.compile(r"(?i)(?<!\w)(?:لل\w{3,}|لتكنولوجيا|لتقنية|لأنظمة|مجموعة|تكنولوجيا|بنك|جامعة)|\b(?:tech\w*|solutions?|systems?|software|group|services?|trading|industr\w+|factory|products?|bank|international|consult\w+|media|digital|communications?|logistics|farms?|foods?|pharma\w*|manufactur\w+)\b")


def pita(P):
    L = []; vus = set()
    for p in range(1, 60):
        T = [(i, propre(n), propre(v)) for i, n, v in re.findall(r'(?s)<h4><a href="[^"]*Company/Details/(\d+)">(.*?)</a></h4>\s*<p class="location">(.*?)</p>', texte(P, f"https://www.pita.ps/ar/Company/List?page={p}"))]; T = [x for x in T if x[0] not in vus]
        if not T:
            break
        vus |= {x[0] for x in T}; L += [{"numero": "PITA-" + i, "nom": n, "statut": "autre", "ville": v.split("-")[-1].strip() or None, "x_region": v.split("-")[0].strip() or None, "activite_brute": "تكنولوجيا المعلومات", "source": "PITA (sociétés palestiniennes de technologies de l'information)"} for i, n, v in T if SOCIETE.search(n) or GENERIQUE.search(n)]
    print("PITA : pages", p - 1, "fiches", len(vus)); return L


def paltrade(P):
    T = [(propre(n), propre(v)) for n, v in re.findall(r'(?s)paltrade_members_title[^>]*>(.*?)</h2>\s*<div class="paltrade_members_city[^>]*>(.*?)</div>', texte(P, "https://paltrade.org/paltrade-members/en"))]; print("PalTrade : fiches", len(T))
    return [{"numero": "PT-" + court(n), "nom": n, "statut": "autre", "ville": v or None, "source": "PalTrade (membres)"} for n, v in T if SOCIETE.search(n) or GENERIQUE.search(n)]


def sonde(R):
    print("rien à essayer")


def recolte(R):
    P = R.Poli(); L = []
    for f in (gaza, naplouse, bethleem, pita, paltrade):
        x = f(P); print(f.__name__, len(x), "sociétés", flush=True)
        if not x:
            raise RuntimeError(f.__name__ + " : aucune société, rien n'est écrit")
        L += x
    finir(R, "ps", L, {"source": "Chambres de commerce de Gaza, Naplouse et Bethléem, PITA, PalTrade", "note": "annuaires de membres ; sociétés dont le nom porte une forme de société"})

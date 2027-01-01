"""Yémen : annuaire commercial de la Fédération des chambres de commerce et banques agréées par la Banque centrale (Aden). Sociétés seulement ; ni propriétaire, ni téléphone."""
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


def federation(P):
    L = []; vus = set()
    for s in ("استيراد", "تصدير", "جملة", "تجزئة", "صناعي", "مهني", "خدمات", "استيراد وتصدير"):
        d, n = 1000000, 0
        for _ in range(400):
            t = texte(P, "https://fycci-ye.org/forms.php?" + urllib.parse.urlencode({"lastId": d, "secName": s})).strip("\ufeff \r\n"); T = json.loads(t) if t[:1] in "[{" and t else []
            T = list(T.values()) if isinstance(T, dict) else T; T = [x for x in T or [] if isinstance(x, dict) and str(x.get("did", "")).isdigit() and int(x["did"]) < d]
            if not T:
                break
            n += len(T); d = min(int(x["did"]) for x in T)
            for x in T:
                nom = propre(x.get("dname")); i = str(x["did"])
                if i not in vus and SOCIETE.search(nom):
                    vus.add(i); L.append({"numero": "FYCCI-" + i, "nom": nom, "statut": "autre", "ville": propre(x.get("dgov")) or None, "activite_brute": propre(x.get("dselaa")) or propre(x.get("dservices")) or s, "x_categorie": s, "source": "Fédération des chambres de commerce et d'industrie du Yémen (annuaire commercial)"})
        print("rubrique", len(s), "lettres :", n, "fiches", flush=True)
    return L


def banques(P):   # liste des banques agréées, nom anglais et adresse
    import subprocess
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1", shell=True)
    open("/tmp/b.pdf", "wb").write(P.lire("https://cby-ye.com/files/6b1e963cc6b68.pdf", timeout=120)[2]); t = subprocess.run(["pdftotext", "-layout", "/tmp/b.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); L = []
    for l in t.splitlines():
        a = re.match(r"\s*([A-Z0-9][^\u0600-\u06ff\u202a-\u202e]*?Yemen)\b", l); n = re.search(r"(?:https?://\S+|www\.\S+)\s+([A-Z][A-Za-z&'’().,–\- ]*Bank[A-Za-z&'’().,–\- ]*|[A-Z][A-Za-z&'’().,–\- ]*)", l)
        if n and re.search(r"(?i)bank|microfinance", n.group(1)):
            nom = propre(n.group(1)); L.append({"numero": "CBY-" + court(nom), "nom": nom, "statut": "actif", "activite_brute": "Banque agréée", "x_adresse": propre(a.group(1)) if a else None, "source": "Banque centrale du Yémen, Aden (banques agréées)"})
    return L


def sonde(R):
    print("rien à essayer")


def recolte(R):
    P = R.Poli(); L = []
    for f in (federation, banques):
        x = f(P); print(f.__name__, len(x), "sociétés", flush=True)
        if not x:
            raise RuntimeError(f.__name__ + " : aucune société, rien n'est écrit")
        L += x
    finir(R, "ye", L, {"source": "Fédération des chambres de commerce du Yémen, Banque centrale du Yémen", "note": "annuaire de membres ; sociétés dont le nom porte une forme de société"})

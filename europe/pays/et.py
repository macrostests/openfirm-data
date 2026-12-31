"""Éthiopie : sources officielles publiques d'entreprises."""
import re, json, urllib.parse


def forme(R, u, c, e, b, liens=45):
    t = b.decode("utf-8", "replace"); ty = (e.get("Content-Type") or "")[:40]
    print(f"\n[et] {u} : HTTP {c} {ty} {len(b)} o ; captcha={'captcha' in t.lower()}", flush=True)
    if "html" in ty:
        ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t); print("   titre", ti and ti.group(1).strip()[:100], "; tableaux", t.count("<table"), "lignes", t.count("<tr"))
        L = sorted(set(re.findall(r'(?:href|src)=["\']([^"\'#]+)', t)))
        F = [x for x in L if re.search(r"(?i)\.(xlsx?|csv|zip|pdf|js)(\?|$)", x)]; print("   fichiers", [x[-110:] for x in F][:liens]); print("   liens", [x[:90] for x in L if x not in F and not re.search(r"(?i)\.(css|png|jpg|svg|ico|webp|woff2?)|fonts\.|facebook|twitter|mailto|tel:", x)][:liens])
    elif "json" in ty:
        try:
            j = json.loads(t); print("   json", type(j).__name__, list(j)[:20] if isinstance(j, dict) else (len(j), list(j[0])[:30] if j and isinstance(j[0], dict) else ""))
        except Exception as x:
            print("   json illisible", type(x).__name__)
    else:
        print("   début", R.masque(t[:60]))


def essai(R, P, U, **k):
    for u in U:
        try:
            c, e, b = P.lire(u, timeout=45, maxi=3000000); forme(R, u, c, e, b, **k)
        except Exception as x:
            print(f"[et] {u} : {type(x).__name__} {str(x)[:160]}", flush=True)


E = "https://www.eca.gov.et/wp-content/uploads/"
AM = "የኮንስትራክሽን-ምዝገባ-መረጃ-"


def medias(P):   # listes publiées par l'autorité : inscriptions d'entreprises de construction (pas les listes de professionnels, qui sont des personnes)
    G = {}
    for p in range(1, 6):
        c, e, b = P.lire(f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type,date", timeout=90)
        if c != 200 or b[:1] != b"[":
            break
        for x in json.loads(b):
            u = urllib.parse.unquote(x["source_url"])
            if x["mime_type"] == "application/pdf" and re.search(r"(?i)contractor|consultant|system-report|web-report|ምዝገባ", u):
                G[u] = x["date"][:10]
    return G


def tables(b):   # rangées du PDF, cellules telles que tracées
    import subprocess, sys
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "-q", "install", "pdfplumber"], check=True); import pdfplumber
    import io
    with pdfplumber.open(io.BytesIO(b)) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    yield [re.sub(r"\s+", " ", str(c or "")).strip() for c in r]
            p.close()


def medias(P):   # listes publiées par l'autorité : inscriptions d'entreprises de construction (pas les listes de professionnels, qui sont des personnes)
    G = {}
    for p in range(1, 6):
        c, e, b = P.lire(f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type,date", timeout=90)
        if c != 200 or b[:1] != b"[":
            break
        for x in json.loads(b):
            u = urllib.parse.unquote(x["source_url"])
            if x["mime_type"] == "application/pdf" and re.search(r"(?i)contractor|consultant|system-report|web-report|ምዝገባ", u):
                G[u] = x["date"][:10]
    return G


def ouvrir(b):
    import io, subprocess, sys
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "-q", "install", "pdfplumber"], check=True); import pdfplumber
    return pdfplumber.open(io.BytesIO(b))


def layout(b, *o):
    import subprocess
    if subprocess.run("which pdftotext", shell=True, capture_output=True).returncode:
        subprocess.run("sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils", shell=True, capture_output=True)
    open("/tmp/a.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", *o, "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" .,;:-_|'\"")
MOIS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def date(s):
    s = str(s or ""); m = re.search(r"([A-Za-z]{3})[a-z]* (\d{1,2}), (20\d\d)", s)
    if m and m.group(1).lower() in MOIS:
        return f"{m.group(3)}-{MOIS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", s)
    return m.group(0) if m else None


TITRES = (("nom", r"name of (?:company|organization)|^company name"), ("resp", r"owner|requester"), ("ville", r"^city"), ("cat", r"types? of contr|type of registration|^category"), ("cat2", r"consultancy|fields on"),
          ("niv", r"^level"), ("date", r"date of issued|completed date|executed time"))
FIXES = {10: dict(date=1, nom=2, resp=3, ville=6, cat=8, niv=9), 8: dict(nom=0, resp=1, ville=4, cat=5, niv=6, date=7)}   # listes sans ligne de titres dans le tableau


def lit_tables(b):
    H = None; out = []; rejet = 0
    with ouvrir(b) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    r = [re.sub(r"\s+", " ", str(c or "")).strip() for c in r]
                    if re.search(r"(?i)name of (?:company|organization)", " ".join(r)):
                        H = {k: i for k, m in TITRES for i, c in reversed(list(enumerate(r))) if re.search("(?i)" + m, c)}; L = len(r); continue
                    if len(r) < 8:
                        continue
                    h = H if H and L == len(r) else FIXES.get(len(r)); g = {k: r[i] for k, i in (h or {}).items()}
                    if not h or not date(g.get("date")) and not re.search(r"(?i)[a-z]{3}", g.get("nom", "")):
                        rejet += 1; continue
                    out.append(g)
            p.close()
    return out, rejet


def lit_certificats(b):   # entreprises ou bureaux inscrits pour l'année : nom, numéro de certificat, délivré le, expire le
    D = r"[A-Z][a-z]+ \d{1,2}, 20\d\d, \d{1,2}:\d\d [AP]M"; out = []; t = layout(b); n = len(re.findall(D, t)) // 2
    for l in t.split("\n"):
        m = re.search(rf"^\s*(\S.*?)\s{{2,}}(\S*/\S*|\S*\d\S*)\s+(?:(\S.*?)\s{{2,}}(\d+)\s+)?({D})\s+({D})\s+(\S+(?: \S+)*)", l)
        if m:
            q = re.split(r"\s{2,}", l.strip()); out.append({"nom": m.group(1), "cert": m.group(2), "cat": m.group(3) or next((x for x in q[-3:] if re.search(r"(?i)contr|works|drill", x)), ""), "niv": m.group(4) or (q[-1] if re.fullmatch(r"\d{1,2}", q[-1]) else ""), "date": m.group(5), "fin": date(m.group(6)), "resp": m.group(7)})
    return out, n - len(out)


def lit_mots(b):   # tableau sans filets : colonnes séparées par les bandes blanches de la page, rangées ancrées sur la date
    out = []; rejet = 0
    with ouvrir(b) as d:
        for p in d.pages:
            M = p.extract_words(); A = [w for w in M if re.match(r"20\d\d-\d\d-\d\d", w["text"])]
            if not A:
                continue
            haut = min(w["top"] for w in A) - 14; M = [w for w in M if w["top"] > haut]; C = [0] * (int(p.width) + 2)
            for w in M:
                for x in range(int(w["x0"]), int(w["x1"]) + 1):
                    C[min(x, len(C) - 1)] = 1
            B = []; x = 0
            while x < len(C):
                if C[x]:
                    y = x
                    while y < len(C) and any(C[y:y + 4]):
                        y += 1
                    B.append((x, y)); x = y
                else:
                    x += 1
            if len(B) not in (7, 8, 9):
                rejet += len(A); continue
            R = [[[] for _ in B] for _ in A]
            for w in M:
                k = next(i for i, (x0, x1) in enumerate(B) if x0 <= int(w["x0"]) <= x1); j = min(range(len(A)), key=lambda i: abs(A[i]["top"] - w["top"])); R[j][k].append(w["text"])
            for r in R:
                r = [" ".join(c) for c in r]; g = next((i for i, c in enumerate(r) if re.fullmatch(r"(?i)male|female|na|m|f", c)), None)
                if g != 2:
                    rejet += 1; continue
                out.append({"nom": r[0], "resp": r[1], "ville": r[4] if len(r) > 4 else "", "cat": r[5] if len(r) > 5 else "", "date": next((c for c in r if date(c)), "")})
            p.close()
    return out, rejet


SOC = r"(?i)\bP\.?\s?L\.?\s?C\b|private limited|\bS\.?C\b\.?$|share company|\bLtd|limited|\bCo\b|company|enterprise|corporation|group|partners|association|cooperative|\bJV\b|joint venture|S\.?p\.?A|consultan|engineers"
cle = lambda s: re.sub(r"[\W_]+", " ", str(s).upper()).strip()
VILLES = {"AA": "Addis Ababa", "A A": "Addis Ababa", "ADDIS ABEBA": "Addis Ababa", "ADDISABABA": "Addis Ababa", "ADDIS": "Addis Ababa", "ADDIS ABABA": "Addis Ababa", "ADDIS ABAB": "Addis Ababa"}


def ville(s):
    k = cle(s)
    return None if k in ("", "NA", "N A", "NONE") or re.search(r"\d{3}", k) or len(k) < 2 else VILLES.get(k, "Addis Ababa" if re.match(r"ADDIS AB", k) else propre(s).title())


def reunir(R):
    import hashlib, collections, time
    P = R.Poli(); G = medias(P); T = {}; tot = collections.Counter(); auj = time.strftime("%Y-%m-%d"); print("[et] listes", len(G), flush=True)
    for u, d in sorted(G.items(), key=lambda x: x[1]):
        f = u.split("/")[-1]
        if "System-Report-Jan" in f:   # même tableau que la liste n° 19, sans le numéro de dossier
            continue
        c, e, b = P.lire(urllib.parse.quote(u, safe=":/"), timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            print("[et]", f[:60], "HTTP", c, "pas un PDF"); continue
        L, rejet = lit_certificats(b) if re.search("(?i)contractor|consultant", f) else lit_mots(b) if "Remaining" in f else lit_tables(b); n = 0; ind = 0
        for g in L:
            nom = propre(g.get("nom")); k = cle(nom); r = cle(g.get("resp"))
            if len(k) < 3 or not re.search(r"[^\W\d_]{2}", k) or k in ("NA", "N A", "COMPANY NAME", "TEST"):
                tot["nom vide"] += 1; continue
            q = set(r.split()); s = bool(re.search(SOC, nom)); i = not s and (k == r or len(q) > 1 and len(q & set(k.split())) >= 2); n += 1; ind += i
            v = T.setdefault(k, {"nom": nom, "ind": False, "cat": [], "niv": None, "ville": None, "d": None, "p": None, "fin": None, "cert": None, "soc": s}); v["ind"] |= i
            da = date(g.get("date"))
            for y in (g.get("cat"), g.get("cat2")):
                y = re.sub(r"(?i)^TER RESOURCE.*", "Water Resource Consulting Firm", propre(y)).title()
                if len(y) > 3 and y not in v["cat"]:
                    v["cat"].append(y)
            if da and (not v["p"] or da < v["p"]):
                v["p"] = da
            if not v["d"] or da and da >= v["d"]:
                v["d"] = da or v["d"]; v["ville"] = ville(g.get("ville")) or v["ville"]; v["niv"] = propre(g.get("niv")) or v["niv"]
            if g.get("fin") and g["fin"] > (v["fin"] or ""):
                v["fin"], v["cert"] = g["fin"], g.get("cert")
        print(f"[et] {f[:62]} ({d}) : {len(L)} lignes lues, {rejet} rejetées, {n} gardées dont {ind} au nom de l'exploitant ; {len(T)} noms distincts", flush=True); tot["lignes"] += n
    d = R.pd.DataFrame([{"numero": "ECA-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": v["nom"], "individuelle": v["ind"] and not v["soc"], "statut": "actif" if (v["fin"] or "") >= auj else "autre", "ville": v["ville"], "activite_brute": " ; ".join(v["cat"]) or None,
        "x_niveau": v["niv"], "x_inscription_premiere": v["p"], "x_inscription_derniere": v["d"], "x_certificat": v["cert"], "x_certificat_fin": v["fin"]} for k, v in T.items()])
    d["id"] = "et:" + d["numero"]; d["pays"] = "et"; d["source"] = "Ethiopian Construction Authority, entreprises de construction inscrites"; d["licence"] = "licence non précisée"
    d["forme_brute"] = d["nom"].map(lambda n: "Private Limited Company" if re.search(r"(?i)\bP\.?\s?L\.?\s?C\b|private limited", n) else "Share Company" if re.search(r"(?i)share company|\bS\.?\s?C\.?$", n) else None)
    print("[et]", dict(tot), "; noms", len(d), "doublons", int(d["id"].duplicated().sum()), "individuelles", int(d["individuelle"].sum()), "villes", int(d["ville"].notna().sum()), "activité", int(d["activite_brute"].notna().sum()), "certificat en cours", int((d["statut"] == "actif").sum()), "formes", d["forme_brute"].value_counts().to_dict())
    print("[et] activités", d["activite_brute"].value_counts().head(12).to_dict(), "; longueurs de nom", d["nom"].str.len().describe().round(1).to_dict(), "; dates", d["x_inscription_premiere"].min(), d["x_inscription_derniere"].max(), "; noms avec chiffres longs", int(d["nom"].str.contains(r"\d{5}").sum()), "; > 70", int((d["nom"].str.len() > 70).sum()))
    return d


def medias(P):   # listes publiées par l'autorité : inscriptions d'entreprises de construction (pas les listes de professionnels, qui sont des personnes)
    G = {}
    for p in range(1, 6):
        c, e, b = P.lire(f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type,date", timeout=90)
        if c != 200 or b[:1] != b"[":
            break
        for x in json.loads(b):
            u = urllib.parse.unquote(x["source_url"])
            if x["mime_type"] == "application/pdf" and re.search(r"(?i)contractor|consultant|system-report|web-report|ምዝገባ", u):
                G[u] = x["date"][:10]
    return G


def ouvrir(b):
    import io, subprocess, sys
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "-q", "install", "pdfplumber"], check=True); import pdfplumber
    return pdfplumber.open(io.BytesIO(b))


def layout(b, *o):
    import subprocess
    if subprocess.run("which pdftotext", shell=True, capture_output=True).returncode:
        subprocess.run("sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils", shell=True, capture_output=True)
    open("/tmp/a.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", *o, "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" .,;:-_|'\"")
MOIS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def date(s, jm=False):   # jm : jour avant le mois
    s = str(s or ""); m = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d\d)\b", s)
    if m:
        a, b = int(m.group(1)), int(m.group(2)); j, k = (a, b) if jm else (b, a)
        return f"{m.group(3)}-{k:02d}-{j:02d}" if 1 <= k <= 12 and 1 <= j <= 31 else None; m = re.search(r"([A-Za-z]{3})[a-z]* (\d{1,2}), (20\d\d)", s)
    if m and m.group(1).lower() in MOIS:
        return f"{m.group(3)}-{MOIS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", s)
    return m.group(0) if m else None


TITRES = (("nom", r"name of (?:company|organization)|^company name"), ("resp", r"owner|requester"), ("ville", r"^city"), ("cat", r"types? of contr|type of registration|^category"), ("cat2", r"consultancy|fields on"),
          ("niv", r"^level"), ("date", r"date of issued|completed date|executed time"))
FIXES = {10: dict(date=1, nom=2, resp=3, ville=6, cat=8, niv=9), 8: dict(nom=0, resp=1, ville=4, cat=5, niv=6, date=7)}   # listes sans ligne de titres dans le tableau


def lit_tables(b):
    H = None; out = []; rejet = 0
    with ouvrir(b) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    r = [re.sub(r"\s+", " ", str(c or "")).strip() for c in r]
                    if re.search(r"(?i)name of (?:company|organization)", " ".join(r)):
                        H = {k: i for k, m in TITRES for i, c in reversed(list(enumerate(r))) if re.search("(?i)" + m, c)}; L = len(r); continue
                    if len(r) < 8:
                        continue
                    h = H if H and L == len(r) else FIXES.get(len(r)); g = {k: r[i] for k, i in (h or {}).items()}
                    if not h or not date(g.get("date")) and not re.search(r"(?i)[a-z]{3}", g.get("nom", "")):
                        rejet += 1; continue
                    out.append(g)
            p.close()
    return out, rejet


def lit_certificats(b):   # entreprises ou bureaux inscrits pour l'année : nom, numéro de certificat, délivré le, expire le
    D = r"[A-Z][a-z]+ \d{1,2}, 20\d\d, \d{1,2}:\d\d [AP]M"; out = []; t = layout(b); n = len(re.findall(D, t)) // 2
    for l in t.split("\n"):
        m = re.search(rf"^\s*(\S.*?)\s{{2,}}(\S*/\S*|\S*\d\S*)\s+(?:(\S.*?)\s{{2,}}(\d+)\s+)?({D})\s+({D})\s+(\S+(?: \S+)*)", l)
        if m:
            q = re.split(r"\s{2,}", l.strip()); out.append({"nom": m.group(1), "cert": m.group(2), "cat": m.group(3) or next((x for x in q[-3:] if re.search(r"(?i)contr|works|drill", x)), ""), "niv": m.group(4) or (q[-1] if re.fullmatch(r"\d{1,2}", q[-1]) else ""), "date": m.group(5), "fin": date(m.group(6)), "resp": m.group(7)})
    return out, n - len(out)


def lit_mots(b):   # tableau sans filets : colonnes séparées par les bandes blanches de la page, rangées ancrées sur la date
    out = []; rejet = 0
    with ouvrir(b) as d:
        for p in d.pages:
            M = p.extract_words(); A = [w for w in M if re.match(r"20\d\d[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]20\d\d", w["text"])]
            if not A:
                continue
            haut = min(w["top"] for w in A) - 14; M = [w for w in M if w["top"] > haut]; C = [0] * (int(p.width) + 2)
            for w in M:
                for x in range(int(w["x0"]), int(w["x1"]) + 1):
                    C[min(x, len(C) - 1)] = 1
            B = []; x = 0
            while x < len(C):
                if C[x]:
                    y = x
                    while y < len(C) and any(C[y:y + 4]):
                        y += 1
                    B.append((x, y)); x = y
                else:
                    x += 1
            if len(B) not in (7, 8, 9):
                rejet += len(A); continue
            R = [[[] for _ in B] for _ in A]
            for w in M:
                k = next(i for i, (x0, x1) in enumerate(B) if x0 <= int(w["x0"]) <= x1); j = min(range(len(A)), key=lambda i: abs(A[i]["top"] - w["top"])); R[j][k].append(w["text"])
            for r in R:
                r = [" ".join(c) for c in r]; g = next((i for i, c in enumerate(r) if re.fullmatch(r"(?i)male|female|na|m|f", c)), None)
                if g != 2:
                    rejet += 1; continue
                out.append({"nom": r[0], "resp": r[1], "ville": r[4] if len(r) > 4 else "", "cat": r[5] if len(r) > 5 else "", "date": next((c for c in r if date(c) or date(c, True)), "")})
            p.close()
    return out, rejet


SOC = r"(?i)\bP\.?\s?L\.?\s?C\b|private limited|\bS\.?C\b\.?$|share company|\bLtd|limited|\bCo\b|company|enterprise|corporation|group|partners|association|cooperative|\bJV\b|joint venture|S\.?p\.?A|consultan|engineers"
METIER = r"(?i)constr|contr|build|work|trad|engin|water|drill|consult|general|business|road|hotel|import|export|industr|factory|manufact|develop|real estate|design|architec|solution|service|invest|tech|office|agency|bureau|project|plan|ኮንስት|ሥራ|ስራ|ተቋራጭ"
cle = lambda s: re.sub(r"[\W_]+", " ", str(s).upper()).strip()
VILLES = {"AA": "Addis Ababa", "A A": "Addis Ababa", "ADDIS ABEBA": "Addis Ababa", "ADDISABABA": "Addis Ababa", "ADDIS": "Addis Ababa", "ADDIS ABABA": "Addis Ababa", "ADDIS ABAB": "Addis Ababa"}


def ville(s):
    k = cle(s)
    return None if k in ("", "NA", "N A", "NONE") or re.search(r"\d{3}", k) or len(k) < 2 else VILLES.get(k, "Addis Ababa" if re.match(r"ADDIS AB", k) else propre(s).title())


def reunir(R):
    import hashlib, collections, time
    P = R.Poli(); G = medias(P); T = {}; tot = collections.Counter(); auj = time.strftime("%Y-%m-%d"); print("[et] listes", len(G), flush=True)
    for u, d in sorted(G.items(), key=lambda x: x[1]):
        f = u.split("/")[-1]
        if "System-Report-Jan" in f:   # même tableau que la liste n° 19, sans le numéro de dossier
            continue
        c, e, b = P.lire(urllib.parse.quote(u, safe=":/"), timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            print("[et]", f[:60], "HTTP", c, "pas un PDF"); continue
        L, rejet = lit_certificats(b) if re.search("(?i)contractor|consultant", f) else lit_mots(b) if "Remaining" in f else lit_tables(b); n = 0; ind = 0; J = [re.match(r"(\d{1,2})[/-](\d{1,2})[/-]20", str(g.get("date") or "").strip()) for g in L]; J = [(int(m.group(1)), int(m.group(2))) for m in J if m]; jm = sum(a > 12 for a, b in J); mj = sum(b > 12 for a, b in J); sur = not J or not jm or not mj
        for g in L:
            nom = propre(re.sub(r"\+?\d{7,}", " ", g.get("nom") or "")); k = cle(nom); r = cle(g.get("resp"))
            if len(k) < 3 or not re.search(r"[^\W\d_]{2}", k) or k in ("NA", "N A", "COMPANY NAME", "TEST"):
                tot["nom vide"] += 1; continue
            q = set(r.split()); s = bool(re.search(SOC, nom)); i = not s and (k == r or len(q) > 1 and len(q & set(k.split())) >= 2 or not re.search(METIER, nom)); n += 1; ind += i
            v = T.setdefault(k, {"nom": nom, "ind": False, "cat": [], "niv": None, "ville": None, "d": None, "p": None, "fin": None, "cert": None, "soc": s}); v["ind"] |= i
            da = date(g.get("date"), jm > mj) if sur else None
            for y in (g.get("cat"), g.get("cat2")):
                y = re.sub(r"(?i)^TER RESOURCE.*", "Water Resource Consulting Firm", propre(y)).title()
                if len(y) > 3 and y not in v["cat"]:
                    v["cat"].append(y)
            if da and (not v["p"] or da < v["p"]):
                v["p"] = da
            if not v["d"] or da and da >= v["d"]:
                v["d"] = da or v["d"]; v["ville"] = ville(g.get("ville")) or v["ville"]; v["niv"] = propre(g.get("niv")) or v["niv"]
            if g.get("fin") and g["fin"] > (v["fin"] or ""):
                v["fin"], v["cert"] = g["fin"], g.get("cert")
        print(f"[et] {f[:62]} ({d}) : {len(L)} lignes lues, {rejet} rejetées, {n} gardées dont {ind} au nom de l'exploitant ; {len(T)} noms distincts ; jour d'abord {jm}, mois d'abord {mj}", flush=True); tot["lignes"] += n
    d = R.pd.DataFrame([{"numero": "ECA-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": v["nom"], "individuelle": v["ind"] and not v["soc"], "statut": "actif" if (v["fin"] or "") >= auj else "autre", "ville": v["ville"], "activite_brute": " ; ".join(v["cat"]) or None,
        "x_niveau": v["niv"], "x_inscription_premiere": v["p"], "x_inscription_derniere": v["d"], "x_certificat": v["cert"], "x_certificat_fin": v["fin"]} for k, v in T.items()])
    d["id"] = "et:" + d["numero"]; d["pays"] = "et"; d["source"] = "Ethiopian Construction Authority, entreprises de construction inscrites"; d["licence"] = "licence non précisée"
    d["forme_brute"] = d["nom"].map(lambda n: "Private Limited Company" if re.search(r"(?i)\bP\.?\s?L\.?\s?C\b|private limited", n) else "Share Company" if re.search(r"(?i)share company|\bS\.?\s?C\.?$", n) else None)
    print("[et]", dict(tot), "; noms", len(d), "doublons", int(d["id"].duplicated().sum()), "individuelles", int(d["individuelle"].sum()), "villes", int(d["ville"].notna().sum()), "activité", int(d["activite_brute"].notna().sum()), "certificat en cours", int((d["statut"] == "actif").sum()), "formes", d["forme_brute"].value_counts().to_dict())
    print("[et] activités", d["activite_brute"].value_counts().head(12).to_dict(), "; longueurs de nom", d["nom"].str.len().describe().round(1).to_dict(), "; dates", d["x_inscription_premiere"].min(), d["x_inscription_derniere"].max(), "; noms avec chiffres longs", int(d["nom"].str.contains(r"\d{5}").sum()), "; > 70", int((d["nom"].str.len() > 70).sum()))
    return d


def ong(R, P):   # organisations étrangères de la société civile, liste de l'autorité ACSO
    import collections
    u = "https://acso.gov.et/wp-content/uploads/2026/02/List-of-Foreign-Civil-Society-Organizations-registered-in-ACSO.pdf"; c, e, b = P.lire(u, timeout=300); out = []; K = collections.Counter()
    with ouvrir(b) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    r = [str(x or "") for x in r]; K[len(r)] += 1
                    if len(r) == 8 and r[0].strip().isdigit() and r[4].strip():
                        out.append({"numero": "ACSO-" + re.sub(r"\s", "", r[4]), "nom": propre(r[1].replace("-\n", "-")) or propre(r[2]), "forme_brute": "Civil Society Organization", "statut": "autre", "date_debut": date(re.sub(r"\s+", " ", re.sub(r"(\d),\s*(\d)", r"\1, \2", r[3]))),
                            "ville": ville(re.split(r"[,\n]", r[7])[0]), "activite_brute": propre(r[5]).replace("\n", " ") or None, "individuelle": False})
            p.close()
    o = R.pd.DataFrame(out); o = o[o["nom"].str.len() > 1].drop_duplicates("numero"); o["id"] = "et:" + o["numero"]; o["pays"] = "et"; o["source"] = "Authority for Civil Society Organizations (ACSO), organisations étrangères inscrites"; o["licence"] = "licence non précisée"
    print("[et] ACSO", dict(K), len(out), "->", len(o), "dates", int(o["date_debut"].notna().sum()), "villes", int(o["ville"].notna().sum()), o["activite_brute"].value_counts().head(5).to_dict(), "longueur moyenne du nom", round(o["nom"].str.len().mean(), 1), flush=True)
    return o


def banques(R, P):   # établissements agréés par la banque centrale
    import hashlib
    out = {}
    for ch, a in (("banks", "Banque"), ("insurers", "Assurance"), ("microfinance-institute", "Microfinance"), ("capital-goods-finance", "Crédit-bail d'équipement")):
        try:
            c, e, b = P.lire(f"https://nbe.gov.et/financial-institutions/{ch}/", timeout=90)
        except Exception as x:
            print("[et] nbe", ch, type(x).__name__, str(x)[:100]); continue
        t = b.decode("utf-8", "replace"); t = t[t.find("</header>") + 1:]; n = 0
        for m in re.finditer(r"(?s)<(h[1-6]|td|strong|p|span|a|li)\b[^>]*>(.*?)</\1>", t):
            x = propre(re.sub(r"&#8217;", "'", re.sub(r"&amp;|&#038;", "&", re.sub(r"<[^>]+>", " ", m.group(2)))))
            if 6 < len(x) < 75 and re.search(r"(?i)\bS\.?\s?C\b\.?$|share company$|\b(?:bank|insurance|microfinance|micro finance|micro-finance|leasing|financing)( institutions?| company)?( \(?S\.?\s?C\.?\)?)?$", x) and not re.search(r"(?i)national bank of ethiopia|^about|governance|^list|^the |licens|^of ", x) and cle(x) not in out:
                out[cle(x)] = (x, a); n += 1
        print("[et] nbe", ch, c, len(t), "noms", n, "liens utiles", sorted(set(re.findall(r"financial-institutions/([a-z-]+)/", b.decode("utf-8", "replace"))))[:12], flush=True)
    o = R.pd.DataFrame([{"numero": "NBE-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": n, "statut": "actif", "activite_brute": a, "individuelle": False, "forme_brute": "Share Company" if re.search(r"(?i)S\.?\s?C\.?\)?$|share company", n) else None} for k, (n, a) in out.items()])
    if len(o):
        o["id"] = "et:" + o["numero"]; o["pays"] = "et"; o["source"] = "National Bank of Ethiopia, établissements agréés"; o["licence"] = "licence non précisée"
    return o


def tout(R):
    P = R.Poli(); D = []
    for f in (banques, ong):
        try:
            D.append(f(R, P))
        except Exception as x:
            print("[et]", f.__name__, "non lu :", type(x).__name__, str(x)[:150], flush=True)
    D.append(reunir(R)); d = R.pd.concat([x for x in D if len(x)], ignore_index=True); d["_c"] = d["nom"].map(cle); d = d.drop_duplicates("_c").drop(columns="_c")
    print("[et] réuni", len(d), d["source"].value_counts().to_dict(), "individuelles", int(d["individuelle"].sum())); return d


def medias(P):   # listes publiées par l'autorité : inscriptions d'entreprises de construction (pas les listes de professionnels, qui sont des personnes)
    G = {}
    for p in range(1, 6):
        c, e, b = P.lire(f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type,date", timeout=90)
        if c != 200 or b[:1] != b"[":
            break
        for x in json.loads(b):
            u = urllib.parse.unquote(x["source_url"])
            if x["mime_type"] == "application/pdf" and re.search(r"(?i)contractor|consultant|system-report|web-report|ምዝገባ", u):
                G[u] = x["date"][:10]
    return G


def ouvrir(b):
    import io, subprocess, sys
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "-q", "install", "pdfplumber"], check=True); import pdfplumber
    return pdfplumber.open(io.BytesIO(b))


def layout(b, *o):
    import subprocess
    if subprocess.run("which pdftotext", shell=True, capture_output=True).returncode:
        subprocess.run("sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils", shell=True, capture_output=True)
    open("/tmp/a.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", *o, "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


propre = lambda s: re.sub(r"\s+", " ", str(s or "")).strip(" .,;:-_|'\"")
MOIS = {m: i for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split(), 1)}


def date(s, jm=False):   # jm : jour avant le mois
    s = str(s or ""); m = re.search(r"\b(\d{1,2})[/-](\d{1,2})[/-](20\d\d)\b", s)
    if m:
        a, b = int(m.group(1)), int(m.group(2)); j, k = (a, b) if jm else (b, a)
        return f"{m.group(3)}-{k:02d}-{j:02d}" if 1 <= k <= 12 and 1 <= j <= 31 else None
    m = re.search(r"([A-Za-z]{3})[a-z]* (\d{1,2}), (20\d\d)", s)
    if m and m.group(1).lower() in MOIS:
        return f"{m.group(3)}-{MOIS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}"
    m = re.search(r"(20\d\d)-(\d\d)-(\d\d)", s)
    return m.group(0) if m else None


TITRES = (("nom", r"name of (?:company|organization)|^company name"), ("resp", r"owner|requester"), ("ville", r"^city"), ("cat", r"types? of contr|type of registration|^category"), ("cat2", r"consultancy|fields on"),
          ("niv", r"^level"), ("date", r"date of issued|completed date|executed time"))
FIXES = {10: dict(date=1, nom=2, resp=3, ville=6, cat=8, niv=9), 8: dict(nom=0, resp=1, ville=4, cat=5, niv=6, date=7)}   # listes sans ligne de titres dans le tableau


def lit_tables(b):
    H = None; out = []; rejet = 0
    with ouvrir(b) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    r = [re.sub(r"\s+", " ", str(c or "")).strip() for c in r]
                    if re.search(r"(?i)name of (?:company|organization)", " ".join(r)):
                        H = {k: i for k, m in TITRES for i, c in reversed(list(enumerate(r))) if re.search("(?i)" + m, c)}; L = len(r); continue
                    if len(r) < 8:
                        continue
                    h = H if H and L == len(r) else FIXES.get(len(r)); g = {k: r[i] for k, i in (h or {}).items()}
                    if not h or not date(g.get("date")) and not re.search(r"(?i)[a-z]{3}", g.get("nom", "")):
                        rejet += 1; continue
                    out.append(g)
            p.close()
    return out, rejet


def lit_certificats(b):   # entreprises ou bureaux inscrits pour l'année : nom, numéro de certificat, délivré le, expire le
    D = r"[A-Z][a-z]+ \d{1,2}, 20\d\d, \d{1,2}:\d\d [AP]M"; out = []; t = layout(b); n = len(re.findall(D, t)) // 2
    for l in t.split("\n"):
        m = re.search(rf"^\s*(\S.*?)\s{{2,}}(\S*/\S*|\S*\d\S*)\s+(?:(\S.*?)\s{{2,}}(\d+)\s+)?({D})\s+({D})\s+(\S+(?: \S+)*)", l)
        if m:
            q = re.split(r"\s{2,}", l.strip()); out.append({"nom": m.group(1), "cert": m.group(2), "cat": m.group(3) or next((x for x in q[-3:] if re.search(r"(?i)contr|works|drill", x)), ""), "niv": m.group(4) or (q[-1] if re.fullmatch(r"\d{1,2}", q[-1]) else ""), "date": m.group(5), "fin": date(m.group(6)), "resp": m.group(7)})
    return out, n - len(out)


def lit_mots(b):   # tableau sans filets : colonnes séparées par les bandes blanches des pages, rangées ancrées sur la date
    import collections, statistics
    out = []; rejet = 0; pages = []; K = collections.Counter()
    with ouvrir(b) as d:
        for p in d.pages:
            M = p.extract_words(); A = [w for w in M if re.match(r"20\d\d[-/]\d{1,2}[-/]\d{1,2}|\d{1,2}[-/]\d{1,2}[-/]20\d\d", w["text"])]
            if A:
                haut = min(w["top"] for w in A) - 14; pages.append((A, [w for w in M if w["top"] > haut]))
            p.close()
    def bandes(M):
        B = []
        for x0, x1 in sorted((w["x0"], w["x1"]) for w in M):
            if B and x0 - B[-1][1] < 4:
                B[-1][1] = max(B[-1][1], x1)
            else:
                B.append([x0, x1])
        return B
    X = [bandes(M) for _, M in pages]; K.update(len(B) for B in X); n = K.most_common(1)[0][0]; bon = [B for B in X if len(B) == n]
    lim = [statistics.median((B[i][1] + B[i + 1][0]) / 2 for B in bon) for i in range(n - 1)]; print("[et] sans filets : bandes par page", dict(K), flush=True)
    for A, M in pages:
        R = [[[] for _ in range(n)] for _ in A]
        for w in M:
            m = (w["x0"] + w["x1"]) / 2; k = sum(m > l for l in lim); j = min(range(len(A)), key=lambda i: abs(A[i]["top"] - w["top"])); R[j][k].append(w["text"])
        for r in R:
            r = [" ".join(c) for c in r]
            if not re.fullmatch(r"(?i)male|female|na|m|f|", r[2]):
                rejet += 1; continue
            out.append({"nom": r[0], "resp": r[1], "ville": r[4] if n > 4 else "", "cat": r[5] if n > 5 else "", "date": next((c for c in r if date(c) or date(c, True)), "")})
    return out, rejet


SOC = r"(?i)\bP\.?\s?L\.?\s?C\b|private limited|\bS\.?C\b\.?$|share company|\bLtd|limited|\bCo\b|company|enterprise|corporation|group|partners|association|cooperative|\bJV\b|joint venture|S\.?p\.?A|consultan|engineers"
METIER = r"(?i)constr|contr|build|work|trad|engin|water|drill|consult|general|business|road|hotel|import|export|industr|factory|manufact|develop|real estate|design|architec|solution|service|invest|tech|office|agency|bureau|project|plan|ኮንስት|ሥራ|ስራ|ተቋራጭ"
cle = lambda s: re.sub(r"[\W_]+", " ", str(s).upper()).strip()
VILLES = {"AA": "Addis Ababa", "A A": "Addis Ababa", "ADDIS ABEBA": "Addis Ababa", "ADDISABABA": "Addis Ababa", "ADDIS": "Addis Ababa", "ADDIS ABABA": "Addis Ababa", "ADDIS ABAB": "Addis Ababa"}


def ville(s):
    k = cle(s)
    return None if k in ("", "NA", "N A", "NONE") or re.search(r"\d{3}", k) or len(k) < 2 else VILLES.get(k, "Addis Ababa" if re.match(r"ADDIS AB", k) else propre(s).title())


def reunir(R):
    import hashlib, collections, time
    P = R.Poli(); G = medias(P); T = {}; tot = collections.Counter(); auj = time.strftime("%Y-%m-%d"); print("[et] listes", len(G), flush=True)
    for u, d in sorted(G.items(), key=lambda x: x[1]):
        f = u.split("/")[-1]
        if "System-Report-Jan" in f:   # même tableau que la liste n° 19, sans le numéro de dossier
            continue
        c, e, b = P.lire(urllib.parse.quote(u, safe=":/"), timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            print("[et]", f[:60], "HTTP", c, "pas un PDF"); continue
        L, rejet = lit_certificats(b) if re.search("(?i)contractor|consultant", f) else lit_mots(b) if "Remaining" in f else lit_tables(b); n = 0; ind = 0; J = [re.match(r"(\d{1,2})[/-](\d{1,2})[/-]20", str(g.get("date") or "").strip()) for g in L]; J = [(int(m.group(1)), int(m.group(2))) for m in J if m]; jm = sum(a > 12 for a, b in J); mj = sum(b > 12 for a, b in J); sur = not J or not jm or not mj
        for g in L:
            nom = propre(re.sub(r"\+?\d{7,}", " ", g.get("nom") or "")); k = cle(nom); r = cle(g.get("resp"))
            if len(k) < 3 or not re.search(r"[^\W\d_]{2}", k) or k in ("NA", "N A", "COMPANY NAME", "TEST"):
                tot["nom vide"] += 1; continue
            q = set(r.split()); s = bool(re.search(SOC, nom)); i = not s and (k == r or len(q) > 1 and len(q & set(k.split())) >= 2 or not re.search(METIER, nom)); n += 1; ind += i
            v = T.setdefault(k, {"nom": nom, "ind": False, "cat": [], "niv": None, "ville": None, "d": None, "p": None, "fin": None, "cert": None, "soc": s}); v["ind"] |= i
            da = date(g.get("date"), jm > mj) if sur else None
            for y in (g.get("cat"), g.get("cat2")):
                y = re.sub(r"(?i)^TER RESOURCE.*", "Water Resource Consulting Firm", propre(y)).title()
                if len(y) > 3 and y not in v["cat"]:
                    v["cat"].append(y)
            if da and (not v["p"] or da < v["p"]):
                v["p"] = da
            if not v["d"] or da and da >= v["d"]:
                v["d"] = da or v["d"]; v["ville"] = ville(g.get("ville")) or v["ville"]; v["niv"] = propre(g.get("niv")) or v["niv"]
            if g.get("fin") and g["fin"] > (v["fin"] or ""):
                v["fin"], v["cert"] = g["fin"], g.get("cert")
        print(f"[et] {f[:62]} ({d}) : {len(L)} lignes lues, {rejet} rejetées, {n} gardées dont {ind} au nom de l'exploitant ; {len(T)} noms distincts ; jour d'abord {jm}, mois d'abord {mj}", flush=True); tot["lignes"] += n
    d = R.pd.DataFrame([{"numero": "ECA-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": v["nom"], "individuelle": v["ind"] and not v["soc"], "statut": "actif" if (v["fin"] or "") >= auj else "autre", "ville": v["ville"], "activite_brute": " ; ".join(v["cat"]) or None,
        "x_niveau": v["niv"], "x_inscription_premiere": v["p"], "x_inscription_derniere": v["d"], "x_certificat": v["cert"], "x_certificat_fin": v["fin"]} for k, v in T.items()])
    d["id"] = "et:" + d["numero"]; d["pays"] = "et"; d["source"] = "Ethiopian Construction Authority, entreprises de construction inscrites"; d["licence"] = "licence non précisée"
    d["forme_brute"] = d["nom"].map(lambda n: "Private Limited Company" if re.search(r"(?i)\bP\.?\s?L\.?\s?C\b|private limited", n) else "Share Company" if re.search(r"(?i)share company|\bS\.?\s?C\.?$", n) else None)
    print("[et]", dict(tot), "; noms", len(d), "doublons", int(d["id"].duplicated().sum()), "individuelles", int(d["individuelle"].sum()), "villes", int(d["ville"].notna().sum()), "activité", int(d["activite_brute"].notna().sum()), "certificat en cours", int((d["statut"] == "actif").sum()), "formes", d["forme_brute"].value_counts().to_dict())
    print("[et] activités", d["activite_brute"].value_counts().head(12).to_dict(), "; longueurs de nom", d["nom"].str.len().describe().round(1).to_dict(), "; dates", d["x_inscription_premiere"].min(), d["x_inscription_derniere"].max(), "; noms avec chiffres longs", int(d["nom"].str.contains(r"\d{5}").sum()), "; > 70", int((d["nom"].str.len() > 70).sum()))
    return d


def ong(R, P):   # organisations étrangères de la société civile, liste de l'autorité ACSO
    import collections
    u = "https://acso.gov.et/wp-content/uploads/2026/02/List-of-Foreign-Civil-Society-Organizations-registered-in-ACSO.pdf"; c, e, b = P.lire(u, timeout=300); out = []; K = collections.Counter()
    with ouvrir(b) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    r = [str(x or "") for x in r]; K[len(r)] += 1
                    if len(r) == 8 and r[0].strip().isdigit() and r[4].strip():
                        out.append({"numero": "ACSO-" + re.sub(r"\s", "", r[4]), "nom": propre(r[1].replace("-\n", "-")) or propre(r[2]), "forme_brute": "Civil Society Organization", "statut": "autre", "date_debut": date(re.sub(r"\s+", " ", re.sub(r"(\d),\s*(\d)", r"\1, \2", r[3]))),
                            "ville": ville(re.split(r"[,\n]", r[7])[0]), "activite_brute": propre(r[5]).replace("\n", " ") or None, "individuelle": False})
            p.close()
    o = R.pd.DataFrame(out); o = o[o["nom"].str.len() > 1].drop_duplicates("numero"); o["id"] = "et:" + o["numero"]; o["pays"] = "et"; o["source"] = "Authority for Civil Society Organizations (ACSO), organisations étrangères inscrites"; o["licence"] = "licence non précisée"
    print("[et] ACSO", dict(K), len(out), "->", len(o), "dates", int(o["date_debut"].notna().sum()), "villes", int(o["ville"].notna().sum()), o["activite_brute"].value_counts().head(5).to_dict(), "longueur moyenne du nom", round(o["nom"].str.len().mean(), 1), flush=True)
    return o


def banques(R, P):   # établissements agréés par la banque centrale
    import hashlib
    out = {}
    for ch, a in (("banks", "Banque"), ("insurers", "Assurance"), ("microfinance-institute", "Microfinance"), ("capital-goods-finance", "Crédit-bail d'équipement")):
        try:
            c, e, b = P.lire(f"https://nbe.gov.et/financial-institutions/{ch}/", timeout=90)
        except Exception as x:
            print("[et] nbe", ch, type(x).__name__, str(x)[:100]); continue
        t = b.decode("utf-8", "replace"); t = t[t.find("</header>") + 1:]; n = 0
        print("   pages suivantes", sorted(set(re.findall(r'href="([^"]*(?:page|paged)[^"]*)"', t)))[:8], "formes", [re.sub(r"[^\W\d_]", "a", y)[:40] for y in re.findall(r"(?s)<h[1-6][^>]*>\s*(?:<a[^>]*>)?([^<]{4,80})<", t)][:25], "images", len(re.findall("<img", t)))
        for m in re.finditer(r"(?s)<(h[1-6]|td|strong|p|span|a|li)\b[^>]*>(.*?)</\1>", t):
            x = propre(re.sub(r"&#8217;", "'", re.sub(r"&amp;|&#038;", "&", re.sub(r"<[^>]+>", " ", m.group(2)))))
            if 6 < len(x) < 75 and re.search(r"(?i)\bS\.?\s?C\b\.?$|share company$|\b(?:bank|insurance|microfinance|micro finance|micro-finance|leasing|financing)( institutions?| company)?( \(?S\.?\s?C\.?\)?)?$", x) and not re.search(r"(?i)national bank of ethiopia|^about|governance|^list|^the |licens|^of ", x) and cle(x) not in out:
                out[cle(x)] = (x, a); n += 1
        print("[et] nbe", ch, c, len(t), "noms", n, "liens utiles", sorted(set(re.findall(r"financial-institutions/([a-z-]+)/", b.decode("utf-8", "replace"))))[:12], flush=True)
    o = R.pd.DataFrame([{"numero": "NBE-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": n, "statut": "actif", "activite_brute": a, "individuelle": False, "forme_brute": "Share Company" if re.search(r"(?i)S\.?\s?C\.?\)?$|share company", n) else None} for k, (n, a) in out.items()])
    if len(o):
        o["id"] = "et:" + o["numero"]; o["pays"] = "et"; o["source"] = "National Bank of Ethiopia, établissements agréés"; o["licence"] = "licence non précisée"
        print("[et] nbe formes", [re.sub(r"[^\W\d_]", "a", y) for y in o["nom"]][:24])
    return o


def tout(R):
    P = R.Poli(); D = []
    for f in (banques, ong):
        try:
            D.append(f(R, P))
        except Exception as x:
            print("[et]", f.__name__, "non lu :", type(x).__name__, str(x)[:150], flush=True)
    D.append(reunir(R)); d = R.pd.concat([x for x in D if len(x)], ignore_index=True); d["_c"] = d["nom"].map(cle); d = d.drop_duplicates("_c").drop(columns="_c")
    print("[et] réuni", len(d), d["source"].value_counts().to_dict(), "individuelles", int(d["individuelle"].sum())); return d


def sonde(R):
    P = R.Poli(); banques(R, P); ong(R, P); G = medias(P)
    for u in G:
        if re.search("Remaining|contractor", u):
            c, e, b = P.lire(urllib.parse.quote(u, safe=":/"), timeout=300); L, x = (lit_mots if "Remaining" in u else lit_certificats)(b); print("[et]", len(L), x, "dates", sum(bool(date(g.get("date"))) for g in L), "villes", sum(bool(ville(g.get("ville"))) for g in L), "noms", len({cle(g["nom"]) for g in L}), "fin", max(g.get("fin") or "" for g in L))
    return
    tout(R)


def recolte(R):
    d = tout(R)
    if len(d) < 12000 or d["nom"].str.len().gt(120).mean() > 0.01:
        raise RuntimeError("[et] lecture incomplète, rien n'est écrit")
    x = R.avec_ancienne("et", d)
    R.ecrire("et", x, {"source": "Ethiopian Construction Authority (entreprises inscrites) ; ACSO (organisations étrangères) ; National Bank of Ethiopia ; Banque mondiale, titulaires de contrats ; GLEIF", "licence": "licence non précisée (listes officielles publiées) ; Banque mondiale et GLEIF : voir la licence de chaque ligne", "lu_le": "2026-12-31", "partiel": True,
        "note": "Base partielle : le registre du commerce (etrade.gov.et) ne se consulte pas librement. Entreprises de construction et bureaux d'études inscrits de 2024 à 2026, organisations étrangères, établissements financiers, titulaires de contrats publics. « Actif » : certificat annuel ou agrément en cours ; sinon état inconnu. x_inscription : date d'inscription auprès de l'autorité, pas de création."})

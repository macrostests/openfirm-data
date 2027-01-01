"""Guyana : listes officielles publiées de sociétés."""
import re, html, collections, difflib, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[gy] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[gy] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[gy] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


S_LC = "Guyana, Local Content Register (Ministry of Natural Resources)"
S_NP = "Guyana, marchés publics attribués (National Procurement and Tender Administration)"
OFF = "publication officielle, licence non précisée"
MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
FORME = re.compile(r"(?i)\b(?:inc|incorporated|ltd|limited|corp|corporation|llc|plc|company|co)\b\.?")
METIER = re.compile(r"(?i)\b(?:constr\w*|contract\w*|enterpri\w*|ents?|serv\w*|suppl\w*|invest\w*|inv|general|gen|engineer\w*|eng|trading|store|stores|group|consult\w*|associates?|electric\w*|hardware|pharmac\w*|auto|transport\w*|logistics|establishment|farms?|industr\w*|solutions|systems|security|agenc\w*|international|holdings|motors?|garage|import\w*|distribut\w*|manufactur\w*|builders?|building|machin\w*|equipment|tech\w*|medical|caterers|catering|printer\w*|printing|rentals?|sawmills?|mining|marine|workshop|fabricat\w*|cooperative|co-op|society|foundation|university)\b")
ETRANGER = re.compile(r"(?i)\b(?:china|india|pvt|private|jamaica|trinidad|tobago|barbados|suriname|brazil|brasil|ltda|canada|usa|u\.s\.a?|uk|u\.k|gmbh|s\.?a\.?s|n\.v|b\.v|s\.a|a/s|aps|dubai|uae|nepal|bangladesh|miami|florida|new york|turkey|as)\b")
ABR = [(r"\b(?:CONSTR|CONST|CONSTRUC|CONSTRUCT|CONSTRUCTIONS)\b", "CONSTRUCTION"), (r"\b(?:SERV|SERVS|SERVICE|SER|SERVES)\b", "SERVICES"), (r"\b(?:GEN|GENRAL)\b", "GENERAL"), (r"\b(?:CONTR|CONT|CONTRACTOR|CONTRACTORS)\b", "CONTRACTING"), (r"\b(?:ENT|ENTS|ENTERPRISES)\b", "ENTERPRISE"), (r"\b(?:INV|INVESTMENTS|INVEST)\b", "INVESTMENT"), (r"\b(?:SUP|SUPP|SUPPLY|SUPPLIER|SUPPLIERS)\b", "SUPPLIES"), (r"\b(?:ENG|ENGR|ENGINEERS)\b", "ENGINEERING"), (r"\bLTD\b|\bLIMITED\b", "LTD"), (r"\bINCORPORATED\b", "INC"), (r"\bCOMPANY\b", "CO"), (r"\bCORPORATION\b", "CORP"), (r"\bAND\b|&", " ")]


def net(v):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(v or "")))).strip(" -–,;:*\"")


def cle(v):
    v = re.sub(r"[.'’`]", "", v.upper())
    for a, b in ABR:
        v = re.sub(a, b, v)
    return re.sub(r"[^A-Z0-9]", "", v)


def iso(v):
    m = re.search(r"([A-Za-z]{3})[a-z]* (\d{1,2}), (\d{4})", v or ""); return f"{m.group(3)}-{MOIS[m.group(1).lower()]:02d}-{int(m.group(2)):02d}" if m and m.group(1).lower() in MOIS else None


def registre_local(R, P):   # titulaires d'un certificat ; les propriétaires loueurs (personnes) ne sont pas lus ; adresse pour les sociétés seulement
    B = "https://localcontent.gov.gy/registry"; L = []
    for t in ("company", "sole_proprietor"):
        i = 0; der = 1
        while i < der and i < 200:
            i += 1; c, e, b = P.lire(f"{B}?type={t}&page={i}"); x = b.decode("utf8", "replace"); der = max([der] + [int(q) for q in re.findall(r"[?&;]page=(\d+)", x)]); z = re.findall(r'(?s)<article class="registry-card">(.*?)</article>', x)
            if c != 200 or not z:
                raise RuntimeError(f"gy : page {t} {i} inattendue, HTTP {c}, {len(b)} octets")
            for q in z:
                h = re.search(r"(?s)<h2>(.*?)</h2>", q); s = re.search(r'(?s)class="tag-list[^"]*">(.*?)</div>', q)
                L.append({"nom": net(h.group(1)) if h else None, "type": t, "cert": net(re.search(r'certificate-number">([^<]+)', q).group(1)), "fin": iso(net(re.search(r"(?s)<small>(.*?)</small>", q).group(1))) if "<small>" in q else None, "act": [a for a in map(net, re.findall(r"<span>(.*?)</span>", s.group(1))) if a and not re.match(r"\+\d", a)] if s else [], "etat": net((re.search(r'status-badge[^"]*">([^<]+)', q) or [0, ""])[1])})
        print(f"[gy] {t} : {der} pages, {sum(q['type'] == t for q in L)} certificats", flush=True)
    for q in L:
        if q["type"] == "company":
            c, e, b = P.lire("https://localcontent.gov.gy/certificate/" + urllib.parse.quote(q["cert"])); x = b.decode("utf8", "replace")
            dl = {net(a): net(d) for a, d in re.findall(r"(?s)<dt>(.*?)</dt>\s*<dd>(.*?)</dd>", x)}; q["adresse"] = dl.get("Registered address"); q["depuis"] = iso(dl.get("Valid from")); s = re.search(r'(?s)class="tag-list">(.*?)</div>', x)
            if s:
                q["act"] = [a for a in map(net, re.findall(r"<span>(.*?)</span>", s.group(1))) if a]
    print(f"[gy] états {collections.Counter(q['etat'] for q in L)} ; adresses {sum(bool(q.get('adresse')) for q in L)}", flush=True); return L


def marches(R, P):
    c, e, b = P.lire("https://www.npta.gov.gy/tenders-awarded/", timeout=300); x = b.decode("utf8", "replace"); N = {}
    l = [[net(q) for q in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; l = [q for q in l if len(q) == 10]; rejet = collections.Counter()
    if len(l) < 10000:
        raise RuntimeError(f"gy : {len(l)} marchés seulement, page jugée incomplète")
    for q in l:
        v = re.sub(r"(?i)[\s,(–-]*\b(?:lots?|lt|packages?|pkg|items?)\b\.?\s*[:#-]?\s*\(?[\dA-Z]?\d*\b.*$|[\s,(-]+L\s?\d+\b.*$|\s*\([^)]*$", "", q[2]).strip(" -–,;:.(&/") + ("." if re.search(r"(?i)\b(inc|ltd|co)\.$", q[2]) else "")
        r = "vide" if len(v) < 4 else "groupement" if re.search(r"(?i)/|\bJV\b|joint\s*venture|\bconsortium\b|\bin association\b", v) else "étranger" if ETRANGER.search(v) else "sans forme ni métier" if not (FORME.search(v) or METIER.search(v)) else "particulier" if re.match(r"(?i)(?:mr|mrs|ms|dr)\b", v) else None
        if r:
            rejet[r] += 1; continue
        m = re.fullmatch(r"(\d{1,2})/(\d{1,2})/(\d{4})", q[8]); d = f"{m.group(3)}-{int(m.group(2)):02d}-{int(m.group(1)):02d}" if m and int(m.group(2)) < 13 else None
        N.setdefault(cle(v), []).append((v, d, q[0]))
    blocs = collections.defaultdict(list); nb = len(N)
    for k in sorted(N, key=lambda k: -len(N[k])):   # variantes d'écriture d'un même nom
        p = next((a for a in blocs[k[:4]] if re.sub(r"\D", "", a) == re.sub(r"\D", "", k) and difflib.SequenceMatcher(None, a, k).ratio() >= 0.93), None)
        if p:
            N[p] += N.pop(k)
        else:
            blocs[k[:4]].append(k)
    print(f"[gy] {len(l)} marchés, rejetés {dict(rejet)}, {nb} noms, {len(N)} après rapprochement", flush=True); return N


def table(R, LC, N):
    L = {}
    for q in LC:
        k = cle(q["nom"] or "")
        if not k or k in L and L[k]["_fin"] >= (q["fin"] or ""):
            continue
        so = q["type"] == "company"; f = FORME.search(q["nom"]); ad = q.get("adresse")
        L[k] = {"_fin": q["fin"] or "", "nom": q["nom"], "forme_brute": "Company or Public Company" if so else "Sole Proprietor", "statut": "actif" if q["etat"].lower() == "active" else "autre", "individuelle": not so, "activite_brute": q["act"][0] if q["act"] else None, "x_activites": " ; ".join(q["act"])[:600] or None, "x_certificat_contenu_local": q["cert"], "x_certificat_fin": q["fin"], "source": S_LC, **({"x_adresse": ad} if so else {})}
        if so and ad and re.search(r"(?i)georgetown|linden|new amsterdam|lethem|bartica|anna regina|corriverton|rose hall|mabaruma|mahdia", ad):
            L[k]["ville"] = re.search(r"(?i)georgetown|linden|new amsterdam|lethem|bartica|anna regina|corriverton|rose hall|mabaruma|mahdia", ad).group(0).title()
    nu = lambda k: re.sub(r"(?:CO)?(?:INC|LTD|CORP)$", "", k); par = {nu(k): k for k in L}; commun = 0
    for k, z in N.items():
        x = {"x_marches_publics": str(len(z)), "x_dernier_marche": max((d for _, d, _ in z if d and d <= R.time.strftime("%Y-%m-%d")), default=None)}; j = k if k in L else par.get(nu(k))
        if j:
            L[j].update(x); commun += 1; continue
        nom = collections.Counter(v for v, _, _ in z).most_common(1)[0][0]; so = bool(re.search(r"(?i)\b(?:inc|incorporated|ltd|limited|corp|corporation|llc|plc)\b", nom))
        L[k] = {"nom": nom, "statut": "autre", "individuelle": False if so else None, "source": S_NP, **x}
    d = R.pd.DataFrame(L.values()).drop(columns="_fin", errors="ignore"); d["numero"] = ["NOM-" + k[:60] for k in L]; d["pays"] = "gy"; d["id"] = "gy:" + d["numero"]; d["licence"] = OFF; d = d.drop_duplicates("numero"); print(f"[gy] communs aux deux listes : {commun} ; {len(d)} entreprises, {d['source'].value_counts().to_dict()}, sociétés sûres {int((d['individuelle'] == False).sum())}", flush=True); return d


def recolte(R):
    P = R.Poli(); d = table(R, registre_local(R, P), marches(R, P)); d = R.avec_ancienne("gy", d)
    R.ecrire("gy", d, {"source": S_LC + " ; " + S_NP, "licence": OFF, "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "fournisseurs locaux certifiés et titulaires de marchés publics ; le registre (DCRA) n'est pas lu ; noms de marchés parfois abrégés"})


def sonde(R):   # relecture de la base écrite, sans demande au site
    R.r2().download_file("openfirm-site", "_state/europe/gy/entreprises.parquet", "/tmp/a.parquet"); d = R.pd.read_parquet("/tmp/a.parquet"); print(len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict(), d["individuelle"].value_counts(dropna=False).to_dict()); print({c: round(float(d[c].notna().mean()), 2) for c in d.columns}, "doublons id", int(d["id"].duplicated().sum()), "nom", int(d["nom"].duplicated().sum()))
    e = d[d["individuelle"].ne(True)]; print("villes", d["ville"].value_counts().head(12).to_dict()); print(e.sample(min(70, len(e)), random_state=3)["nom"].tolist())
    for s, g in e.groupby("source"):
        print(s[:40], g.sample(min(40, len(g)), random_state=5)["nom"].tolist())

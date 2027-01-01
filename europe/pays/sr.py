"""Suriname : listes officielles publiées de sociétés."""
import re, html, json, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[sr] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[sr] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[sr] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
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


H = "register.belastingdienst.sr"; U = f"https://{H}/REG/btw-register/btw"


def chaine(R):   # le serveur envoie un mauvais certificat intermédiaire : le bon est pris à l'adresse écrite dans son certificat ; racine du système, nom et dates toujours vérifiés
    import socket, ssl, subprocess, urllib.request

    def court():   # intermédiaire seul, sans les certificats croisés
        pem = subprocess.run(["openssl", "s_client", "-connect", f"{H}:443", "-servername", H], input=b"", capture_output=True, timeout=60).stdout
        t = subprocess.run(["openssl", "x509", "-noout", "-text"], input=pem, capture_output=True).stdout.decode(); q = R.get(re.search(r"CA Issuers - URI:(http\S+)", t).group(1), 60)
        c = ssl.create_default_context(); c.verify_flags &= ~ssl.VERIFY_X509_PARTIAL_CHAIN; c.load_verify_locations(cadata=q if not q.startswith(b"-----") else q.decode()); return c
    ctx = None
    for nom, f in (("intermédiaire seul", court), ("chaîne complète", lambda: R.contexte_chaine(H))):
        try:
            c = f()
            with socket.create_connection((H, 443), timeout=60) as x, c.wrap_socket(x, server_hostname=H):
                print(f"[sr] certificat vérifié ({nom})", flush=True); ctx = c; break
        except Exception as e:
            print(f"[sr] {nom} : {type(e).__name__} {str(e)[:120]}", flush=True)
        R.time.sleep(2)
    if not ctx:
        raise RuntimeError("sr : certificat du serveur non vérifiable, rien n'est lu")
    o = urllib.request.urlopen

    def f(q, *a, **k):
        u = q if isinstance(q, str) else q.full_url
        if urllib.parse.urlsplit(u).netloc == H:
            k["context"] = ctx
        return o(q, *a, **k)
    urllib.request.urlopen = f   # pour robots.txt
    P = R.Poli()   # ce lecteur ne sert qu'à ce site ; le contrôle des renvois reste en place
    for g in P.ouvre.handlers:
        if isinstance(g, urllib.request.HTTPSHandler):
            g._context = ctx
    return P


def api(P, cookie, **q):
    c, e, b = P.lire(U + "?" + urllib.parse.urlencode(q), entetes={"accept": "application/json", "content-type": "application/json", "x-requested-with": "XMLHttpRequest", "cookie": cookie})
    if c != 200 or "json" not in (e.get("Content-Type") or ""):
        raise RuntimeError(f"sr : réponse inattendue, HTTP {c}, {len(b)} octets")
    return json.loads(b)["BTW"]


def session(P):   # la page remet un cookie de session, comme à tout visiteur
    c, e, b = P.lire(U); return "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])


S_BTW = "Suriname, registre TVA (Belastingdienst, BTW Geregistreerde bedrijven)"


def lire_registre(R):
    """Recherche publique par numéro fiscal, 50 lignes par page et 10 pages au plus par recherche : le numéro est allongé d'un chiffre tant qu'il reste trop de réponses."""
    P = chaine(R); k = session(P); vus = {}; lib = {}; n = 0

    def page(f, i):
        nonlocal n
        n += 1; j = api(P, k, pagesize=50, page=i, FIN=f)
        for c, v in (j.get("dynamicschema") or {}).items():
            lib.setdefault(c, {}).update({str(x["code"]): x["label"] for x in v if "code" in x})
        l = [next(iter(q.values())) if len(q) == 1 else q for v in (j.get("_embedded") or {}).values() for q in v]
        return l, j["paging"]
    _, g = page("0", 1); total = g["totalresults"]; print(f"[sr] registre : {total} établissements annoncés (numéros contenant 0), {g['maxpages']} pages au plus", flush=True)
    file = ["1000", "2000"]; manque = 0
    while file:
        f = file.pop(0); l, g = page(f, 1); t = g["totalresults"]
        if t > 50 * min(10, g["maxpages"]) and len(f) < 10:
            file[:0] = [f + c for c in "0123456789"]; continue
        lus = len(l); vus.update({q["Vestigingsnummer"]: q for q in l}); i = 1
        while lus < t and l:
            i += 1; l, _ = page(f, i); lus += len(l); vus.update({q["Vestigingsnummer"]: q for q in l})
        manque += max(0, t - lus)
        if n > 3000:
            raise RuntimeError("sr : trop de demandes")
    print(f"[sr] {n} demandes, {len(vus)} établissements lus sur {total}, {manque} lignes manquantes ; numéros {collections.Counter(R.masque(str(q.get('FIN'))) + str(q.get('FIN'))[:1] for q in vus.values()).most_common(5)}", flush=True)
    return vus, lib, total


def table(R, vus, lib):
    net = lambda v: re.sub(r"\s+", " ", str(v or "")).strip(" ;,") or None; G = collections.defaultdict(list)
    for v, q in sorted(vus.items()):
        f = str(q.get("Rechtsvorm") or ""); ind = bool(re.search(r"(?i)eenmans|natuurlijk|persoonlijk", f)) or (not f and str(q.get("FIN") or "").startswith("1"))
        G[("V" + v.split(".")[0]) if ind or not q.get("FIN") else str(q["FIN"])].append((ind if f else (True if ind else None), q))
    L = []; A = lib.get("Bedrijfsactiviteiten", {}); RV = lib.get("Rechtsvorm", {})
    for num, z in G.items():
        ind = z[0][0]; z = [q for _, q in z]; ouv = [q for q in z if not q.get("Einddatum")]; q = (ouv or z)[0]; f = str(q.get("Rechtsvorm") or "")
        act = list(dict.fromkeys(A.get(str(a), "") for y in z for a in (y.get("Bedrijfsactiviteiten") or []))); act = [a for a in act if a]; com = list(dict.fromkeys(filter(None, (net(y.get("Vestigingsnaam")) for y in z))))
        nom = net(q.get("Belastingplichtige")) if not ind else (com[0] if com else net(q.get("Belastingplichtige"))); ad = net(q.get("Vestigingsadres")); m = re.search(r"\(([^()]+)\)\s*$", ad or "")
        r = {"numero": num, "nom": nom, "forme_brute": RV.get(f) or re.sub(r"(?<=[a-z])(?=[A-Z])", " ", f) or None, "statut": "actif" if ouv else "autre", "ville": net(m.group(1)) if m else None, "activite_brute": act[0][:200] if act else None, "individuelle": ind,
             "x_activites": " ; ".join(act)[:600] or None, "x_tva_depuis": min((y["Ingangsdatum"] for y in z if y.get("Ingangsdatum")), default=None), "x_tva_fin": None if ouv else max(y["Einddatum"] for y in z), "x_etablissements": str(len(z))}
        if not ind:
            r["x_adresse"] = ad; r["x_noms_commerciaux"] = " ; ".join(c for c in com if c.upper() != (nom or "").upper())[:300] or None
        L.append(r)
    d = R.pd.DataFrame(L); d["pays"] = "sr"; d["id"] = "sr:" + d["numero"]; d["source"] = S_BTW; d["licence"] = "publication officielle, licence non précisée"; d["date_debut"] = None; d["date_fin"] = None
    return d[d["nom"].notna()]


def sonde(R):   # relecture de la base écrite, sans demande au site
    R.r2().download_file("openfirm-site", "_state/europe/sr/entreprises.parquet", "/tmp/a.parquet"); d = R.pd.read_parquet("/tmp/a.parquet"); print(len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict(), d["individuelle"].value_counts(dropna=False).to_dict()); print({c: round(float(d[c].notna().mean()), 2) for c in d.columns}, "doublons id", int(d["id"].duplicated().sum()), "nom", int(d["nom"].duplicated().sum()))
    e = d[d["individuelle"].ne(True)]; print("villes", d["ville"].value_counts().head(12).to_dict()); print(e.sample(min(70, len(e)), random_state=3)["nom"].tolist())
    for s, g in e.groupby("source"):
        print(s[:40], g.sample(min(40, len(g)), random_state=5)["nom"].tolist())


def recolte(R):
    vus, lib, total = lire_registre(R)
    if len(vus) < 0.97 * total:
        raise RuntimeError(f"sr : lecture incomplète ({len(vus)} sur {total}), rien n'est écrit")
    d = table(R, vus, lib); print(f"[sr] {len(d)} entreprises ; formes {d['forme_brute'].value_counts().head(12).to_dict()} ; individuelles {int(d['individuelle'].fillna(False).sum())} ; statuts {d['statut'].value_counts().to_dict()}", flush=True)
    d = R.avec_ancienne("sr", d)
    R.ecrire("sr", d, {"source": S_BTW, "licence": "publication officielle, licence non précisée", "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "entreprises inscrites à la TVA, en activité ou non ; le registre du commerce (KKF) n'est pas lu"})

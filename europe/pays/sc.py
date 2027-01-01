"""Seychelles : entités agréées publiées par l'autorité financière (FSA) et répertoire officiel des produits touristiques (ministère du Tourisme),
réunis avec la base d'avant (GLEIF, marchés publics). La recherche du registre répond par une erreur 500. Ni responsables, ni guides, ni agents commissionnés : ce sont des personnes."""
import hashlib, html as H, io, re, subprocess, urllib.parse


def textes(b, n="/tmp/sc_s.pdf"):
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(n, "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", n, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def net(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"(?s)<[^>]+>", " ", x))).strip()


def voir(P, R, u, n=14, mots=None, liens=25):
    try:
        c, e, b = P.lire(u, timeout=120)
    except Exception as x:
        print("==", u[:110], type(x).__name__, str(x)[:120], flush=True); return None
    print(f"== {u[:150]} : {c}, {len(b)} o, {e.get('Content-Type')}", flush=True)
    if b[:4] == b"%PDF":
        t = textes(b); L = [l for l in t.splitlines() if l.strip()]
        print(f"   {t.count(chr(12))} p, {len(L)} lignes, Ltd {len(re.findall(r'(?i)ltd|limited', t))}", flush=True)
        for l in L[:n]:
            print("   >", l[:190], flush=True)
        return t
    t = b.decode("utf-8", "replace"); s = re.sub(r"(?is)<(script|style).*?</\1>", " ", t)
    print("   texte", net(s)[:n * 60], flush=True); L = {}
    for h, x in re.findall(r"(?is)<a\b[^>]*href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", s):
        if re.search(mots or r"(?i)list|regist|licen[cs]|compan|download|supplier|operator|pdf|xls|csv|page", h + net(x)):
            L[urllib.parse.urljoin(u, h)] = net(x)
    for h, x in list(L.items())[:liens]:
        print("   -", h[:170], "|", x[:70], flush=True)
    return t


def base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet"); a = R.pd.read_parquet("/tmp/b.parquet")
        print(f"BASE {cc} {len(a)}", a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), list(a.columns), flush=True)
    except Exception as x:
        print("BASE", cc, type(x).__name__, x, flush=True)


FSA = "FSA Seychelles, entités agréées"
TOUR = "Ministère du Tourisme des Seychelles, répertoire des produits touristiques"
DUR = "ministère du Tourisme des Seychelles, établissements durables reconnus"
SOCIETE = r"(?i)\b(?:ltd|limited|pty|proprietary|plc|inc|llc|llp|corp|company|bank|authority)\b"
ILES = {"mahe": "Mahé", "mahé": "Mahé", "praslin": "Praslin", "la digue": "La Digue", "ladigue": "La Digue"}


def cle(n):
    return re.sub(r"[^a-z0-9]", "", re.sub(r"(?i)\b(?:pty|ltd|limited|proprietary)\b", "", str(n)).lower())


def lire_fsa(P):
    L = []
    for p in ("capital-markets", "fiduciary", "international-trade-zone", "insurance", "collective-investment-scheme", "gambling", "hire-purchase-and-credit-sales"):
        t = P.lire("https://fsaseychelles.sc/regulated-entities/" + p)[2].decode("utf-8", "replace"); k = 0
        for z in re.split(r'<div class="tab-pane tab-pane[^"]*" id="tab-', t)[1:]:
            g = z.split('"')[0]
            if "representative" in g or "sub-agents" in g:   # des personnes
                continue
            for c in re.split(r'<div class="card">', z)[1:]:
                m = re.search(r"(?s)<h5>(.*?)</h5>", c)
                if not m or not net(m.group(1)):
                    continue
                a = re.search(r'(?s)fa-map"></span>(.*?)(?:<p class="bd">|$)', c); w = re.search(r'(?s)fa-globe"></span>\s*<a href="[^"]*"[^>]*>(.*?)</a>', c)
                L.append({"nom": net(m.group(1)), "activite_brute": g.replace("-", " "), "x_adresse": net(re.sub(r"<br\s*/?>", ", ", a.group(1))).strip(" ,") if a else None, "x_site": net(w.group(1)) if w else None, "source": FSA, "soc": True}); k += 1
        print(f"[sc] FSA {p} : {k}", flush=True)
    return L


def lire_tourisme(P, R):
    L = []; pages = ("directory-of-tourism-products", "sustainable-seychelles-recognition-and-certification-document")
    for p in pages:
        t = P.lire("https://tourism.gov.sc/?ova_doc=" + p)[2].decode("utf-8", "replace")
        for f in dict.fromkeys(re.findall(r"href=[\"']([^\"']+wp-content/uploads/[^\"']+\.xlsx)", t)):
            b = P.lire(re.sub(r"^https?://tourism\.gov\.sc(?::443)?", "https://tourism.gov.sc", f))[2]
            for o, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, dtype=str).items():
                if re.search(r"(?i)guide|commission|gbb", o):
                    continue
                d.columns = [re.sub(r"\s+", " ", str(c)).strip().lower() for c in d.columns]
                n = next((c for c in d.columns if c in ("operators", "operator", "business name", "name of establishment")), None)
                if not n:
                    print("[sc] feuille sans nom reconnu :", o, list(d.columns), flush=True); continue
                v = lambda r, c: re.sub(r"\s+", " ", str(r[c])).strip() if c in d.columns and isinstance(r[c], str) else None; k = 0
                for _, r in d.iterrows():
                    x = v(r, n)
                    if not x or len(x) < 2 or x.isdigit():
                        continue
                    a = v(r, "address") or v(r, "location"); ile = v(r, "island") or next((q for q in ILES if a and q in a.lower()), None)
                    act = v(r, "license type") or v(r, "category") or (o if "ertified" not in o else "Tourism establishment")
                    L.append({"nom": x, "activite_brute": act, "x_adresse": a, "x_region": ILES.get((ile or "").lower(), ile), "source": TOUR if p == pages[0] else DUR, "soc": bool(re.search(SOCIETE, x))}); k += 1
                print(f"[sc] tourisme {p[:12]} {o} : {k}", flush=True)
    return L


def recolte(R):
    P = R.Poli(); L = lire_fsa(P) + lire_tourisme(P, R); G = {}
    for r in L:
        g = G.setdefault(cle(r["nom"]) or r["nom"], dict(r, acts=[]))
        for c in ("x_adresse", "x_region", "x_site"):
            g[c] = g.get(c) or r.get(c)
        g["soc"] = g["soc"] or r["soc"]
        if r["activite_brute"] and r["activite_brute"] not in g["acts"]:
            g["acts"].append(r["activite_brute"])
    print(f"[sc] {len(L)} lignes lues, {len(G)} entreprises distinctes", flush=True)
    if len(G) < 500:
        raise RuntimeError("lecture trop courte")
    R.r2().download_file("openfirm-site", "_state/europe/sc/entreprises.parquet", "/tmp/sc_a.parquet"); a = R.pd.read_parquet("/tmp/sc_a.parquet")
    a = a[~a["source"].isin([FSA, TOUR, DUR])]; connus = {cle(n): i for i, n in zip(a["id"], a["nom"])}
    N = []; plus = {}
    for k, g in G.items():
        x = {"x_adresse": g.get("x_adresse"), "x_region": g.get("x_region"), "x_site": g.get("x_site"), "x_activites": " ; ".join(g["acts"]) or None}
        if k in connus:   # déjà connue par son identifiant LEI : complétée, pas doublée
            plus[connus[k]] = dict(x, activite_brute=x["x_activites"]); continue
        num = "L" + hashlib.sha1(k.encode()).hexdigest()[:12]
        N.append({"id": "sc:" + num, "pays": "sc", "numero": num, "nom": g["nom"], "statut": "actif", "activite_brute": g["acts"][0] if g["acts"] else None, "source": g["source"],
                  "licence": "licence non précisée (source officielle)", "individuelle": False if g["soc"] else None, **x})
    a = a.copy()
    for c in ("x_adresse", "x_region", "x_site", "x_activites"):
        a[c] = [plus.get(i, {}).get(c) for i in a["id"]]
    a["activite_brute"] = [v if isinstance(v, str) and v else plus.get(i, {}).get("activite_brute") for i, v in zip(a["id"], a["activite_brute"])]
    d = R.pd.concat([R.pd.DataFrame(N), a], ignore_index=True)
    print(f"[sc] nouvelles {len(N)}, déjà connues complétées {len(plus)}, base d'avant gardée {len(a)} ; doublons d'id {int(d['id'].duplicated().sum())} ; sources {d['source'].value_counts().to_dict()}", flush=True)
    R.ecrire("sc", d, {"source": "FSA Seychelles (entités agréées), ministère du Tourisme (répertoire, mars 2026), GLEIF, Banque mondiale", "licence": "licence non précisée (sources officielles) ; GLEIF : CC0", "lu_le": "2027-01-01", "partiel": True,
                       "note": "Listes sectorielles officielles ; le registre des sociétés n'est pas consultable en masse."})

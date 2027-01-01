"""Belize : avis officiels du registre des sociétés (sociétés radiées ou dissoutes) publiés par la Financial Services Commission. Le registre lui-même n'est pas lu."""
import re, html, json, io, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        u = urllib.parse.quote(u, safe=":/%?&=,+;~#!()"); c, e, b = P.lire(u, **k); print(f"{c} {len(b)} {e.get('Content-Type')} {u[:200]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"{type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def texte(b):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))).strip()


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def base(R, cc):
    try:
        s = R.r2_json(f"{cc}/stats.json"); print(cc, "stats", str(s)[:500])
    except Exception as x:
        print(cc, "stats", type(x).__name__, str(x)[:80])
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet"); d = R.pd.read_parquet("/tmp/b.parquet"); print(cc, len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict())
    except Exception as x:
        print(cc, "base", type(x).__name__, str(x)[:80])


def accueil(R, P, us, n=90, t=300):
    for u in us:
        c, b = lire(R, P, u)
        if c == 200 and b[:4] != b"%PDF":
            L = list(dict.fromkeys((a.replace("https://", ""), x[:60]) for a, x in liens(u, b))); print("  texte", texte(b)[:t]); print("  liens", len(L), L[:n])


def wp(R, P, site, mots):
    for q in mots:
        c, b = lire(R, P, f"{site}/wp-json/wp/v2/media?search={q}&per_page=100&_fields=source_url,date")
        if c != 200:
            return
        try:
            print("  ", q, [(x["date"][:10], x["source_url"].split("/uploads/")[-1]) for x in json.loads(b) if not re.search(r"(?i)\.(png|jpe?g|webp|gif)$", x["source_url"])][:60])
        except Exception as x:
            print("  ", type(x).__name__)

def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def voir(R, P, u, pages=(0, 1, 2), n=900):
    c, b = lire(R, P, u)
    if b[:4] != b"%PDF":
        print("  pas un PDF", texte(b)[:200]); return
    D = pdf(b); T = [p.get_text("text", sort=True) for p in D]; print("  pages", len(D), "caractères", sum(map(len, T)), "LIMITED", sum(len(re.findall(r"(?i)\b(?:ltd|limited|inc|corp|llc|s\.?a)\b", t)) for t in T), "images", sum(len(p.get_images()) for p in D))
    for i in pages:
        if i < len(T):
            print(f"  --- p{i}", re.sub(r"[ \t]{3,}", "  |  ", T[i])[:n].replace("\n", " // "))
    return T


W = "https://www.belizefsc.org.bz/wp-content/uploads/"
AVIS = "Belize, avis officiels du registre des sociétés (Gazette, Financial Services Commission)"
LIC = "Belize, Financial Services Commission, titulaires de licences"
OFF = "publication officielle, aucune licence écrite"
# fichier, série des numéros (n : registre actuel, a : ancien registre des IBC), nature de l'avis, date de l'avis
F = [("2024/01/776-of-2023-2018-dissolved-companies.pdf", "a", "dissoute", "2023-12-07"), ("2024/01/gazette-supplement-no.-2-of-2024.pdf", "a", "dissoute", "2024-01-23"), ("2024/02/gazette-supplement-no.-3-of-2024-Struck-Companies.pdf", "n", "radiée", "2024-02-21"),
     ("2025/01/gazette-supplement-no.-2-of-2025.pdf", "a", "dissoute", "2025-01-17"), ("2025/01/gazette-supplement-no.-3-of-2025.pdf", "n", "radiée", "2025-01-17"), ("2026/03/2026-Struck-Off-List-supplement-no.-2-of-2026.pdf", "n", "radiée", "2026-02-26"), ("2026/05/supplement-no.-5-of-2026.pdf", "a", "dissoute", "2026-04-13")]
DATE = re.compile(r"^(\d\d)/(\d\d)/(\d{4})$")


def cle(v):
    return re.sub(r"[^\w]", "", str(v or "").upper())


def serrer(v):
    """« S u n s h i n e I n t e r » (lettres écartées dans le fichier) redevient « Sunshine Inter »."""
    return re.sub(r"(?:(?<=\s)|^)(?:[^\W\d_]{1,2} ){5,}[^\W\d_]{1,2}(?=\s|$)", lambda m: re.sub(r"(?<=[a-z])(?=[A-Z])", " ", m[0].replace(" ", "")), v)


def lignes_page(p, serie):
    """(numéro, ancien numéro, nom, date de radiation) d'une page : colonnes de numéros repérées par leur alignement, nom à leur droite, suite du nom aux lignes d'après."""
    M = []
    for w in p.get_text("words"):   # page tournée : positions telles qu'on les lit
        import pymupdf
        r = (pymupdf.Rect(w[:4]) * p.rotation_matrix).normalize() if p.rotation else w; M.append((r[0], r[1], r[2], r[3], w[4]))
    h = [w[1] for w in M if w[4].upper() == "GAZETTE"]
    M = sorted((w for w in M if not any(abs(w[1] - y) < 4 for y in h)), key=lambda w: (round(w[1]), w[0])); num = re.compile(r"^\d{9}$" if serie == "n" else r"^(?:\d{1,3}(?:,\d{3})+|\d{1,6})$")
    C = [w for w in M if num.match(w[4]) and not any(abs(v[1] - w[1]) < 3 and -1 < w[0] - v[2] < 9 for v in M if v is not w)]
    if not C:
        return [], 0
    def pres(i):
        return [sum(abs(v[i] - w[i]) < 3 for v in C) for w in C]
    s = max(2, 0.2 * len(C)) if len(C) > 3 else 1; C = [w for w, a, b in zip(C, pres(0), pres(2)) if max(a, b) >= s]
    G = []   # colonnes
    for w in sorted(C, key=lambda w: w[0]):
        if G and w[0] - G[-1][0] < 45:
            G[-1][1].append(w)
        else:
            G.append([w[0], [w]])
    out = []; perdus = 0
    for k, (x, L) in enumerate(G):
        L.sort(key=lambda w: w[1]); d = max(w[2] for w in L); f = G[k + 1][0] - 2 if k + 1 < len(G) else 1e9
        Z = [w for w in M if w[0] >= d - 1 and w[0] < f and w not in L]
        anciens = [min((v for v in Z if abs(v[1] - w[1]) < 4), key=lambda v: v[0], default=None) for w in L]; a = [v[0] for v in anciens if v and re.fullmatch(r"\d{1,6}", v[4])]
        m = sorted(a)[len(a) // 2] if serie == "n" and len(a) > 0.3 * len(L) else None
        for i, w in enumerate(L):
            bas = L[i + 1][1] - 4 if i + 1 < len(L) else w[1] + 30
            q = sorted((v for v in Z if w[1] - 4 <= v[1] < min(bas, w[1] + 48)), key=lambda v: (round((v[1] - w[1]) / 5), v[0])); anc = dt = None; n = []
            for v in q:
                j = DATE.match(v[4])
                if j:
                    dt = f"{j[3]}-{j[2]}-{j[1]}"
                elif m is not None and abs(v[1] - w[1]) < 4 and abs(v[0] - m) < 14 and re.fullmatch(r"\d{1,6}", v[4]) and not n:
                    anc = v[4]
                else:
                    j = re.search(r"(\d\d)/(\d\d)/(\d{4})$", v[4]); n.append(v[4][:j.start()] if j else v[4]); dt = f"{j[3]}-{j[2]}-{j[1]}" if j else dt
            out.append((w[4].replace(",", ""), anc, serrer(re.sub(r"\s+", " ", " ".join(n)).strip()), dt)); perdus += not n
    return out, perdus


def listes(R, P):
    """Toutes les sociétés des avis, une ligne par société."""
    T = []
    for f, serie, nature, jour in F:
        c, b = lire(R, P, W + f); n = v = 0
        if b[:4] != b"%PDF":
            raise RuntimeError(f"fichier absent : {f}")
        D = pdf(b)
        for p in D:
            L, q = lignes_page(p, serie); n += len(L); v += q; T += [(serie, a, b_, nom, d, nature, jour) for a, b_, nom, d in L if nom and not re.match(r"(?:BELIZE )?GAZETTE\b|the Belize Companies Act|[\d ]+$", nom)]
        print(f"[bz] {f} : {len(D)} pages, {n} numéros, {v} sans nom", flush=True)
    return R.pd.DataFrame(T, columns=["serie", "num", "ancien", "nom", "fin", "nature", "avis"])


def base_avis(R, P):
    d = listes(R, P); d["cle"] = d["nom"].map(cle); d = d[d["cle"].str.len() > 2]
    d.loc[d["nature"].eq("radiée") & d["fin"].isna(), "fin"] = d["avis"]
    d = d.sort_values("avis", kind="stable"); N = d[d["serie"] == "n"]; A = d[d["serie"] == "a"]
    n = N.groupby("num").agg(nom=("nom", "last"), cle=("cle", "last"), ancien=("ancien", "first"), fin=("fin", "first"), nature=("nature", "last"), avis=("avis", "last")).reset_index()
    a = A.groupby(["num", "cle"]).agg(nom=("nom", "last"), fin=("fin", "first"), nature=("nature", "last"), avis=("avis", "last")).reset_index()
    seul = set(a["cle"][~a["cle"].duplicated(keep=False)]) & set(n["cle"][~n["cle"].duplicated(keep=False)]); pont = a[a["cle"].isin(seul)].set_index("cle")
    print(f"[bz] registre actuel {len(n)}, ancien registre {len(a)}, dans les deux {len(seul)}", flush=True)
    for c, s in (("ancien", "num"), ):
        n[c] = n[c].fillna(n["cle"].map(pont[s]))
    n["nature"] = n["nature"].where(~n["cle"].isin(seul), "dissoute"); a = a[~a["cle"].isin(seul)].copy(); a["ancien"] = a["num"]
    n["numero"] = n["num"]; double = a["num"].duplicated(keep=False); print(f"[bz] anciens numéros portés par plusieurs noms : {int(double.sum())}", flush=True)
    import hashlib
    a["numero"] = ["IBC-" + x + ("-" + hashlib.sha1(k.encode()).hexdigest()[:6] if t else "") for x, k, t in zip(a["num"], a["cle"], double)]
    o = R.pd.concat([n, a], ignore_index=True); o["statut"] = "radie"; o["source"] = AVIS; o["numero_registre"] = o["numero"].where(o["numero"].str.match(r"\d{9}$"), o["num"])
    c, b = lire(R, P, W + "2025/12/Gazette-Extraordinary-Court-and-Administrative-Restorations-30-DECEMBER-2025.pdf")
    if b[:4] == b"%PDF":
        r = re.findall(r"\b(\d{9})\s+(\d{1,6})\b", " ".join(p.get_text("text", sort=True) for p in pdf(b))); m = (o["numero"].isin({x for x, _ in r}) | o["ancien"].isin({y for _, y in r})) & (o["avis"] < "2025-12-30"); o.loc[m, "statut"] = "actif"; o.loc[m, "fin"] = None; print(f"[bz] rétablies : {len(r)} dans l'avis, {int(m.sum())} retrouvées", flush=True)
    c, b = lire(R, P, W + "2024/01/licensedb1.csv")
    if c == 200:
        l = R.pd.read_csv(io.BytesIO(b), dtype=str, encoding="utf8", encoding_errors="replace").fillna(""); x = l["Licensee"].str.strip(); l = l[x.str.contains(r"(?i)\b(?:ltd|limited|inc|corp|corporation|llc|s\.?a\.?|plc)\b\.?\s*$") & ~x.str.contains(r"(?i)incorrect|test|duplicate")].copy(); l["nom"] = l["Licensee"].str.replace(r"\s+", " ", regex=True).str.strip(); l["cle"] = l["nom"].map(cle); l = l.sort_values("License_Category", ascending=False, kind="stable").drop_duplicates("cle"); l = l[~l["cle"].isin(set(o["cle"]))]
        l = R.pd.DataFrame({"numero": ["FSC-" + hashlib.sha1(k.encode()).hexdigest()[:10] for k in l["cle"]], "nom": l["nom"], "cle": l["cle"], "statut": "autre", "source": LIC, "activite_brute": l["License_Category"].replace("", None)}); print(f"[bz] titulaires de licences en plus : {len(l)}", flush=True); o = R.pd.concat([o, l], ignore_index=True)
    o = o.rename(columns={"fin": "date_fin", "ancien": "x_ancien_numero", "nature": "x_avis", "avis": "x_date_avis"}); o["pays"] = "bz"; o["id"] = "bz:" + o["numero"]; o["licence"] = OFF; o["individuelle"] = False
    return o.drop_duplicates("id")


def sonde(R):
    P = R.Poli(); D = pdf(lire(R, P, W + F[-1][0])[1]); print([(p.rotation, tuple(round(x) for x in p.rect), len(p.get_text("words"))) for p in D][:8], [tuple(w[:5]) for w in D[3].get_text("words")][:12]); o = base_avis(R, P); print(len(o), o["source"].value_counts().to_dict(), o["statut"].value_counts().to_dict(), o["date_fin"].str[:7].value_counts().head(25).to_dict())
    L = o["nom"].str.len(); print("longueurs", L.describe().to_dict(), "sans suffixe", int((~o["nom"].str.contains(r"(?i)(?:ltd|limited|inc|corp|corporation|llc|l\.l\.c|s\.?a|co|company|plc|p\.l\.l\.c|incorporated|ag|gmbh|foundation)\W*$")).sum()))
    print(o[o["x_date_avis"].eq("2026-04-13")].sample(30, random_state=1)[["numero", "x_ancien_numero", "nom", "date_fin", "x_avis"]].to_string())
    print(o.loc[L.sort_values(ascending=False).index[:12], ["numero", "nom"]].values.tolist()); print(o[~o["nom"].str.contains(r"(?i)(?:ltd|limited|inc|corp|corporation|llc|l\.l\.c|s\.?a|co|company|plc|p\.l\.l\.c|incorporated)\W*$")].sample(40, random_state=2)[["numero", "nom"]].values.tolist())


def recolte(R):
    P = R.Poli(); o = base_avis(R, P)
    try:   # identifiants LEI déjà connus
        R.r2().download_file("openfirm-site", "_state/europe/bz/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); a = a[a["lei"].notna()]; a = a.assign(k=a["nom"].map(cle)).drop_duplicates("k", keep=False).set_index("k"); o["lei"] = o["cle"].map(a["lei"]); print(f"[bz] identifiants LEI rattachés : {int(o['lei'].notna().sum())}", flush=True)
    except Exception as e:
        print("[bz] base d'avant :", type(e).__name__, flush=True)
    if len(o) < 25000 or o["nom"].str.len().median() > 45:
        raise RuntimeError("lecture des avis incomplète")
    o = R.avec_ancienne("bz", o.drop(columns=["cle", "num", "serie"], errors="ignore")); R.ecrire("bz", o, {"source": AVIS + " ; GLEIF", "licence": OFF, "lu_le": "2027-01-01", "partiel": True, "note": "sociétés radiées ou dissoutes annoncées de 2023 à 2026, titulaires de licences et LEI ; les sociétés actives du registre ne sont pas lues"})

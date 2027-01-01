"""Tadjikistan : base PARTIELLE. Le registre d'État unique (comité fiscal) n'est plus servi : registry.andoz.tj n'existe plus dans le DNS (01.01.2027), andoz.tj ne répond pas à GitHub.
Listes officielles lues : producteurs du Portail commercial (ministère du Développement économique et du Commerce), exportateurs de l'Agence pour l'exportation (export.tj),
établissements financiers, assureurs et auditeurs agréés (Banque nationale). Les titulaires de contrats de la Banque mondiale de la base d'avant sont gardés.
Dirigeants, téléphones et courriels jamais gardés. gumruk.tj (registres de la douane) : page de vérification anti-robot le 01.01.2027, ne pas lire."""
import re, hashlib, html as H, urllib.parse, time

txt = lambda c: re.sub(r"\s+", " ", re.sub("[\u200b\ufeff\xa0]", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))))).strip()
lignes = lambda x: [[txt(t) for t in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
FORMES = [("Филиал", r"ФИЛИАЛ"), ("Представительство", r"ПРЕДСТАВИТЕЛЬСТВО"), ("ГУП", r"ГУП|КВД|КФД|КДФ"), ("ООО", r"[OО]{3}|ҶДММ|ҶММ|ЖДММ|ЖММ|ДЖММ|JDMM|LLC"), ("ЗАО", r"ЗАО|ҶСП"), ("ОАО", r"ОАО|ОАЗО|ОЗАО|ҶСК"), ("МКФ", r"МКФ")]
VIDE = re.compile(r"\b(?:" + "|".join(f for _, f in FORMES) + r"|МДО|МКО|КМ|ВМ)\b")
SRC = {"tt": "Portail commercial du Tadjikistan, producteurs (tajtrade.tj)", "ex": "Agence pour l'exportation du Tadjikistan, exportateurs (export.tj)", "bn": "Banque nationale du Tadjikistan, organismes agréés (nbt.tj)"}


def haut(n):   # lettres latines glissées dans un nom en cyrillique
    n = n.upper(); return n.translate(str.maketrans("OACEHKMPTX", "ОАСЕНКМРТХ")) if re.search("[А-Я]", n) else n


def cle(n):
    n = haut(n); c = re.sub(r"[\W_]", "", VIDE.sub(" ", n)); return c if len(c) >= 2 else re.sub(r"[\W_]", "", n)


def forme(n):
    return next((f for f, m in FORMES if re.search(r"(?<!\w)(?:" + m + r")(?!\w)", haut(n))), None)


def ville(a):
    m = re.search(r"(?:\bг\.|\bгород|ш\.)\s*([А-ЯЁӢӮҚҒҲҶ][\w-]+)", a or "") or re.search(r"\b(Душанбе|Худжанд|Куляб|Бохтар|Хорог)\b", a or ""); return m.group(1) if m else None


def lire(P, u):
    for k in (0, 20, 60):
        time.sleep(k)
        try:
            c, e, b = P.lire(u, timeout=90)
        except OSError as x:
            print(f"[tj] {type(x).__name__}, nouvel essai", flush=True); continue
        if len(b) < 15000 and re.search(rb"(?i)one moment|being verified", b):
            h = urllib.parse.urlsplit(u).netloc; P.morts[h] = "page de vérification"; raise RuntimeError(h + " : page de vérification anti-robot, arrêt")
        if c == 200:
            return b.decode("utf-8", "replace")
        if c == 404:
            return None
    raise RuntimeError("lecture impossible : " + u[:80])


def producteurs(P):
    out = {}
    for r in lignes(lire(P, "https://tajtrade.tj/menu/40?l=ru")):
        if len(r) == 3 and r[0].isdigit() and len(r[1]) > 2:
            out.setdefault((cle(r[1]), r[2].upper()), {"s": "tt", "nom": r[1], "ville": re.sub(r"\s+район$", "", r[2]) or None, "statut": "autre"})
    if len(out) < 2500:
        raise RuntimeError(f"liste trop courte : {len(out)}")
    return list(out.values())


def exportateurs(P):
    x = lire(P, "https://export.tj/ru/companies"); N = sorted({int(n) for n in re.findall(r"/ru/company/(\d+)", x)}); out = []
    for n in range(1, max(N) + 1):
        y = lire(P, f"https://export.tj/ru/company/{n}")
        d = {r[0]: r[1] for r in lignes(y or "") if len(r) == 2}; nom = d.get("Название на русском") or d.get("Название на таджикском") or d.get("Название на английском")
        if nom and len(nom) > 2 and not re.search(r"(?i)статистик", nom):
            v = re.sub(r"(?i)^\s*район\s+|\s+район\s*$", "", (d.get("Город") or "").split(",")[0]).strip(); out.append({"s": "ex", "nom": nom, "num": f"EX-{n}", "ville": re.sub(r"^(?:г\.|город|ш\.)\s*", "", v) if v and v != "-" else ville(d.get("Регион")), "statut": "autre",
                        "x_region": d.get("Регион"), "x_adresse": d.get("Адрес"), "x_nom_tadjik": d.get("Название на таджикском"), "x_nom_anglais": d.get("Название на английском")})
    print(f"[tj] exportateurs : {len(N)} liens, {len(out)} fiches lues", flush=True)
    return out


def banque(P):
    out = {}; B = "https://nbt.tj/ru/"
    for u, t, st in (("banking_system/banks.php", "Банк", "actif"), ("banking_system/tashkilot_amonatii_karzii_khurd.php", "Микрокредитная депозитная организация", "actif"), ("banking_system/tashkilot_karzii_khurd.php", "Микрозаймовая организация", "actif"),
                     ("banking_system/fondhoi_karzii_khurd.php", "Микрозаймовый фонд", "actif"), ("sugurta/insurance_companies.php", "Страховая организация", "actif"), ("banking_system/audit_list.php", "Аудиторская организация", "actif"),
                     ("banking_system/tashkilothoi_karzii_dar_holati_barhamdi_karordoshta.php", "Кредитная организация в стадии ликвидации", "autre")):
        n = 0; q = None
        for r in lignes(lire(P, B + u) or ""):
            if len(r) >= 3 and re.fullmatch(r"\d+\.?", r[0]) and len(r[1]) > 3:
                q = {"s": "bn", "nom": r[1], "ville": None, "statut": st, "activite_brute": t}; n += 1
                if "audit" in u:
                    q["x_adresse"] = re.split(r"(?i)\s*(?:тел|phone|факс|web|e.?mail)", r[3])[0].strip(" ,;") if len(r) > 3 else None
                    if re.search(r"(?i)pakistan|пакистан|карачи", r[3] if len(r) > 3 else ""):
                        q = None; continue
                out.setdefault(cle(r[1]), q)
            elif q and len(r) >= 2 and re.match(r"(?i)адрес|суроға|address", r[0]):
                q["x_adresse"] = r[1]
        print(f"[tj] banque nationale, {u.split('/')[-1]} : {n}", flush=True)
        if not n and "banks" in u:
            raise RuntimeError("liste des banques vide")
    for q in out.values():
        q["ville"] = ville(q.get("x_adresse"))
    return list(out.values())


def reunir(R):
    P = R.Poli(); L = producteurs(P); par = {}; print(f"[tj] producteurs : {len(L)}", flush=True)
    for q in L:
        q["num"] = "TT-" + hashlib.sha1((cle(q["nom"]) + "|" + (forme(q["nom"]) or "") + "|" + (q["ville"] or "").upper()).encode()).hexdigest()[:12]; par.setdefault(cle(q["nom"]), []).append(q)
    for f in (exportateurs, banque):
        try:
            A = f(P)
        except Exception as e:   # une source muette ne bloque pas : ses lignes d'avant sont gardées
            print(f"[tj] {f.__name__} non lu : {type(e).__name__} {str(e)[:120]}", flush=True); continue
        m = 0
        for q in A:
            c = [p for p in par.get(cle(q["nom"]), []) if p["s"] != q["s"]]
            if len(c) == 1 and len(cle(q["nom"])) > 3 and (not q["ville"] or not c[0]["ville"] or q["ville"][:4].upper() == c[0]["ville"][:4].upper()):   # même société déjà dans la liste : complétée
                m += 1
                for k, v in q.items():
                    if k.startswith("x_") or k == "activite_brute":
                        c[0].setdefault(k, v)
                if q["statut"] == "actif":
                    c[0]["statut"] = "actif"
                continue
            q.setdefault("num", "BN-" + hashlib.sha1(cle(q["nom"]).encode()).hexdigest()[:12]); L.append(q); par.setdefault(cle(q["nom"]), []).append(q)
        print(f"[tj] {f.__name__} : {len(A)} lues, {m} déjà dans la liste", flush=True)
    d = R.pd.DataFrame(L).drop_duplicates("num"); d["forme_brute"] = d["nom"].map(forme); d["source"] = d["s"].map(SRC); d["licence"] = "licence non précisée"; d["individuelle"] = False; d["pays"] = "tj"; d["numero"] = d["num"]; d["id"] = "tj:" + d["num"]
    for c in R.COLS + [k for k in d.columns if k.startswith("x_")]:
        if c not in d.columns:
            d[c] = None
        if c != "individuelle":
            d[c] = d[c].where(d[c].notna() & ~d[c].isin(["", "-", "—"]), None)
    X = [c for c in d.columns if c.startswith("x_")]; print(f"[tj] {len(d)} lignes ; remplissage " + " ".join(f"{c} {int(d[c].notna().sum())}" for c in ["nom", "forme_brute", "ville", "activite_brute"] + X), flush=True)
    return d[R.COLS + X]


def sonde(R):
    d = reunir(R)
    for s, g in d.groupby("source"):
        print("==", s, len(g), g["ville"].value_counts().head(12).to_dict())
        for r in g.head(70 if "nbt" in s else 12)[["nom", "forme_brute", "ville", "activite_brute", "x_adresse"]].values.tolist():
            print("  ", r)
    print(R.avec_ancienne("tj", d)["source"].value_counts().to_dict())


def recolte(R):
    d = R.avec_ancienne("tj", reunir(R))
    R.ecrire("tj", d, {"source": "Listes officielles : Portail commercial (producteurs), Agence pour l'exportation, Banque nationale ; Banque mondiale (contrats)", "licence": "licence non précisée (listes officielles) ; CC BY 4.0 (Banque mondiale)", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "partiel : registre du comité fiscal non accessible ; numéro interne ; noms en russe pour les producteurs, en caractères latins pour les contrats de la Banque mondiale, d'où de possibles doublons"})

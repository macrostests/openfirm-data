"""Égypte : le registre du commerce n'est ouvert qu'aux comptes de l'administration numérique. Base réunie à partir de listes publiques :
importateurs autorisés (NFSA, numéro fiscal), établissements de la loi 5/2015 (fédération des industries, FEI), agences de voyages (ETAA), registres de l'autorité financière (FRA)."""
import collections, hashlib, io, subprocess, sys, unicodedata
import re, html, json, time, urllib.parse, urllib.request, urllib.error

REFUS = set()


def page(R, u, montrer=True, mots=None):
    """Une demande, robots.txt d'abord ; arrêt sur le site au premier refus ou captcha."""
    h = urllib.parse.urlsplit(u).netloc
    if h in REFUS:
        print("  (site arrêté)", u[:120]); return None
    try:
        if not R.permis(u):
            print("  robots.txt interdit ou illisible", u[:140]); return None
        time.sleep(1.1)
        q = urllib.request.Request(u, headers=R.UA)
        with urllib.request.urlopen(q, timeout=45) as x:
            b = x.read(15_000_000); ct = x.headers.get("Content-Type"); f = x.geturl()
    except urllib.error.HTTPError as e:
        print("  HTTP", e.code, u[:140])
        if e.code in (403, 429):
            REFUS.add(h)
        return None
    except Exception as e:
        print("  échec", type(e).__name__, str(e)[:110], u[:140])
        return None
    s = b.decode("utf-8", "replace") if "html" in (ct or "") or "json" in (ct or "") or "xml" in (ct or "") else ""
    print("  200", len(b), ct, u[:140], "->", f[:120] if f != u else "=", "CAPTCHA" if re.search("captcha", s, re.I) else "")
    if s and montrer:
        t = re.search(r"<title[^>]*>(.*?)</title>", s, re.S | re.I); print("    titre", html.unescape(t.group(1)).strip()[:100] if t else None)
        L = [(html.unescape(re.sub(r"<[^>]+>|\s+", " ", b_)).strip()[:50], a) for a, b_ in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s, re.S | re.I)]
        M = mots or r"xls|pdf|csv|director|member|compan|factor|export|import|search|list|register|دليل|شركات|مصانع|قائمة|بحث|أعضاء|سجل|مصدر|استعلام"
        vus = []
        for x in L:
            if re.search(M, " ".join(x), re.I) and x[1] not in [v[1] for v in vus]:
                vus.append(x)
        print("    liens", len(L), *[f"\n      {a} | {b_[:150]}" for a, b_ in vus[:28]])
    return s or b


def propre(s):
    s = unicodedata.normalize("NFKC", html.unescape(re.sub(r"<[^>]+>", " ", str(s or ""))))
    s = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u0640]", "", s); s = re.sub(r"\s+", " ", s).strip(" -–_.،,|*")
    return s or None


def cle(s):
    s = re.sub(r"[\u064b-\u065f]", "", str(s or "").upper()); s = re.sub("[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[^\w]+", " ", s).strip(); s = re.sub(r"^(شركه|مؤسسه|مصنع) ", "", s)
    return re.sub(r"\s+", "", s)


FORMES = [(r"ش ?\.? ?ذ ?\.? ?م ?\.? ?م|ذات مسئ?ؤ?[وي]+ل[يى]ة محدودة|\bL\.? ?L\.? ?C\b", "ش.ذ.م.م"), (r"ش ?\. ?م ?\. ?م|شركة مساهمة|\bS\.? ?A\.? ?E\b", "ش.م.م"), (r"توص[يى]ة بالاسهم|توص[يى]ة بالأسهم", "توصية بالأسهم"),
          (r"توص[يى]ة بس[يى]طة", "توصية بسيطة"), (r"شركة تضامن|تضامن$", "تضامن"), (r"شركة الشخص الواحد", "شركة الشخص الواحد"), (r"^جمع[يى]ة", "جمعية"), (r"صندوق", "صندوق")]
MOTS = r"شرك|شركاه|مؤسس|مصنع|مصانع|للاست|والاست|استيراد|تصدير|للتجار|تجارة|التجاري|للصناع|صناعة|صناعات|توزيع|تور|سياح|جروب|مجموعة|جمعي|صندوق|بنك|فندق|للأغذ|للاغذ|غذائ|للتسويق|للتوريد|مكتب|هيئة|اخوان|أولاد|وشر|ترافيل|فارم|للأدوية|للخدم|للمواد|للزيوت|للحوم|الدولي|العالمي|ش\.|[A-Za-z]{3}|إيجيبت|ايجيبت|تريد|فود"


def forme_de(n):
    return next((f for m, f in FORMES if re.search(m, n or "")), None)


def glyphes(police):
    """Glyphe -> texte, par la table des caractères puis par les substitutions arabes (GSUB) de la police jointe au PDF."""
    from fontTools.ttLib import TTFont
    T = TTFont(io.BytesIO(police)); m = {}
    for t in T["cmap"].tables:
        for u, g in t.cmap.items():
            m.setdefault(g, unicodedata.normalize("NFKC", chr(u)))
    L = T["GSUB"].table.LookupList.Lookup if "GSUB" in T else []
    for _ in range(5):
        n = len(m)
        for k in L:
            for st in k.SubTable:
                st = getattr(st, "ExtSubTable", st); ty = st.LookupType
                if ty == 1:
                    for a, b in st.mapping.items():
                        if a in m:
                            m.setdefault(b, m[a])
                elif ty == 2:
                    for a, b in st.mapping.items():
                        if a in m and b:
                            m.setdefault(b[0], m[a]); [m.setdefault(x, "") for x in b[1:]]
                elif ty == 3:
                    for a, b in st.alternates.items():
                        if a in m:
                            [m.setdefault(x, m[a]) for x in b]
                elif ty == 4:
                    for a, ls in st.ligatures.items():
                        for l in ls:
                            c = [a, *l.Component]
                            if all(x in m for x in c):
                                m.setdefault(l.LigGlyph, "".join(m[x] for x in c))
        if len(m) == n:
            break
    return {T.getGlyphID(g): t for g, t in m.items()}


def importateurs(R):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber", "fonttools", "pypdf"], check=True); import pdfplumber, pypdf
    s = page(R, "https://www.nfsa.gov.eg/", montrer=False) or ""
    a = next(a for a in re.findall(r'<a[^>]+href="([^"#]+)"', s) if "الواردات" in urllib.parse.unquote(a) and "القائم" in urllib.parse.unquote(a))
    q = page(R, urllib.parse.urljoin("https://nfsa.gov.eg/", html.unescape(a)), montrer=False) or ""
    u = next(urllib.parse.urljoin("https://nfsa.gov.eg/", x).replace("http://", "https://") for x in re.findall(r'href="([^"]+\.pdf)"', q, re.I) if "MyWebMedia" in x or "IMP" in x.upper())
    b = page(R, u, montrer=False); G = {}
    pdf = pypdf.PdfReader(io.BytesIO(b)); date = str(pdf.metadata.get("/CreationDate") or "")[2:10]
    for p in pdf.pages:
        for o in (p["/Resources"].get("/Font") or {}).values():
            o = o.get_object(); n = o["/BaseFont"].lstrip("/")
            if n not in G and "/DescendantFonts" in o:
                f = o["/DescendantFonts"][0].get_object()["/FontDescriptor"].get_object().get("/FontFile2")
                try:
                    G[n] = glyphes(f.get_object().get_data()) if f else {}
                except Exception as e:
                    G[n] = {}; print("  police", n, type(e).__name__)
    print("  polices", {k: len(v) for k, v in G.items()}); X = []; rate = collections.Counter(); ici = [0]

    def texte(chars):
        C = []
        for c in chars:
            m = re.fullmatch(r"\(cid:(\d+)\)", c["text"]); t = c["text"]
            if m:
                t = G.get(c["fontname"], {}).get(int(m.group(1)))
                if t is None:
                    rate[(c["fontname"], m.group(1))] += 1; t = "\ufffd"
            C.append((c["top"], (c["x0"] + c["x1"]) / 2, unicodedata.normalize("NFKC", t)))
        C.sort(); lignes = []
        for y, x, t in C:
            if not lignes or y - lignes[-1][0] > 4:
                lignes.append((y, []))
            lignes[-1][1].append((x, t))
        r = []
        for _, l in lignes:
            l.sort(key=lambda z: -z[0]); T = [t for _, t in l]; o = []; i = 0
            while i < len(T):   # les suites latines et les nombres se lisent dans l'autre sens
                if re.match(r"[A-Za-z0-9]", T[i] or " "):
                    j = i
                    while j + 1 < len(T) and re.fullmatch(r"[A-Za-z0-9&.,'’/+() \-]*", T[j + 1] or ""):
                        j += 1
                    while j > i and not re.match(r"[A-Za-z0-9.)]", T[j] or ""):
                        j -= 1
                    o += T[i:j + 1][::-1]; i = j + 1
                else:
                    o.append(T[i]); i += 1
            r.append("".join(o))
        return " ".join(r)
    with pdfplumber.open(io.BytesIO(b)) as d:
        for P in d.pages:
            for tb in P.find_tables():
                for rg in tb.rows:
                    c = [texte([k for k in P.chars if z[0] <= (k["x0"] + k["x1"]) / 2 < z[2] and z[1] <= (k["top"] + k["bottom"]) / 2 < z[3]]) if z else "" for z in rg.cells]
                    n = re.sub(r"\D", "", c[0]) if len(c) == 4 else ""
                    if len(n) >= 7:
                        X.append((n, propre(c[2]), propre(c[1])))
                    else:
                        ici[0] += 1
            P.close()
    print("  importateurs", len(X), "numéros distincts", len({x[0] for x in X}), "longueurs", collections.Counter(len(x[0]) for x in X).most_common(5), "lignes écartées", ici[0], "glyphes inconnus", sum(rate.values()), rate.most_common(12))
    print("  noms vides", sum(not x[1] for x in X), "avec glyphe inconnu", sum("\ufffd" in (x[1] or "") for x in X), "avec marque", sum(bool(x[2]) for x in X)); M = collections.Counter(w for x in X for w in (x[1] or "").split())
    print("  mots les plus fréquents", [(w, k) for w, k in M.most_common(60) if k >= 40])
    iso = f"{date[:4]}-{date[4:6]}-{date[6:8]}"
    return [{"numero": n, "nom": m, "statut": "actif", "x_marque": q, "x_numero_fiscal": n if len(n) == 9 else None, "x_licence": "importateur alimentaire autorisé (NFSA), liste du " + iso, "source": "NFSA, liste des importateurs alimentaires autorisés, " + iso} for n, m, q in X if m]


def fei(R):
    O = []; n = 1; der = 1
    while n <= der:
        s = page(R, f"https://www.fei.org.eg/ar/law5/search?page={n}", montrer=False)
        if not s:
            raise RuntimeError(f"FEI : page {n} non lue")
        der = max([der, *map(int, re.findall(r"[?&;]page=(\d+)", s))])
        for c in re.split(r'<div class="card">', s)[1:]:
            v = lambda l: propre((re.search(l + r"\s*:?\s*</strong>(.*?)</p>", c, re.S) or [0, ""])[1])
            nom = v("اسم المنشئة")
            if not nom:
                continue
            T = re.findall(r"<tbody>(.*?)</tbody>", c, re.S); L = [[propre(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for t in T[:1] for r in re.findall(r"<tr>(.*?)</tr>", t, re.S)]
            K = [[propre(x) for x in re.findall(r"<td[^>]*>(.*?)</td>", r, re.S)] for t in T[1:2] for r in re.findall(r"<tr>(.*?)</tr>", t, re.S)]
            F = sorted(x[4] for x in K if len(x) > 4 and re.fullmatch(r"\d{4}-\d\d-\d\d", x[4] or "")); pr = list(dict.fromkeys(x[1] for x in L if len(x) > 1 and x[1])); ty = list(dict.fromkeys(x[1] for x in K if len(x) > 1 and x[1]))
            O.append({"nom": nom, "ville": v("المدينة"), "x_adresse": v("العنوان"), "activite_brute": v("القطاع"), "x_produits": " ; ".join(pr[:25])[:900] or None, "x_licence": ("FEI : " + ", ".join(ty[:4]) + (f", valable jusqu'au {F[-1]}" if F else "")) if ty else None,
                      "statut": "actif" if F and F[-1] >= time.strftime("%Y-%m-%d") else "autre", "source": "Fédération des industries égyptiennes (FEI), établissements de la loi 5/2015"})
        n += 1
    print("  FEI pages", der, "établissements", len(O), "villes", len({x["ville"] for x in O}), "secteurs", len({x["activite_brute"] for x in O}), "actifs", sum(x["statut"] == "actif" for x in O)); return O


def etaa(R):
    s = page(R, "https://www.etaa-egypt.org/SitePages/Companies.aspx", montrer=False) or ""; S = max(re.findall(r"<select.*?</select>", s, re.S), key=len); o = [(a.strip(), propre(b)) for a, b in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', S, re.S)]
    o = [(a, b) for a, b in o if re.fullmatch(r"\d+", a) and a not in ("0", "-1") and b]; print("  ETAA", len(o), "identifiants distincts", len({a for a, _ in o}), "longueurs", collections.Counter(len(a) for a, _ in o).most_common(5), "bornes", min((int(a) for a, _ in o), default=0), max((int(a) for a, _ in o), default=0))
    return [{"numero": "etaa-" + a, "nom": b, "statut": "actif", "activite_brute": "وكالة سفر وسياحة", "x_licence": "agence de voyages (ETAA)", "source": "ETAA, répertoire des agences de voyages"} for a, b in o]


FRA = [("سجلات-لشركات-التمويل", "التمويل"), ("تسجيل-و-تحديث-سجلات-لشركات-سوق-المال", "سوق المال"), ("سجلات-في-مجال-التأمين", "التأمين"), ("سجلات-صناديق-التامين-الخاصة", "صناديق التأمين الخاصة"), ("الشركات-المرخص-لها-بمزاولة-نشاط-التكن", "التكنولوجيا المالية")]


def fra(R):
    s = page(R, "https://fra.gov.eg/updates/", montrer=False) or ""; LI = [html.unescape(u).replace("http://", "https://") for u in dict.fromkeys(re.findall(r'href="(https?://fra\.gov\.eg/[^"]+)"', s))]; O = []
    for slug, dom in FRA:
        base = next((u.split("?")[0].rstrip("/") + "/" for u in LI if slug in urllib.parse.unquote(u) and "/en/" not in u), None)
        if not base:
            print("  FRA sans page", dom); continue
        s = page(R, base, montrer=False) or ""; ch = lambda nom: [(a, propre(b)) for a, b in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>([^<]*)', (re.search(r'<select[^>]+name="' + nom + r'".*?</select>', s, re.S) or [""])[0]) if a and a != "all"]
        tx, ty = ch("taxonomy_filter"), ch("filtered_type"); print("  FRA", dom, tx, ty)
        for t, lib in ty or [("all", None)]:
            n = 1; der = 1; av = len(O)
            while n <= der and n < 80:
                q = page(R, base + (f"page/{n}/" if n > 1 else "") + "?" + urllib.parse.urlencode({"taxonomy_filter": "all", "filtered_type": t, "description_search": ""}), montrer=False)
                if not q:
                    break
                der = max([der, *map(int, re.findall(r"/page/(\d+)/", q))]); tb = max(re.findall(r"<table.*?</table>", re.sub(r"<!--.*?-->", "", q, flags=re.S), re.S) or [""], key=len); R_ = re.findall(r"<tr.*?</tr>", tb, re.S)
                H = [propre(x) or "" for x in re.findall(r"<th.*?</th>", R_[0], re.S)] if R_ else []
                for r in R_[1:]:
                    d = dict(zip(H, re.findall(r"<td.*?</td>", r, re.S))); g = lambda m: propre(next((v for k, v in d.items() if re.search(m, k)), None))
                    nom = g("اسم (الشركة|الصندوق|الجمعية|الجهة)")
                    if nom:
                        da = re.search(r"\d{4}-\d\d-\d\d", g("تاريخ") or ""); O.append({"nom": nom, "statut": "actif", "activite_brute": g("نوع النشاط") or lib or dom, "x_adresse": g("عنوان"), "x_licence": "FRA : " + (lib or dom) + (f", licence du {da.group(0)}" if da else ""), "source": "FRA, registres de l'autorité financière"})
                n += 1
            print("   ", dom, lib, "pages", der, "lignes", len(O) - av, "en-têtes", H)
    return O


def reunir(R):
    P = []
    for f in (importateurs, etaa, fra, fei):
        P.append(f(R))
    base = {}; parnom = {}; fus = collections.Counter()
    for k, L in enumerate(P):
        for x in L:
            c = cle(x["nom"])
            if not c:
                continue
            if "numero" in x:
                if x["numero"] in base:
                    fus["même numéro"] += 1; continue
            y = parnom.get(c)
            if y is not None and ("numero" not in x or k):   # même nom déjà connu par une autre liste : une seule fiche, champs complétés
                fus["même nom"] += 1
                for a, v in x.items():
                    if a == "x_licence" and v and v not in (y.get(a) or ""):
                        y[a] = (y[a] + " ; " if y.get(a) else "") + v
                    elif a not in ("numero", "source") and v and not y.get(a):
                        y[a] = v
                if x["statut"] == "actif":
                    y["statut"] = "actif"
                continue
            x.setdefault("numero", ("fei-" if "FEI" in x["source"] else "fra-") + hashlib.sha1((c + "|" + cle(x.get("ville"))).encode()).hexdigest()[:10])
            if x["numero"] in base:
                continue
            base[x["numero"]] = x; parnom.setdefault(c, x)
    d = R.pd.DataFrame(list(base.values())); d["pays"] = "eg"; d["id"] = "eg:" + d["numero"]; d["forme_brute"] = d["nom"].map(forme_de); d["licence"] = "licence non précisée"
    imp = d["source"].str.startswith("NFSA"); d["individuelle"] = imp & d["x_marque"].isna() & ~d["nom"].str.contains(MOTS, regex=True) & d["nom"].str.split().str.len().between(2, 6)
    print("  fusions", dict(fus), "total", len(d), d["source"].value_counts().to_dict(), "individuelles", int(d["individuelle"].sum()), "formes", d["forme_brute"].value_counts().to_dict(), "statuts", d["statut"].value_counts().to_dict())
    return d


def sonde(R):
    reunir(R)


def recolte(R):
    d = reunir(R)
    for m, mini in (("NFSA", 3500), ("ETAA", 1800), ("FEI", 2000), ("Fédération", 2000), ("FRA", 300)):
        n = int(d["source"].str.contains(m).sum()); 
        if n < mini:
            raise RuntimeError(f"eg : {m} trop court ({n}), rien n'est écrit")
    d = R.avec_ancienne("eg", d)
    R.ecrire("eg", d, {"source": "NFSA (importateurs alimentaires autorisés), FEI (établissements de la loi 5/2015), ETAA (agences de voyages), FRA (registres financiers), LEI, Banque mondiale", "licence": "licence non précisée (listes publiques officielles)", "lu_le": time.strftime("%Y-%m-%d"),
                       "registre": False, "partiel": True, "note": "le registre du commerce n'est consultable qu'avec un compte de l'administration numérique ; base réunie à partir de listes publiques"})

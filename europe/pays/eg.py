"""Égypte : le registre du commerce n'est ouvert qu'aux comptes de l'administration numérique. Base réunie à partir de listes publiques :
importateurs autorisés (NFSA, numéro fiscal), établissements de la loi 5/2015 (fédération des industries, FEI), agences de voyages (ETAA)."""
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
    if len(b) < 1500 and "html" in (ct or "") and re.search("rejected|support id|access denied|blocked|captcha|incapsula|cf-chl", s, re.I) or len(b) < 400 and "html" in (ct or ""):
        REFUS.add(h); print("  refus servi en 200, site arrêté", len(b), u[:140]); return None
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
    s = re.sub(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u0640]", "", s); s = re.sub(r"\s+", " ", s).replace("\ufffd", "").strip(" -–_.،,|*")
    return s.replace("ە", "ه").replace("ں", "ن") or None


def cle(s):
    s = re.sub(r"[\u064b-\u065f]", "", str(s or "").upper()); s = re.sub("[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    s = re.sub(r"[^\w]+", " ", s).strip(); s = re.sub(r"^(شركه|مؤسسه|مصنع) ", "", s)
    return re.sub(r"\s+", "", s)


FORMES = [(r"ش ?\.? ?ذ ?\.? ?م ?\.? ?م|ذات مسئ?ؤ?[وي]+ل[يى]ة محدودة|\bL\.? ?L\.? ?C\b", "ش.ذ.م.م"), (r"ش ?\. ?م ?\. ?م|شركة مساهمة|\bS\.? ?A\.? ?E\b", "ش.م.م"), (r"توص[يى]ة بالاسهم|توص[يى]ة بالأسهم", "توصية بالأسهم"),
          (r"توص[يى]ة بس[يى]طة", "توصية بسيطة"), (r"شركة تضامن|تضامن$", "تضامن"), (r"شركة الشخص الواحد", "شركة الشخص الواحد"), (r"^جمع[يى]ة", "جمعية"), (r"صندوق", "صندوق")]
MOTS = r"شريك|تصنيع|لصناع|الزراع|للطباع|للتنمي|لمنتج|للحاصل|المصري[ةه]|شرك|شركاه|مؤسس|مصنع|مصانع|للاست|والاست|استيراد|تصدير|للتجار|تجارة|التجاري|للصناع|صناعة|صناعات|توزيع|تور|سياح|جروب|مجموعة|جمعي|صندوق|بنك|فندق|للأغذ|للاغذ|غذائ|للتسويق|للتوريد|مكتب|هيئة|اخوان|أولاد|وشر|ترافيل|فارم|للأدوية|للخدم|للمواد|للزيوت|للحوم|الدولي|العالمي|ش\.|[A-Za-z]{3}|إيجيبت|ايجيبت|تريد|فود"


PRENOMS = set("""محمد احمد أحمد محمود مصطفى مصطفي على علي حسن حسين حسنى حسني السيد سيد ابراهيم إبراهيم عمر عمرو خالد كريم طارق ياسر هشام هانى هاني ايمن أيمن اشرف أشرف عادل سامى سامي سمير سعيد سعد صلاح صبرى صبري رمضان شعبان رجب جمال كمال
جلال ناصر نبيل وليد وائل وليم يوسف يحيى يحي ياسين يسرى عماد عصام عاطف علاء عيد عيسى فتحى فتحي فوزى فوزي فؤاد فاروق فريد فايز فرج مجدى مجدي ماجد مدحت ممدوح منصور منير موسى مينا مايكل مارك ميلاد نادر نجيب هيثم حمدى حمدي حمادة حماده حازم حاتم حسام
اسامة أسامة اسامه أسامه اسلام إسلام اسماعيل إسماعيل امير أمير امين أمين انور أنور ايهاب إيهاب بدر بهاء تامر ثروت جابر جرجس جورج خليل خليفة رأفت رافت رامى رامي رضا رفعت زكريا زياد زين سالم سليمان سليم شريف شادى شادي شوقى شحاته شحاتة صابر صالح صفوت ضياء
طه عثمان عوض غريب عبدالله عبدالرحمن عبدالعزيز عبدالفتاح عبدالحميد عبدالمنعم عبدالناصر عبدالحكيم عبدالعال عبدالسلام عبدالغنى عبدالمجيد عبدالمقصود عبده مروان مؤمن معتز معاذ بلال باسم بسام بطرس لطفى ماهر مسعد مرسى مختار نصر نور هادى فاطمة فاطمه منى مني
هدى هبه هبة نجلاء نهى نادية ناديه نهلة مها مروة مروه مريم امل أمل امانى امال ايمان إيمان اسماء أسماء زينب سامية سناء سحر شيماء دعاء داليا رانيا ريهام سمر سلوى عزة عزه عبير غادة غاده وفاء هناء هالة هاله رشا نشوى يسرا جيهان انتصار عبد عبد ابو أبو""".split())


def personne(n):
    """Commerçant inscrit sous son propre nom : pas de mot de société et des prénoms courants, ou établissement « لصاحبها »."""
    n = n or ""
    if re.search(r"لصاحب|منش[أاآ]ة فرد", n):
        return True
    M = re.sub(r"[^\w ]", " ", n).split()
    return bool(M) and not re.search(MOTS, n) and (M[0] in PRENOMS or sum(m in PRENOMS for m in M) >= 2)


def forme_de(n):
    return next((f for m, f in FORMES if re.search(m, n or "")), None)


def glyphes(police):
    """Glyphe -> texte, par la table des caractères puis par les substitutions arabes (GSUB) de la police jointe au PDF."""
    from fontTools.ttLib import TTFont
    T = TTFont(io.BytesIO(police)); m = {}; paires = {}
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
                        if re.fullmatch("[ء-ي]", m.get(a) or "") and len(b) > 1 and not any(m.get(x) for x in b[1:]):   # lettre dessinée en deux fois : corps sans points, puis points
                            paires[(b[0], tuple(sorted(b[1:])))] = m[a]; m.setdefault(b[0], m[a]); [m.setdefault(x, "") for x in b[1:]]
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
    I = T.getGlyphID
    return {I(g): t for g, t in m.items()}, {(I(a), tuple(sorted(I(x) for x in b))): t for (a, b), t in paires.items()}, {I(x): (T["glyf"][x].xMin + T["glyf"][x].xMax) / 2 / T["head"].unitsPerEm for _, b in paires for x in b if T["glyf"][x].numberOfContours}


CORPS = {**{c: "B" for c in "بتثنيىٮںئ"}, **{c: "F" for c in "فقڡٯ"}, **{c: "S" for c in "سش"}, **{c: "H" for c in "حخج"}, **{c: "D" for c in "دذ"}, **{c: "R" for c in "رز"}, **{c: "C" for c in "صض"}, **{c: "T" for c in "طظ"}, **{c: "A" for c in "عغ"}, **{c: "E" for c in "هةە"}}
LETTRES = {("B", "1b"): "ب", ("B", "2h"): "ت", ("B", "3h"): "ث", ("B", "1h"): "ن", ("B", "2b"): "ي", ("F", "1h"): "ف", ("F", "2h"): "ق", ("S", "3h"): "ش", ("H", "1h"): "خ", ("H", "1b"): "ج", ("D", "1h"): "ذ", ("R", "1h"): "ز", ("C", "1h"): "ض", ("T", "1h"): "ظ", ("A", "1h"): "غ", ("E", "2h"): "ة"}


def corps(t):
    return CORPS.get(t or "")


def types_points(paires):
    """Nombre et place des points d'un glyphe, d'après les lettres qu'il sert à former."""
    V = collections.defaultdict(collections.Counter)
    for (_, q), t in paires.items():
        if len(q) == 1:
            for (_, ty), l in LETTRES.items():
                if l == t:
                    V[q[0]][ty] += 1
    return {g: c.most_common(1)[0][0] for g, c in V.items()}


def importateurs(R):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber", "fonttools", "pypdf"], check=True); import pdfplumber, pypdf
    s = page(R, "https://www.nfsa.gov.eg/", montrer=False) or ""
    a = next(a for a in re.findall(r'<a[^>]+href="([^"#]+)"', s) if "الواردات" in urllib.parse.unquote(a) and "القائم" in urllib.parse.unquote(a))
    q = page(R, urllib.parse.urljoin("https://nfsa.gov.eg/", html.unescape(a)), montrer=False) or ""
    u = next(urllib.parse.urljoin("https://nfsa.gov.eg/", x).replace("http://", "https://") for x in re.findall(r'href="([^"]+\.pdf)"', q, re.I) if "MyWebMedia" in x or "IMP" in x.upper())
    b = page(R, u, montrer=False); G = {}; PA = {}; PT = {}; TP = {}; CX = {}
    pdf = pypdf.PdfReader(io.BytesIO(b)); date = str(pdf.metadata.get("/CreationDate") or "")[2:10]
    for p in pdf.pages:
        for o in (p["/Resources"].get("/Font") or {}).values():
            o = o.get_object(); n = o["/BaseFont"].lstrip("/")
            if n not in G and "/DescendantFonts" in o:
                f = o["/DescendantFonts"][0].get_object()["/FontDescriptor"].get_object().get("/FontFile2")
                try:
                    G[n], PA[n], CX[n] = glyphes(f.get_object().get_data()) if f else ({}, {}, {}); PT[n] = {x for _, q in PA[n] for x in q}; TP[n] = types_points(PA[n]); print("  points", n, TP[n], {k: round(v, 3) for k, v in CX[n].items()})
                except Exception as e:
                    G[n] = {}; print("  police", n, type(e).__name__)
    print("  polices", {k: (len(v), len(PA.get(k, {})), len(PT.get(k, ()))) for k, v in G.items()});
    from pdfminer import pdffont
    vieux = pdffont.PDFCIDFont.to_unichr

    def lire(self, cid):   # le numéro du glyphe est gardé quand la police jointe permet de le traduire
        if G.get(str(self.basefont).lstrip("/")):
            raise pdffont.PDFUnicodeNotDefined(None, cid)
        return vieux(self, cid)
    pdffont.PDFCIDFont.to_unichr = lire; seuls = collections.Counter()
    X = []; rate = collections.Counter(); ici = [0]

    def texte(chars):
        C = []; V = []; pts = []
        for c in chars:   # chaque groupe de points rejoint le corps de lettre placé au même endroit
            m = re.fullmatch(r"\(cid:(\d+)\)", c["text"]); g = int(m.group(1)) if m else None
            (pts if g is not None and g in PT.get(c["fontname"], ()) else V).append([c, g, []])
        E = []   # un glyphe peut porter deux lettres liées : une case par lettre, de droite à gauche
        for v in V:
            c, g, _ = v; t = c["text"]
            if g is not None:
                t = G.get(c["fontname"], {}).get(g)
                if t is None:
                    rate[(c["fontname"], str(g))] += 1; t = "\ufffd"
            v[2] = list(t); l = (c["x1"] - c["x0"]) / max(len(t), 1)
            if g is not None:
                E += [[v, i, c["x1"] - l * i - l, c["x1"] - l * i, corps(x), c["top"], c["fontname"]] for i, x in enumerate(v[2]) if corps(x)]
        D = []
        for n, (q, g, _) in enumerate(pts):
            f = q["fontname"]; x = q["x0"] + CX[f].get(g, 0) * q["size"]; ty = TP[f].get(g)
            for k, e in enumerate(E):
                if e[6] == f and abs(e[5] - q["top"]) < 9 and (e[4], ty) in LETTRES:
                    D.append((max(e[2] - x, x - e[3], 0) * 10 + abs((e[2] + e[3]) / 2 - x), n, k, LETTRES[(e[4], ty)]))
        fait = set(); pris = set()
        for z, n, k, l in sorted(D):
            if n not in fait and k not in pris and z < 45:
                fait.add(n); pris.add(k); E[k][0][2][E[k][1]] = l
        seuls.update((g, TP[q["fontname"]].get(g)) for n, (q, g, _) in enumerate(pts) if n not in fait)
        for c, g, t in V:
            t = "".join(t)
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
    print("  importateurs", len(X), "numéros distincts", len({x[0] for x in X}), "longueurs", collections.Counter(len(x[0]) for x in X).most_common(5), "lignes écartées", ici[0], "glyphes inconnus", sum(rate.values()), rate.most_common(12), "points orphelins", sum(seuls.values()), seuls.most_common(8), "lettres sans points", sum(bool(re.search("[ٮںٯڡ]", x[1] or "")) for x in X)); pdffont.PDFCIDFont.to_unichr = vieux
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


# FRA (fra.gov.eg, registres financiers) : page de refus après environ 75 demandes le 31.12 ; source retirée.
def reunir(R):
    P = []
    for f in (importateurs, etaa, fei):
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
            x.setdefault("numero", "fei-" + hashlib.sha1((c + "|" + cle(x.get("ville"))).encode()).hexdigest()[:10])
            if x["numero"] in base:
                continue
            base[x["numero"]] = x; parnom.setdefault(c, x)
    d = R.pd.DataFrame(list(base.values())); d["pays"] = "eg"; d["id"] = "eg:" + d["numero"]; d["forme_brute"] = d["nom"].map(forme_de); d["licence"] = "licence non précisée"
    d["individuelle"] = d["nom"].map(personne) & ~d["source"].str.startswith("ETAA"); sans = ~d["nom"].str.contains(MOTS, regex=True) & ~d["individuelle"]
    print("  sans mot de société et non marquées", int(sans.sum()), d.loc[sans, "source"].str[:4].value_counts().to_dict(), "| marquées par source", d.loc[d["individuelle"], "source"].str[:4].value_counts().to_dict())
    print("  fusions", dict(fus), "total", len(d), d["source"].value_counts().to_dict(), "individuelles", int(d["individuelle"].sum()), "formes", d["forme_brute"].value_counts().to_dict(), "statuts", d["statut"].value_counts().to_dict())
    return d


def sonde(R):
    X = importateurs(R); n = [x["nom"] for x in X]; p = [personne(x) for x in n]; sans = [x for x, q in zip(n, p) if not q and not re.search(MOTS, x)]
    print("  individuelles", sum(p), "sans mot de société et non marquées", len(sans), "mots courants de ce reste", [w for w, k in collections.Counter(w for x in sans for w in x.split()).most_common(40) if k >= 5])


def recolte(R):
    d = reunir(R)
    for m, mini in (("NFSA", 3500), ("ETAA", 1800), ("FEI", 2000)):
        n = int(d["source"].str.contains(m).sum()); 
        if n < mini:
            raise RuntimeError(f"eg : {m} trop court ({n}), rien n'est écrit")
    d = R.avec_ancienne("eg", d)
    R.ecrire("eg", d, {"source": "NFSA (importateurs alimentaires autorisés), FEI (établissements de la loi 5/2015), ETAA (agences de voyages), LEI, Banque mondiale", "licence": "licence non précisée (listes publiques officielles)", "lu_le": time.strftime("%Y-%m-%d"),
                       "registre": False, "partiel": True, "note": "le registre du commerce n'est consultable qu'avec un compte de l'administration numérique ; base réunie à partir de listes publiques"})

"""Maroc : Bulletin officiel, édition des annonces légales, judiciaires et administratives (Secrétariat général du gouvernement).
Un PDF par semaine depuis janvier 2020, quatre colonnes de largeur fixe lues de droite à gauche. Seules les données de la société sont gardées :
jamais les associés, les gérants ni les liquidateurs. Clé : tribunal et numéro du registre du commerce (chaque greffe a sa propre suite)."""
import re, json, os, subprocess, collections, unicodedata, datetime, time

S = "https://www.sgg.gov.ma"
VERSION = 1
REF = re.compile(r"^\W{0,2}\d{1,4}\s*(?:bis|مكرر)?\s*[A-Z]{1,3}\W{0,2}$")
BIDI = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\u0640\ufffd\u064b-\u0652\x00-\x08]")
COL = ((436, 159), (297, 139), (158, 139), (20, 138))   # gouttières constantes de 2020 à 2026 : 154-163, 292-302, 431-441
MOIS = {"يناير": 1, "فبراير": 2, "مارس": 3, "أبريل": 4, "ابريل": 4, "إبريل": 4, "أبريال": 4, "ماي": 5, "مايو": 5, "يونيو": 6, "يونيه": 6, "يوليوز": 7, "يوليو": 7, "غشت": 8, "أغسطس": 8, "شتنبر": 9, "سبتمبر": 9, "أكتوبر": 10, "اكتوبر": 10, "نونبر": 11, "نوفمبر": 11, "دجنبر": 12, "ديسمبر": 12}
VILLES = {"الدار البيضاء": "Casablanca", "الدارالبيضاء": "Casablanca", "الرباط": "Rabat", "فاس": "Fès", "مراكش": "Marrakech", "أكادير": "Agadir", "اكادير": "Agadir", "أڭادير": "Agadir", "طنجة": "Tanger", "مكناس": "Meknès", "وجدة": "Oujda",
          "سلا": "Salé", "تمارة": "Témara", "القنيطرة": "Kénitra", "تطوان": "Tétouan", "المحمدية": "Mohammedia", "الجديدة": "El Jadida", "آسفي": "Safi", "اسفي": "Safi", "أسفي": "Safi", "بني ملال": "Béni Mellal", "خريبكة": "Khouribga", "سطات": "Settat", "برشيد": "Berrechid",
          "الناظور": "Nador", "الناضور": "Nador", "الحسيمة": "Al Hoceïma", "العيون": "Laâyoune", "الداخلة": "Dakhla", "وادي الذهب": "Dakhla", "كلميم": "Guelmim", "كليميم": "Guelmim", "طانطان": "Tan-Tan", "طان طان": "Tan-Tan", "تيزنيت": "Tiznit", "تارودانت": "Taroudant", "إنزكان": "Inezgane", "انزكان": "Inezgane",
          "ورزازات": "Ouarzazate", "ورززات": "Ouarzazate", "زاكورة": "Zagora", "الرشيدية": "Errachidia", "ميدلت": "Midelt", "تازة": "Taza", "تاونات": "Taounate", "صفرو": "Sefrou", "بولمان": "Boulemane", "خنيفرة": "Khénifra", "الخميسات": "Khémisset", "تيفلت": "Tiflet", "الرماني": "Rommani",
          "سيدي قاسم": "Sidi Kacem", "سيدي سليمان": "Sidi Slimane", "سوق أربعاء الغرب": "Souk El Arbaa", "سوق الأربعاء": "Souk El Arbaa", "سوق أربعاء": "Souk El Arbaa", "مشرع بلقصيري": "Mechra Bel Ksiri", "وزان": "Ouezzane", "شفشاون": "Chefchaouen", "العرائش": "Larache", "القصر الكبير": "Ksar El Kébir", "أصيلة": "Asilah", "اصيلة": "Asilah",
          "بركان": "Berkane", "تاوريرت": "Taourirt", "جرادة": "Jerada", "جرسيف": "Guercif", "كرسيف": "Guercif", "فجيج": "Figuig", "بوعرفة": "Bouarfa", "الدريوش": "Driouch", "الصويرة": "Essaouira", "قلعة السراغنة": "El Kelâa des Sraghna", "قلعة": "El Kelâa des Sraghna", "ابن جرير": "Benguerir", "بنجرير": "Benguerir", "بن جرير": "Benguerir", "ابن كرير": "Benguerir", "بنكرير": "Benguerir",
          "شيشاوة": "Chichaoua", "إمنتانوت": "Imintanoute", "امنتانوت": "Imintanoute", "اليوسفية": "Youssoufia", "سيدي بنور": "Sidi Bennour", "الفقيه بن صالح": "Fkih Ben Salah", "أزيلال": "Azilal", "ازيلال": "Azilal", "قصبة تادلة": "Kasba Tadla", "وادي زم": "Oued Zem", "واد زم": "Oued Zem", "أبي الجعد": "Boujad", "ابي الجعد": "Boujad", "بنسليمان": "Benslimane", "ابن سليمان": "Benslimane", "بن سليمان": "Benslimane", "ابن أحمد": "Ben Ahmed", "بن أحمد": "Ben Ahmed", "بوزنيقة": "Bouznika",
          "السمارة": "Es-Semara", "طرفاية": "Tarfaya", "بوجدور": "Boujdour", "أسا": "Assa", "طاطا": "Tata", "بيوكرى": "Biougra", "بيوكرة": "Biougra", "تنغير": "Tinghir", "إفران": "Ifrane", "افران": "Ifrane", "أزرو": "Azrou", "ازرو": "Azrou", "الحاجب": "El Hajeb", "تاركيست": "Targuist", "تارجيست": "Targuist", "الصخيرات": "Skhirat", "النواصر": "Nouaceur", "مديونة": "Médiouna", "بوسكورة": "Bouskoura", "المضيق": "M'diq", "الفنيدق": "Fnideq", "مرتيل": "Martil", "أيت ملول": "Aït Melloul", "ايت ملول": "Aït Melloul", "سيدي إفني": "Sidi Ifni"}
_V = "|".join(re.escape(v).replace(r"\ ", r"\s*") for v in sorted(VILLES, key=len, reverse=True))
_VF = {re.sub(r"\s", "", k): v for k, v in VILLES.items()}
RE_V = re.compile(r"(?<![ء-ي])(?:و|ب|ل)?(" + _V + r")(?![ء-ي])")
RE_T = re.compile(r"محكمة\s*(?:التجارية|الابتدائية)?\s*(?:التجارية|الابتدائية)?\s*(?:ب|ل)?(?:مدينة\s*)?\s*(" + _V + r")(?![ء-ي])")
FORMES = (("SASU", r"شركة\s*(?:ال)?مساهمة\s*(?:ال)?مبسطة\s*ذات\s*(?:ال)?شريك\s*(?:ال)?وحيد|\bSASU\b"), ("SAS", r"مساهمة\s*(?:ال)?مبسطة|\bSAS\b"), ("SARL AU", r"مسؤ?و?لية\s*(?:ال)?محدودة\s*،?\s*(?:ذات|ل|ب)?\s*(?:ال)?(?:شريك|شريط)\s*(?:ال)?وحيد|محدودة\s*المسؤ?و?لية\s*(?:ذات|ب)?\s*(?:ال)?شريك|شريك\s*وحيد|ذات\s*الشريك\s*الوحيد|(?i:\bS\.?A\.?R\.?L\.?\s*[-/,(]*\s*(?:à\s*|D')?A\.?\s*U\b|SARLAU|associ[ée]\s+unique)"),
          ("SARL", r"مسؤ?و?لية\s*(?:ال)?محدودة|محدودة\s*(?:ال)?مسؤ?و?لية|ش\s*\.?\s*(?:ذ\s*\.?\s*)?م\s*\.?\s*م|(?i:\bS\.?A\.?R\.?L\b|responsabilit[ée]\s+limit[ée]e)"), ("SA", r"شركة\s*(?:ال)?مساهمة|مجهولة\s*(?:ال)?اسم|(?i:soci[ée]t[ée]\s+anonyme)|\bS\.?A\b"), ("SNC", r"شركة\s*(?:ال)?تضامن|\bSNC\b"), ("SCS", r"توصية"), ("GIE", r"نفع\s*(?:ال)?اقتصادي|\bGIE\b"), ("Société civile", r"شركة\s*(?:ال)?مدنية"), ("Succursale", r"فرع\s*(?:ال)?شركة"))
FORMES = tuple((a, re.compile(b)) for a, b in FORMES)
RE_LF = re.compile(r"^\W*(?:شركة\s*(?:ذات|محدودة|(?:ال)?مساهمة|(?:ال)?تضامن|(?:ال)?مدنية)|ش\s*\.\s*(?:ذ\s*\.\s*)?م|الشريك|مسؤولية|رأسمال|برأسمال|وعنوان|عنوان|مقرها|المقر|رقم\s*(?:ال)?(?:تقييد|سجل)|السجل|س\.ت|إعلان|تأسيس|حل|قفل|تصفية|تفويت|تحويل|تعيين|رفع|الرفع|زيادة|الزيادة|نقل|إنهاء|ملاءمة|تمديد|تجديد|هبة|إقالة|اندماج|قرر |المؤرخ|محضر|بيع|فتح|إضافة|تعديل|تغيير|توسيع|استقالة|إحداث|بمقتضى|بموجب|تم |الجمع|RC\b|R\.C|ICE|I\.C\.E|CAPITAL|SI[EÈ]GE|CONSTITUTION)|^\W*(?i:S\.?A\.?R\.?L\.?(?:\s*[-/,(]*\s*A\.?\s*U\.?)?|S\.?A\.?S?|soci[ée]t[ée] (?:[àa] respo|anonyme).*|au capital.*|a? ?associ[ée].*)\W*$")
PAYSL = re.compile(r"المغرب\W*$|(?i:\bmaroc)\W*$|(?i:morocco)")
JETON = re.compile(r"(?i)^\W*(?:fiduciaire|cabinet|comptab|bureau|centre d.affaires|مكتب|ديوان|ائتمانية|موثق|الأستاذ|t[ée]l|fax|الهاتف|الفاكس|e-?mail)")


def reparer(l):   # la police des PDF inverse les ligatures lam-alif et lam-mim en tête de mot
    l = re.sub(r"\s+", " ", BIDI.sub("", unicodedata.normalize("NFKC", l))).strip()
    l = re.sub(r"(?<![ء-ي])([وبفك]?)ا([إأآا])ل(?=[ء-ي])", r"\1ال\2", l)
    l = re.sub(r"(?<=[ء-ي])ا([إأآا])ل(?=جتماعي|قتصادي|قتضاء|بتدائية|ستثنائي|يداع|ساسي)", r"ال\1", l)
    l = re.sub(r"(?<![ء-ي])([وبفك]?)امل(?=[ء-ي])", r"\1الم", l); l = re.sub(r"(?<![ء-ي])ل([إأا])ل(?=[ء-ي]{3})", r"لل\1", l); l = re.sub(r"(?<![ء-ي])ملدة", "لمدة", l)
    for a, b in (("إعالن", "إعلان"), ("أوالد", "أولاد"), ("السالم", "السلام"), ("مؤهالت", "مؤهلات"), ("مسؤلية", "مسؤولية"), ("المسؤلية", "المسؤولية"), ("اإلجتماعي", "الاجتماعي"), ("الإجتماعي", "الاجتماعي"), ("الإقتضاء", "الاقتضاء"), ("الإبتدائية", "الابتدائية"), ("الإستثنائي", "الاستثنائي"), ("مليون", "مليون"), ("المواصالت", "المواصلات"), ("النقل ملا", "النقل لما"), ("الأشغال ", "الأشغال ")):
        l = l.replace(a, b)
    return re.sub(r"(?<![ء-ي])(ب?)سال(?![ء-ي])", r"\1سلا", l)


def liste(R, P):
    """Numéros de l'édition des annonces : la page du site charge cette liste (module 3116)."""
    c, e, b = P.lire(S + "/arabe/imprimerieofficielle.aspx"); t = b.decode("utf-8", "replace"); ck = "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])
    jet = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', t); r = []
    for j in [x for x in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t) if "TableListBO" in x and re.search(r"ModuleId = 3116\b", x)][:1]:
        c, _, b = P.lire(S + "/DesktopModules/MVC/TableListBO/BO/AjaxMethod", entetes={"ModuleId": "3116", "TabId": re.search(r"TabId = (\d+)", j).group(1), "RequestVerificationToken": jet.group(1) if jet else "", "Cookie": ck, "X-Requested-With": "XMLHttpRequest"})
        r = json.loads(b); r = json.loads(r) if isinstance(r, str) else r
    L = {}
    for x in r:
        d = datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=int(re.search(r"-?\d+", x["BoDate"]).group(0)) + 12 * 3600000)
        L[x["BoUrl"]] = (str(x["BoNum"]).strip(), d.strftime("%Y-%m-%d"), x["BoUrl"] if x["BoUrl"].startswith("http") else S + x["BoUrl"])
    if len(L) < 350:
        raise RuntimeError(f"ma : {len(L)} numéros seulement dans la liste du site")
    return sorted(L.values(), key=lambda x: (x[1], x[0]))


def outils():
    subprocess.run("which pdftotext || sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)


def lignes(P, u):
    """Rend (lignes dans l'ordre de lecture, pages, pages sans texte) ou None."""
    c, e, b = P.lire(u.replace(" ", "%20"), timeout=900)
    if c != 200 or b[:4] != b"%PDF":
        return None
    f = "/tmp/bo.pdf"; open(f, "wb").write(b)
    J = [subprocess.Popen(["pdftotext", "-x", str(x), "-y", "66", "-W", str(w), "-H", "760", f, f"/tmp/bo{k}.txt"], stderr=subprocess.DEVNULL) for k, (x, w) in enumerate(COL)]
    [j.wait() for j in J]
    C = [open(f"/tmp/bo{k}.txt", encoding="utf8", errors="replace").read().split("\f") for k in range(4)]; os.remove(f)
    n = max(map(len, C)) - 1; L = []; vides = 0
    for p in range(n):
        q = [reparer(l) for c in C if p < len(c) for l in c[p].split("\n")]; q = [l for l in q if l]
        vides += len(q) < 5; L += q
    return L, n, vides


def annonces(t):
    A = []; c = []
    for l in t:
        if REF.match(l):
            A.append((l, c[-150:])); c = []
        else:
            c.append(l)
    return A


LAT = re.compile(r"[A-Za-zÀ-ÿ]")
def propre(x):
    x = re.sub(r"\s+", " ", x or "").strip(" .:،,;«»\"“”*-–_()[]/'|")
    x = re.sub(r"(?i)(?:[\s,،\-–(]+(?:s\.?a\.?r\.?l\.?(?:\s*[-/,.(]*\s*(?:d'?|à )?a\.?\s*u\.?)?|sarlau|ش\s*\.\s*(?:ذ\s*\.\s*)?م\s*\.?\s*م?|شركة\s*ذات.*|société (?:a|à) resp.*))+\W*$", "", x)
    return re.sub(r"^(?:شركة|لشركة)\s+(?=[A-Za-z0-9])", "", x).strip(" .:،,;«»\"“”*-–_()[]/'|")


LIEU = re.compile(r"(?i)شارع|زنقة|تجزئة|عمارة|شقة|الطابق|إقامة|الرقم|رقم \d|\b(?:rue|avenue|av|bd|boulevard|lot|imm|immeuble|appt?|étage|etage|résidence|residence|hay|n°|bp|tel|fax)\b|السيد|بمقتضى|المحكمة|القانون|الجمع|حصص|بتاريخ|الجريدة|الشركة|إعلان|عقد|تأسيس|استثنائي|عادي|المسير|رأسمال|تفويت|مسؤولية|محدودة|الشريك|الوحيد|تعديل|ملخص|قرار|إشهار|تصفية|التجاري|مؤرخ|درهم|تسمية|التسمية|إنشاء|القانوني")
lettres = lambda x: re.sub(r"[\W_]", "", x).upper()
def entete(a):
    """Nom de la société dans l'en-tête : les lignes qui précèdent la forme juridique, sans le déposant. Sûr si le même nom revient dans le corps de l'annonce."""
    ks = [i for i, l in enumerate(a[:18]) if RE_LF.search(l)]
    if not ks:
        return None, False
    faible = None
    for k in ([x for x in ks if x][:4]):
        reste = lettres("".join(a[k:]))
        for s in range(max(0, k - 5), k):
            c = propre(" ".join(a[s:k])); q = lettres(c)
            if len(q) >= 3 and len(c) <= 110 and q in reste and not LIEU.search(c):
                return c, True
        p = max([i for i, l in enumerate(a[:k]) if PAYSL.search(l) or JETON.search(l) or LIEU.search(l) or re.search(r"\d[\d ./-]{7,}|\b\d{5}\b", l)] or [-1])
        c = propre(" ".join(a[p + 1:k][-3:])) if p + 1 < k else ""
        if 2 <= len(c) <= 70 and not LIEU.search(c) and next((i for i, l in enumerate(a[k:k + 8]) if PAYSL.search(l)), 99) >= next((i for i, l in enumerate(a[k:k + 8]) if re.search(r"مقر|رأس\s*مال|السجل", l)), 50 if not any(PAYSL.search(l) for l in a[k:k + 8]) else 100):   # une adresse suit : c'était le déposant, on cherche plus bas
            faible = c; break
    return faible, False


def nombre(x):
    x = re.sub(r"[^\d.,]", "", x or "").strip(".,"); x = re.sub(r"[.,]\d{2}$", "", x) if re.search(r"[.,]\d{3}[.,]\d{2}$|^\d{4,}[.,]\d{2}$", x) else x
    x = re.sub(r"\D", "", x); return x if x and 0 < int(x) < 10 ** 12 else None


def dates(T):
    r = []
    for m in re.finditer(r"(\d{1,2})\s*(" + "|".join(MOIS) + r")\s*،?\s*(20\d\d|19\d\d)|(\d{1,2})[/\-.](\d{1,2})[/\-.](20\d\d)|(20\d\d)[/\-.](\d{1,2})[/\-.](\d{1,2})", T):
        g = m.groups()
        a, b, c = (int(g[2]), MOIS[g[1]], int(g[0])) if g[0] else (int(g[5]), int(g[4]), int(g[3])) if g[3] else (int(g[6]), int(g[7]), int(g[8]))
        try:
            r.append(datetime.date(a, b, c).isoformat())
        except ValueError:
            pass
    return r


CS = r"[\s:.،؛\-–_]*"
SC = r"س?جل\s*(?:التجاري?|تجاري)"
def lire_annonce(a, pub):
    """Une annonce -> champs de la société, ou None si elle ne concerne pas une société."""
    T = "\n".join(a)
    if not re.search(r"شرك|SARL|S\.A|(?i:soci[ée]t)|ش\s*\.\s*م", T) or re.search(r"الحوض\s*المائي|نظام\s*المياه", T):
        return None
    forme = next((f for f, m in FORMES if m.search(T)), None)
    if not forme:
        return None
    r = {"forme": forme, "pub": pub}
    tete, sur = entete(a); r["sur"] = sur
    cree = bool(re.search(r"(?:تأسيس|إحداث|تكوين)\s*(?:ال)?شركة|إعداد\s*القانون|وضع\s*القانون|(?i:\bconstitution\b)", T)); nom = None; r["src"] = ""
    m = re.search(r"تسمية\s*الشركة.{0,70}?تسميتها" + CS + r"(.{2,140}?)\s*(?:\n\s*)?(?:غرض|موضوع|هدف|الغرض|الهدف|الموضوع|عنوان|المقر|شكل)", T, re.S)
    if m:
        nom = propre(re.sub(r"\s*:\s*\.?|(?<=\s)\.(?=\w\w)", " ", m.group(1))); r["src"] = "label"
    if not nom:
        m = re.search(r"(?:تقرر|تمت|تم)\s*(?:حل|تعيين.{0,60}?لشركة|قفل\s*تصفية|تحويل.{0,40}?لشركة|رفع\s*رأسمال)\s*(?:ال|ل)?(?:شركة)?\s+([A-Za-zÀ-ÿ0-9][^ء-ي]{1,90}?)\s*[،\-(]*\s*(?:شركة|الشريك|ش\.|مبلغ|مقرها|وعنوان)", T, re.S)
        if m:
            nom = propre(m.group(1)); r["src"] = "corps"
    if (not nom or len(nom) < 2) and tete and len(tete) >= 2:
        nom = tete; r["src"] = "tete"
    if not nom or len(nom) < 2:
        m = re.search(r"التسمية(?:\s*(?:الاجتماعية|التجارية))?" + CS + r"([^\n]{2,90})", T)
        if m:
            nom = propre(m.group(1)); r["src"] = "التسمية"
    if not nom or len(nom) < 2 or len(re.sub(r"[\W\d]", "", nom)) < 2:
        return None
    r["nom"] = nom[:150]; r["accord"] = (lettres(nom) == lettres(tete)) if tete and r["src"] != "tete" else None
    if r["accord"]:
        r["nom"] = tete
    # numéro du registre du commerce
    for s, m in (("entete", re.search(r"رقم\s*(?:ال)?تقييد\s*(?:في|ب)?\s*(?:ال)?" + SC + CS + r"(\d{1,7})(?![\d/])", T)),
                 ("inscrit", re.search(r"تم\s*(?:ال)?تقييد\s*(?:في|ب)?\s*(?:ال)?" + SC + r".{0,110}?رقم" + CS + r"(\d{1,7})(?![\d/])", T, re.S)),
                 ("libre", re.search(SC + r"\s*(?:للشركة|للمحكمة|بالمحكمة[^\d]{0,40}?)?\s*(?:عدد|تحت\s*(?:ال)?رقم|رقم|تحت\s*عدد)?" + CS + r"(\d{2,7})(?![\d/])", T)),
                 ("rc", re.search(r"(?i)\bR\.?\s?C\.?\s*(?:n°|N°)?" + CS + r"(\d{2,7})(?![\d/])", T))):
        if m and int(m.group(1)) > 0:
            r["rc"] = str(int(m.group(1))); r["rcsrc"] = s; break
    t = RE_T.findall(T); r["tribunal"] = _VF.get(re.sub(r"\s", "", t[-1])) if t else None
    m = re.search(r"(?:التعريف\s*الموحد\s*(?:للمقاولة|للمقاولات)?|\bI\.?C\.?E\b)" + CS + r"((?:\d\s?){15})(?!\d)", T); r["ice"] = re.sub(r"\s", "", m.group(1)) if m else None
    ad = None
    for q in (r"عنوان\s*المقر\s*الاجتماعي" + CS + r"(.{5,220}?)\s*(?:\n\s*)?(?:المدة|مدة\s*الشركة|مبلغ\s*رأس|رأسمال)", r"عنوان\s*مقرها\s*(?:الاجتماعي)?" + CS + r"(.{5,200}?)\s*(?:المغرب|رقم\s*(?:ال)?تقييد|\n\s*(?:حل|قفل|تأسيس|تفويت|تحويل|تعيين|رفع|إعلان)|$)", r"(?:المقر\s*الاجتماعي|مقرها\s*الاجتماعي|مقرها)" + r"\s*(?::|ب )" + CS + r"(.{5,160}?)\s*(?:\n\s*(?:المدة|مدة|رأس|الرأسمال|التسيير|حل|قفل|تأسيس|بمقتضى|السجل|رقم)|\.\s*\n)"):
        m = re.search(q, T, re.S)
        if m:
            ad = re.sub(r"\s+", " ", m.group(1)).strip(" .:،-"); ad = re.sub(r"[\s\-،.]*المغرب$", "", ad); break
    r["adresse"] = ad; v = RE_V.findall(ad or ""); r["ville"] = _VF.get(re.sub(r"\s", "", v[-1])) if v else None
    m = re.search(r"(?<!\d)([1-9]\d{4})(?!\d)", ad or ""); r["cp"] = m.group(1) if m else None
    m = re.search(r"غرض\s*الشركة(?:\s*بإيجاز)?" + CS + r"(.{3,300}?)\s*(?:\n\s*)?عنوان\s*المقر", T, re.S); r["activite"] = re.sub(r"\s+", " ", m.group(1)).strip(" .:،-*") if m else None
    m = re.search(r"رأس\s*مال(?:ها|\s*الشركة)?" + CS + r"(\d[\d.,]*)", T); r["capital"] = nombre(m.group(1)) if m else None
    D = [d for d in dates(T) if d <= pub]
    r["evt"] = "cloture" if re.search(r"(?:قفل|إقفال|اختتام|إغلاق|إنهاء)\s*(?:عملية\s*|عمليات\s*)?(?:ال)?تصفية|التشطيب\s*(?:على|من)\s*(?:الشركة|السجل)|تشطيب\s*(?:على\s*)?(?:ال)?(?:شركة|سجل)|الجمعية\s*الختامية", T) else "dissolution" if re.search(r"(?:تقرر\s*|^\W*)حل\s+(?!محل)|حل\s*(?:ال)?(?:شركة|مسبق)|الحل\s*المسبق|(?:ال)?تصفية\s*(?:ال)?(?:شركة|ودية|مسبقة)", T, re.M) else "creation" if cree else "autre"
    r["acte"] = (D[0] if r["evt"] == "creation" else max(D)) if D else None
    return r


def numero(P, x):
    """Un numéro du Bulletin -> (table des annonces de sociétés, comptes)."""
    q = lignes(P, x[2])
    if q is None:
        return None, {"illisible": 1}
    A = annonces(q[0]); r = []; err = 0
    for ref, a in A:
        try:
            y = lire_annonce(a, x[1])
        except Exception:
            err += 1; y = None
        if y:
            r.append(dict(y, bo=x[0], ref=ref))
    return r, {"pages": q[1], "sans texte": q[2], "annonces": len(A), "sociétés": len(r), "erreurs": err}


def bilan(pd, d):
    p = lambda s: round(100 * float(s.mean()), 1) if len(s) else None
    print("   évènements", d["evt"].value_counts().to_dict(), "| formes", d["forme"].value_counts().to_dict(), "| nom lu par", d["src"].value_counts().to_dict(), flush=True)
    print("   % : RC", p(d["rc"].notna()), "tribunal", p(d["tribunal"].notna()), "ICE", p(d["ice"].notna()), "adresse", p(d["adresse"].notna()), "ville", p(d["ville"].notna()), "capital", p(d["capital"].notna()), "date", p(d["acte"].notna()), "activité (créations)", p(d.loc[d["evt"] == "creation", "activite"].notna()),
          "| RC lu par", d["rcsrc"].value_counts().to_dict(), "| nom = en-tête", p(d.loc[d["accord"].notna(), "accord"].astype(bool)), "| nom latin", p(d["nom"].str.contains(LAT)), "long.", d["nom"].str.len().describe()[["25%", "50%", "75%", "max"]].to_dict(), flush=True)
    for c in ("evt", "src"):
        print("   en-tête confirmé", p(d["sur"]), "; accord si confirmé", p(d.loc[d["accord"].notna() & d["sur"], "accord"].astype(bool)), "; sinon", p(d.loc[d["accord"].notna() & ~d["sur"], "accord"].astype(bool)), {k: p(g["sur"]) for k, g in d.groupby("src")}) if c == "evt" else None; print("   par", c, {k: (len(g), "RC", p(g["rc"].notna()), "trib", p(g["tribunal"].notna()), "nom>60", p(g["nom"].str.len() > 60)) for k, g in d.groupby(c)}, flush=True)


def slug(x):
    return re.sub(r"[^A-Z]+", "-", unicodedata.normalize("NFD", x).encode("ascii", "ignore").decode().upper()).strip("-")


RATTACHE = {"Bouskoura": "Casablanca", "Nouaceur": "Casablanca", "Médiouna": "Casablanca", "Aït Melloul": "Inezgane", "Skhirat": "Témara", "M'diq": "Tétouan", "Fnideq": "Tétouan", "Martil": "Tétouan", "Bouznika": "Benslimane", "Sidi Ifni": "Tiznit", "Ifrane": "Azrou"}
def societes(R, d):
    """Annonces -> une ligne par société. Clé : tribunal + numéro du registre ; à défaut, tribunal + nom."""
    pd = R.pd; d = d.sort_values(["pub", "bo"], kind="stable").reset_index(drop=True); d["k"] = d["nom"].map(lettres)
    faux = d["nom"].map(lambda x: not LAT.search(x) and bool(re.search(r"المغرب|ص\.?\s*ب", x) or not re.sub(r"[\W\d_]", "", RE_V.sub("", x)) or LIEU.search(x) and not re.search("شركة", x)))
    print(f"[ma] noms qui sont une adresse, écartés : {int(faux.sum())} annonces", flush=True); d = d[~faux].reset_index(drop=True)
    d["k"] = d["nom"].map(lettres); g = d.groupby("k")["rc"].nunique(); faux = d["k"].isin(set(g[g >= 40].index)) | d["k"].str.fullmatch(r"(?:SARL|SARLAU|AU|SOCIETE|STE|CONSTITUTION|DISSOLUTION|LIQUIDATION|شمم|شذمم)+")
    print(f"[ma] formules prises pour un nom (40 numéros différents et plus), écartées : {int(faux.sum())} annonces, {d.loc[faux, 'k'].nunique()} formules", flush=True); d = d[~faux].reset_index(drop=True)
    vt = d["ville"].replace(RATTACHE); d["trib_lu"] = d["tribunal"].notna(); d["tribunal"] = d["tribunal"].fillna(vt); d["sur"] = d["sur"].astype(bool) | d["src"].isin(["label", "corps"])
    # même numéro et même nom : même société, le tribunal nommé dans une annonce sert aux autres
    a = d[d["rc"].notna()]; lu = a[a["trib_lu"]].groupby(["rc", "k"])["tribunal"].agg(lambda s: s.value_counts().index[0]); m = a.set_index(["rc", "k"]).index.map(lu.to_dict().get); d.loc[a.index, "tribunal"] = pd.Series(m, index=a.index).where(lambda s: s.notna(), a["tribunal"])
    # numéro lu dans le texte libre et nom sans rapport avec celui du registre : le numéro n'est pas retenu
    a = d[d["rc"].notna() & d["tribunal"].notna()].copy(); a["f"] = a["rcsrc"].map({"entete": 0, "inscrit": 0}).fillna(2) + (~a["sur"]).astype(int)
    ref = a.sort_values(["f", "pub"], ascending=[True, False], kind="stable").drop_duplicates(["tribunal", "rc"]).set_index(["tribunal", "rc"])["nom"].to_dict()
    mots = lambda x: {lettres(w) for w in re.split(r"[\W_]+", x) if len(w) > 2} - {"STE", "SARL", "SOCIETE", "THE", "GROUP", "MAROC", "SERVICES", "SERVICE", "TRAVAUX", "TRANS", "TRANSPORT", "NEGOCE", "AND", "DES"}
    def proche(t, r, n, k):
        o = ref[(t, r)]; q = lettres(o); return k == q or (len(k) > 3 and (k in q or q in k)) or bool(mots(n) & mots(o))
    mal = [i for i, t, r, n, k in zip(a.index, a["tribunal"], a["rc"], a["nom"], a["k"]) if not proche(t, r, n, k)]
    print(f"[ma] {len(d)} annonces ; numéro et tribunal {len(a)} ; nom sans rapport avec le numéro {len(mal)}", flush=True); d.loc[mal, "rc"] = None
    cle = (d["tribunal"].map(slug, na_action="ignore") + "-" + d["rc"]).where(d["rc"].notna())
    # annonce sans numéro : rattachée si le nom, dans ce tribunal, ne désigne qu'une société
    n = d[cle.notna()].assign(c=cle).groupby(["tribunal", "k"])["c"].agg(["nunique", "first"]); u = n.loc[n["nunique"] == 1, "first"].to_dict(); x = cle.isna() & d["tribunal"].notna()
    cle[x] = [u.get(z) for z in zip(d.loc[x, "tribunal"], d.loc[x, "k"])]
    # tribunal inconnu : rattachée si ce nom (assez long) ne désigne qu'une société dans tout le pays, et si le numéro ne le dément pas
    n = d[cle.notna()].assign(c=cle).groupby("k")["c"].agg(["nunique", "first"]); u = n.loc[n["nunique"] == 1, "first"].to_dict(); x = cle.isna() & d["tribunal"].isna() & d["k"].str.len().ge(8)
    cle[x] = [c if c and (not r or c.rsplit("-", 1)[1] == r) else None for c, r in ((u.get(k), r if isinstance(r, str) else None) for k, r in zip(d.loc[x, "k"], d.loc[x, "rc"]))]
    x = cle.isna(); cle[x] = "NOM-" + d.loc[x, "tribunal"].map(slug, na_action="ignore").fillna("MA") + "-" + d.loc[x, "k"].str[:60]
    d["numero"] = cle; d["q"] = (~d["sur"]).astype(int) + (d["src"].eq("التسمية")).astype(int)
    B = d.sort_values(["numero", "q", "pub"], ascending=[True, True, False], kind="stable").drop_duplicates("numero").set_index("numero"); D = d.sort_values("pub", ascending=False, kind="stable"); r = pd.DataFrame(index=B.index)
    der = lambda c, M=D: M[M[c].notna()].drop_duplicates("numero").set_index("numero")[c].reindex(r.index)
    r["nom"] = B["nom"]; r["forme_brute"] = der("forme"); r["x_adresse"] = der("adresse"); r["ville"] = der("ville"); r["code_postal"] = der("cp"); r["x_capital"] = der("capital"); r["x_activites"] = der("activite"); r["x_ice"] = der("ice"); r["x_tribunal"] = der("tribunal"); r["numero_registre"] = der("rc"); r["x_derniere_annonce"] = der("pub")
    C = d[d["evt"].eq("creation")].drop_duplicates("numero").set_index("numero"); t = C["acte"].where((pd.to_datetime(C["pub"]) - pd.to_datetime(C["acte"], errors="coerce")).dt.days.between(0, 730), C["pub"]); r["date_debut"] = t.reindex(r.index)
    F = d[d["evt"].eq("cloture")].drop_duplicates("numero", keep="last").set_index("numero"); t = F["acte"].where((pd.to_datetime(F["pub"]) - pd.to_datetime(F["acte"], errors="coerce")).dt.days.between(0, 1100), F["pub"]); r["date_fin"] = t.reindex(r.index)
    L = d[d["evt"].eq("dissolution")]["numero"]; r["statut"] = "actif"; r.loc[r.index.isin(set(L)), "statut"] = "autre"; r.loc[r["date_fin"].notna(), "statut"] = "radie"; r["x_etat"] = r["statut"].map({"autre": "dissolution publiée", "radie": "clôture de la liquidation publiée"})
    r["activite_brute"] = r["x_activites"].str[:200]; return r.reset_index()


def lots(R, e):
    T = []
    for k in range(e["lots"]):
        R.r2().download_file("openfirm-site", f"_state/europe/ma-annonces/v{VERSION}-lot-{k:04d}.parquet", "/tmp/l.parquet"); T.append(R.pd.read_parquet("/tmp/l.parquet"))
    return R.pd.concat(T, ignore_index=True)


def sonde(R):
    pd = R.pd; e = R.r2_json("ma-annonces/etat.json"); d = lots(R, e); r = societes(R, d); nom = r["numero"].str.startswith("NOM-"); k = r["nom"].map(lettres)
    print(len(r), "sociétés ; sans clé de registre", int(nom.sum()), "dont tribunal inconnu", int(r["numero"].str.startswith("NOM-MA-").sum()), "avec numéro sans tribunal", int((nom & r["numero_registre"].notna()).sum()), "| statut", r["statut"].value_counts().to_dict())
    print("sans clé et même nom qu'une société à clé", int((nom & k.isin(set(k[~nom]))).sum()), "; noms en double parmi les sociétés à clé", int(k[~nom].duplicated().sum()), "; même nom et même numéro, autre tribunal", int(r[~nom].assign(k=k).duplicated(["k", "numero_registre"]).sum()))
    v = r["nom"].value_counts().head(12); print([(R.masque(x), int(n), "latin" if LAT.search(x) else "arabe", len(set(r.loc[r["nom"] == x, "x_tribunal"].dropna())), round(float(r.loc[r["nom"] == x, "numero_registre"].notna().mean()), 2)) for x, n in v.items()])
    print("doublons id", int(r["numero"].duplicated().sum()), "bulletins par an", collections.Counter(x[-13:-9] if False else re.search(r"/(20\d\d)/", x).group(1) if re.search(r"/(20\d\d)/", x) else "?" for x in e["faits"]))


def recolte(R):
    """Les numéros lus restent dans R2 : un passage ne relit que les nouveaux (et tout, si la lecture change de version)."""
    pd = R.pd; P = R.Poli(); outils(); t0 = time.time(); K = "ma-annonces"; L = liste(R, P)
    e = R.r2_json(f"{K}/etat.json") or {}
    if e.get("version") != VERSION:
        e = {"version": VERSION, "faits": {}, "lots": 0, "comptes": {}}
    reste = [x for x in L if x[2] not in e["faits"]]; print(f"[ma] {len(L)} numéros du {L[0][1]} au {L[-1][1]} ; à lire {len(reste)}", flush=True); lot = []; faits = []
    def garder():
        if lot:
            pd.DataFrame(lot).to_parquet("/tmp/lot.parquet", index=False, compression="zstd"); R.r2().upload_file("/tmp/lot.parquet", "openfirm-site", f"_state/europe/{K}/v{VERSION}-lot-{e['lots']:04d}.parquet"); e["lots"] += 1
        e["faits"].update(faits); R.r2().put_object(Bucket="openfirm-site", Key=f"_state/europe/{K}/etat.json", Body=json.dumps(e, ensure_ascii=False).encode()); lot.clear(); faits.clear()
    for i, x in enumerate(reste):
        if time.time() - t0 > 4 * 3600:
            garder(); raise RuntimeError(f"ma : temps du passage écoulé, {len(reste) - i} numéros restants, avancement gardé")
        try:
            r, c = numero(P, x)
        except R.Refus:
            garder(); raise
        except Exception as z:
            print(f"[ma] {x[0]} : {type(z).__name__} {str(z)[:120]}", flush=True); continue
        if r is None:
            print(f"[ma] {x[0]} ({x[1]}) : fichier absent ou illisible", flush=True); continue
        lot += r; faits.append((x[2], c)); [e["comptes"].__setitem__(k, e["comptes"].get(k, 0) + v) for k, v in c.items()]
        if len(faits) >= 25:
            garder(); print(f"[ma] {i + 1}/{len(reste)} numéros, {e['comptes']}, {int(time.time() - t0)} s", flush=True)
    garder(); d = lots(R, e); print(f"[ma] {len(e['faits'])} numéros lus, {e['comptes']}", flush=True); bilan(pd, d)
    r = societes(R, d); r["pays"] = "ma"; r["id"] = "ma:" + r["numero"]; r["individuelle"] = False; r["source"] = "Bulletin officiel du Maroc, annonces légales (sgg.gov.ma)"; r["licence"] = "publication officielle, licence non précisée"
    a = r["numero"].str.startswith("NOM-"); print(f"[ma] {len(r)} sociétés ; sans numéro de registre {int(a.sum())} ; statut {r['statut'].value_counts().to_dict()} ; créations {int(r['date_debut'].notna().sum())} ; par année {r['date_debut'].str[:4].value_counts().sort_index().tail(9).to_dict()}", flush=True)
    print("[ma] remplissage %", {c: round(100 * float(r[c].notna().mean()), 1) for c in r.columns}, "tribunaux", r["x_tribunal"].value_counts().head(12).to_dict(), flush=True)
    print("[ma] noms répétés (formes)", [(R.masque(x), int(n)) for x, n in r["nom"].value_counts().head(15).items()], flush=True)
    if len(r) < 100000:
        raise RuntimeError("ma : trop peu de sociétés, rien n'est écrit")
    r = R.avec_ancienne("ma", r)
    R.ecrire("ma", r, {"source": "Bulletin officiel du Royaume du Maroc, édition des annonces légales, judiciaires et administratives (Secrétariat général du gouvernement, sgg.gov.ma)", "licence": "publication officielle, licence non précisée", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": f"Sociétés citées dans les annonces du {L[0][1]} au {L[-1][1]} (créations, modifications, dissolutions). Actif : aucune dissolution publiée depuis 2020. Une société sans annonce depuis 2020 manque."})

"""Libye. Registre du commerce en ligne (cr.eidc.gov.ly) illisible au 01.01.2027.
Source lue : registre des marques de l'autorité du registre du commerce (cca.gov.ly) : sociétés libyennes titulaires ou mandataires."""
import collections, hashlib, json, re

URL = "https://cca.gov.ly/ar/trademarks?page="
SOURCE = "Autorité du registre du commerce de Libye (cca.gov.ly), registre des marques : titulaires et mandataires libyens"
VILLES = ("طرابلس مصراتة بنغازي زليتن الزاوية صبراتة غريان سبها البيضاء طبرق درنة اجدابيا سرت الخمس ترهونة زوارة جنزور تاجوراء المرج مسلاتة "
          "صرمان يفرن نالوت الزنتان هون الكفرة اوباري مرزق غدامس العجيلات الجميل رقدالين ككلة غات ودان القبة شحات الابيار القره بوللي قصر بن غشير").split(" ")
SOCIETE = r"شركه|الشركه|مصرف|مساهمه|تشاركيه|المسءوليه|دمم$"
AUTRE = r"^(?:ال)?(?:مصنع|معمل|مصانع|موسسه|جمعيه|جهاز|هيءه|جامعه|نادي|مطحن|مطاحن|مخبز|مركز|مجموعه|صندوق|وزاره|مستشفي|مصحه|منظمه|اتحاد|فندق)"


def propre(s):
    return re.sub(r"\s+", " ", re.sub(r"[\u0640\u064b-\u0652\u200e\u200f\u202a-\u202e\ufeff]", "", s or "")).strip(" .،,-/")


def simple(s):   # orthographe réduite : hamzas, ta marbouta, points fautifs fréquents
    s = propre(s).translate(str.maketrans("أإآٱةىؤئذثظ", "اااا" + "هيوءدتض"))
    s = re.sub(r"[^\w\s]", " ", s); s = re.sub(r"\bشركة?ه?(?=\S{4})", lambda m: m.group(0) + " " if m.group(0).endswith("ه") else m.group(0), s)
    return re.sub(r"\s+", " ", s).strip()


def cle(s):
    s = re.sub(r"(?:\b(?:دات|دو)\s+)?(?:ال)?مس\s?[وء]+ليه\s+(?:ال)?محدوده|\b(?:ال)?محدوده$|\bد\s*م\s*م\b|\bش\s*م\s*ل?\b|\bل\s*ل?\s*م\b", " ", simple(s))
    return re.sub(r"^(?:ال)?شركه", "", re.sub(r"\s+", "", s))


def forme(s):
    t = simple(s)
    if re.search(r"محدوده|\bد\s*م\s*م\b", t): return "شركة ذات مسؤولية محدودة"
    if re.search(r"مساهمه|\bش\s*م\b", t): return "شركة مساهمة"
    if "تشاركيه" in t: return "تشاركية"
    return None


def ville(a):
    a = re.sub(r"^(?:مدينه|ليبيا)\s*", "", simple(a))
    for v in VILLES:
        if re.match(r"(?:ال)?" + re.escape(re.sub("^ال", "", simple(v))) + r"\b", a): return v
    return None


def page(s):   # la liste est dans les données de la page
    t = "".join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', s))
    m = re.search(r'"pagination":(\{[^}]*\})', t); d = json.JSONDecoder(); L = []
    for q in re.finditer(r'\{"id":\d+,"documentId":"[a-z0-9]+","mark_name"', t):
        L.append(d.raw_decode(t[q.start():])[0])
    return L, json.loads(m.group(1)) if m else {}


def recolte(R):
    P = R.Poli(); M = {}; n, p = 1, 1; total = 0
    while p <= n:
        for essai in range(3):
            c, e, b = P.lire(URL + str(p)); L, m = page(b.decode("utf8", "replace")) if c == 200 else ([], {})
            if L and m.get("page") == p: break
            R.time.sleep(20)
        else:
            raise RuntimeError(f"page {p} : HTTP {c}, {len(b)} octets, forme inattendue")
        n, total = m["pageCount"], m["total"]; M.update({q["documentId"]: q for q in L}); p += 1
        if p % 50 == 0: print(f"[ly] page {p}/{n}, {len(M)} marques", flush=True)
    print(f"[ly] marques {len(M)} sur {total}", flush=True)
    if len(M) < 0.97 * total: raise RuntimeError("liste incomplète")
    S = {}; C = collections.Counter()
    for q in sorted(M.values(), key=lambda q: (q.get("order_date") or "9", q["documentId"])):
        for role in ("applicant", "agent"):
            nom, adr = propre(q.get(role + "_name")), propre(q.get(role + "_address")); t = simple(nom)
            pays = simple(q.get("applicant_nationality")) if role == "applicant" else ""
            if len(t) < 4 or nom == "لا يوجد": C[role, "vide"] += 1; continue
            if not ("ليبيا" in pays or "ليبيه" in pays or (role == "agent" and ("ليبيا" in simple(adr) or ville(adr)))): C[role, "hors de Libye ou inconnu"] += 1; continue
            soc = bool(re.search(SOCIETE, t) or forme(nom))
            if not soc and not re.search(AUTRE, t): C[role, "sans marque de société, écarté"] += 1; continue
            k = cle(nom)
            if len(k) < 3: C[role, "nom trop court"] += 1; continue
            C[role, "gardé"] += 1; s = S.setdefault(k, {"nom": nom, "soc": soc, "roles": set(), "marques": [], "dates": [], "classes": set()})
            s["soc"] |= soc; s["roles"].add(role)
            for ch, v in (("forme", forme(nom)), ("ville", ville(adr)), ("adresse", adr if adr != "لا يوجد" else None)):
                if v: s[ch] = v
            if role == "applicant":
                if propre(q.get("mark_name")): s["marques"].append(propre(q["mark_name"]))
                if re.match(r"\d{4}-\d\d-\d\d$", q.get("order_date") or ""): s["dates"].append(q["order_date"])
                s["classes"] |= {int(x) for x in re.findall(r"رقم\s*\(?\s*(\d{1,2})\b|الفئة\s*(\d{1,2})\b", json.dumps(q.get("goods_and_services") or "", ensure_ascii=False)) for x in x if x and 1 <= int(x) <= 45}
    print("[ly]", dict(C), "; sociétés", len(S), flush=True)
    lignes = []
    for k, s in S.items():
        num = "M" + hashlib.sha1(k.encode()).hexdigest()[:12].upper(); mq = list(dict.fromkeys(s["marques"]))
        lignes.append({"id": "ly:" + num, "pays": "ly", "numero": num, "nom": s["nom"], "forme_brute": s.get("forme"), "statut": "autre", "date_debut": None, "date_fin": None, "ville": s.get("ville"),
                       "source": SOURCE, "licence": "licence non précisée", "individuelle": False if s["soc"] else None, "x_adresse": s.get("adresse"), "x_marques": " ; ".join(mq[:15]) or None,
                       "x_nombre_marques": str(len(mq)) if mq else None, "x_premiere_marque_deposee": min(s["dates"]) if s["dates"] else None, "x_derniere_marque_deposee": max(s["dates"]) if s["dates"] else None,
                       "x_classes_nice": ", ".join(map(str, sorted(s["classes"]))) or None, "x_role": "mandataire en marques" if s["roles"] == {"agent"} else None})
    d = R.pd.DataFrame(lignes); d = d.drop_duplicates("id")
    print("[ly] remplissage", {c: round(float(d[c].notna().mean()), 2) for c in d.columns}, "; villes", d["ville"].nunique(), flush=True)
    d = R.avec_ancienne("ly", d)
    R.ecrire("ly", d, {"source": SOURCE, "licence": "licence non précisée", "lu_le": R.time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "sociétés libyennes citées au registre des marques (publication 2015 et après) ; le registre du commerce en ligne est hors service ; statut inconnu"})


def sonde(R):   # formes des noms, sur quelques pages
    P = R.Poli(); C = collections.Counter()
    for p in (30, 200, 350):
        L, m = page(P.lire(URL + str(p))[2].decode("utf8", "replace"))
        for q in L:
            a = q["applicant_name"]; t = simple(a); print(bool(re.search(SOCIETE, t) or forme(a)), bool(re.search(AUTRE, t)), q["applicant_nationality"], "|", a if "شرك" in a else R.masque(a), "|", cle(a) if "شرك" in a else "", "|", forme(a), "|", ville(q["applicant_address"]), "|", q["goods_and_services"])
    for u in ("https://portal-gucc.ly/", "https://portal.mcci.ly/", "https://mcci.ly/", "https://osr.ltnet.gov.ly/"):
        try:
            c, e, b = P.lire(u); s = b.decode("utf8", "replace"); print("##", u, c, len(b), re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s))[:900], re.findall(r"""href=["']([^"'#]+)""", s)[:50])
        except Exception as x: print("##", u, type(x).__name__, str(x)[:150])

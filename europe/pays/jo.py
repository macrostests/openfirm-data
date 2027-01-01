"""Jordanie : listes publiques des chambres d'industrie (Jordanie, Zarqa) et du dépositaire des titres, réunies à la base des entrepreneurs du bâtiment.
Le registre des sociétés (CCD) et le portail opendata.gov.jo ne répondent pas ici. Ni téléphone, ni adresse électronique, ni dirigeant gardés."""
import hashlib, html, json, re, urllib.parse

ENT = r"شرك|مؤسس|مصنع|مصانع|معمل|معامل|مخابز|مخبز|صناع|للإنتاج|لإنتاج|للانتاج|لانتاج|إنتاج|انتاج|منتجات|تجار|مجموعة|مشغل|محددة|منجرة|مطبعة|مطابع|ألمنيوم|المنيوم|ألبان|البان|مزارع|كسار|طوب|بلاط|رخام|حجر|أثاث|اثاث|موبيليا|حلويات|ملابس|أدوية|ادوية|ورشة|مركز|المساهمة|المحدودة|ذ\.?\s?م|فرع|[A-Za-z]{4}"
net = lambda s: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
cle = lambda s: re.sub(r"[^\w]", "", s.upper())
Q = lambda u: urllib.parse.quote(u, safe=":/?&=%#+,;@")


def chambre(P, dit):   # Chambre d'industrie de Jordanie : guide industriel
    U = "https://jci.org.jo/wp-json/wp/v2/"
    def tout(t, champs):
        o, i, n = [], 1, 1
        while i <= n:
            c, e, b = P.lire(f"{U}{t}?per_page=100&page={i}&orderby=id&order=asc&_fields={champs}")
            if c != 200:
                raise RuntimeError(f"jci {t} page {i} : HTTP {c}")
            j = json.loads(b); n = int(e.get("X-WP-TotalPages") or 1); o += j; i += 1
        dit(f"[jo] jci {t} : {len(o)} sur {e.get('X-WP-Total')}"); return o
    S = {q["id"]: net(q["name"]) for q in tout("sector", "id,name")}; B = {q["id"]: net(q["name"]) for q in tout("chamber-branch", "id,name")}
    return [dict(numero=f"JCI-{q['id']}", nom=net(q["title"]["rendered"]), activite_brute=" ; ".join(S.get(k, "") for k in q.get("sector") or []) or None,
                 x_chambre=" ; ".join(B.get(k, "") for k in q.get("chamber-branch") or []) or None, statut="autre", source="Jordanie, chambre d'industrie (JCI), guide industriel") for q in tout("company", "id,title,sector,chamber-branch")]


def zarqa(P, dit):   # Chambre d'industrie de Zarqa : membres, par lettre
    x = P.lire(Q("https://www.zci.org.jo/ar/members/ا"))[2].decode("utf8", "replace"); L = sorted({urllib.parse.unquote(a) for a in re.findall(r'href="(?:https://www\.zci\.org\.jo)?/ar/members/([^"?]+)"', x)}); o = {}; lus = 0
    for l in L:
        l = html.unescape(l).strip()
        if not l or re.search(r"[%\"./-]", l):
            continue
        p = 0
        while p < 60:
            c, e, b = P.lire(Q("https://www.zci.org.jo/ar/members/" + l) + (f"?page={p}" if p else "")); x = b.decode("utf8", "replace"); R_ = re.split(r'class="views-row ', x)[1:]; k = 0
            for r in R_:
                m = re.search(r'(?s)اسم المنشأة:.*?class="field-content">(.*?)</div>', r); g = re.search(r'(?s)المجموعة:.*?class="field-content">(.*?)</div>', r)
                if m and net(m.group(1)):
                    k += 1; o.setdefault(cle(net(m.group(1))), (net(m.group(1)), net(g.group(1)) if g else None))
            lus += k
            if not k or f"page={p + 1}" not in x:
                break
            p += 1
    dit(f"[jo] zarqa : {len(L)} lettres, {lus} lignes, {len(o)} noms")
    return [dict(numero="ZCI-" + hashlib.sha1(k.encode()).hexdigest()[:10], nom=n, activite_brute=g or None, ville="الزرقاء", x_chambre="غرفة صناعة الزرقاء", statut="autre", source="Jordanie, chambre d'industrie de Zarqa, membres") for k, (n, g) in o.items()]


def titres(P, dit):   # dépositaire des titres (SDC) : sociétés par actions, actions seulement
    o = {}
    for sc in (1, 2, 3):
        for s in ("active", "inactive"):
            vu = set(); p = 0
            while p < 40:
                x = P.lire(f"https://www.sdc.com.jo/ar/isinList?cat=900&sub_cat={sc}&status={s}" + (f"&page={p}" if p else ""))[2].decode("utf8", "replace"); k = 0
                for t in re.findall(r"(?s)<tr.*?</tr>", x):
                    d = [net(z) for z in re.findall(r"(?s)<td.*?</td>", t)]
                    if len(d) >= 5 and re.fullmatch(r"\d{4,8}", d[1]) and d[1] not in vu:
                        vu.add(d[1]); k += 1
                        if "سهم" in d[4]:
                            o.setdefault(d[1], dict(numero="SDC-" + d[1], nom=d[3], x_isin=d[2] if re.fullmatch(r"JO[0-9A-Z]{10}", d[2]) else None, forme_brute="شركة مساهمة عامة", statut="autre", individuelle=False, x_titre=s, source="Jordanie, dépositaire des titres (SDC)"))
                if not k:
                    break
                p += 1
            dit(f"[jo] titres {sc} {s} : {len(vu)} titres, {p} pages ; liens de pages {sorted(set(re.findall(r'[?&;](?:page|pageNo|p)=[0-9]+', x)))[:3]}")
    return list(o.values())


def lire(R, dit=print):
    P = R.Poli(); T = []
    for f in (titres, chambre, zarqa):
        try:
            T += f(P, dit)
        except R.Refus as e:
            dit(f"[jo] {f.__name__} : {e}")
    d = R.pd.DataFrame(T); d["nom"] = d["nom"].str.strip(); d = d[d["nom"].str.len() > 2]
    g = d["nom"].str.contains(ENT) | d["source"].str.contains("SDC"); dit(f"[jo] {len(d)} lignes, {int((~g).sum())} noms sans mot d'entreprise écartés"); d = d[g]
    d = d[~d["nom"].map(cle).duplicated()].reset_index(drop=True)
    soc = d["nom"].str.contains(r"شرك[ةه]|المساهمة|ذ\.?\s?م\.?\s?م"); mai = d["nom"].str.contains("^مؤسس[ةه]") & ~soc
    d["individuelle"] = [False if a or c == False else True if b else None for a, b, c in zip(soc, mai, d["individuelle"])]
    f = d["nom"].str.contains(r"ذ\.?\s?م\.?\s?م"); d["forme_brute"] = d["forme_brute"].where(d["forme_brute"].notna(), None)
    d.loc[f, "forme_brute"] = "شركة ذات مسؤولية محدودة"; d.loc[mai, "forme_brute"] = "مؤسسة فردية"; d["forme_brute"] = d["forme_brute"].fillna("(entreprise, forme non précisée)")
    d["id"] = "jo:" + d["numero"]; d["pays"] = "jo"; d["licence"] = "publication officielle, licence non précisée"
    dit(f"[jo] retenues {len(d)} ; sources {d['source'].value_counts().to_dict()} ; individuelle {d['individuelle'].value_counts(dropna=False).to_dict()}")
    return d


def sonde(R):
    d = lire(R); print(len(d), R.avec_ancienne("jo", d)["source"].value_counts())


def recolte(R):   # la base du bâtiment (JCCA, lecture « jo » de recolte.py) est gardée telle quelle
    d = R.avec_ancienne("jo", lire(R, lambda t: print(t, flush=True)))
    print(f"[jo] total {len(d)}, noms vides {int(d['nom'].isna().sum())}, numéros en double {int(d['id'].duplicated().sum())}, colonnes {list(d.columns)}", flush=True)
    R.ecrire("jo", d.drop_duplicates("id").reset_index(drop=True), {"source": "Jordanie : JCCA (bâtiment), chambres d'industrie (JCI, Zarqa), dépositaire des titres (SDC), GLEIF", "licence": "publication officielle, licence non précisée", "lu_le": "2027-01-01", "registre": False, "partiel": True,
             "note": "bâtiment, industrie et sociétés cotées seulement ; situation au registre non connue"})

"""Oman : listes officielles réunies. Conseil des marchés (sociétés inscrites, avec numéro de registre), autorité des services financiers, villes industrielles (Madayn).
Le registre du commerce (business.gov.om) est protégé : non lu. Écartés : personnes sous contrat de véhicule, propriétaires, indépendants (numéro d'identité), sociétés étrangères."""
import html as H, json, re, time, urllib.parse


def champs(t):   # champs cachés et saisis d'un formulaire ASP.NET, comme le navigateur les renverrait
    d = {}
    for m in re.findall(r"(?is)<input\b[^>]*>", t):
        a = dict((k.lower(), H.unescape(v)) for k, v in re.findall(r"""([\w$-]+)=["']([^"']*)["']""", m))
        if a.get("name") and a.get("type", "text").lower() in ("hidden", "text"):
            d[a["name"]] = a.get("value", "")
    return d


TB = "https://etendering.tenderboard.gov.om/product/publicDash"


def texte(h):
    return re.sub(r"\s+", " ", re.sub(r"(?is)<script.*?</script>|<style.*?</style>|<option.*?</option>|<[^>]+>", " ", h)).strip()


def lignes_tb(t):   # (identifiant interne, nom, numéros, catégories, échéances, type) ; ni adresse, ni téléphone, ni télécopie
    L = []
    for r in re.findall(r'(?is)<tr class="(?:odd|even)[^"]*">(.*?)</tr>', t):
        k = re.search(r"getProcActivities\('(\w+)'\)", r); r = re.sub(r"(?s)<!--.*?-->", "", r)
        c = [[H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", y))).strip() for y in re.split(r"(?i)<br\s*/?>", x)] for x in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", r)]
        if k and len(c) >= 9:
            L.append((k.group(1), " ".join(c[1]), " ".join(c[2]), [x for x in c[6] if x], [x for x in c[7] if x], " ".join(c[8]).strip()))
    return L


class Navigateur:   # liste « Sociétés inscrites », ouverte par le bouton public de l'accueil ; une page par seconde au plus ; arrêt à la première page de refus
    def __init__(self, R, langue):
        assert all(R.permis("https://etendering.tenderboard.gov.om/product/" + x) for x in ("publicDash", "ReportAction")), "robots.txt"
        self.R = R; self.p, self.n, self.g = R._chrome(); g = self.g; g.set_default_timeout(90000)
        try:
            g.goto(TB, wait_until="domcontentloaded"); g.wait_for_timeout(3000)
            if langue == "LTR":
                with g.expect_navigation(wait_until="domcontentloaded"):
                    g.locator("[onclick*=\"homePageLang('LTR')\"]:visible").first.click()
                g.wait_for_timeout(3000)
            with g.expect_navigation(wait_until="domcontentloaded"):
                g.locator("[onclick*='getRegVendors']").first.click()
            self.controle()
        except Exception:
            self.fin(); raise

    def controle(self):
        g = self.g
        for _ in range(20):   # la page peut encore se remplir
            t = g.content(); mal = re.findall(r"(?i)Security Page|request rejected|access denied|captcha", texte(t))
            if mal or "getProcActivities(" in t:
                break
            g.wait_for_timeout(1000)
        if mal or "getProcActivities(" not in t:
            raise RuntimeError(f"page inattendue, {len(t)} signes, {mal[:3]}, {g.url.split('?')[0] if not g.is_closed() else ''} : arrêt")
        self.t = t

    def page(self, k):
        self.g.wait_for_timeout(1100)
        with self.g.expect_navigation(wait_until="domcontentloaded") as r:
            self.g.evaluate("(k)=>{ShowPage(k)}", k)
        if r.value and r.value.status != 200:
            raise RuntimeError(f"HTTP {r.value.status} : arrêt")
        self.controle(); return lignes_tb(self.t)

    def fin(self):
        for f in (self.n.close, self.p.stop):
            try:
                f()
            except Exception:
                pass


PERSONNES = {"عقود المركبات", "صاحب العقار", "صاحب أعمال حرة", "Vehicle Contracts", "Vehicle Contract", "Property Owner", "Freelancer"}
ETRANGER = {"عالمية", "International"}
CLE = lambda n: re.sub(r"(WLL|LLC|SAOG|SAOC|SPC|COMPANY|CO|LTD|LIMITED|شمم|شمعع|شمعم|ششو)$", "", re.sub(r"[\W_ـ]", "", re.sub(r"\(.*?\)", " ", str(n or "")).upper()).replace("أ", "ا").replace("إ", "ا").replace("آ", "ا"))


def forme(*noms):
    for n in noms:
        x = " " + re.sub(r"[.\s/]+", " ", str(n or "")).upper() + " "; s = x.replace(" ", "")
        for k, a, b in (("SAOG", "SAOG", "شمعع"), ("SAOC", "SAOC", "شمعم"), ("SPC", "SPC", "ششو"), ("LLC", "LLC", "شمم")):
            if s.endswith(a) or s.endswith(b) or f" {a} " in x:
                return k
    return None


def lire_tb(R, langue, pages=None):
    L, N, k, der, reprises = {}, None, 1, 1, 0; t0 = time.time()
    while k <= der:
        try:
            if N is None:
                N = Navigateur(R, langue); M = lignes_tb(N.t); der = min(int(re.search(r'name="hidMax" value="(\d+)"', N.t).group(1)), pages or 10 ** 6)
                if k > 1:
                    M = N.page(k)
            else:
                M = N.page(k)
        except Exception as x:
            if "arrêt" in str(x) or reprises >= 6:   # refus ou page inattendue : on n'insiste pas
                raise
            reprises += 1; print(f"[om] marchés {langue}, page {k} : {type(x).__name__}, reprise {reprises}", flush=True)
            try:
                N and N.fin()
            except Exception:
                pass
            N = None; time.sleep(30); continue
        if not M:
            raise RuntimeError(f"page {k} vide : arrêt")
        for l in M:
            L[l[0]] = l
        if k % 50 == 0 or k == der:
            print(f"[om] marchés {langue} : page {k}/{der}, {len(L)} inscrits, {time.time() - t0:.0f} s", flush=True)
        k += 1
    N.fin(); return L


def societes_tb(L, jour):
    S, n = {}, {"personnes": 0, "étrangères": 0, "sans numéro": 0, "même numéro": 0}
    for k, nom, num, cat, fin, typ in L.values():
        m = re.fullmatch(r"(\d+)-(\d{5,8})", num)
        if typ in PERSONNES:
            n["personnes"] += 1; continue
        if typ in ETRANGER:
            n["étrangères"] += 1; continue
        if not m:
            n["sans numéro"] += 1; continue
        f = max([f"{q[6:]}-{q[3:5]}-{q[:2]}" for q in fin if re.fullmatch(r"\d\d-\d\d-\d{4}", q)], default=None); cr = m.group(2).lstrip("0")
        q = {"cle": k, "numero": cr, "nom": nom, "x_nom_arabe": nom, "activite_brute": cat[0] if cat else None, "x_activites": " ; ".join(dict.fromkeys(cat)) or None, "x_inscription_marches": m.group(1), "x_inscription_marches_fin": f,
             "x_taille": "PME" if "صغيرة" in typ else None, "statut": "actif" if f and f >= jour else "autre", "source": "Conseil des marchés d'Oman, sociétés inscrites"}
        if cr in S:
            n["même numéro"] += 1
            if (S[cr]["x_inscription_marches_fin"] or "") >= (f or ""):
                continue
        S[cr] = q
    print("[om] marchés :", len(L), "inscrits,", len(S), "sociétés ; écartés", n, flush=True); return S


def lire_fsa(R, P):
    T = {1: "Assurance", 2: "Courtier en assurance", 3: "Agent d'assurance", 4: "Réassurance", 5: "Gestion de frais de santé", 6: "Société de titres", 7: "Fonds de placement", 9: "Audit externe", 11: "Institution du marché des capitaux", 12: "Conseil juridique", 13: "Évaluation", 20: "Comptabilité et audit"}; S = {}
    P.lire("https://fsa.gov.om/Home/AuthorizedAndAccredited")
    for k, nom in T.items():
        a, n = 0, 1
        while a < n:
            q = {"draw": 1, "columns": [{"data": c, "name": "", "searchable": True, "orderable": c == "CompanyNameEn", "search": {"value": "", "regex": False}} for c in ("Id", "", "CompanyNameEn")], "order": [{"column": 2, "dir": "asc"}], "start": a, "length": 100, "search": {"value": "", "regex": False}, "companyType": str(k)}
            c, e, b = P.lire("https://fsa.gov.om/Home/GetCompaniesList", data=json.dumps(q).encode(), entetes={"Content-Type": "application/json; charset=utf-8", "X-Requested-With": "XMLHttpRequest"}); z = json.loads(b); n = z["recordsTotal"]
            if not z["data"]:
                break
            a += len(z["data"])
            for r in z["data"]:
                v = lambda c: re.sub(r"\s+", " ", str(r.get(c) or "")).strip(" -") or None
                cr = re.sub(r"\D", "", v("CRNumber") or "").lstrip("0"); d = (v("EstablishmentDate") or "")[:10]
                if not v("CompanyNameEn") or not 5 <= len(cr) <= 8:
                    continue
                if cr in S:
                    S[cr]["x_agrement"] += " ; " + nom if nom not in S[cr]["x_agrement"] else ""; continue
                S[cr] = {"numero": cr, "nom": v("CompanyNameEn"), "x_nom_arabe": v("CompanyNameAr"), "date_debut": d if "1900" < d[:4] <= "2100" and d[4:] != "-01-01T" and d[:4] not in ("1900", "0001") else None, "x_adresse": re.sub(r"(?i)(tel|phone|mobile|gsm|fax|e-?mail)\b.*", "", v("AddressEn") or "").strip(" ,-") or None,
                         "activite_brute": nom, "x_agrement": nom, "statut": "actif", "source": "Autorité des services financiers d'Oman (FSA)"}
    print("[om] services financiers :", len(S), "sociétés, datées", sum(bool(q["date_debut"]) for q in S.values()), flush=True); return S


def lire_madayn(R, P, pages=None, fiches=None):   # ni contact, ni téléphone, ni adresse électronique
    U = "https://ems.madayn.om/newDir/directory.aspx"; G = "ctl00$MainContent$RadGrid_tenants"; S = {}
    c, e, b = P.lire(U); t = b.decode("utf8", "replace"); k, n = 0, 1
    while k < n and not (pages and k >= pages):
        q = champs(t); q.update({"__EVENTTARGET": G, "__EVENTARGUMENT": f"FireCommand:{G}$ctl00;" + (f"Page;{k + 1}" if k else "PageSize;50")})
        c, e, b = P.lire(U, data=urllib.parse.urlencode(q).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded", "Referer": U}, timeout=240); t = b.decode("utf8", "replace")
        total, n = map(int, re.search(r"rgInfoPart\">.*?<strong>(\d+)</strong> items in\s*<strong>(\d+)</strong>", t, re.S).groups())
        for r in re.findall(r'(?is)<tr class="rg(?:Alt)?Row"[^>]*>(.*?)</tr>', t):
            v = [H.unescape(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))).strip() or None for x in re.findall(r"(?is)<td\b[^>]*>(.*?)</td>", r)]
            if len(v) > 8 and v[4] and (v[5] or v[6]):
                z = v[2] or ""; S[v[4]] = {"numero": "MAD-" + v[4], "nom": v[5] or v[6], "x_nom_arabe": v[6], "activite_brute": v[7] or v[8], "x_zone": z or None, "ville": re.sub(r"\s*Industrial (?:City|Estate)$", "", z) if re.search(r"Industrial (?:City|Estate)$", z) else None, "statut": "autre", "source": "Madayn, annuaire des villes industrielles"}
        k += 1
    print("[om] Madayn :", len(S), "entreprises sur", total, flush=True); D = {}
    try:
        for a, i in enumerate(list(S)[:fiches]):
            c, e, b = P.lire("https://ems.madayn.om/newDir/TenantDetails.aspx?lang=&tid=" + i); x = H.unescape(texte(b.decode("utf8", "replace"))); g = lambda p: (re.search(p, x) or [0, None])[1]
            if c != 200 or "Main Details" not in x:
                if c != 200 and sum(1 for q in D.values() if q is None) > 20:
                    print("[om] fiches Madayn : trop d'erreurs, arrêt à", a, flush=True); break
                D[i] = None; continue
            D[i] = g(r"Date Of Establishment :\s*(\d\d?/\d\d?/\d{4})"); S[i]["x_statut_juridique"] = g(r"Legal Status :\s*(.{2,40}?)\s+(?:Email|Phone|Fax|Post)\b"); S[i]["code_postal"] = g(r"Post Code:\s*(\d{3})\b")
    except R.Refus as z:
        print("[om] fiches Madayn :", z, flush=True)
    J = [q.split("/") for q in D.values() if q]; jm = sum(int(q[0]) > 12 for q in J); mj = sum(int(q[1]) > 12 for q in J); print("[om] fiches Madayn :", len(D), "lues,", len(J), "dates, jour en tête", jm, "mois en tête", mj, flush=True)
    for i, q in D.items():
        if q and (jm == 0) != (mj == 0):
            p = q.split("/"); p = p if jm else [p[1], p[0], p[2]]
            if "1950" <= p[2] <= time.strftime("%Y") and p[2] != "1900" and int(p[1]) <= 12 and int(p[0]) <= 31:
                S[i]["date_debut"] = f"{p[2]}-{int(p[1]):02d}-{int(p[0]):02d}"
    return S


def assembler(R, pages=None, fiches=None):
    P = R.Poli(); jour = time.strftime("%Y-%m-%d"); S = societes_tb(lire_tb(R, "RTL", pages), jour)
    try:   # second passage : les mêmes lignes en anglais, pour le nom
        E = lire_tb(R, "LTR", pages); n = 0; ar = {q["cle"]: q for q in S.values()}
        for k, l in E.items():
            if k in ar and re.search(r"[A-Za-z]{2}", l[1]):
                ar[k]["nom"] = l[1]; n += 1
        print("[om] noms latins :", n, "sur", len(S), flush=True)
    except Exception as x:
        print("[om] passage en anglais :", type(x).__name__, str(x)[:200], flush=True)
    for cr, q in lire_fsa(R, P).items():
        if cr in S:
            s = S[cr]; s.update({a: q[a] for a in ("date_debut", "x_adresse", "x_agrement", "nom", "x_nom_arabe") if q[a]}); s["statut"] = "actif"
        else:
            S[cr] = q
    K = {}
    for q in S.values():
        for a in ("nom", "x_nom_arabe"):
            c = CLE(q.get(a)); len(c) > 4 and K.setdefault(c, set()).add(q["numero"])
    try:
        M = lire_madayn(R, P, pages and 2, fiches); uni, vus = 0, set()
        for i, q in M.items():
            c = [CLE(q["nom"]), CLE(q["x_nom_arabe"])]; z = next((K[x] for x in c if len(K.get(x, ())) == 1), None)
            if z:   # même nom qu'une seule société déjà connue : une seule ligne
                s = S[next(iter(z))]; uni += 1
                for a in ("x_zone", "ville", "code_postal", "date_debut", "x_statut_juridique"):
                    if q.get(a) and not s.get(a):
                        s[a] = q[a]
            elif c[0] and c[0] not in vus:
                vus.add(c[0]); S[q["numero"]] = q
        print("[om] Madayn :", uni, "réunies,", len(vus), "ajoutées", flush=True)
    except Exception as x:
        print("[om] Madayn :", type(x).__name__, str(x)[:200], flush=True)
    d = R.pd.DataFrame(list(S.values())).drop(columns=["cle"]); d["pays"] = "om"; d["id"] = "om:" + d["numero"]; d["licence"] = "licence non précisée"; d["date_fin"] = None
    d["forme_brute"] = [forme(a, b) for a, b in zip(d["nom"], d["x_nom_arabe"])]; d["individuelle"] = [False if f or str(a) not in ("nan", "None") else None for f, a in zip(d["forme_brute"], d["x_agrement"])]
    if "x_statut_juridique" in d:   # villes industrielles : forme juridique publiée
        j = d["x_statut_juridique"].fillna(""); d["forme_brute"] = d["forme_brute"].where(d["forme_brute"].notna(), j.where(~j.isin(["", "Others"]), None)); print("[om] formes Madayn :", j[j != ""].value_counts().to_dict(), flush=True)
        seul = j.str.contains(r"(?i)sole|individual|proprietor"); d["individuelle"] = [True if s else False if x not in ("", "Others") else v for v, x, s in zip(d["individuelle"], j, seul)]
    print("[om] réunion :", len(d), "numéros uniques", d["numero"].nunique(), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict(), "| remplies", d.notna().sum().to_dict(), "| longueurs de numéro", d["numero"].str.len().value_counts().to_dict(), flush=True); return d


def sonde(R):
    assembler(R, pages=2, fiches=20)


def recolte(R):
    d = R.avec_ancienne("om", assembler(R))
    R.ecrire("om", d, {"source": "Conseil des marchés d'Oman, FSA, Madayn", "licence": "licence non précisée", "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "listes officielles réunies ; « actif » : inscription au Conseil des marchés ou agrément financier en cours, la situation au registre du commerce n'est pas publiée"})

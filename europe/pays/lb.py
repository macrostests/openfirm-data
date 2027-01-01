"""Liban : annuaire de la Chambre de Saïda et du Liban-Sud, établissements licenciés du ministère de l'Industrie, fournisseurs de l'Autorité des marchés publics.
Le registre du commerce (cr.justice.gov.lb) a un contrôle anti-robot : il n'est pas lu."""
import gzip, html, json, re, urllib.parse

CCIAS = "Chambre de commerce, d'industrie et d'agriculture de Saïda et du Liban-Sud (annuaire des sociétés inscrites)"
IND = "Liban, ministère de l'Industrie (guide industriel, établissements licenciés)"
PPA = "Liban, Autorité des marchés publics (fournisseurs)"
LIC = "licence non précisée"
RECHERCHES = [("work_type", m) for m in "aei"] + [("company_name", m) for m in "اeaoiuيوylrnstرمنلبدسعتdmcbgp0123"]
ZAHLE = "Chambre de commerce, d'industrie et d'agriculture de Zahlé et de la Bekaa (annuaire des membres)"
TITULAIRE = re.compile(r"\s*[-/(–،]*\s*\b(?:ل|و)?(?:صاحب|صاحبت|[اأ]صحاب)(?:ها|هما|هم|ه)\b.*$")   # « مؤسسة X لصاحبها Y » : le nom du propriétaire n'est pas gardé
SOC = re.compile(r"(?i)شركة|شركات|ش\s*\.?\s*م\s*\.?\s*[لم]|\bs\.?\s*a\.?\s*l\b|\bs\.?\s*a\.?\s*r\.?\s*l\b|\bltd\b|\bllc\b|\bl\.l\.c|\binc\b|\bcompany\b|\bco\b|\bcorp|\bholding\b|\boffshore\b|\bgroup\b|\bbank\b|\bsté\b|\bst[eé] ")
PUBLIC = re.compile(r"(?i)^\W*(?:وزارة|بلدية|اتحاد بلديات|إتحاد بلديات|محافظة|قائمقامية|قيادة الجيش|الجيش اللبناني|المديرية العامة|مديرية|رئاسة|مجلس (?:النواب|الوزراء)|ministry|municipality|municipalit[eé]|test\b)")


def txt(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x or ""))).strip()


def lire(P, u, essais=3, timeout=300):
    for i in range(essais):
        c, e, b = P.lire(u, entetes={"Accept-Encoding": "gzip"}, timeout=timeout)
        if c == 200:
            return e, (gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b).decode("utf-8", "replace")
    raise RuntimeError(f"HTTP {c}")


def enseigne(n):
    c = TITULAIRE.sub("", re.sub(r"^\s*السادة\s+", "", n or "")).strip(" -/()"); return c if len(c) > 3 else n


def jour(v):
    m = re.fullmatch(r"(\d\d)-(\d\d)-(\d{4})", v or ""); return f"{m[3]}-{m[2]}-{m[1]}" if m and "1850" < m[3] < "2028" and m[2] <= "12" and m[1] <= "31" else None


def cle(s):
    return re.sub(r"[\W_]", "", s.upper().translate(str.maketrans("أإآىة", "ااايه")))


def lieux(P):
    T = {}
    for t in ("governorate", "district", "region", "isic", "industrial_activity", "permit_category"):
        p = 1
        while True:
            e, x = lire(P, f"https://www.industry.gov.lb/wp-json/wp/v2/{t}?per_page=100&page={p}&_fields=id,name,parent")
            L = json.loads(x); T.update({q["id"]: (txt(q["name"]), q.get("parent")) for q in L})
            if p >= int(e.get("X-WP-TotalPages") or 1):
                break
            p += 1
        print(f"[lb] {t} : {p} pages, {len(T)} termes", flush=True)
    return T


def industrie(P, T):
    S, p = [], 1
    nom = lambda q, c: next((T[i][0].replace("_", " ") for i in q.get(c) or [] if i in T), None)
    while True:
        e, x = lire(P, f"https://www.industry.gov.lb/wp-json/wp/v2/industrial_permits?per_page=100&page={p}&orderby=id&order=asc&_fields=id,title,permit_category,industrial_activity,governorate,district,region,isic")
        for q in json.loads(x):
            n = txt(q["title"]["rendered"]); s = bool(SOC.search(n))
            S.append({"numero": f"MI-{q['id']}", "nom": n, "ville": nom(q, "region"), "activite_brute": nom(q, "industrial_activity"), "source": IND, "individuelle": False if s else None,
                      "x_region": nom(q, "governorate"), "x_district": nom(q, "district"), "x_code_activite": nom(q, "isic"), "x_categorie_licence": nom(q, "permit_category")})
        if p >= int(e.get("X-WP-TotalPages") or 1):
            break
        p += 1
    print(f"[lb] industrie : {len(S)} établissements, annoncés {e.get('X-WP-Total')}", flush=True); return S


def chambre(P, villes):
    S, sans, total = {}, 0, None
    for c, m in RECHERCHES:
        try:
            _, x = lire(P, "https://www.ccias.org.lb/directory?" + c + "=" + urllib.parse.quote(m), 1, 600)
        except Exception as z:
            print(f"[lb] chambre, une lettre : {type(z).__name__} {str(z)[:100]}", flush=True)
            if type(z).__name__ == "Refus":
                break
            continue
        total = total or int((re.findall(r'data-count="(\d+)"', x) or [0])[0]); av = len(S)
        for q in x.split('id="modalDirectory_')[1:]:
            k = q[:q.find('"')]
            if k in S:
                continue
            f = {txt(a): txt(re.sub(r"(?s)<!--.*?-->", "", b)) for a, b in re.findall(r"(?s)<th[^>]*>(.*?)</th>\s*<td[^>]*>(.*?)</td>", re.sub(r"(?s)<svg.*?</svg>", "", q[:q.find("</table>")]))}
            g = lambda c: (lambda v: None if v in ("", "-") else v)(re.sub(r"[=\s]+$", "", f.get(c) or "").strip())
            n, t, a = g("Company Name"), g("Company Type"), g("Location"); ind = bool(re.search(r"(?i)propriet|individual|sole", t or ""))
            v = re.split(r"\s*[-–،,]\s*", a or "")[0].strip()
            S[k] = {"numero": k, "nom": n, "forme_brute": t, "date_debut": jour(g("Establish Date")), "ville": v if cle(v) in villes else None, "activite_brute": (g("Works In") or "")[:400] or None, "source": CCIAS,
                    "individuelle": ind if t else None, "x_adresse": None if ind else a, "x_district": g("Districts"), "x_classe": g("Level")}
        sans = 0 if len(S) > av else sans + 1; print(f"[lb] chambre : +{len(S) - av}, {len(S)} sur {total}", flush=True)
        if (total and len(S) >= total) or sans >= 9:
            break
    return list(S.values())


def zahle(P, villes):
    import hashlib
    S, p, fin = {}, 1, 1
    while p <= fin:
        _, x = lire(P, "https://www.cciaz.org.lb/english/membersearch.php?search=1&menu=127-local&parent=&lname=&ln_comm=&lkind=" + (f"&thispage={p}" if p > 1 else ""))
        fin = max([fin] + [int(q) for q in re.findall(r"thispage=(\d+)", x)]); av = len(S); y = x[x.rfind("</form>"):]
        for r in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", y):
            c = [txt(q) for q in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)]
            if len(c) != 5 or c[0] == "Company" or len(c[0]) < 2:
                continue
            k = "Z-" + hashlib.sha1((cle(c[0]) + "|" + cle(c[4])).encode()).hexdigest()[:10]; s = bool(SOC.search(c[0])); v = re.split(r"\s*[-–،,]\s*", c[4])[0].strip()
            S[k] = {"numero": k, "nom": c[0], "ville": v if cle(v) in villes else None, "activite_brute": c[3][:400] or None, "source": ZAHLE, "individuelle": False if s else None, "x_adresse": (c[4] or None) if s else None}
        if len(S) == av:   # page répétée ou vide : fin
            print(f"[lb] Zahlé p{p} : rien de nouveau", flush=True); break
        p += 1
    print(f"[lb] Zahlé : {len(S)} membres, {fin} pages", flush=True); return list(S.values())


def marches(P):
    S, vus, p, fin, vides, publics = [], set(), 1, 1, 0, 0
    while p <= fin:
        try:
            _, x = lire(P, f"https://www.ppa.gov.lb/ar/suppliers?page={p}")
        except Exception as z:
            print(f"[lb] marchés p{p} : {type(z).__name__} {str(z)[:100]}", flush=True)
            if type(z).__name__ == "Refus" or p == 1:
                break
            p += 1; continue
        if p == 1:
            fin = -(-int(re.search(r'of\s*<span class="fw-semibold">(\d+)', x)[1]) // 100)
        for r in re.findall(r"(?is)<tr>(.*?)</tr>", x):
            c = [txt(q) for q in re.findall(r"(?is)<td>(.*?)</td>", r)]
            if len(c) < 9 or not c[0].isdigit():
                continue
            noms = list(dict.fromkeys(q for q in c[2:5] if len(q) > 1 and re.search(r"[^\W\d_]{2}", q)))
            if not noms:
                vides += 1; continue
            if PUBLIC.search(noms[0]):
                publics += 1; continue
            f = re.sub(r"\D.*", "", c[5]).lstrip("0"); f = f if 3 < len(f) < 10 else None; k = f or cle(noms[0])
            if k in vus:
                continue
            vus.add(k); s = bool(SOC.search(" ".join(noms)))
            S.append({"numero": f"PPA-{c[0]}", "nom": noms[0], "source": PPA, "individuelle": False if s else None, "x_nom_en": noms[1] if s and len(noms) > 1 else None, "x_numero_fiscal": f if s else None, "x_adresse": (c[8] or None) if s else None})
        if p % 20 == 0:
            print(f"[lb] marchés p{p}/{fin} : {len(S)}", flush=True)
        p += 1
    print(f"[lb] marchés : {len(S)} fournisseurs distincts, {vides} sans nom, {publics} organismes publics écartés", flush=True); return S


def recolte(R):
    P = R.Poli(); T = lieux(P); I = industrie(P, T)
    villes = {cle(n) for n, _ in T.values() if n and not n[0].isdigit()}
    C, Z, M = chambre(P, villes), zahle(P, villes), marches(P); D, vus = [], set()
    print(f"[lb] lus : chambre {len(C)}, Zahlé {len(Z)}, industrie {len(I)}, marchés {len(M)}", flush=True)
    if len(C) < 8000 or len(Z) < 1000 or len(I) < 6000 or len(M) < 14000:   # 1er passage complet : 8 443, 6 927 et 15 835
        raise RuntimeError("une des quatre listes est incomplète, rien n'est écrit")
    for L in (C, Z, I, M):   # même nom dans deux listes : la première l'emporte ; à l'intérieur d'une liste, chaque numéro reste
        for q in L:
            q["nom"] = enseigne(q["nom"])
        k = [cle(q["nom"] or "") for q in L]; D += [q for q, c in zip(L, k) if len(c) < 6 or c not in vus]; vus |= set(k)
    d = R.pd.DataFrame(D); d["pays"] = "lb"; d["id"] = "lb:" + d["numero"]; d["statut"] = "autre"; d["licence"] = LIC
    d = d[d["nom"].fillna("").str.len() > 1].drop_duplicates("id").reset_index(drop=True); print(f"[lb] réunies {len(d)} ; {d['source'].value_counts().tolist()} ; sociétés {int((d['individuelle'] == False).sum())}, individuelles {int((d['individuelle'] == True).sum())} ; remplies {(d.notna().mean() * 100).round().astype(int).to_dict()}", flush=True)
    d = R.avec_ancienne("lb", d)
    R.ecrire("lb", d, {"source": " ; ".join((CCIAS, ZAHLE, IND, PPA)), "licence": LIC, "lu_le": "2027-01-01", "registre": False, "partiel": True,
                       "note": "Quatre listes officielles réunies, sans le registre du commerce : inscrits visibles de la Chambre de Saïda et du Liban-Sud (environ 8 400, pour 27 676 annoncés sur sa page), membres de celle de Zahlé et de la Bekaa, établissements industriels licenciés de tout le pays, fournisseurs de l'État. Beyrouth, Mont-Liban et Nord très partiels. Statut non publié."})


def sonde(R):   # contrôle des motifs, sans demande réseau
    for n in ("مؤسسة النور لصاحبها فلان", "السادة بنك ش م ل", "مؤسسة النور لاصحابها أ و ب", "شركة صاحب"):
        print(enseigne(n))

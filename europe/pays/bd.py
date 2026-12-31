"""Bangladesh : le registre des sociétés (RJSC, roc.gov.bd) demande un captcha. Base PARTIELLE tirée de listes officielles publiées :
 - National Board of Revenue : assujettis à la TVA équipés d'une caisse fiscale, avec leur numéro BIN (PDF du 11.12.2024), et liste des établissements équipés sans numéro ;
 - Custom Bond Commissionerate, Chattogram : titulaires de licences d'entrepôt sous douane (actives, suspendues, fermées, annulées) ;
 - Bangladesh Public Procurement Authority : titulaires des marchés publics publiés ;
 - Direction générale de la santé : cliniques, centres de diagnostic et banques du sang privés agréés (14.01.2020) ;
 - Bangladesh Securities and Exchange Commission : sociétés autorisées à lever du capital.
Ni dirigeant, ni téléphone, ni adresse électronique."""
import hashlib, html, json, re, subprocess, sys, urllib.parse


def voir(R, P, u, liens=r"(?i)\.(?:pdf|xlsx?|csv|zip|docx?)\b", n=12, menu=0, **k):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=5000000, **k)
    except R.Refus as x:
        print(f"[bd] {u} : REFUS {x}", flush=True); return ""
    except Exception as x:
        print(f"[bd] {u} : {type(x).__name__} {str(x)[:110]}", flush=True); return ""
    t = b.decode("utf8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[bd] {u} : {c} {e.get('Content-Type')} {len(b)} o ; {html.unescape(ti.group(1)).strip()[:80] if ti else ''} ; tr {len(re.findall('(?i)<tr', t))} table {len(re.findall('(?i)<table', t))} captcha {len(re.findall('(?i)captcha', t))}", flush=True)
    L = list(dict.fromkeys(re.findall(r"""(?:href|src|action|url)\s*[=:]\s*["']([^"' ]+)""", t)))
    d = [x for x in L if re.search(liens, x)]
    if d:
        print(f"     {len(d)} liens : " + " | ".join(x[-130:] for x in d[:n]), flush=True)
    if menu:
        print("     tous : " + " | ".join(x[-90:] for x in L if not re.search(r"(?i)\.(css|png|jpe?g|svg|ico|woff2?)", x))[:menu], flush=True)
    return t


def robots(R, h):   # le fichier robots.txt lui-même : pourquoi est-il illisible ?
    import urllib.request, urllib.error
    try:
        with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=20) as r:
            b = r.read(3000); print(f"[bd] robots {h} : {r.status} {r.headers.get('Content-Type')} {len(b)} o ; {b[:250]!r}", flush=True)
    except urllib.error.HTTPError as x:
        print(f"[bd] robots {h} : HTTP {x.code}", flush=True)
    except Exception as x:
        print(f"[bd] robots {h} : {type(x).__name__} {str(x)[:110]}", flush=True)


def forme(R, t, n=3):   # tableau d'une page : en-têtes et formes masquées
    for tb in re.findall(r"(?is)<table.*?</table>", t)[:4]:
        L = [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in re.findall(r"(?is)<tr.*?</tr>", tb)]
        L = [l for l in L if l]
        print(f"     tableau {len(L)} lignes ; en-têtes {re.findall(r'(?is)<th[^>]*>(.*?)</th>', tb)[:12]} ; formes {[[R.masque(c) for c in l[:9]] for l in L[1:1 + n]]}", flush=True)


def chaines(R, hotes):   # serveurs qui oublient leur certificat intermédiaire : vérification complète avec l'intermédiaire publié par l'autorité
    import urllib.request
    o = urllib.request.urlopen; ctx = {}
    for h in hotes:
        try:
            ctx[h] = R.contexte_chaine(h)
        except Exception as x:
            print(f"[bd] chaîne {h} : {type(x).__name__} {str(x)[:120]}", flush=True)
    def ouvrir(q, *a, **k):
        h = urllib.parse.urlsplit(q if isinstance(q, str) else q.full_url).hostname
        return o(q, *a, **({"context": ctx[h]} if h in ctx else {}), **k)
    urllib.request.urlopen = ouvrir
    return ctx


def cases(tb):
    return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?i)<br\s*/?>|</p>|</div>", " ¦ ", c)))).strip(" ¦") for c in re.findall(r"(?is)<t[hd][^>]*>(.*?)</t[hd]>", l)] for l in re.findall(r"(?is)<tr.*?(?=<tr|</table|$)", tb)]


def sonde(R):
    import subprocess, sys, collections
    P = R.Poli()
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    for x in ("license/status-active", "license/status-suspended", "licenstatus/close", "licenstatus/cancel", "bin/lock-list", "gb/lock-list"):
        t = voir(R, P, "https://www.cbcctg.gov.bd/wp-json/" + x)
        try:
            j = json.loads(t); j = j if isinstance(j, list) else next((v for v in j.values() if isinstance(v, list)), [j]) if isinstance(j, dict) else j
            print("     ", len(j), type(j[0]).__name__, list(j[0])[:20] if isinstance(j[0], dict) else len(j[0]), [R.masque(v)[:50] for v in (j[0].values() if isinstance(j[0], dict) else j[0])][:14], flush=True)
        except Exception as x:
            print("      pas de JSON", type(x).__name__, flush=True)
    B = "http://hospitaldghs.gov.bd/wp-content/uploads/2020/01/"
    for f in ("Private-Hospital-Clinic-New-upto-14-January-2020.pdf", "Private-Hospital-Clinic-Renew-upto-14-January-2020.pdf", "Diagnostic-Center-New-upto-14-January-2020.pdf", "Diagnostic-Center-Renew-upto-14-January-2020.pdf", "Blood-Bank-New-upto-14-January-2020.pdf"):
        try:
            c, e, b = P.lire(B + f, timeout=200); open("/tmp/h.pdf", "wb").write(b)
            with pdfplumber.open("/tmp/h.pdf") as d:
                tb = d.pages[0].extract_tables(); tc = d.pages[len(d.pages) // 2].extract_tables(); print(f"[bd] {f} : {c} {len(b)} o, {len(d.pages)} pages, {[(len(x), len(x[0])) for x in tb + tc]} ; en-tête {tb[0][:1] if tb else (d.pages[0].extract_text() or '')[:80]}", flush=True)
                for l in (tb[0][1:3] + tc[0][:2] if tb and tc else []):
                    print("      ", [R.masque(x) for x in l], flush=True)
        except Exception as x:
            print(f"[bd] {f} : {type(x).__name__} {str(x)[:120]}", flush=True)
    for u in ("https://www.sec.gov.bd/public-ltd-company", "https://www.sec.gov.bd/private-ltd-company"):
        t = voir(R, P, u, liens=r"page=|ltd-company", n=20); T = [l for l in cases(t) if len(l) > 3]; print("     ", len(T), T[:1], collections.Counter(re.sub(r"[\d,./-]+", "9", l[2])[:30] for l in T).most_common(5), flush=True)
    for a, k in (("contract-award", 0), ("contract-award", 100), ("contract-award", 300), ("noa-award", 0), ("noa-award", 200)):
        t = voir(R, P, f"https://bppa.gov.bd/{a}/{a}-list.html?page={k}"); q = 6 if a[0] == "c" else 4
        print("     ", [[R.masque(l[q])[:60], len(l[q])] for l in cases(t) if len(l) > 6 and l[0].strip().isdigit()][:10], flush=True)
        n = (re.findall(r"awards-(\d+)\.html", t) or [0])[0]
        if n and k < 101:
            t = voir(R, P, f"https://bppa.gov.bd/{a}-details/{a}s-{n}.html"); L = [x for l in cases(t) for x in l if x and x != ":"]
            print("      libellés :", [x[:40] if re.search("(?i)^(name|location|address|contract|consultant|supplier|date|status|was|if|procure|proposed|agency|ministry|evalu)", x) and len(x) < 60 and not re.search(r"\d", x) else "~" + str(len(x)) for x in L], flush=True)
    t = voir(R, P, "https://nbr.gov.bd//frontend_controllers/efd_controller/index/eng"); T = [l for l in cases(re.findall(r"(?is)<table.*?</table>", t)[0]) if len(l) == 6]
    print("      EFD", len(T), "catégories", collections.Counter(l[4] for l in T).most_common(12), "noms distincts", len({l[1].lower() for l in T}), "couples", len({(l[1].lower(), l[2].lower()) for l in T}), flush=True)


DISTRICTS = """Bagerhat Bandarban Barguna Barishal Bhola Bogura Brahmanbaria Chandpur Chapainawabganj Chattogram Chuadanga Cumilla Cox's-Bazar Dhaka Dinajpur Faridpur Feni Gaibandha Gazipur Gopalganj Habiganj Jamalpur Jashore Jhalokathi Jhenaidah Joypurhat Khagrachhari Khulna Kishoreganj Kurigram Kushtia Lakshmipur Lalmonirhat Madaripur Magura Manikganj Meherpur Moulvibazar Munshiganj Mymensingh Naogaon Narail Narayanganj Narsingdi Natore Netrokona Nilphamari Noakhali Pabna Panchagarh Patuakhali Pirojpur Rajbari Rajshahi Rangamati Rangpur Satkhira Shariatpur Sherpur Sirajganj Sunamganj Sylhet Tangail Thakurgaon""".split()
VARIANTES = {"Chittagong": "Chattogram", "Comilla": "Cumilla", "Jessore": "Jashore", "Bogra": "Bogura", "Barisal": "Barishal", "Cox's Bazar": "Cox's Bazar", "Coxs Bazar": "Cox's Bazar", "Coxsbazar": "Cox's Bazar", "Cox'S Bazar": "Cox's Bazar", "Laxmipur": "Lakshmipur",
             "Netrakona": "Netrokona", "Moulavibazar": "Moulvibazar", "Maulvibazar": "Moulvibazar", "Jhalokati": "Jhalokathi", "Narayangonj": "Narayanganj", "Munshigonj": "Munshiganj", "Manikgonj": "Manikganj", "Sirajgonj": "Sirajganj", "Kishoregonj": "Kishoreganj",
             "Gopalgonj": "Gopalganj", "Sunamgonj": "Sunamganj", "Hobiganj": "Habiganj", "Habigonj": "Habiganj", "Norsingdi": "Narsingdi", "Khagrachari": "Khagrachhari", "Chapai Nawabganj": "Chapainawabganj", "Brahmanbaria": "Brahmanbaria", "B. Baria": "Brahmanbaria"}
VILLES = {**{d.replace("-", " ").lower(): d.replace("-", " ") for d in DISTRICTS}, **{k.lower(): v for k, v in VARIANTES.items()}}
VILLE = re.compile(r"(?i)\b(" + "|".join(sorted(map(re.escape, VILLES), key=len, reverse=True)) + r")\b(?!\s*(?:road|rd|highway|cantonment|trunk|university|bank))")
ETRANGER = re.compile(r"(?i)\b(?:china|p\.?\s?r\.?\s?c|india|japan|korea|singapore|malaysia|germany|france|italy|spain|u\.?k\.?|united kingdom|england|u\.?s\.?a|turkey|t[uü]rkiye|denmark|sweden|norway|finland|netherlands|belgium|switzerland|austria|australia|canada|"
                      r"thailand|vietnam|pakistan|nepal|sri lanka|hong kong|taiwan|dubai|u\.?a\.?e|russia|ukraine|greece|portugal|poland|czech|new delhi|kolkata|beijing|shanghai|tokyo|seoul|mumbai|indonesia|philippines|egypt|israel|ireland|luxembourg|iran|saudi)\b")
LTD = re.compile(r"(?i)\b(?:ltd|limited|plc|pvt|llc|inc|corporation)\b")
METIER = re.compile(r"(?i)\b(?:m/s|messrs|ltd|limited|plc|pvt|inc|corp\w*|compan\w+|co|enterprises?|traders?|trading|construct\w*|builders?|engineer\w*|consult\w*|associates?|international|brothers|bros|stores?|agenc\w+|syndicate|group|systems?|technolog\w+|solutions?|"
                    r"services?|industr\w+|works|motors|electr\w+|computers?|press|printers?|printing|pharma\w*|supplier\w*|firm|organi[sz]ation|foundation|centre|center|institute|network|communications?|media|design\w*|architects?|developers?|power|energy|steel|cement|jv|joint venture|"
                    r"restaurant|hotel|shop|mart|fashion\w*|jewell?er\w*|tailor\w*|sweets?|bakery|bazar|food\w*|house|gallery|electronics?|furniture|cafe|kitchen|biriyani|motor|auto|studio|parlou?r|salon|saloon|boutique|textiles?|garments?|traders|library|pharmacy|medical|dental|clinic|hospital|"
                    r"collection|plaza|super|store|corner|point|world|zone|club|resort|courier|transport\w*|cable|online|digital|telecom|mobile|tiles|sanitary|hardware|paint|glass|optics?|watch|shoes?|leather|bags?|cosmetics|toys?|books?|sports?|crafts?|caterers?|catering|confectionery|chinese|"
                    r"fast|coffee|juice|grill|kabab|dine|dining|lounge|community|convention|decorat\w*|filling|station|lpg|gas|oil|rice|flour|mills?|farm|fisher\w*|poultry|feed|agro|seed|cold|storage)\b|&")
PERSONNE = re.compile(r"(?i)^(?:md|mohd|mohammad|mohammed|muhammad|mst|mrs|mr|dr|prof|engr|adv|sheikh|sk|syed|kazi|begum|haji|al-?haj)\b[. ]")
propre = lambda t: re.sub(r"\s+", " ", str(t or "").replace("\x00", " ")).strip(" ,;¦-|")
nomme = lambda n: re.sub(r"\s*\(?\s*vat registered\s*\)?$", "", propre(n), flags=re.I)
cle = lambda n: re.sub(r"\W+", "", re.sub(r"(?i)\bpvt\b|\bprivate\b|\bthe\b", "", re.sub(r"(?i)\blimited\b", "ltd", re.sub(r"(?i)^\W*(?:m\s?/?\s?s\b|messrs)[.: ]*", "", str(n)))).lower())


def ville(a):
    m = VILLE.findall(a or ""); return VILLES[m[-1].lower()] if m else None


def ligne(num, nom, adr, src, statut="autre", **x):
    nom, adr = nomme(nom), propre(adr) or None
    return {"numero": num or "LISTE-" + hashlib.sha1((cle(nom) + "|" + re.sub(r"\W+", "", (adr or "").lower())[:40]).encode()).hexdigest()[:12], "nom": nom, "statut": statut, "x_adresse": adr, "ville": x.pop("ville", None) or ville(adr), "source": src,
            "forme_brute": "Limited" if LTD.search(nom) else None, "individuelle": bool(PERSONNE.match(nom) and not METIER.search(nom)) or None, **x}


def nbr_bin(P, pdfplumber):
    """Assujettis à la TVA équipés d'une caisse fiscale : numéro BIN de 13 chiffres."""
    c, e, b = P.lire("https://nbr.gov.bd/uploads/publications/BIN_Holder_List.pdf", timeout=600); open("/tmp/bin.pdf", "wb").write(b); L = []; vues = autres = 0
    with pdfplumber.open("/tmp/bin.pdf") as d:
        for pg in d.pages:
            for tb in pg.extract_tables():
                for l in tb:
                    if len(l) != 8 or l[0] == "S/N":
                        continue
                    n = re.sub(r"\D", "", l[1] or ""); vues += 1
                    if len(n) != 13 or not propre(l[2]):
                        autres += 1; continue
                    L.append(ligne(n, l[2], l[3], "National Board of Revenue, assujettis à la TVA équipés d'une caisse fiscale", "actif", x_bureau_tva=" / ".join(propre(v) for v in l[6:8] if propre(v)) or None))
            pg.close()
    print(f"[bd] BIN : {vues} lignes, {autres} sans numéro lisible, {len({l['numero'] for l in L})} numéros", flush=True); return L


def nbr_efd(P):
    c, e, b = P.lire("https://nbr.gov.bd//frontend_controllers/efd_controller/index/eng", timeout=300); T = [l for l in cases(re.findall(r"(?is)<table.*?</table>", b.decode("utf8", "replace"))[0]) if len(l) == 6 and l[0].isdigit()]
    L = [ligne(None, l[1], l[2], "National Board of Revenue, établissements équipés d'une caisse fiscale", ville=ville(l[5]) or ville(l[2]), x_quartier=propre(l[5]) or None) for l in T if len(propre(l[1])) > 1]
    print(f"[bd] caisses sans numéro : {len(L)} lignes", flush=True); return L


def bond(P):
    D = {}
    for x, st in (("gb/lock-list", ""), ("bin/lock-list", ""), ("license/status-active", "active"), ("license/status-suspended", "suspendue"), ("licenstatus/close", "fermée"), ("licenstatus/cancel", "annulée")):
        c, e, b = P.lire("https://www.cbcctg.gov.bd/wp-json/" + x); j = json.loads(b)
        for o in j:
            D.setdefault(o["id"], {}).update({**o, "_st": st or D.get(o["id"], {}).get("_st") or "bloquée"})
    L = []
    for o in D.values():
        n = re.sub(r"\D", "", str(o.get("bin13") or "")); n = n if len(n) == 13 and n.strip("0") else None
        if len(propre(o.get("name"))) > 1:
            L.append(ligne(n, html.unescape(str(o["name"])), html.unescape(str(o.get("address") or "")), "Custom Bond Commissionerate, Chattogram, licences d'entrepôt sous douane", "actif" if o["_st"] == "active" else "autre", x_licence_douane=o["_st"], x_type_licence=propre(o.get("bondtype")) or None, x_activite=propre(o.get("operation")) or None))
    print(f"[bd] entrepôts sous douane : {len(L)} titulaires, {sum(l['numero'].isdigit() for l in L)} avec BIN", flush=True); return L


def marches(R, P):
    L, vus = [], 0
    for a, q in (("contract-award", 6), ("noa-award", 4)):
        for k in range(0, 700):
            c, e, b = P.lire(f"https://bppa.gov.bd/{a}/{a}-list.html?page={k}"); t = b.decode("utf8", "replace")
            if c != 200 or "Public Procurement Authority" not in t:
                print(f"[bd] {a} page {k} : HTTP {c}, {len(b)} o, arrêt de cette liste", flush=True); break
            T = [l for l in cases(t) if len(l) > 6 and l[0].isdigit()]
            if not T:
                break
            for l in T:
                vus += 1
                if a[0] == "c":
                    n, _, ad = l[q].partition("¦")
                else:
                    n, ad = l[q], l[q + 1]
                n = re.split(r"(?i)[,;]\s*(?:address|house|road|plot|holding|vill?age|vill?)\b", propre(n))[0]; ad = propre(ad.replace("¦", ","))
                if not 3 < len(n) <= 90 or re.match(r"(?i)^\(?[ai1]\s?\)", n) or re.search(r"(?i)\bjv\b|joint venture|\blot\b|package|\btk\b|\bbdt\b", n) or ETRANGER.search(ad[-60:]) or (not METIER.search(n)) or re.search(r"\d{6}|@", n):
                    continue
                L.append(ligne(None, n, re.sub(r"(?i)[\w.+-]+@[\w.-]+|\b(?:tel|phone|mobile|cell|fax|e-?mail)\b.*$", "", ad), "Bangladesh Public Procurement Authority, titulaires de marchés publics"))
        print(f"[bd] {a} : {k} pages, {vus} attributions lues, {len(L)} retenues", flush=True)
    return L


def sante(P, pdfplumber):
    L = []; J = "-upto-14-January-2020.pdf"
    for f, act in (("Private-Hospital-Clinic-New", "Private hospital / clinic"), ("Private-Hospital-Clinic-Renew", "Private hospital / clinic"), ("Diagnostic-Center-New", "Diagnostic centre"), ("Diagnostic-Center-Renew", "Diagnostic centre"), ("Blood-Bank-New", "Blood bank")):
        c, e, b = P.lire("http://hospitaldghs.gov.bd/wp-content/uploads/2020/01/" + f + J, timeout=300); open("/tmp/h.pdf", "wb").write(b)
        with pdfplumber.open("/tmp/h.pdf") as d:
            for pg in d.pages:
                for tb in pg.extract_tables():
                    for l in tb:
                        if len(l) >= 5 and (l[0] or "").strip().isdigit() and re.fullmatch(r"\w{2,5}\d{5,8}", propre(l[-2])) and len(propre(l[1])) > 2:
                            L.append(ligne("DGHS-" + propre(l[-2]).upper(), l[1], None, "Directorate General of Health Services, établissements privés agréés", ville=ville(l[-3]) or propre(l[-3]) or None, activite_brute=act, x_licence_valable=propre(l[-1])[:10]))
    print(f"[bd] santé : {len(L)} lignes, {len({l['numero'] for l in L})} licences", flush=True); return L


def bourse(P):
    L = []
    for f in ("public", "private"):
        c, e, b = P.lire(f"https://www.sec.gov.bd/{f}-ltd-company")
        L += [{**ligne(None, l[1], None, "Bangladesh Securities and Exchange Commission, autorisations de capital"), "forme_brute": f"{f.capitalize()} Limited Company"} for l in cases(b.decode("utf8", "replace")) if len(l) == 5 and l[0].isdigit() and len(l[1]) > 3]
    print(f"[bd] BSEC : {len(L)} autorisations", flush=True); return L


def recolte(R):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True); import pdfplumber
    P = R.Poli(); L = nbr_bin(P, pdfplumber)
    if len({l["numero"] for l in L}) < 15000:
        raise RuntimeError("bd : liste BIN incomplète, rien n'est écrit")
    for f in (lambda: bond(P), lambda: bourse(P), lambda: nbr_efd(P), lambda: marches(R, P), lambda: sante(P, pdfplumber)):
        try:
            L += f()
        except Exception as x:   # une liste absente ne doit pas empêcher les autres
            print(f"[bd] liste non lue : {type(x).__name__} {str(x)[:150]}", flush=True)
    N, S, C, A = {}, {}, {}, {}; F = []   # numéro ; société « Limited » par nom ; nom + ville ; nom par source
    for l in L:
        k = cle(l["nom"])
        if not k or l["numero"] in N:
            o = N.get(l["numero"])
            if o:
                o.update({c: v for c, v in l.items() if v and not o.get(c)})
            continue
        lim = LTD.search(l["nom"]); o = None
        if not l["numero"].isdigit():   # sans BIN : même société déjà vue sous un autre numéro
            o = S.get(k) if lim else C.get((k, l["ville"]))
            if o and not lim and o["source"] == l["source"] and l["source"].startswith("National"):   # deux boutiques du même nom dans la même ville : deux adresses, deux lignes
                o = None
        if o:
            o.update({c: v for c, v in l.items() if v and not o.get(c)}); continue
        N[l["numero"]] = l; F.append(l); C.setdefault((k, l["ville"]), l)
        if lim:
            S.setdefault(k, l)
    d = R.pd.DataFrame(F); d["pays"] = "bd"; d["id"] = "bd:" + d["numero"]; d["licence"] = "licence non précisée (listes officielles publiées)"
    print(f"[bd] {len(d)} après rapprochement ; ville {d['ville'].notna().mean():.0%} ; adresse {d['x_adresse'].notna().mean():.0%} ; Limited {int(d['forme_brute'].notna().sum())} ; personnes {int(d['individuelle'].fillna(False).sum())} ; longueur des noms {d['nom'].str.len().describe().round().to_dict()}", flush=True)
    print(d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict(), flush=True)
    d = R.avec_ancienne("bd", d)
    R.ecrire("bd", d, {"source": "NBR, Custom Bond Commissionerate Chattogram, BPPA, DGHS, BSEC", "licence": "licence non précisée (listes officielles publiées)", "lu_le": "2026-12-31", "partiel": True,
                       "note": "registre RJSC derrière un captcha ; listes officielles publiées, surtout des assujettis à la TVA équipés d'une caisse fiscale (décembre 2024)"})

"""Iran : ni le registre (ilenc.ssaa.ir) ni le Journal officiel (rrk.ir) ne répondent depuis GitHub, comme presque tous les sites publics iraniens. Base PARTIELLE :
unités industrielles titulaires d'une licence du ministère de l'Industrie, des Mines et du Commerce (jusqu'à l'an 1403, soit mars 2025),
jeu publié sous CC BY 4.0 par farmaanaa.ir sur Hugging Face, et entreprises iraniennes de Wikidata (CC0, par QLever).
Téléphones et noms de dirigeants jamais gardés ; le nom du dirigeant sert seulement à reconnaître un exploitant individuel."""
import re, time, json, hashlib, urllib.parse, urllib.request, urllib.error

JEU = "Farmaanaa/iran_industrial_licenses_1403.csv"
LIC = f"https://huggingface.co/datasets/{JEU}/resolve/main/iran_industrial_licenses_1403.csv"
QL = "https://qlever.dev/api/wikidata"
REQ = """PREFIX wdt: <http://www.wikidata.org/prop/direct/> PREFIX wd: <http://www.wikidata.org/entity/> PREFIX rdfs: <http://www.w3.org/2000/01/rdf-schema#>
SELECT ?s (SAMPLE(?f) AS ?fa) (SAMPLE(?e) AS ?en) (MIN(?d) AS ?debut) (MIN(?x) AS ?fin) (SAMPLE(?w) AS ?site) (SAMPLE(?i) AS ?secteur) (SAMPLE(?v) AS ?siege) (SAMPLE(?p) AS ?pays) WHERE {
?s wdt:P17 wd:Q794 . ?s wdt:P31/wdt:P279* wd:Q4830453 . OPTIONAL { ?s rdfs:label ?f FILTER(LANG(?f) = "fa") } OPTIONAL { ?s rdfs:label ?e FILTER(LANG(?e) = "en") }
OPTIONAL { ?s wdt:P571 ?d } OPTIONAL { ?s wdt:P576 ?x } OPTIONAL { ?s wdt:P856 ?w } OPTIONAL { ?s wdt:P452 ?ii . ?ii rdfs:label ?i FILTER(LANG(?i) = "en") }
OPTIONAL { ?s wdt:P159 ?vv . ?vv rdfs:label ?v FILTER(LANG(?v) = "fa") . ?vv wdt:P17 ?p } } GROUP BY ?s"""
CHIFFRES = str.maketrans("يكىۀة٠١٢٣٤٥٦٧٨٩۰۱۲۳۴۵۶۷۸۹", "یکیهه01234567890123456789")
SOCIETE = re.compile(r"شرکت|تعاونی|سهامی|موسسه|بنیاد|سازمان|بانک|گروه|صنایع|صنعت|کارخانه|تولید|مجتمع|بازرگانی|کشتیرانی|پتروشیمی|فولاد|سیمان|مسئولیت|معدن|معادن|هلدینگ|گستر|سازان|شهرداری|اداره|دانشگاه")


def propre(s):
    s = re.sub(r"[\u200c\u200e\u200f\u00a0\t\r\n ]+", " ", str(s or "").translate(CHIFFRES)).strip(" -,،.;:*'\"")
    return "" if s.lower() in ("nan", "none", "null", "") or not re.search(r"[^\W_]", s) else s


cle = lambda s: re.sub(r"[\W_]", "", re.sub(r"^\s*شرکت\b", "", propre(s)).upper())


def adresse(s):   # sans téléphone
    s = re.sub(r"(تلفن|تلفکس|فکس|فاکس|موبایل|همراه|نمابر|ت|ف)\s*[:：.\-]*\s*[\d\s\-/]{5,}", " ", propre(s)); s = re.sub(r"(?<!\d)0?9\d{9}(?!\d)|(?<!\d)0\d{9,10}(?!\d)|(?<!\d)0\d{2,3}\s*-\s*\d{5,8}(?!\d)|\d{7,}", " ", s)
    s = re.sub(r"\S+@\S+", " ", s); return re.sub(r"\s+", " ", s).strip(" -,،.;:") or None


def gregorien(s):   # calendrier solaire iranien -> AAAA-MM-JJ
    s = propre(s); m = re.fullmatch(r"(\d{1,2})[/-](\d{1,2})[/-](1[234]\d\d)", s); s = "/".join(m.groups()[::-1]) if m else s   # jour/mois/année dans le fichier
    if re.fullmatch(r"(?:19[5-9]|20[0-2])\d-\d\d-\d\d", s):
        return s
    m = re.fullmatch(r"(1[234]\d\d)[/-](\d{1,2})[/-](\d{1,2})", s)
    if not m:
        return None
    a, mo, j = map(int, m.groups())
    if not (1300 <= a <= 1406 and 1 <= mo <= 12 and 1 <= j <= 31):
        return None
    import datetime
    a += 1595; n = -355668 + 365 * a + a // 33 * 8 + (a % 33 + 3) // 4 + j + ((mo - 1) * 31 if mo < 7 else (mo - 7) * 30 + 186)
    return (datetime.date(1, 1, 1) + datetime.timedelta(days=n - 366)).isoformat()


def forme(n):
    for r, f in ((r"سهامی\s*\(?\s*عام", "سهامی عام"), (r"سهامی\s*\(?\s*خاص|\(\s*س\s*\.?\s*خ\s*\)", "سهامی خاص"), (r"مسئولیت\s*محدود|مسولیت\s*محدود|\(\s*با?\s*\.?\s*م\s*\.?\s*م\s*\)", "با مسئولیت محدود"), (r"تعاونی", "تعاونی"), (r"تضامنی", "تضامنی"), (r"^موسسه|مؤسسه", "موسسه")):
        if re.search(r, n):
            return f


def licences(R):
    c, e, b = R.Poli().lire(LIC, maxi=2000); print("[ir] licences : code", c, flush=True); R.telecharger(LIC, "/tmp/lic.csv")
    d = R.pd.read_csv("/tmp/lic.csv", dtype=str, on_bad_lines="skip"); n0 = len(d)
    for a, b in (("nom", "Unit_Name"), ("prov", "Province"), ("dep", "County"), ("cit", "City"), ("chef", "CEO_Name"), ("a4", "Activity_Group_4_Digit"), ("parc", "Industrial_Park"), ("typ", "License_Type")):
        d[a] = d[b].map(propre)
    d = d[d["nom"].str.len() >= 2].copy(); d["date"] = d["License_Date"].map(gregorien); d["k"] = d["nom"].map(cle); d = d[d["k"] != ""]; d["kc"] = d["chef"].map(cle)
    d["indiv"] = [bool(c) and len(c) > 4 and not SOCIETE.search(n) and (c in k or (len(k) > 6 and k in c)) for c, k, n in zip(d["kc"], d["k"], d["nom"])]
    d["indiv"] |= d["nom"].str.contains(r"^(?:آقای|اقای|خانم)\b|و\s?شرکا|و شریک")
    d["g"] = d["k"] + "|" + d["prov"].map(cle) + d["indiv"].map(lambda v: "|" if v else "") + d["dep"].map(cle).where(d["indiv"], "")
    print(f"[ir] {n0} licences lues, {len(d)} avec un nom, dates lues {d['date'].notna().mean():.3f}, licences d'exploitants individuels {int(d['indiv'].sum())}, unités distinctes {d['g'].nunique()}", flush=True)
    u = lambda s, m=8: " ; ".join(list(dict.fromkeys(x for x in s if x))[:m]) or None; L = []
    for g, t in d.sort_values("date", na_position="first", kind="stable").groupby("g", sort=True):
        z = t.iloc[-1]; ds = [x for x in t["date"] if isinstance(x, str)]; dep = z["dep"] or None
        L.append({"numero": "MIMT-" + hashlib.sha1(g.encode()).hexdigest()[:12].upper(), "nom": z["nom"], "forme_brute": forme(z["nom"]), "statut": "autre", "ville": z["cit"] or dep, "activite_brute": z["a4"] or None, "individuelle": bool(t["indiv"].any()),
                  "x_adresse": adresse(z["Workshop_Address"]), "x_siege": adresse(z["Head_Office_Address"]), "x_region": z["prov"] or None, "x_departement": dep, "x_zone_industrielle": z["parc"] or None, "x_activites": u(t["a4"]), "x_licence_type": u(t["typ"]),
                  "x_licences": str(len(t)), "x_licence_premiere": min(ds) if ds else None, "x_licence_derniere": max(ds) if ds else None})
    o = R.pd.DataFrame(L); o["source"] = "Ministère iranien de l'Industrie, des Mines et du Commerce, unités sous licence jusqu'à 1403 (jeu farmaanaa.ir, Hugging Face)"; o["licence"] = "CC BY 4.0"; return o


def wikidata(R):
    P = R.Poli(); c, e, b = P.lire(QL + "?query=" + urllib.parse.quote(REQ), entetes={"Accept": "application/sparql-results+json"}, timeout=300); j = json.loads(b)["results"]["bindings"]; print("[ir] wikidata : code", c, len(j), "entités", flush=True); L = []
    v = lambda x, k: propre((x.get(k) or {}).get("value")) or None
    dt = lambda s: (lambda m: m.group(0) if m and m.group(0)[5:] != "00-00" and "-00" not in m.group(0) else None)(re.match(r"\d{4}-\d\d-\d\d", s or ""))
    for x in j:
        n = v(x, "fa") or v(x, "en"); a, z = v(x, "debut"), v(x, "fin")
        if n and not re.fullmatch(r"Q\d+", n):
            L.append({"numero": "WD-" + x["s"]["value"].rsplit("/", 1)[1], "nom": n, "forme_brute": forme(n), "statut": "radie" if z else "autre", "date_debut": dt(a), "date_fin": dt(z), "ville": v(x, "siege") if (v(x, "pays") or "").endswith("/Q794") else None, "activite_brute": v(x, "secteur"), "individuelle": False,
                      "x_nom_anglais": v(x, "en"), "x_site": (x.get("site") or {}).get("value")})
    o = R.pd.DataFrame(L); o["source"] = "Wikidata"; o["licence"] = "CC0 1.0"; return o


def assembler(R):
    a = licences(R)
    try:
        w = wikidata(R); ka = set(a["nom"].map(cle)); w["k"] = w["nom"].map(cle); n = len(w); w = w[~w["k"].isin(ka)].drop_duplicates("k").drop(columns="k"); print(f"[ir] wikidata : {n} nommées, {len(w)} ajoutées", flush=True); a = R.pd.concat([a, w], ignore_index=True)
    except Exception as x:
        print("[ir] wikidata non lu :", type(x).__name__, str(x)[:200], flush=True)
    a["pays"] = "ir"; a["id"] = "ir:" + a["numero"]; print("[ir] doublons de numéro :", int(a["id"].duplicated().sum()), flush=True); a = a.drop_duplicates("id")
    print("[ir] remplissage", {k: round(float(a[k].notna().mean()), 3) for k in a.columns}, "individuelles", int(a["individuelle"].sum()), flush=True)
    return a


def rrk(R):   # Journal officiel : le serveur oublie son certificat intermédiaire ; vérification entière, avec celui que publie l'autorité (Certum)
    import socket; g = socket.getaddrinfo; t0 = time.time()
    while True:   # les serveurs de noms de rrk.ir ne répondent pas toujours : on redemande au résolveur habituel, puis on garde sa réponse
        try:
            A = g("rrk.ir", 443, type=socket.SOCK_STREAM); break
        except socket.gaierror:
            if time.time() - t0 > 400:
                raise RuntimeError("rrk.ir : nom non résolu pendant 400 s")
            time.sleep(10)
    socket.getaddrinfo = lambda h, *a, **k: A if h == "rrk.ir" else g(h, *a, **k); print(f"[ir] rrk.ir : nom résolu en {time.time() - t0:.0f} s, {len(A)} adresses", flush=True)
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=R.contexte_chaine("rrk.ir")))); return R.Poli(2.0)


def sonde(R):
    P = rrk(R)
    try:
        with urllib.request.urlopen(urllib.request.Request("https://rrk.ir/robots.txt", headers=R.UA), timeout=60) as x:
            print("[ir] robots rrk.ir", x.status, flush=True)
    except urllib.error.HTTPError as x:
        print("[ir] robots rrk.ir : code", x.code, flush=True)
        if x.code not in (404, 410):
            return
    except Exception as x:
        print("[ir] robots rrk.ir : sans réponse,", type(x).__name__, str(x)[:200], flush=True)
    time.sleep(3)
    txt = lambda c: re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c))).strip()
    import http.cookiejar
    urllib.request.install_opener(urllib.request.build_opener(urllib.request.HTTPSHandler(context=R.contexte_chaine("rrk.ir")), urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())))   # session anonyme ordinaire du site
    ses = lambda x: re.sub(r"(session=|/)\d{9,}", r"\1x", re.sub(r"cs=[\w-]+", "cs=x", x))
    H0 = "https://rrk.ir/ords/r/rrs/rrs-front/"; t = P.lire(H0 + "home", timeout=90)[2].decode("utf-8", "replace"); import html as HH
    l = [HH.unescape(h) for h in re.findall(r'href="([^"]+)"', t)]; l = [h for h in l if "داده-باز" in urllib.parse.unquote(h)]; print("[ir] liens vers les données ouvertes", len(l), [ses(urllib.parse.unquote(x)) for x in l[:3]], flush=True)
    u = urllib.parse.urljoin(H0, l[0]); u = urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=%-_") if not u.isascii() else u
    c, e, b = P.lire(u, timeout=120); t = b.decode("utf-8", "replace"); print("[ir] page", c, len(b), "captcha", len(re.findall("(?i)captcha|کد امنیتی|تصویر امنیتی|عبارت امنیتی", t)), re.findall(r"(?is)<title[^>]*>(.*?)</title>", t)[:1], flush=True)
    at = lambda g, a: (lambda m: HH.unescape(m.group(1)) if m else "")(re.search(r'(?:^|\s)' + a + r'="([^"]*)"', g))
    print("[ir] formulaire", ses(re.search(r"<form[^>]*wwv_flow[^>]*>", t).group(0)), flush=True)
    for g in re.findall(r"<[a-z-]+[^>]*P199_[A-Z_]*DATE[^>]*>|<[a-z-]+[^>]*P199_NEWSPAPER_TA[^>]*>|<input[^>]*type=\"hidden\"[^>]*>|<select[^>]*>", t)[:60]:
        print("[ir] balise", ses(re.sub(r'(value|data-for)="[^"]{12,}"', r'\1="(long)"', g))[:330], flush=True)

    def soumettre(t, valeurs, demande):
        f = re.search(r"<form[^>]*wwv_flow[^>]*>", t).group(0); par = {}; items = []; ck = {}
        T = re.findall(r"<(?:input|select|textarea|npx[\w-]*|a-date-picker|oj-[\w-]+)[^>]*>", t); tete = {at(g, "id"): at(g, "value") for g in T if at(g, "id").startswith("p")}
        for g in T:
            if at(g, "data-for"):
                ck[at(g, "data-for")] = at(g, "value")
        for g in T:
            n = at(g, "name") or at(g, "id")
            if re.match(r"P\d+_", n) and not at(g, "data-for") and n not in [x["n"] for x in items] and at(g, "type") not in ("radio", "checkbox"):
                it = {"n": n, "v": valeurs.get(n, at(g, "value"))}
                if n in ck:
                    it["ck"] = ck[n]
                items.append(it)
        for n, v in valeurs.items():
            if n not in [x["n"] for x in items]:
                items.append({"n": n, "v": v})
        for g in T:
            n = at(g, "name")
            if n.startswith("p_"):
                par[n] = at(g, "value")
        par["p_request"] = demande; par["p_json"] = json.dumps({"pageItems": {"itemsToSubmit": items, "protected": tete.get("pPageItemsProtected", ""), "rowVersion": tete.get("pPageItemsRowVersion", ""), "formRegionChecksums": []}, "salt": tete.get("pSalt", "")}, ensure_ascii=False)
        a = urllib.parse.urljoin("https://rrk.ir/ords/", at(f, "action"));
        if not a.startswith("https://rrk.ir/ords/"):
            a = "https://rrk.ir/ords/" + at(f, "action")
        c, e, b = P.lire(a, data=urllib.parse.urlencode(par).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", "Referer": u}, timeout=180); return c, e.get("Content-Type"), b.decode("utf-8", "replace"), [x["n"] for x in items]
    for nom, val, dem in (("un jour", {"P199_NEWSPAPERDATE_AZ": "1405/09/01", "P199_NEWSPAPER_TA": "1405/09/01"}, "btnSearch"), ("nom", {"P199_COMPANY_NAME": "فولاد"}, "btnSearch")):
        c, ct, r, it = soumettre(t, val, dem); print("[ir] recherche", nom, c, ct, len(r), "objets", len(it), flush=True)
        if len(r) < 3000:
            print("[ir]   réponse", ses(re.sub(r"\s+", " ", txt(r) if "<" in r[:20] else r))[:500], flush=True)
        if "json" in (ct or "") and "redirectURL" in r:
            v = urllib.parse.urljoin("https://rrk.ir/ords/", json.loads(r)["redirectURL"]); v = urllib.parse.quote(urllib.parse.unquote(v), safe=":/?&=%-_") if not v.isascii() else v; c, e, b = P.lire(v, timeout=180); r = b.decode("utf-8", "replace"); print("[ir]   suite", c, len(r), flush=True)
        if len(r) > 3000:
            Z = re.sub(r"(?is)<td[^>]*>.*?</td>", "<td>", r); print("[ir]   lignes", len(re.findall("<tr", r)), "cellules", len(re.findall("<td", r)), "titres", [txt(x)[:60] for x in re.findall(r"(?is)<h[1-4][^>]*>(.*?)</h[1-4]>", Z)], flush=True)
            for k in list(re.finditer(r"interactiveReport\(|interactiveGrid\(|a-IRR-header|a-IRR-pagination|\"columns\"|noDataFound|a-IRR-noData|PARDAKHT_REGION|irDownload|\"pagination\"|maxRow|download", r))[:40]:
                z = re.sub(r"\s+", " ", re.sub(r"(?is)<td[^>]*>.*?</td>", "<td>", r[k.start():k.start() + 1500])); print("[ir]   repère", k.start(), ses(z)[:700 if "interactive" in k.group(0) else 200], flush=True)
            x = r.find("<div", r.find('id="PARDAKHT_REGION"')); print("[ir]   paiement", txt(re.sub(r"(?is)<td[^>]*>.*?</td>", " ", r[x:x + 9000]))[:900], flush=True)


def recolte(R):
    d = R.avec_ancienne("ir", assembler(R))
    R.ecrire("ir", d, {"source": "Licences industrielles du ministère iranien de l'Industrie (jeu farmaanaa.ir) et Wikidata", "licence": "CC BY 4.0 (licences) ; CC0 1.0 (Wikidata)", "lu_le": "2026-12-31", "partiel": True,
                       "note": "Pas le registre : unités industrielles titulaires d'une licence jusqu'à mars 2025, plus entreprises de Wikidata et base d'avant. Statut des sociétés inconnu."})

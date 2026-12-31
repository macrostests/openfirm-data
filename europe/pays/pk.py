"""Pakistan : le registre (SECP) refuse GitHub (403) et la liste du fisc (ATL) coupe la connexion. Base réunie à partir de listes publiques :
répertoire des contribuables du fisc (FBR, 2013 à 2018 ; sociétés et associations seulement, jamais les particuliers), chambres de commerce
(Karachi, Gujranwala, Sialkot, Sargodha, Islamabad ; Lahore a répondu 403 le 31.12 : ne pas y retourner), exportateurs (TDAP), établissements industriels du Pendjab. PARTIEL.
Représentants, téléphones, courriels et numéros d'identité jamais gardés. NTN gardé pour les sociétés et associations seulement."""
import re, io, os, sys, subprocess, time, json, html as H, hashlib, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
VILLES = """Karachi Lahore Faisalabad Rawalpindi Gujranwala Peshawar Multan Hyderabad Islamabad Quetta Bahawalpur Sargodha Sialkot Sukkur Larkana Sheikhupura Jhang Gujrat Mardan Kasur Sahiwal Okara Wah Mingora Mirpurkhas Chiniot Nawabshah Kamoke Burewala Jhelum Sadiqabad Khanewal Hafizabad Kohat Jacobabad Shikarpur Muzaffargarh Khanpur Gojra Bahawalnagar Abbottabad Muridke Pakpattan Khuzdar Jaranwala Chishtian Daska Bhalwal Ahmadpur Kamalia Tando Vehari Nowshera Swabi Khushab Dadu Mianwali Chaman Charsadda Kandhkot Hasilpur Attock Haripur Wazirabad Sambrial Hub Kotri Thatta Badin Layyah Lodhran Narowal Chakwal Bhakkar Raiwind Taxila Mansehra Swat Mirpur Muzaffarabad Gilgit Gwadar Hattar Pasrur Dina Kharian Turbat""".split()
RV = re.compile(r"\b(" + "|".join(VILLES + ["Rahim ?Yar ?Khan", "D\\.? ?G\\.? ?Khan", "D\\.? ?I\\.? ?Khan", "Toba Tek Singh", "Mandi Baha\\w+", "Dera Ghazi Khan", "Dera Ismail Khan"]) + r")\b", re.I)
RS = re.compile(r"\b(LTD|LIMITED|L\.?L\.?P|SMC|GUARANTEE)\b|\(\s*(PVT|PRIVATE|P)\.?\s*\)", re.I)


def ville(a, defaut=None):
    m = RV.findall(a or ""); return m[-1].title() if m else defaut


def propre(n):
    n = re.sub(r"\s+", " ", (n or "").replace("ﬃ", "ffi").replace("ﬁ", "fi")).strip()
    return re.sub(r"^(M\s*/\s*[Ss]\.?|Messrs\.?)\s*(?=\S)", "", n, flags=re.I).strip(" -,;")


def cle(n):
    n = re.sub(r"\bPRIVATE\b", "PVT", (n or "").upper()); n = re.sub(r"\(\s*P\s*\)", "PVT", n); n = re.sub(r"\bLIMITED\b", "LTD", n)
    return re.sub(r"[^A-Z0-9]", "", re.sub(r"\bCOMPANY\b", "CO", n.replace("&", " AND ")))


def forme(n):
    u = (n or "").upper()
    if not RS.search(u):
        return None
    return "Limited Liability Partnership" if re.search(r"\bL\.?L\.?P\b", u) else "Single Member Company" if "SMC" in u else "Guarantee Limited" if "GUARANTEE" in u else "Private Limited" if re.search(r"PVT|PRIVATE|\(\s*P\.?\s*\)", u) else "Limited"


def lire(R, u, m=100000000, t=300, d=None):
    if not R.permis(u):
        raise RuntimeError(f"robots.txt refuse {u}")
    for essai in range(4):
        time.sleep(1.2 + 10 * essai)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA, data=d), timeout=t) as r:
                return r.read(m)
        except urllib.error.HTTPError as e:
            if e.code < 500 or essai == 3:
                raise
        except Exception:
            if essai == 3:
                raise


def ntn(c):   # sept chiffres, éventuellement suivis d'une clé ; un numéro d'identité (treize chiffres) est écarté
    m = re.search(r"(?<!\d)(\d{7})(?:\s*-+\s*\d)?(?![\d-])", re.sub(r"\s", "", c or "")); return m.group(1) if m else None


def fbr(R):
    f = "/tmp/fbr.parquet"; R.telecharger("https://github.com/hashirsafdar/pakistan-taxpayer/raw/HEAD/docs/data/all.parquet", f)
    d = R.pd.read_parquet(f, filters=[("category", "in", ["company", "aop"])]); d = d[d["ntn_7"].fillna("").str.fullmatch(r"\d{7}") & d["name"].notna()].sort_values("year")
    print(f"[pk] fisc : {len(d)} lignes, {d['ntn_7'].nunique()} numéros, {d.groupby('category')['ntn_7'].nunique().to_dict()}", flush=True); out = []
    for n, g in d.groupby("ntn_7", sort=True):
        l = g.iloc[-1]; out.append({"no": n, "ntn": n, "nom": propre(l["name"]), "cat": l["category"], "an": int(l["year"]), "premier": int(g["year"].iloc[0]), "impot": int(l["tax_paid"])})
    return out


def pdf_texte(b, nom, *a):
    f = f"/tmp/{nom}.pdf"; open(f, "wb").write(b); return subprocess.run(["pdftotext", "-layout", *a, f, "-"], capture_output=True, text=True, errors="replace").stdout


def kcci(R):
    u = "https://www.kcci.com.pk/"; x = lire(R, u + "active-members.php").decode("utf-8", "replace"); V = {}
    for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x):
        c = [txt(z) for z in re.findall(r"(?is)<td[^>]*>(.*?)</td>", l)]
        if len(c) >= 2 and c[0].isdigit():
            V[c[0]] = {"no": c[0], "nom": propre(c[1])}
    k = 0
    for q, classe in (("corp", "Corporate"), ("asoci", "Associate")):
        b = lire(R, u + f"kccidownloads/election-2024-26/vl26{q}.pdf"); pdf_texte(b, "k" + q, "-l", "1")
        m = re.search(r"Page size:\s+([\d.]+) x ([\d.]+)", subprocess.run(["pdfinfo", f"/tmp/k{q}.pdf"], capture_output=True, text=True).stdout); w, h = float(m.group(1)), float(m.group(2))
        for x0 in (0, int(w / 2)):
            t = subprocess.run(["pdftotext", "-layout", "-x", str(x0), "-y", "0", "-W", str(int(w / 2)), "-H", str(int(h) + 1), f"/tmp/k{q}.pdf", "-"], capture_output=True, text=True, errors="replace").stdout
            for z in re.split(r"(?=\b\d+-[A-Z] - Membership)", t):
                m = re.match(r"\d+-[A-Z] - Membership\s*\w*\s*-\s*(\d+)", z)
                if not m or m.group(1).lstrip("0") not in V:
                    continue
                e = V[m.group(1).lstrip("0")]; L = [l.strip() for l in z.splitlines()[1:] if l.strip()]; A = []
                for l in L[1:]:
                    if re.match(r"(Ph|Tel|Te|Mob|CNIC|NTN|STRN)\w*\s*[:.]", l):
                        break
                    A.append(l)
                if A and cle(A[0]) and cle(e["nom"]).endswith(cle(A[0])) and not re.search(r"\d", A[0]):
                    A = A[1:]
                n = re.search(r"NTN\s*:\s*(\d{7})(?!\d)", z); e.update(classe=classe, adresse=propre(" ".join(A[:4])) or None, ntn=n.group(1) if n else None); k += 1
    print(f"[pk] Karachi : {len(V)} membres, {k} blocs d'adresse", flush=True)
    return [dict(e, ville=ville(e.get("adresse")), actif=True) for e in V.values()]


def tableaux(a):   # (fichier, première page, dernière page)
    import pdfplumber
    f, i, j = a; out = []
    with pdfplumber.open(f) as p:
        for q in p.pages[i:j]:
            for t in q.extract_tables():
                out += [[(c or "") for c in l] for l in t]
            q.close()
    return out


def lignes_pdf(b, nom):
    f = f"/tmp/{nom}.pdf"; open(f, "wb").write(b); n = int(re.search(r"Pages:\s+(\d+)", subprocess.run(["pdfinfo", f], capture_output=True, text=True).stdout).group(1))
    return tableaux((f, 0, n))


def gcci(R):
    u = "https://gcci.org.pk/web/general_members_dt"; out = []; total = 1
    while len(out) < total:
        d = {"draw": 1, "start": len(out), "length": 100, "order[0][column]": 0, "order[0][dir]": "asc", "search[value]": ""}
        for i, n in enumerate(("id", "gcci_id", "rep_phone", "firm_address", "city")):
            d.update({f"columns[{i}][data]": n, f"columns[{i}][searchable]": "true", f"columns[{i}][orderable]": "true", f"columns[{i}][search][value]": ""})
        b = lire(R, u, d=urllib.parse.urlencode(d).encode())
        if b[:1] != b"{":
            print(f"[pk] Gujranwala : réponse {len(b)} o au rang {len(out)} : {re.sub('[A-Za-z]', 'a', txt(b.decode('utf-8', 'replace')))[:150]}", flush=True); break
        J = json.loads(b); total = int(J["recordsTotal"])
        if not J["data"]:
            break
        for l in J["data"]:
            p = re.split(r"(?i)<br\s*/?>", l["firm_address"] or "", maxsplit=1)
            out.append({"no": l["gcci_id"] or l["id"], "nom": propre(txt(p[0])), "adresse": txt(p[1]) or None if len(p) > 1 else None, "ville": (l["city"] or "").strip().title() or None})
    print(f"[pk] Gujranwala : {len(out)} membres sur {total}", flush=True); return out


def sialkot(R):
    t = pdf_texte(lire(R, "https://scci.com.pk/jotelab/2022/04/General-Body-Members-List.pdf"), "sialkot"); out = []; e = None; pa = 60; pn = 9
    for l in t.splitlines():
        if "MAIN BUSINESS" in l:
            pa = l.find("MAIN BUSINESS"); continue
        S = [(m.start(), m.group(0).strip()) for m in re.finditer(r"\S+(?: \S+)*", l)]
        m = re.match(r"\s{0,4}([A-Z]-?\d{2,6})\s+\S", l)
        if m and len(S) > 1:
            e = {"no": m.group(1), "nom": propre(S[1][1]), "A": [], "fin": False}; pn = S[1][0]
            e["activite"] = next((s for p, s in S[2:] if abs(p - pa) <= 8), None); out.append(e)
        elif e and S and not e["fin"]:
            if re.search(r"N\.?\s?T\.?\s?N", l):
                e["fin"] = True; z = re.search(r"N\.?\s?T\.?\s?N\D{0,12}(\d{7})(?!\d)", l); e["ntn"] = z.group(1) if z else None
            elif abs(S[0][0] - pn) <= 3 and len(e["A"]) < 4 and not re.search(r"Page \d|@", l):
                e["A"].append(S[0][1])
    for e in out:
        a = " ".join(e.pop("A")); e.pop("fin"); e.update(adresse=a or None, ville=ville(a))
    print(f"[pk] Sialkot : {len(out)} membres", flush=True); return out


def sargodha(R):
    x = lire(R, "https://www.scci.org.pk/").decode("utf-8", "replace"); out = []
    for l in dict.fromkeys(H.unescape(l) for l in re.findall(r"href=[\"']([^\"']*LIST (?:CORPORATE|ASSOCIATE) CLASS VOTERS[^\"']*)", x)):
        q = "Corporate" if "CORPORATE" in l else "Associate"
        for c in lignes_pdf(lire(R, urllib.parse.urljoin("https://www.scci.org.pk/", urllib.parse.quote(l))), "sg" + q):
            if len(c) >= 8 and c[0].strip().isdigit():
                a = re.sub(r"\s+", " ", c[2]).strip(); out.append({"no": re.sub(r"\s", "", c[4]) or f"{q[0]}{c[0]}", "nom": propre(c[1]), "adresse": a or None, "ntn": ntn(c[5]), "ville": ville(a), "classe": q, "actif": True})
    print(f"[pk] Sargodha : {len(out)} membres", flush=True); return out


def exportateurs(R):
    V = {}
    for q in "aeiouybcdfghjklmnpqrstvwxz0123456789":
        V.update({l["key"]: l["name"] for l in json.loads(lire(R, "https://pakistanexportersdirectory.gov.pk/api/get-companies/" + q))})
    print(f"[pk] exportateurs : {len(V)} fiches", flush=True); return [{"no": str(k), "nom": propre(H.unescape(n)), "exp": True} for k, n in sorted(V.items())]


def tdap(R):
    x = lire(R, "https://tdap.gov.pk/pakistani-exporters/").decode("utf-8", "replace"); out = []; F = list(dict.fromkeys(re.findall(r"href=[\"'](https://tdap\.gov\.pk/[^\"']+/Chapter-(?:\d+)[^\"']*\.pdf)", x))); ko = 0
    for u in F:
        ch = re.search(r"Chapter-(\d+)", u).group(1); s = re.sub(r"[-_]+", " ", re.search(r"Chapter-\d+-?(.*)\.pdf", u).group(1)).strip().capitalize()
        try:
            t = lignes_pdf(lire(R, u), "tdap")
        except Exception:
            ko += 1; continue
        e = None
        for c in t:
            c = [z.strip() for z in c]
            if len(c) >= 5 and c[0].isdigit() and c[-3]:
                e = {"no": None, "nom": propre(c[-3]), "ntn": (re.sub(r"\D", "", c[-2]) or "0").zfill(7)[:7] if len(re.sub(r"\D", "", c[-2])) in (6, 7) else None, "adresse": re.sub(r"\s+", " ", c[-1]) or None, "sect": f"{ch} {s}", "exp": True}; e["ville"] = ville(e["adresse"]); out.append(e)
    print(f"[pk] exportateurs par chapitre : {len(F)} fichiers, {ko} illisibles, {len(out)} lignes", flush=True); return out


def pendjab(R):
    x = lire(R, "https://doi.punjab.gov.pk/node/68").decode("utf-8", "replace"); out = []; F = list(dict.fromkeys(re.findall(r"href=[\"']([^\"']*Industrial%20Directory[^\"']*\.pdf)", x))); ko = 0
    for l in F:
        d = urllib.parse.unquote(re.search(r"Directory%20(.*)\.pdf", l).group(1)); d = {"DG Khan": "Dera Ghazi Khan", "MB Din": "Mandi Bahauddin", "RY Khan": "Rahim Yar Khan", "TT Singh": "Toba Tek Singh"}.get(d, d)
        try:
            T = lignes_pdf(lire(R, urllib.parse.urljoin("https://doi.punjab.gov.pk/", l)), "doi")
        except Exception:
            ko += 1; continue
        for c in T:
            if len(c) != 9 or not c[0].strip().isdigit():
                continue
            z = re.sub(r"\s+", " ", c[1]).strip(); m = re.match(r"(.*?\b(?:LTD|LIMITED)\b\.?)", z, re.I) or re.match(r"([^,]{4,}),", z) or re.match(r"(\D{6,}?)\s+(?:\d|PLOT|NEAR)", z)
            n = propre(m.group(1)) if m else None
            if n:
                an = c[4].strip(); out.append({"no": None, "nom": n, "district": d, "an_creation": an if re.fullmatch(r"(18|19|20)\d\d", an) else None, "activite": propre(c[7]) or propre(c[3]) or None, "effectif": c[6].strip() if c[6].strip().isdigit() else None, "capacite": re.sub(r"\s+", " ", c[8]).strip() or None})
    print(f"[pk] industries du Pendjab : {len(F)} fichiers, {ko} illisibles, {len(out)} établissements", flush=True); return out


def icci(R):
    u = "https://icci.app/ords/r/chamber/directory/directory"
    if not R.permis(u):
        raise RuntimeError("robots.txt")
    p, b, g = R._chrome(); out = {}; g.goto(u, wait_until="load", timeout=90000); g.wait_for_selector("table.a-IRR-table td", timeout=60000)
    for k in range(600):
        time.sleep(1.2)
        T = g.eval_on_selector_all("table.a-IRR-table tr", "t => t.map(l => [...l.querySelectorAll('td')].map(c => c.innerText))"); T = [c for c in T if len(c) >= 3]
        for c in T:
            a = re.sub(r"\s+", " ", c[2]).strip(); out[(propre(c[0]), a)] = 1
        n = g.locator("button.a-IRR-button--pagination[aria-label='Next'], button[title='Next'], button[aria-label='Next']")
        if not n.count() or not n.first.is_enabled():
            break
        av = T[0] if T else None; n.first.click()
        for _ in range(40):
            time.sleep(0.5); z = g.eval_on_selector_all("table.a-IRR-table tr", "t => t.map(l => [...l.querySelectorAll('td')].map(c => c.innerText)).filter(c => c.length >= 3)[0]")
            if z != av:
                break
    b.close(); print(f"[pk] Islamabad : {len(out)} membres, {k + 1} pages", flush=True)
    return [{"no": None, "nom": n, "adresse": a or None, "ville": ville(a), "actif": True} for n, a in out if n]


def pseb(R, pages=5000):
    u = "https://techdestination.com/wp-admin/admin-ajax.php"; V = {}; total = None
    r = R.get("https://techdestination.com/robots.txt").decode("utf-8", "replace")
    if not re.search(r"(?im)^\s*Allow:\s*/wp-admin/admin-ajax\.php\s*$", r) and not R.permis(u):
        raise RuntimeError("robots.txt refuse la recherche : " + re.sub(r"\s+", " ", r)[:300])
    R.permis("https://techdestination.com/"); vide = 0
    for k in range(1, pages + 1):
        time.sleep(1.1)
        for essai in range(4):
            try:
                with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA, data=urllib.parse.urlencode({"action": "tech_hub_2026_results", "type": "companies", "page": k, "search": "", "city": "", "expertise": ""}).encode()), timeout=90) as q:
                    J = json.loads(q.read())
                break
            except urllib.error.HTTPError as e:
                if e.code < 500 or essai == 3:
                    raise
            except Exception:
                if essai == 3:
                    raise
            time.sleep(15 * (essai + 1))
        m = re.search(r"of ([\d,]+)", txt(J.get("summary") or "")); total = int(m.group(1).replace(",", "")) if m else total; av = len(V)
        for c in re.split(r"(?i)<article", J.get("html") or "")[1:]:
            i = re.search(r"[?&;]id=([0-9a-f]{12,})", c); h = re.search(r"(?is)<h\d[^>]*>(.*?)</h\d>\s*(?:<p[^>]*>(.*?)</p>)?", c); a = re.search(r"\b(?:Founded|Since|Est\w*)\D{0,6}((?:19|20)\d\d)\b", txt(c))
            if i and h:
                l = txt(h.group(2) or ""); V[i.group(1)] = {"no": i.group(1), "nom": propre(txt(h.group(1))), "ville": ville(l), "an_creation": a.group(1) if a else None, "activite": "IT / IT-enabled services", "actif": True}
        vide = vide + 1 if len(V) == av else 0
        if k in (1, 50) or k % 200 == 0:
            print(f"[pk] PSEB page {k} : {len(V)} sur {total}", flush=True)
        if vide >= 5 or (total and len(V) >= total):
            break
    print(f"[pk] PSEB : {len(V)} sociétés sur {total}, {k} pages", flush=True); return list(V.values())


O = "licence non précisée"
SOURCES = [   # ordre : la première source qui connaît une entreprise lui donne son numéro
    ("NTN", fbr, "Répertoire des contribuables 2013-2018 (FBR)", "publication officielle du FBR ; extraction hashirsafdar/pakistan-taxpayer sous MIT", 60000),
    ("KCCI", kcci, "Chambre de commerce de Karachi, membres actifs", O, 25000),
    ("GCCI", gcci, "Chambre de commerce de Gujranwala, membres", O, 15000),
    ("SKT", sialkot, "Chambre de commerce de Sialkot, membres (2022)", O, 2000),
    ("SGD", sargodha, "Chambre de commerce de Sargodha, électeurs 2026", O, 800),
    ("ICCI", icci, "Chambre de commerce d'Islamabad, annuaire", O, 500),
    ("PSEB", pseb, "Sociétés informatiques inscrites au PSEB (Tech Destination)", O, 15000),
    ("TDAP", tdap, "Exportateurs par chapitre (TDAP, 2022)", O, 3000),
    ("PED", exportateurs, "Pakistan Exporters Directory (TDAP)", O, 25000),
    ("DOI", pendjab, "Directory of Industrial Establishments (Pendjab)", O, 5000)]


def tout(R):
    subprocess.run("sudo apt-get install -y -q poppler-utils > /dev/null 2>&1; python -m pip install -q pdfplumber", shell=True, check=True); D = {}
    for p, f, nom, lic, mini in SOURCES:
        t = time.time()
        try:
            D[p] = [e for e in f(R) if e["nom"] and len(cle(e["nom"])) > 1]
        except Exception as e:
            print(f"[pk] {nom} : {type(e).__name__} {str(e)[:200]}", flush=True); D[p] = []
        d = D[p]; n = len(d) or 1
        print(f"[pk] {p} : {len(d)} en {time.time() - t:.0f} s ; adresse {sum(bool(e.get('adresse')) for e in d) / n:.2f}, ville {sum(bool(e.get('ville')) for e in d) / n:.2f}, NTN {sum(bool(e.get('ntn')) for e in d) / n:.2f}, sociétés {sum(bool(forme(e['nom'])) for e in d) / n:.2f}, activité {sum(bool(e.get('activite')) for e in d) / n:.2f}, longueur du nom {sum(len(e['nom']) for e in d) / n:.0f}{' INCOMPLET' if len(d) < mini else ''}", flush=True)
    return D


def reunir(R, D):
    E, IN, IC, IV, IT = [], {}, {}, {}, {}; fus = {}
    for p, _, nom, lic, _ in SOURCES:
        for r in D[p]:
            k = cle(r["nom"]); so = forme(r["nom"]); n = r.get("ntn"); v = r.get("ville") or r.get("district"); e = None
            if p != "NTN":
                e = IN.get(n) if n else None
                e = e or (IC.get(k) if so else None) or (IV.get((k, v)) if v else None)
                if not e and k in IT and not v:
                    e = IT[k]
            if e:
                fus[p] = fus.get(p, 0) + 1
                for c in ("adresse", "ville", "activite", "classe", "effectif", "capacite", "an_creation", "district", "exp"):
                    if r.get(c) and not e.get(c):
                        e[c] = r[c]
                e["src"].append(nom) if nom not in e["src"] else None
                e["sect"] = e.get("sect", []) + ([r["sect"]] if r.get("sect") and r["sect"] not in e.get("sect", []) else [])
                e["actif"] = e.get("actif") or r.get("actif")
                if so and n and not e.get("ntn"):
                    e["ntn"] = n
            else:
                no = r["no"] or hashlib.sha1(f"{k}|{v or ''}".encode()).hexdigest()[:10]
                e = dict(r, id=f"pk:{no if p == 'NTN' else p + '-' + no}", src=[nom], lic=lic, sect=[r["sect"]] if r.get("sect") else [], soc=p == "NTN" or bool(so)); E.append(e)
                if not e["soc"]:
                    e["ntn"] = None
            if p == "NTN":
                IN[n] = e
            if so:
                IC.setdefault(k, e)
            if v:
                IV.setdefault((k, v), e)
            IT.setdefault(k, e)
    print(f"[pk] {len(E)} entreprises ; rapprochées {fus}", flush=True); S = lambda e: "; ".join(e["src"])
    d = R.pd.DataFrame([{"id": e["id"], "pays": "pk", "numero": e["id"][3:], "nom": e["nom"], "forme_brute": forme(e["nom"]) or ("Company" if e.get("cat") == "company" else "Association of Persons" if e.get("cat") == "aop" else None),
        "statut": "actif" if e.get("actif") else "autre", "date_debut": None, "date_fin": None, "code_postal": None, "ville": e.get("ville"), "activite_brute": e.get("activite"), "source": e["src"][0], "licence": e["lic"],
        "individuelle": False if e["soc"] else True if re.match(r"(MR|MRS|MISS|MS|DR)\b\.? ", e["nom"], re.I) else None,
        "x_ntn": e.get("ntn"), "x_adresse": e.get("adresse"), "x_district": e.get("district"), "x_annee_creation": e.get("an_creation"), "x_effectif": e.get("effectif"), "x_capacite": e.get("capacite"), "x_categorie_membre": e.get("classe"),
        "x_exportateur": "oui" if e.get("exp") else None, "x_chapitres_exportes": "; ".join(e["sect"][:20]) or None, "x_dernier_exercice_fiscal": str(e["an"]) if e.get("an") else None, "x_premier_exercice_fiscal": str(e["premier"]) if e.get("premier") else None,
        "x_impot_paye_pkr": str(e["impot"]) if e.get("impot") is not None else None, "x_autres_sources": "; ".join(e["src"][1:]) or None} for e in E])
    n = len(d); d = d.drop_duplicates("id").reset_index(drop=True); print(f"[pk] {n - len(d)} numéros en double écartés ; statuts {d['statut'].value_counts().to_dict()} ; villes {d['ville'].notna().mean():.2f} ; sources {d['source'].value_counts().to_dict()}", flush=True)
    return d


def sonde(R):
    def q(k, **a):
        time.sleep(1.5)
        with urllib.request.urlopen(urllib.request.Request("https://techdestination.com/wp-admin/admin-ajax.php", headers=R.UA, data=urllib.parse.urlencode({"action": "tech_hub_2026_results", "type": "companies", "page": k, "search": "", "city": "", "expertise": "", **a}).encode()), timeout=90) as r:
            J = json.loads(r.read())
        h = J.get("html") or ""; print(f"[pseb] page {k} {a} : {len(re.findall('<article', h))} cartes ; {txt(J.get('summary') or '')[:80]} ; {txt(h)[:100] if '<article' not in h else ''}", flush=True)
    for k in (694, 696, 697, 698, 700, 710, 800, 1000, 1115):
        q(k)
    for c in ("Lahore", "Karachi", "Islamabad", "Rawalpindi", "Faisalabad", "Peshawar", "Multan", "Sialkot"):
        q(1, city=c)
    for c in "aez":
        q(1, search=c)


def recolte(R):
    D = tout(R); manque = [p for p, _, _, _, mini in SOURCES if len(D[p]) < mini]
    if manque:   # les sociétés des sources absentes restent, prises dans la base d'avant
        print(f"[pk] sources absentes ou incomplètes : {manque}", flush=True)
        if len(manque) > 3 or "NTN" in manque:
            raise RuntimeError("pk : trop de sources absentes, rien n'est écrit")
    d = R.avec_ancienne("pk", reunir(R, D))
    try:   # LEI et dates déjà connus : reportés sur la société de même nom
        a = R.pd.read_parquet("/tmp/anc.parquet"); a["k"] = a["nom"].map(cle); a = a[a["nom"].map(lambda n: bool(forme(n)))].drop_duplicates("k").set_index("k"); k = d["nom"].map(cle).where(d["nom"].map(lambda n: bool(forme(n))))
        k = k.where(~k.duplicated())
        for c in ("lei", "numero_registre", "date_debut", "code_postal", "ville"):
            if c in a.columns:
                d[c] = d[c].fillna(k.map(a[c])) if c in d.columns else k.map(a[c])
        print(f"[pk] LEI reportés : {int(d['lei'].notna().sum()) if 'lei' in d.columns else 0}", flush=True)
    except FileNotFoundError:
        pass
    R.ecrire("pk", d, {"source": "Répertoire des contribuables du FBR (2013-2018), chambres de commerce de Karachi, Gujranwala, Sialkot, Sargodha et Islamabad, exportateurs (TDAP), sociétés informatiques (PSEB), industries du Pendjab", "licence": "publications officielles et listes publiques ; licence non précisée (extraction FBR : MIT)",
        "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "note": "le registre SECP (327 162 sociétés fin novembre 2026) refuse la lecture ; sociétés et associations du répertoire fiscal, membres des chambres et exportateurs"})

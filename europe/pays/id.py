"""Indonésie : aucun registre complet lisible (AHU Online est derrière un captcha). Réunion de listes officielles ouvertes :
- annuaire des systèmes électroniques privés (PSE, ministère de la Communication et du Numérique) ;
- fichiers ouverts de Java central (industries, coopératives, petites entreprises, entreprises déclarées au travail) ;
- fabricants des produits enregistrés à l'agence du médicament et de l'alimentation (BPOM) ;
- sociétés titulaires d'un certificat halal (BPJPH), lecture lente en plusieurs passages.
La base des marchés publics (OCDS) est gardée. Chaque source garde son avancement dans R2 (_state/europe/id-avance/)."""
import collections, hashlib, html as H, http.cookiejar, json, os, re, threading, time, urllib.error, urllib.parse, urllib.request
from concurrent.futures import ThreadPoolExecutor

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()

def lire(R, u, m=3000000, t=60, h=None):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(u, headers=dict(R.UA, **(h or {}))), timeout=t) as r:
        return r.read(m), r.headers.get("Content-Type") or "", r.geturl()

NOM = re.compile(r"(?i)^(nama|nm)?[ _.]*(perusahaan|badan usaha|koperasi|unit usaha|ikm|umkm|toko|usaha|industri|merk? usaha|perusahaan ?/ ?.*|badan hukum)$|^nama_?(perusahaan|usaha|badan|industri|koperasi)|^nama (perusahaan|usaha|badan|industri|koperasi)|^(perusahaan|company)$")

def tables(R, ch, fmt):
    """Tableaux d'un fichier : [(colonnes, lignes)] ; la ligne d'en-tête est cherchée dans les 15 premières."""
    pd = R.pd; F = []
    try:
        F = list(pd.read_excel(ch, sheet_name=None, header=None, dtype=str).values())
    except Exception:
        for enc in ("utf-8-sig", "latin-1"):
            for sep in (",", ";", "\t", "|"):
                try:
                    f = pd.read_csv(ch, header=None, dtype=str, sep=sep, encoding=enc, on_bad_lines="skip", engine="c", names=None)
                    if f.shape[1] > 2:
                        F = [f]; break
                except Exception:
                    pass
            if F:
                break
    o = []
    for f in F:
        for k in range(min(15, len(f))):
            c = [re.sub(r"\s+", " ", str(x)).strip() if isinstance(x, str) else "" for x in f.iloc[k]]
            if sum(bool(x) for x in c) >= 3 and any(NOM.match(x) for x in c):
                d = f.iloc[k + 1:].copy(); d.columns = range(d.shape[1]); o.append((c, d)); break
    return o

def catalogue(R):
    vus = {}; g = []
    for q in ("perusahaan", "nib", "industri", "koperasi", "umkm", "usaha", "izin", "tdp", "ikm", "hotel", "toko", "apotek", "konstruksi", "ekspor"):
        j = json.loads(lire(R, "https://data.jatengprov.go.id/api/3/action/package_search?rows=1000&start=0&q=title:%s" % q, 90000000, 120)[0])["result"]; L = j["results"]
        for d in range(1000, min(j["count"], 5000), 1000):
            L += json.loads(lire(R, "https://data.jatengprov.go.id/api/3/action/package_search?rows=1000&start=%d&q=title:%s" % (d, q), 90000000, 120)[0])["result"]["results"]
        for p in L:
            vus[p["id"]] = p
    for p in vus.values():
        for r in p["resources"]:
            f = (r.get("format") or "").lower().strip(". "); u = r.get("url") or ""
            if u.startswith("https://") and (f in ("xlsx", "xls", "csv", "excel") or re.search(r"(?i)\.(xlsx?|csv)$", u)) and not re.search(r"(?i)PDRB|produk domestik|jumlah penduduk|dokumen|program dan kegiatan|laporan", p["title"]):
                g.append({"u": u, "t": p["title"], "o": (p.get("organization") or {}).get("title", ""), "lic": p.get("license_title") or "", "maj": (r.get("last_modified") or r.get("created") or "")[:10], "n": r.get("size") or 0})
    print(f"[id] Java central : {len(vus)} jeux, {len(g)} fichiers, hôtes {dict(collections.Counter(x['u'].split('/')[2] for x in g).most_common(40))}", flush=True)
    return g


# Accord de Louis, 31.12.2026 à 18 h 02 (carte « Oui, ces cinq listes ») : lecture privée du registre des sociétés minières MODI malgré son robots.txt.
# L'accord vaut pour ce seul site (ni MOMI, ni TKDN). Arrêt au premier refus ou captcha.
MODI = "modi.esdm.go.id"

CLE = "id-avance/"
S_PSE = "Indonésie, ministère de la Communication et du Numérique, annuaire des PSE privés (pse.komdigi.go.id)"
S_JT = "Indonésie, portail ouvert de Java central (data.jatengprov.go.id), listes d'entreprises"
S_POM = "Indonésie, BPOM, produits enregistrés (cekbpom.pom.go.id), fabricants"
S_HAL = "Indonésie, BPJPH, certificats halal (bpjph.halal.go.id)"
LIC = {S_PSE: "publication officielle, licence non précisée", S_JT: "données ouvertes, Creative Commons Attribution ou licence non précisée selon le fichier", S_POM: "publication officielle, licence non précisée", S_HAL: "publication officielle, licence non précisée"}
FORMES = [("PT", r"\b(?:P\.? ?T|PERSEROAN TERBATAS|PERSERO)\b\.?"), ("CV", r"\b(?:C\.? ?V)\b\.?"), ("Koperasi", r"\b(?:KOPERASI|KOP|KSP|KSU|KUD|KPRI|PRIMKOP\w*|KOPKAR|KOPONTREN|BMT|KSPPS)\b\.?"), ("UD", r"^(?:U\.? ?D)\b\.?"), ("PD", r"^(?:P\.? ?D|PERUMDA|PERUSDA|PERUSAHAAN DAERAH)\b\.?"), ("Firma", r"^(?:FA|FIRMA)\b\.?"), ("Yayasan", r"\bYAYASAN\b"), ("BUMDes", r"\bBUM ?DES\w*\b")]
FORMES = [(f, re.compile(r)) for f, r in FORMES]
SEUL = {"PT", "CV"}   # nom sans homonyme attendu dans le pays

def r2_ecrire(R, nom, v):
    if R.r2() is not None:
        R.r2().put_object(Bucket="openfirm-site", Key="_state/europe/" + CLE + nom, Body=json.dumps(v, ensure_ascii=False).encode())

def r2_lire(R, nom):
    return R.r2_json(CLE + nom) if R.r2() is not None else None

def forme(nom, bu=""):
    n = nom.upper()
    for f, r in FORMES:
        if r.search(n) if f != "PT" else (re.search(r"^(?:P\.? ?T)\b\.?|[, (]+P\.? ?T\.?\)?$|PERSERO\b", n)):
            return f
    b = re.sub(r"[^A-Z]", "", (bu or "").upper())
    return {"PT": "PT", "PERSEROANTERBATAS": "PT", "CV": "CV", "KOPERASI": "Koperasi", "UD": "UD", "FIRMA": "Firma", "FA": "Firma", "PD": "PD"}.get(b)

def propre(x):
    x = txt(str(x)) if isinstance(x, str) else ""
    x = x.strip(" .,-_;:/'\"*")
    return "" if x.lower() in ("", "nan", "none", "null", "n/a", "0", "tidak ada", "belum ada") else x

def coeur(nom, f=None):
    """Nom sans la forme ni la ponctuation : « PT. Abc », « Abc, PT » et « ABC PT » se rejoignent."""
    n = re.sub(r"[^\w]+", " ", nom.upper()).strip(); n = re.sub(r"^(?:P ?T|C ?V) (?=\S)|(?<=\S) (?:P ?T|C ?V)$", "", n)
    return re.sub(r"\s+", "", n) + ("#CV" if (f or forme(nom)) == "CV" else "")   # une CV et une PT de même nom sont deux entreprises

def kabkota(x):
    x = re.sub(r"\s+", " ", propre(x)).title(); x = re.sub(r"(?i)^kab\.? |^kabupaten ", "Kab. ", x)
    return x if re.search(r"[^\W\d_]{3}", x) else ""

# ---------------------------------------------------------------- 1. PSE
def lire_pse(R):
    v = r2_lire(R, "pse.json")
    if v and time.time() - v["t"] < 20 * 86400:
        return v["d"]
    U = "https://pse.komdigi.go.id/api/v1/tdpse/tdpse-list"; D = {}; C = collections.Counter(); st = collections.Counter()
    if not R.permis(U):
        print("[id] pse : robots refuse", flush=True); return []
    for q in ("202", "DJAI", "KOMDIGI", "PT ", "http", "com"):
        d = 0
        while True:
            time.sleep(1.2)
            r = urllib.request.Request(U, data=json.dumps({"keyword": q, "length": 1000, "sort_by": [{"column": "tanggal_terdaftar", "asc_desc": "ASC"}], "start": d}).encode(), headers=dict(R.UA, **{"Content-Type": "application/json", "Accept": "application/json"}))
            j = json.loads(urllib.request.urlopen(r, timeout=120).read())["data"]; L = j["data"]
            for x in L:
                D[x.get("se_id") or x.get("nomor_tdpse")] = x
            d += len(L)
            if len(L) < 1000 or d >= j["total_rows"]:
                break
        C[q] = j["total_rows"]; print(f"[id] pse « {q} » : {j['total_rows']} ; cumul {len(D)}", flush=True)
    o = []; S = collections.defaultdict(list)
    for x in D.values():
        st[str(x.get("status"))] += 1
        if x.get("is_domestik"):
            S[propre(x.get("pse_name"))].append(x)
    for n, L in S.items():
        o.append({"nom": n, "actif": any(re.search(r"(?i)^(terdaftar|aktif|registered|active)", str(x.get("status"))) for x in L), "domaines": " | ".join(dict.fromkeys(propre(x.get("domain")) for x in L if x.get("domain")))[:300], "tdpse": " | ".join(dict.fromkeys(str(x.get("nomor_tdpse")) for x in L))[:200]})
    print(f"[id] pse : {len(D)} systèmes, {len(o)} exploitants indonésiens ; états {dict(st.most_common(8))}", flush=True)
    r2_ecrire(R, "pse.json", {"t": time.time(), "d": o}); return o

# ---------------------------------------------------------------- 2. Java central
COLONNES = [("bu", r"^(bu|badan[ _]?usaha|bentuk badan( usaha| hukum)?|jenis badan usaha)$"), ("kab", r"^(kab|kabupaten|kabkota|kab ?/ ?kota|kabupaten ?/ ?kota|kota|kab/kota pabrik|kabkota pabrik|kabupaten[_ ]kota)$"), ("kec", r"^(kecamatan|kec|kecamatan (pabrik|usaha))\.?$"), ("desa", r"^(desa|kelurahan|desa ?/ ?kelurahan|kelurahan ?/ ?desa|desa/kel\.?|kel)$"),
            ("adr", r"^(alamat|alamat[ _]?(perusahaan|pabrik|usaha|koperasi|lengkap|kantor)|lokasi( usaha)?)$"), ("kbli", r"^(kbli|kode|kode kbli|kbli 20\d\d)$"), ("act", r"^(komoditi|komoditas|bidang usaha|jenis usaha|sektor|jenis sektor|jenis produk|nama produk|jenis koperasi|kegiatan usaha|sektor usaha)$"),
            ("ech", r"^(skala usaha|skala|klasifikasi usaha)$"), ("eff", r"^(jumlah tenaga kerja|total_tk|tenaga kerja|jumlah tk)$"), ("bh", r"^(no\.?|nomor) ?badan hukum$"), ("dbh", r"^(tanggal|tgl\.?) ?badan hukum$"), ("nib", r"^(nib|no\.? nib|nomor nib|nomor induk berusaha.*)$"), ("prov", r"^(propinsi|provinsi|provinsi pabrik)$")]
ORDRE = [r"^nama[ _]*(perusahaan|badan usaha|badan hukum|koperasi)", r"^(perusahaan|koperasi|company)$", r"^nama[ _]*(usaha|unit usaha|industri|ikm|umkm|toko|merk? usaha|pt)", r"^(unit usaha|umkm|ikm|toko)$"]
EXCLUS = {"data.cilacapkab.go.id", "opendata.patikab.go.id", "opendata.karanganyarkab.go.id", "data.purbalinggakab.go.id", "data.boyolali.go.id", "data.sukoharjokab.go.id", "docs.google.com", "drive.google.com"}   # refus (401/403) ou pannes répétées à la sonde du 31.12

def lire_jateng(R, limite=4200):
    v = r2_lire(R, "jateng.json")
    if v and time.time() - v["t"] < 45 * 86400:
        return v["d"]
    T0 = time.time(); h = collections.defaultdict(list); D = {}; C = collections.Counter(); V = threading.Lock()
    for x in catalogue(R):
        k = x["u"].split("/")[2]
        if k not in EXCLUS and not re.search(r"(?i)non-?\s?commercial|no-?\s?deriv|\bNC\b|\bND\b", x["lic"]) and (x["n"] != 0 or k == "data.jatengprov.go.id"):
            h[k].append(x)
    def garder(T, x):
        an = (re.search(r"20[12]\d", x["t"]) or re.search(r"20[12]\d", x["maj"] or ""))
        an = int(an.group(0)) if an else 0; m = re.search(r"(?i)\b(?:kab\.?|kabupaten|kota) ([a-z]+)", x["t"] if "jatengprov" in x["u"] else x["o"]); kt = (("Kota " if re.search(r"(?i)\bkota ", x["t"] if "jatengprov" in x["u"] else x["o"]) else "Kab. ") + m.group(1).title()) if m and not re.search(r"(?i)^(kota|di|se|dan)$", m.group(1)) else ""
        for c, d in T:
            cb = [q.lower().strip(" .:*") for q in c]; n = next((i for r in ORDRE for i, q in enumerate(cb) if re.search(r, q)), None)
            if n is None:
                C["sans nom"] += 1; continue
            I = {}
            for k, r in COLONNES:
                i = next((i for i, q in enumerate(cb) if i != n and re.search(r, q)), None)
                if i is not None:
                    I[k] = i
            A = {k: [propre(z) for z in d[i]] for k, i in I.items()}; N = [propre(z) for z in d[n]]
            for i, nom in enumerate(N):
                if len(nom) < 3 or len(nom) > 160 or not re.search(r"[^\W\d_]{2}", nom) or re.match(r"(?i)^(nama|jumlah|total|sumber|catatan|keterangan|kecamatan |kabupaten )", nom):
                    continue
                g = {k: L[i] for k, L in A.items()}; ka = kabkota(g.get("kab", "")) or (kt if "kab" not in I else "") or ""; g["kab"] = ka; f = forme(nom, g.get("bu", ""))
                ka2 = re.sub(r"(?i)^kab\. |^kota ", "", ka).upper(); q = "|".join((coeur(nom, f), "" if f in SEUL else ka2, "" if f else (g.get("kec") or "").upper()))
                g["dbh"] = g.get("dbh", "")[:10]; g = {k: z[:200] for k, z in g.items() if z and k != "bu"}
                with V:
                    o = D.setdefault(q, {"nom": nom, "f": f, "an": an})
                    for k, z in g.items():
                        if k not in o or an > o["an"]:
                            o[k] = z
                    o["an"] = max(an, o["an"]); o["f"] = o["f"] or f
                    if "jatengprov" in x["u"] and re.search(r"(?i)^(data industri jateng|daftar perusahaan industri)", x["t"]) and an >= 2025:
                        o["ok"] = 1
                    if re.search(r"(?i)tenaga kerja|naker", x["o"]) or re.search(r"(?i)^(data industri jateng|daftar perusahaan industri)|penanaman modal|investasi", x["t"]):
                        o["ent"] = 1   # liste d'entreprises déclarées : sans forme écrite, ce n'est pas forcément une personne seule
    def hote(k):
        if not R.permis(h[k][0]["u"]):
            C["refus robots " + k] += 1; return
        for a, x in enumerate(sorted(h[k], key=lambda x: -x["n"])):
            if time.time() - T0 > limite:
                C["temps " + k] += len(h[k]) - a; break
            time.sleep(0 if k == "data.jatengprov.go.id" else 9)
            ch = f"/tmp/jt_{k}_{a}"
            try:
                open(ch, "wb").write(lire(R, x["u"], 60000000, 120)[0]); garder(tables(R, ch, ""), x); C["lus"] += 1
            except urllib.error.HTTPError as e:
                C[f"{k} {e.code}"] += 1
                if e.code in (401, 403, 429):
                    break
            except Exception as e:
                C[type(e).__name__] += 1
            finally:
                if os.path.exists(ch):
                    os.remove(ch)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(hote, h))
    o = list(D.values()); print(f"[id] Java central : {len(o)} entreprises ; formes {dict(collections.Counter(x['f'] for x in o))} ; {dict(C)}", flush=True)
    r2_ecrire(R, "jateng.json", {"t": time.time(), "d": o}); return o

# ---------------------------------------------------------------- 3. BPOM
def lire_bpom(R, fin):
    e = r2_lire(R, "bpom.json") or {"pos": 0, "total": None, "d": {}, "t": time.time()}
    if e.get("fini") and time.time() - e["fini"] < 80 * 86400:
        return e
    if e.get("fini"):
        e.update(pos=0, fini=None)
    U = "https://cekbpom.pom.go.id/"
    if not R.permis(U + "produk-dt/all") or not R.permis(U + "all-produk"):
        print("[id] bpom : robots refuse", flush=True); return e
    op = ses = None; ko = 0; sauve = time.time(); pays = collections.Counter()
    while time.time() < fin and (e["total"] is None or e["pos"] < e["total"]):
        try:
            if op is None:
                op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); time.sleep(1.5)
                ses = re.search(r'csrf-token" content="([^"]+)', op.open(urllib.request.Request(U + "all-produk", headers=R.UA), timeout=90).read().decode("utf-8", "replace")).group(1)
            time.sleep(1.1)
            b = urllib.parse.urlencode({"draw": 1, "start": e["pos"], "length": 100, "columns[0][data]": "PRODUCT_ID", "search[value]": "", "search[regex]": "false", "product_register": "", "product_name": "", "product_brand": ""}).encode()
            j = json.loads(op.open(urllib.request.Request(U + "produk-dt/all", data=b, headers=dict(R.UA, **{"X-CSRF-TOKEN": ses, "X-Requested-With": "XMLHttpRequest", "Accept": "application/json"})), timeout=180).read())
        except urllib.error.HTTPError as x:
            if x.code in (401, 403, 429):
                print(f"[id] bpom : {x.code} à {e['pos']}, arrêt", flush=True); break
            op = None; ko += 1; time.sleep(30)
            if ko > 8:
                print(f"[id] bpom : {x.code} répété à {e['pos']}, arrêt", flush=True); break
            continue
        except Exception as x:
            op = None; ko += 1; time.sleep(30)
            if ko > 8:
                print(f"[id] bpom : {type(x).__name__} répété à {e['pos']}, arrêt", flush=True); break
            continue
        L = j.get("data") or []; e["total"] = j["recordsTotal"]; ko = 0
        if not L:
            break
        for x in L:
            n = propre(x.get("MANUFACTURER_NAME") or ""); p = propre(x.get("MANUFACTURER_COUNTRY_DETAIL") or ""); pays[p[:20]] += 1
            if len(n) >= 3 and re.search(r"(?i)indonesia|^id$|^$", p):
                o = e["d"].setdefault(coeur(n) + "|" + ("" if forme(n) in SEUL else propre(x.get("MANUFACTURER_DISTRICT_DETAIL") or "").upper()), {"nom": n, "n": 0, "cl": ""}); o["n"] += 1
                o["ville"] = o.get("ville") or propre(x.get("MANUFACTURER_DISTRICT_DETAIL") or ""); o["prov"] = o.get("prov") or propre(x.get("MANUFACTURER_PROVINCE_DETAIL") or ""); c = str(x.get("CLASS_ID") or "")
                if c and c not in o["cl"].split(","):
                    o["cl"] = (o["cl"] + "," + c).strip(",")
        e["pos"] += len(L)
        if time.time() - sauve > 600:
            sauve = time.time(); r2_ecrire(R, "bpom.json", e); print(f"[id] bpom : {e['pos']} / {e['total']} produits, {len(e['d'])} fabricants", flush=True)
    if e["total"] and e["pos"] >= e["total"]:
        e["fini"] = time.time()
    print(f"[id] bpom : {e['pos']} / {e['total']} produits, {len(e['d'])} fabricants ; pays {dict(pays.most_common(8))}", flush=True); r2_ecrire(R, "bpom.json", e); return e

# ---------------------------------------------------------------- 4. Halal (sociétés seulement)
def page_halal(R, prod, pre, p):
    u = "https://bpjph.halal.go.id/cari/sertifikat?" + urllib.parse.urlencode({"produsen": prod, "no_regis": pre, "page": p})
    s = lire(R, u, 9000000, 120)[0].decode("utf-8", "replace"); v = "".join(json.loads('"' + m + '"') for m in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', s))
    m = re.search(r'"totalItems":(\d+)', v)
    if not m:
        raise ValueError("page sans total")
    k = v.find('"data":[{"', max(0, v.find('"columns"'))); L = json.JSONDecoder().raw_decode(v, k + 7)[0] if k > 0 else []
    return int(m.group(1)), L

def lire_halal(R, fin):
    e = r2_lire(R, "halal.json") or {"file": [[q, "ID"] for q in ("koperasi", "UD", "CV", "PT")], "d": {}, "req": 0, "t": time.time()}
    if not e["file"]:
        return e
    if not R.permis("https://bpjph.halal.go.id/cari/sertifikat?produsen=PT&page=2"):
        print("[id] halal : robots refuse", flush=True); return e
    e["file"].sort(key=lambda x: x[0] != "PT")   # les PT en dernier : beaucoup de produits par société, donc beaucoup de pages pour peu de noms
    sauve = time.time(); ko = 0; T0 = time.time(); r0 = e["req"]
    def prendre(L):
        c = ""
        for x in L:
            pu = x.get("pelaku_usaha") or {}; n = propre(pu.get("nama_pelaku_usaha") or ""); ce = x.get("sertifikat") or {}; c = ce.get("no_sertifikat") or c; f = (x.get("pabrik") or [{}])[0] or {}
            if len(n) < 3 or not forme(n):
                continue
            z = kabkota(f.get("kab_kota") or ""); o = e["d"].setdefault(coeur(n) + "|" + ("" if forme(n) in SEUL else z.upper()), {"nom": n})
            for a, b in (("adr", f.get("alamat")), ("ville", z), ("prov", f.get("provinsi")), ("cp", f.get("kode_pos")), ("act", (x.get("pengajuan") or {}).get("jenis_produk")), ("ech", x.get("skala_usaha")), ("nib", pu.get("nib"))):
                b = propre(b or "")
                if b and a not in o:
                    o[a] = b[:200]
        return c
    def une(q, pre, p):
        nonlocal ko
        while True:
            e["req"] += 1
            try:
                r = page_halal(R, q, pre, p); ko = 0; return r
            except urllib.error.HTTPError as x:
                if x.code in (401, 403, 429):
                    raise
                ko += 1
            except Exception:
                ko += 1
            if ko > 8:
                raise RuntimeError("erreurs répétées")
            time.sleep(20)
    try:
        while e["file"] and time.time() < fin:
            it = e["file"][-1]; q, pre = it[0], it[1]
            if len(it) == 2:
                n, L = une(q, pre, 1); c = prendre(L); e["file"].pop()
                if n > 10000 and len(pre) < 20:
                    e["file"] += [[q, pre + str(i)] for i in range(9, -1, -1)]
                elif n > 10:
                    e["file"].append([q, pre, 1, min(1000, -(-n // 10)), c])   # page lue, dernière page, dernier certificat de la page lue
            else:   # les produits d'un certificat se suivent : on saute les pages d'un même certificat
                p, der, c = it[2:]; pas = 1; bas = p; haut = None
                while bas < der:
                    x = min(der, bas + pas) if haut is None else (bas + haut) // 2
                    if haut is not None and haut - bas <= 1:
                        break
                    n, L = une(q, pre, x); a = [(y.get("sertifikat") or {}).get("no_sertifikat") for y in L]; c2 = prendre(L)
                    if a and all(y == c for y in a):
                        bas = x; pas *= 2
                    elif haut is None and x == bas + 1:
                        haut = x; c = c2; break
                    else:
                        haut = x
                if haut is None or bas >= der:
                    e["file"].pop()
                else:   # la page « haut » contient le changement ; on repart d'elle
                    c = c2 if x == haut else None
                    if c is None:
                        n, L = une(q, pre, haut); c = prendre(L)
                    it[2] = haut; it[4] = c
                    if haut >= der:
                        e["file"].pop()
            if time.time() - sauve > 600:
                sauve = time.time(); r2_ecrire(R, "halal.json", e); print(f"[id] halal : {e['req']} demandes, {len(e['d'])} sociétés, en file {len(e['file'])}, en cours {e['file'][-1][:4] if e['file'] else ''}", flush=True)
    except Exception as x:
        print(f"[id] halal : arrêt, {type(x).__name__} {str(getattr(x, 'code', '') or x)[:100]}", flush=True)
    print(f"[id] halal : {e['req']} demandes ({e['req'] - r0} en {int(time.time() - T0)} s), {len(e['d'])} sociétés, en file {len(e['file'])}", flush=True); r2_ecrire(R, "halal.json", e); return e

# ---------------------------------------------------------------- réunion
def recolte(R):
    pd = R.pd; T0 = time.time(); budget = int(3600 * (4.4 if r2_lire(R, "jateng.json") else 1.25))
    def sur(f, *a):
        try:
            return f(*a)
        except Exception as x:
            print(f"[id] {f.__name__} : {type(x).__name__} {str(x)[:200]}", flush=True); return None
    with ThreadPoolExecutor(4) as ex:
        F = [ex.submit(sur, lire_pse, R), ex.submit(sur, lire_jateng, R, 3900), ex.submit(sur, lire_bpom, R, T0 + budget), ex.submit(sur, lire_halal, R, T0 + budget)]
        pse, jt, pom, hal = [f.result() for f in F]
    KJ = "Banjarnegara Banyumas Batang Blora Boyolali Brebes Cilacap Demak Grobogan Jepara Karanganyar Kebumen Kendal Klaten Kudus Magelang Pati Pekalongan Pemalang Purbalingga Purworejo Rembang Semarang Sragen Sukoharjo Tegal Temanggung Wonogiri Wonosobo Salatiga Surakarta".split(); rk = re.compile(r"(?i)\b(?:(kota|kab(?:upaten)?)\b\.? ?)?(" + "|".join(KJ) + r")\b"); n0 = 0
    for x in jt or []:   # commune absente de la liste : dernière commune (kabupaten ou kota) nommée dans l'adresse
        if not x.get("kab"):
            m = list(rk.finditer(x.get("adr") or ""))
            if m:
                v = m[-1].group(2).title(); x["kab"] = ("Kota " if (m[-1].group(1) or "").lower() == "kota" or v in ("Salatiga", "Surakarta") else "Kab. " if m[-1].group(1) or v not in ("Magelang", "Pekalongan", "Semarang", "Tegal") else "") + v; n0 += 1
    lieu = collections.defaultdict(list)
    for x in jt or []:
        if x.get("kab"):
            lieu[coeur(x["nom"], x.get("f"))].append(x)
    n1 = 0; reste = []
    for x in jt or []:   # même nom, une seule entreprise située : c'est la même (listes du travail sans commune)
        L = lieu.get(coeur(x["nom"], x.get("f")), []) if not x.get("kab") else []
        if len(L) == 1 and len(coeur(x["nom"])) > 5:
            n1 += 1; L[0].update({a: b for a, b in x.items() if a not in L[0]})
        else:
            reste.append(x)
    jt = reste; print(f"[id] Java central : commune tirée de l'adresse {n0}, doublons sans commune réunis {n1}, reste {len(jt)}", flush=True)
    D = {}
    def mettre(nom, f, ville, kec, src, **k):
        q = coeur(nom, f) + "|" + ("" if f in SEUL else re.sub(r"(?i)^kab\. |^kota ", "", ville or "").upper()) + "|" + ("" if f else (kec or "").upper())
        if len(coeur(nom)) < 2:
            return
        o = D.setdefault(q, {"q": q, "nom": nom, "forme_brute": f, "ville": ville or None, "statut": "autre", "source": src, "sources": []})
        if src not in o["sources"]:
            o["sources"].append(src)
        for a, b in {"ville": ville, **k}.items():
            if b and not o.get(a):
                o[a] = b
        if k.get("statut") == "actif":
            o["statut"] = "actif"
    for x in jt or []:
        d = pd.to_datetime(x.get("dbh"), errors="coerce", dayfirst=not re.match(r"\d{4}-", x.get("dbh") or "")) if x.get("dbh") and x.get("f") == "Koperasi" else None
        mettre(x["nom"], x.get("f"), x.get("kab"), x.get("kec"), S_JT, x_adresse=", ".join(z for z in (x.get("adr"), x.get("desa"), x.get("kec")) if z), x_region=x.get("prov") or "Jawa Tengah", x_code_activite=x.get("kbli"), activite_brute=x.get("act"), x_taille=x.get("ech"), x_effectif=x.get("eff"), x_nib=x.get("nib"), x_acte=x.get("bh"), statut="actif" if x.get("ok") else None,
               date_debut=d.strftime("%Y-%m-%d") if d is not None and not pd.isna(d) and 1900 < d.year <= 2026 else None, x_annee_liste=str(x["an"]) if x.get("an") else None, ent=x.get("ent"))
    for x in (hal or {}).get("d", {}).values():
        mettre(x["nom"], forme(x["nom"]), x.get("ville"), "", S_HAL, x_adresse=x.get("adr"), x_region=x.get("prov"), code_postal=x.get("cp") if re.fullmatch(r"\d{5}", x.get("cp") or "") else None, activite_brute=x.get("act"), x_nib=x.get("nib"))
    for x in (pom or {}).get("d", {}).values():
        mettre(x["nom"], forme(x["nom"]), kabkota(x.get("ville") or ""), "", S_POM, x_region=x.get("prov"), x_produits_bpom=str(x["n"]))
    for x in pse or []:
        if len(x["nom"]) > 2:
            mettre(x["nom"], forme(x["nom"]), "", "", S_PSE, x_domaine=x["domaines"], x_tdpse=x["tdpse"], statut="actif" if x["actif"] else None)
    d = pd.DataFrame(list(D.values())).reindex(columns=list(dict.fromkeys(["ent"] + [c for o in D.values() for c in o]))); d["x_sources"] = d.pop("sources").map(" | ".join)
    d["numero"] = "L-" + d["q"].map(lambda k: hashlib.sha1(k.encode()).hexdigest()[:14])
    ch = "/tmp/id_avant.parquet"   # les numéros déjà donnés sont gardés
    if R.r2() is not None:
        R.r2().download_file("openfirm-site", "_state/europe/id/entreprises.parquet", ch); a = pd.read_parquet(ch, columns=["numero", "nom", "source"]); a = a[~a["source"].isin(set(LIC))]
        m = dict(zip(a["nom"].fillna("").map(coeur), a["numero"])); s = d["forme_brute"].isin(SEUL); w = d["q"].str.split("|").str[0].map(m); w = w.where(s & ~w.duplicated())
        print(f"[id] base d'avant hors de ces sources : {len(a)} ; {int(w.notna().sum())} reconnues, numéro gardé", flush=True); d["numero"] = w.fillna(d["numero"])
    d = d.drop(columns="q").drop_duplicates("numero"); d["id"] = "id:" + d["numero"]; d["pays"] = "id"; d["licence"] = d["source"].map(LIC); d["individuelle"] = d["forme_brute"].isna() & d.pop("ent").isna() & ~d["nom"].str.contains(R.SOCIETE); d["forme_brute"] = d["forme_brute"].fillna("(sans forme juridique dans la liste)")
    print(f"[id] réunion : {len(d)} entreprises ; première source {d['source'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().to_dict()} ; villes {int(d['ville'].notna().sum())} ; adresses {int(d['x_adresse'].replace('', None).notna().sum())} ; actives {int((d['statut'] == 'actif').sum())}", flush=True)
    d = R.avec_ancienne("id", d.reset_index(drop=True))
    R.ecrire("id", d, {"source": "listes officielles ouvertes (PSE, Java central, BPOM, BPJPH) et marchés publics OCDS", "licence": "selon la source, notée par ligne", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
             "note": "AHU Online (registre) est derrière un captcha : réunion de listes officielles, numéro interne, situation au registre non connue ; " + (f"BPOM lu à {100 * pom['pos'] // max(1, pom['total'] or 1)} %" if pom else "BPOM non lu") + (f" ; halal : {len(hal['file'])} recherches restantes" if hal else "")})

def sonde(R):
    P = R.Poli(pause=2, accord=(MODI,)); B = f"https://{MODI}/"
    forme_page = lambda b: (len(b), "titre", txt((re.findall(r"(?s)<title>(.*?)</title>", b) or [""])[0])[:100], "captcha", bool(re.search("(?i)captcha|turnstile", b)), "tables", len(re.findall("<table", b)), "lignes", len(re.findall("<tr", b)))
    try:
        for u in ("", "portal/dataPerusahaan", "portal/dataPerusahaan?page=2"):
            c, e, b = P.lire(B + u, maxi=3000000); b = b.decode("utf-8", "replace")
            print("[modi]", u, c, e.get("Content-Type"), forme_page(b), flush=True)
            print("  liens", list(dict.fromkeys(re.findall(r"""(?:href|src|action)=["']([^"']+)""", b)))[:70], flush=True)
            print("  entêtes", [txt(x)[:50] for x in re.findall(r"(?s)<th[ >].*?</th>", b)][:30], "champs", re.findall(r"<(?:input|select)[^>]*>", b)[:12], flush=True)
            print("  appels", re.findall(r"""(?:url|ajax|fetch)\W{1,6}["'][^"']+["']""", b)[:12], flush=True)
            if u:
                print("  lignes", [re.sub(r"\s+", " ", x)[:900] for x in re.findall(r"(?s)<tr.*?</tr>", b)[1:3]], flush=True)
                print("  pied", txt(b)[-900:], flush=True)
        d = re.findall(r"""["']([^"']*detailPerusahaan[^"']*)""", b)
        if d:
            c, e, b = P.lire(urllib.parse.urljoin(B, H.unescape(d[0]))); b = b.decode("utf-8", "replace")
            print("[modi] détail", c, forme_page(b), "intitulés", [txt(x)[:50] for x in re.findall(r"(?s)<(?:th|label|h\d|strong|b)[ >].*?</(?:th|label|h\d|strong|b)>", b)][:80], flush=True)
    except R.Refus as x:
        print("[modi] refus", x, flush=True)
    e = r2_lire(R, "bpom.json") or {}; print("[bpom] état", e.get("pos"), e.get("total"), len(e.get("d", {})), e.get("fini"), flush=True)
    e = r2_lire(R, "halal.json") or {}; print("[halal] état", len(e.get("d", {})), len(e.get("file", [])), e.get("req"), flush=True)
    try:
        u = "https://cekbpom.pom.go.id/"; print("[bpom] délai", R.robots(u).delai, "permis", R.permis(u + "all-produk"), R.permis(u + "produk-dt/all"), flush=True)
        c, h, b = P.lire(u + "all-produk"); b = b.decode("utf-8", "replace"); print("[bpom]", c, forme_page(b), "jeton", bool(re.search("csrf-token", b)), "témoins", [x.split("=")[0] for x in h.get_all("Set-Cookie") or []], flush=True)
        print("  conditions", [x for x in re.findall(r'href="([^"]+)"', b) if re.search("(?i)syarat|ketentuan|terms|kebijakan|disclaimer|privacy", x)], re.findall(r"(?i).{80}(?:hak cipta|copyright|dilarang|ketentuan).{160}", txt(b))[:5], flush=True)
    except R.Refus as x:
        print("[bpom] refus", x, flush=True)

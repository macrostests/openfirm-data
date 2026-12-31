"""Indonésie : portails de données ouvertes et annuaires publics."""
import json, re, time, urllib.parse, urllib.request, urllib.error, html as H, collections
from concurrent.futures import ThreadPoolExecutor

CKAN = """data.go.id katalog.data.go.id opendata.jabarprov.go.id data.jakarta.go.id satudata.jakarta.go.id data.jatengprov.go.id opendata.jatimprov.go.id
satudata.jatimprov.go.id data.jogjaprov.go.id opendata.bantenprov.go.id satudata.bantenprov.go.id opendata.sumselprov.go.id data.sumbarprov.go.id data.riau.go.id
satudata.riau.go.id data.kaltimprov.go.id satudata.kaltimprov.go.id data.kalselprov.go.id data.kalbarprov.go.id satudata.kaltengprov.go.id
data.ntbprov.go.id satudata.nttprov.go.id data.baliprov.go.id balisatudata.baliprov.go.id satudata.sulselprov.go.id data.sultraprov.go.id data.gorontaloprov.go.id
data.lampungprov.go.id opendata.lampungprov.go.id data.jambiprov.go.id data.babelprov.go.id data.bengkuluprov.go.id satudata.sumutprov.go.id data.acehprov.go.id
ckan.surabaya.go.id opendata.surabaya.go.id data.bandung.go.id opendata.bandung.go.id data.semarangkota.go.id data.bogorkota.go.id satudata.bogorkab.go.id
opendata.bekasikota.go.id data.bekasikab.go.id data.depok.go.id opendata.tangerangkota.go.id opendatav2.tangerangkota.go.id satudata.tangerangkab.go.id
satudata.padang.go.id data.purbalinggakab.go.id data.tanahdatar.go.id data.beltim.go.id data.sabangkota.go.id satudata.asahankab.go.id
opendata.hulusungaiselatankab.go.id data.denpasarkota.go.id data.pekanbaru.go.id data.palembang.go.id data.malangkota.go.id data.sidoarjokab.go.id
opendata.gresikkab.go.id satudata.gresikkab.go.id data.banyuwangikab.go.id data.surakarta.go.id data.bantulkab.go.id data.slemankab.go.id data.batam.go.id satudata.batam.go.id
opendata.cirebonkota.go.id opendata.karawangkab.go.id opendata.sumedangkab.go.id opendata.garutkab.go.id satudata.cianjurkab.go.id opendata.ciamiskab.go.id opendata.tasikmalayakota.go.id
data.magelangkab.go.id data.kudus.go.id data.jepara.go.id data.brebeskab.go.id data.banyumaskab.go.id data.wonosobokab.go.id data.kendalkab.go.id
satudata.kemenperin.go.id satudata.kemendag.go.id satudata.kemnaker.go.id data.esdm.go.id satudata.pu.go.id data.pu.go.id satudata.kemenkopukm.go.id data.bkpm.go.id satudata.bkpm.go.id satudata.kemenag.go.id data.kkp.go.id""".split()

SITES = """https://kemenperin.go.id/direktori-perusahaan https://kemenperin.go.id/robots.txt
https://pse.komdigi.go.id/home https://pse.komdigi.go.id/static/json-static/LOKAL_TERDAFTAR/0.json https://pse.kominfo.go.id/static/json-static/LOKAL_TERDAFTAR/0.json
https://oss.go.id/ https://nswi.bkpm.go.id/ https://nib.oss.go.id/
https://lpjk.pu.go.id/ https://siki.pu.go.id/ https://siki.pu.go.id/publik/badan-usaha https://lpjk.net/
https://inaproc.id/ https://daftar-hitam.inaproc.id/ https://daftar-hitam.inaproc.id/non-aktif https://sirup.inaproc.id/ https://spse.inaproc.id/ https://data.inaproc.id/ https://e-katalog.lkpp.go.id/ https://katalog.inaproc.id/
https://nik.depkop.go.id/ https://nik.kop.go.id/ https://ods.kop.go.id/ https://kop.go.id/ https://satudata.kop.go.id/ https://koperasi.kop.go.id/
https://bpjph.halal.go.id/ https://bpjph.halal.go.id/search/sertifikat https://cmsbl.halal.go.id/ https://halal.go.id/ https://info.halal.go.id/
https://cekbpom.pom.go.id/ https://cekbpom.pom.go.id/produk-izin-edar https://sarana.pom.go.id/
https://momi.minerba.esdm.go.id/public/ https://modi.esdm.go.id/ https://modi.esdm.go.id/portal/dataPerusahaan https://geoportal.esdm.go.id/ https://minerba.esdm.go.id/
https://www.idx.co.id/ https://www.ojk.go.id/ https://reksadana.ojk.go.id/ https://sikepo.ojk.go.id/
https://wajiblapor.kemnaker.go.id/ https://insw.go.id/ https://inaexport.id/ https://ditjenpkh.pertanian.go.id/
https://webapi.bps.go.id/ https://tkdn.kemenperin.go.id/ https://siinas.kemenperin.go.id/ https://umkm.kemenkopukm.go.id/ https://umkm.go.id/ https://satudata.umkm.go.id/
https://bnsp.go.id/ https://binwasnaker.kemnaker.go.id/ https://siup.kemendag.go.id/ https://bappebti.go.id/ https://tradeexpert.kemendag.go.id/
https://sipermit.id/ https://siujpt.dephub.go.id/ https://simlala.dephub.go.id/ https://spionam.dephub.go.id/ https://spionam.dephub.go.id/cek/kendaraan https://mitradarat.dephub.go.id/""".split()

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()

def lire(R, u, m=3000000, t=40, h=None):
    time.sleep(1.1)
    with urllib.request.urlopen(urllib.request.Request(u, headers=dict(R.UA, **(h or {}))), timeout=t) as r:
        return r.read(m), r.headers.get("Content-Type") or "", r.geturl()

def un_ckan(a):
    R, d = a; out = []
    for q in ("nama perusahaan", "daftar perusahaan", "nib", "koperasi"):
        u = f"https://{d}/api/3/action/package_search?rows=100&q=" + urllib.parse.quote(q)
        try:
            if not R.permis(u):
                return [f"{d} : robots refuse /api"]
            b, ct, f = lire(R, u); j = json.loads(b)["result"]
        except Exception as e:
            out.append(f"{d} [{q}] {type(e).__name__} {str(getattr(e, 'code', '') or e)[:70]}"); return out
        out.append(f"{d} [{q}] {j['count']}")
        for p in j["results"]:
            ti = p.get("title") or ""
            if not re.search(r"(?i)^\W*(jumlah|persentase|nilai)", ti) and re.search(r"(?i)perusahaan|badan usaha|koperasi|pelaku usaha|industri|nib|izin|umkm", ti):
                out.append(f"    {ti[:90]} | {p.get('license_title')} | {[(r.get('format'), r.get('datastore_active'), r.get('size')) for r in p['resources']][:3]}")
    return out

def un_site(a):
    R, u = a
    try:
        if not R.permis(u):
            return [f"{u} : robots refuse"]
        b, ct, f = lire(R, u); s = b.decode("utf-8", "replace"); t = txt(s)
        return [f"{u} -> {f if f != u else ''} {ct[:30]} {len(b)} o | {t[:260]}", "    " + " ".join(dict.fromkeys(re.findall(r"""(?:https?://[^"'\s<>]*api[^"'\s<>]*|/[\w/-]*(?:api|direktori|perusahaan|daftar|badan)[\w/-]*)""", s)))[:500], "    captcha" if re.search("(?i)captcha|turnstile", s) else ""]
    except Exception as e:
        return [f"{u} : {type(e).__name__} {str(getattr(e, 'code', '') or e)[:120]}"]

def grp(R, L, f):
    g = collections.OrderedDict()
    for x in L:
        k = re.sub(r"^https?://", "", x).split("/")[0]; g.setdefault(".".join(k.split(".")[-3:]) if "https" in x else k, []).append(x)
    def serie(v):
        o = []
        for x in v:
            r = f((R, x)); o += r
        return o
    with ThreadPoolExecutor(24) as ex:
        for o in ex.map(serie, g.values()):
            for l in o:
                if l.strip():
                    print(l, flush=True)

def regle(R, d):
    try:
        b, ct, f = lire(R, f"https://{d}/robots.txt", 100000); t = b.decode("utf-8", "replace")
        return f"{d} robots : {ct[:20]} {re.sub(chr(10), ' / ', t)[:250] if 'html' not in ct else 'page html'}"
    except Exception as e:
        return f"{d} robots : {type(e).__name__} {str(getattr(e, 'code', '') or e)[:90]}"

def scripts(R, u, motif):
    b, ct, f = lire(R, u, 9000000); s = b.decode("utf-8", "replace"); print(f"== {u} {len(s)} ; {txt(s)[:200]}", flush=True)
    for m in re.finditer(motif, s):
        print("  page:", s[max(0, m.start() - 150):m.end() + 250].replace("\n", " "), flush=True); break
    base = "{0.scheme}://{0.netloc}".format(urllib.parse.urlsplit(f)); n = 0
    for j in dict.fromkeys(re.findall(r'src="([^"]+\.js[^"]*)"', s)):
        j = urllib.parse.urljoin(f, H.unescape(j))
        if not j.startswith(base) or not R.permis(j) or n > 25:
            continue
        n += 1
        try:
            c = lire(R, j, 6000000)[0].decode("utf-8", "replace")
        except Exception as e:
            print("  js", j[-60:], type(e).__name__, getattr(e, "code", "")); continue
        for m in list(re.finditer(motif, c))[:6]:
            print("  js", j[-40:], ":", c[max(0, m.start() - 250):m.end() + 350].replace("\n", " "), flush=True)

def essai(R, u, corps=None, h=None):
    if not R.permis(u):
        print(u, ": robots refuse", flush=True); return
    time.sleep(1.1)
    try:
        q = urllib.request.Request(u, data=json.dumps(corps).encode() if corps is not None else None, headers=dict(R.UA, **{"Content-Type": "application/json", "Accept": "application/json"}, **(h or {})))
        with urllib.request.urlopen(q, timeout=60) as r:
            b = r.read(5000000); print(u, corps, r.status, len(b), forme(b), flush=True)
    except urllib.error.HTTPError as e:
        print(u, corps, e.code, txt(e.read(3000).decode("utf-8", "replace"))[:150], flush=True)
    except Exception as e:
        print(u, corps, type(e).__name__, str(e)[:100], flush=True)

def forme(b):
    try:
        j = json.loads(b)
    except Exception:
        return "non json " + txt(b[:20000].decode("utf-8", "replace"))[:150]
    def f(x, n=0):
        if isinstance(x, dict):
            return {k: f(v, n + 1) for k, v in list(x.items())[:30]} if n < 6 else "{}"
        if isinstance(x, list):
            return [len(x), f(x[0], n + 1)] if x else []
        return x if isinstance(x, (int, float, bool)) and abs(x) < 1e9 else type(x).__name__
    return str(f(j))[:700]

NOM = re.compile(r"(?i)^(nama|nm)?[ _.]*(perusahaan|badan usaha|usaha|industri|koperasi|pt|unit usaha|pelaku usaha|ikm|umkm|toko|merk? usaha|perusahaan ?/ ?.*|badan hukum)$|^nama_?(perusahaan|usaha|badan|industri|koperasi)|^nama (perusahaan|usaha|badan|industri|koperasi)|^(perusahaan|company)$")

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

def sonde(R):
    def bpom():
        import http.cookiejar
        op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
        s = op.open(urllib.request.Request("https://cekbpom.pom.go.id/all-produk", headers=R.UA), timeout=60).read().decode("utf-8", "replace"); t = re.search(r'csrf-token" content="([^"]+)', s).group(1)
        print("bpom robots", R.permis("https://cekbpom.pom.go.id/produk-dt/all"), flush=True)
        for n, d in ((100, 0), (100, 50000), (1000, 0)):
            time.sleep(2); t0 = time.time()
            b = urllib.parse.urlencode({"draw": 1, "start": d, "length": n, "columns[0][data]": "PRODUCT_ID", "columns[1][data]": "PRODUCT_REGISTER", "columns[2][data]": "PRODUCT_NAME", "columns[3][data]": "MANUFACTURER_NAME", "search[value]": "", "search[regex]": "false", "product_register": "", "product_name": "", "product_brand": ""}).encode()
            try:
                x = op.open(urllib.request.Request("https://cekbpom.pom.go.id/produk-dt/all", data=b, headers=dict(R.UA, **{"X-CSRF-TOKEN": t, "X-Requested-With": "XMLHttpRequest", "Accept": "application/json"})), timeout=120).read(); j = json.loads(x)
                print("bpom", n, d, round(time.time() - t0, 1), "s", len(x), {k: v for k, v in j.items() if isinstance(v, int)}, len(j.get("data", [])), list((j.get("data") or [{}])[0])[:60], flush=True)
            except urllib.error.HTTPError as e:
                print("bpom", n, d, e.code, txt(e.read(2000).decode("utf-8", "replace"))[:200], flush=True)
    def tkdn():
        B = "https://tkdn.kemenperin.go.id"
        for q in ("/kapasitas", "/kapasitas?tw=2", "/kapasitas?tw=2&page=2", "/kapasitas?kbli=10710", "/kapasitas/3m-indonesia", "/sertifikat?tab=tkdn&page=2", "/sertifikat?page=5"):
            s = lire(R, B + q, 9000000)[0].decode("utf-8", "replace"); z = s[s.find("Direktori kapasitas"):] if "Direktori kapasitas" in s else s[s.find("<h1"):]
            sl = set(re.findall(r'href="/kapasitas/([^"?#]+)', s)); lk = list(dict.fromkeys(re.findall(r'href="(/(?:kapasitas|sertifikat)[?/][^"#]*)"', s)))
            print("tkdn", q, len(s), "sociétés", len(sl), "liens", [x for x in lk if "page=" in x][-3:], len(lk), "| th", txt(" ".join(re.findall(r"(?s)<th[ >].*?</th>", s)))[:300], "| dt", txt(" ".join(re.findall(r"(?s)<dt[ >].*?</dt>", s)))[:300], "|", txt(z)[:700] if "/3m" in q or q == "/kapasitas" else "", flush=True)
            if "sertifikat" in q:
                k = s.find("<article"); k = k if k > 0 else s.find("/sertifikat/"); print("   bloc", re.sub(r">[^<]{4,}<", ">x<", s[k - 300:k + 1800]), flush=True)
    def jateng():
        g = catalogue(R); h = collections.defaultdict(list)
        for x in g:
            h[x["u"].split("/")[2]].append(x)
        T0 = time.time(); C = collections.Counter()
        def hote(k):
            if not R.permis(h[k][0]["u"]):
                print("  jt hôte refusé", k, flush=True); return
            for a, x in enumerate(sorted(h[k], key=lambda x: -x["n"])):
                if time.time() - T0 > 1500 or C["ko:" + k] > 6:
                    break
                time.sleep(0 if k == "data.jatengprov.go.id" else 9)
                ch = f"/tmp/jt_{k}_{a}"
                try:
                    b = lire(R, x["u"], 40000000, 90)[0]; open(ch, "wb").write(b); T = tables(R, ch, "")
                except Exception as e:
                    C["ko:" + k] += 1; C[type(e).__name__ + str(getattr(e, "code", ""))] += 1; continue
                C["lu"] += 1
                for c, d in T:
                    if len(d) >= 40:
                        C["lignes"] += len(d); print("  jt", len(d), "|", x["t"][:60], "|", x["o"][:25], "|", x["maj"], "|", [q[:22] for q in c if q][:16], flush=True)
        with ThreadPoolExecutor(12) as ex:
            list(ex.map(hote, h))
        print("  jt bilan", dict(C), flush=True)
    def f(g):
        try:
            g()
        except Exception as e:
            print(g.__name__, type(e).__name__, str(e)[:150], flush=True)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(f, (bpom, tkdn, jateng)))

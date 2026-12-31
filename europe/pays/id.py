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

def sonde(R):
    def bpjph():
        u = "https://bpjph.halal.go.id/cari/sertifikat"
        s = lire(R, u, 9000000)[0].decode("utf-8", "replace")
        k = s.find("skala_usaha"); print("champs", sorted(set(re.findall(r'\\"([a-z_]{3,40})\\":', s)))[:80], flush=True)
        base = "https://bpjph.halal.go.id"
        for j in dict.fromkeys(re.findall(r'(/_next/static/chunks/[^"\\]+\.js)', s)):
            c = lire(R, base + j, 6000000)[0].decode("utf-8", "replace")
            for m in list(re.finditer(r"createServerReference\)?\(|nama_produk|pelaku_usaha|totalPages", c))[:3]:
                print("  js", j[-20:], ":", c[max(0, m.start() - 200):m.end() + 450].replace("\n", " "), flush=True)
        def page(q):
            t0 = time.time()
            try:
                b = lire(R, u + q, 20000000, 90)[0].decode("utf-8", "replace")
            except Exception as e:
                print(q, type(e).__name__, getattr(e, "code", e), flush=True); return
            ids = re.findall(r"ID\d{14,20}", b)
            print(q, len(b), "o", round(time.time() - t0, 1), "s ; certificats", len(set(ids)), "; méta", re.findall(r'\\"(currentPage|totalItems|pageSize|totalPages)\\":(\d+)', b), "; empreinte", hash(tuple(ids[:3])) % 9999, "échelle", dict(collections.Counter(re.findall(r'skala_usaha\\":\\"([^"\\]*)', b))), flush=True)
        for q in ("", "?page=2", "?page=2&pageSize=100", "?page=2&limit=100", "?page=2&page_size=100", "?page=2&size=100", "?page=1001", "?page=1350051", "?pelaku_usaha=PT", "?nama_pelaku_usaha=PT", "?nama_pelaku=PT", "?pelaku=PT", "?skala_usaha=JU.4", "?no_sertifikat=ID52"):
            page(q)
    def pse():
        U = "https://pse.komdigi.go.id/api/v1/tdpse/tdpse-list"
        for n, d in ((10, 0), (100, 0), (1000, 0), (1000, 10000)):
            essai(R, U, {"keyword": "", "length": n, "sort_by": [], "start": d})
        s = lire(R, "https://pse.komdigi.go.id/pse", 9000000)[0].decode("utf-8", "replace")
        for j in dict.fromkeys(re.findall(r'src="(/_next/static/chunks/[^"]+\.js)', s)):
            c = lire(R, "https://pse.komdigi.go.id" + j, 6000000)[0].decode("utf-8", "replace")
            for m in list(re.finditer(r"tdpse-list|/api/v1/", c))[:4]:
                print("  js", ":", c[max(0, m.start() - 700):m.end() + 500].replace("\n", " "), flush=True)
    def bpom():
        s = lire(R, "https://cekbpom.pom.go.id/", 9000000)[0].decode("utf-8", "replace")
        print("bpom", re.findall(r'(?:href|action|url)\s*[=:]\s*["\']([^"\']+)', s)[:120], flush=True)
        for m in list(re.finditer(r"ajax\s*[(:]|recaptcha|/captcha", s))[:5]:
            print("  bpom", s[max(0, m.start() - 200):m.end() + 500].replace("\n", " "), flush=True)
    def modi():
        for d in ("modi.esdm.go.id", "momi.minerba.esdm.go.id"):
            print(d, repr(lire(R, f"https://{d}/robots.txt", 5000)[0][:400]), flush=True)
    def tkdn():
        s = lire(R, "https://tkdn.kemenperin.go.id/", 9000000)[0].decode("utf-8", "replace"); print("tkdn", list(dict.fromkeys(re.findall(r'href="(/[^"#]*)"', s)))[:80], repr(lire(R, "https://tkdn.kemenperin.go.id/robots.txt", 5000)[0][:500]), flush=True)
    def autres():
        s = lire(R, "https://spionam.dephub.go.id/", 9000000)[0].decode("utf-8", "replace"); print("spionam", list(dict.fromkeys(re.findall(r'(?:href|action)="([^"#]*)"', s)))[:60], flush=True)
        s = lire(R, "https://simlala.dephub.go.id/", 9000000)[0].decode("utf-8", "replace")
        for j in re.findall(r'src="([^"]+\.js)', s):
            j = urllib.parse.urljoin("https://simlala.dephub.go.id/", j)
            if "dephub" in j:
                c = lire(R, j, 9000000)[0].decode("utf-8", "replace"); print("simlala", j, list(dict.fromkeys(re.findall(r'https?://[a-z.\-]*dephub[^"\'`]*|"/?api[^"]*"', c)))[:40], flush=True)
        s = lire(R, "https://satudata.umkm.go.id/custom-dashboard/", 9000000)[0].decode("utf-8", "replace")
        for j in re.findall(r'src="([^"]+\.js)', s):
            j = urllib.parse.urljoin("https://satudata.umkm.go.id/custom-dashboard/", j)
            if "umkm" in j:
                c = lire(R, j, 9000000)[0].decode("utf-8", "replace"); print("umkm", j, list(dict.fromkeys(re.findall(r'https?://[a-z.\-]*umkm[^"\'`]*|"/?api[^"]*"', c)))[:40], flush=True)
    def f(g):
        try:
            g()
        except Exception as e:
            print(g.__name__, type(e).__name__, str(e)[:150], flush=True)
    with ThreadPoolExecutor(8) as ex:
        list(ex.map(f, (bpjph, pse, bpom, modi, tkdn, autres)))

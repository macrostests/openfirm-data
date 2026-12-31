import re, time, json, urllib.request, urllib.error, urllib.parse, http.cookiejar


def _voir(R, u, n=500, liens=r"(?i)\.(xlsx?|csv|zip|xml|json)\b|firma|uye|rehber|liste|sorgu|lisans"):
    try:
        if not R.permis(u):
            print(f"[tr] {u} : robots.txt interdit", flush=True); return ""
        time.sleep(1)
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=45) as r:
            b = r.read(6000000); t = b.decode("utf-8", "replace"); c = r.status; f = r.geturl(); ct = r.headers.get("Content-Type")
    except urllib.error.HTTPError as e:
        print(f"[tr] {u} : HTTP {e.code}", flush=True); return ""
    except Exception as e:
        print(f"[tr] {u} : {type(e).__name__} {str(e)[:110]}", flush=True); return ""
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t))).strip()
    l = list(dict.fromkeys(h for h in re.findall(r"""(?:href|action|src)=["']([^"']+)""", t) if re.search(liens, h)))
    ch = list(dict.fromkeys(re.findall(r"""<(?:input|select)[^>]*name=["']([^"']+)""", t)))
    print(f"[tr] {u} : {c} {ct} {len(b)} o ; {f if f != u else ''} ; captcha {bool(re.search('(?i)captcha|turnstile|guvenlik ?kod', t))} ; tr {t.count('<tr')} ; champs {ch[:14]} ; liens {len(l)} {[i[:110] for i in l[:14]]} ; {x[:n]!r}", flush=True)
    return t


def _robots(u):
    q = urllib.parse.urlsplit(u)
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{q.scheme}://{q.netloc}/robots.txt", headers={"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}), timeout=30) as r:
            return repr(r.read(3000).decode("utf-8", "replace")[:300])
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:120]}"


def _captcha(t):
    return [t[max(0, m.start() - 90):m.end() + 90].replace("\n", " ") for m in list(re.finditer(r"(?i)captcha|turnstile|guvenlik ?kod|güvenlik ?kod|doğrulama kod", t))[:3]]


MEMBRE = r"(?i)uyelerimiz|uye-?_?(arama|ara\b|sorgu|rehber|liste|bilgi-sorgu|firma|bilgileri|veritabani)|firma-?_?(rehber|arama|ara\b|liste|sorgu|bilgi)|kayitli-?_?(uye|firma)|oda-?sicil|uye-rehberi|unvan-sorgu|members|rehberi"


def _chambre(R, u):
    """Page d'accueil d'une chambre, puis ses pages de membres : formes seulement."""
    J = []
    def lire(v):
        if not R.permis(v):
            return None, "robots.txt : refus ou illisible"
        time.sleep(1.2)
        try:
            with urllib.request.urlopen(urllib.request.Request(v, headers=R.UA), timeout=40) as r:
                return (r.geturl(), r.read(5000000).decode("utf-8", "replace")), ""
        except urllib.error.HTTPError as e:
            return None, f"HTTP {e.code}"
        except Exception as e:
            return None, f"{type(e).__name__} {str(e)[:70]}"
    a, m = lire(u)
    if a is None:
        return f"[ch] {u} : {m}"
    L = [h for h in dict.fromkeys(re.findall(r"""href=["']([^"'#]+)""", a[1])) if re.search(MEMBRE, h) and not re.search(r"(?i)meclis|uye\.tobb|\.pdf|telefon|\.css|haber|duyuru|formu|anket", h)]
    J.append(f"[ch] {u} : {len(a[1])} o ; {[h[:90] for h in L[:8]]}")
    for h in L[:3]:
        try:
            v = urllib.parse.quote(urllib.parse.urljoin(a[0], h.strip()), safe=":/?&=%+,;@")
        except Exception:
            continue
        b, m = lire(v)
        if b is None:
            J.append(f"   {v[:120]} : {m}"); continue
        t = b[1]; x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
        f = [(q[:120]) for q in re.findall(r"<form[^>]*>", t)][:3]; ch = list(dict.fromkeys(re.findall(r"""<(?:input|select)[^>]*name=["']([^"']+)""", t)))[:9]
        J.append(f"   {v[:120]} : {len(t)} o, captcha {bool(re.search('(?i)captcha|turnstile|dogrulama ?kod|doğrulama ?kod|güvenlik ?kod', t))}, tr {t.count('<tr')}, LTD/A.S. {len(re.findall('(?i)ltd|limited|a[.]ş|anonim', x))}, champs {ch}, form {f}, iframes {re.findall(r'<iframe[^>]*src=.([^ >]+)', t)[:2]}, pages {sorted(set(re.findall(r'(?i)[?&/](?:sayfa|page|p)[=/][0-9]+', t)))[-3:]}, total {re.findall(r'(?i)(?:toplam|[0-9.]+ (?:kay[ıi]t|firma|üye)).{0,40}', x)[:0]}")
    return "\n".join(J)


CH = """www.satso.org.tr www.eto.org.tr www.etonet.org.tr www.ttso.org.tr www.dtso.org.tr www.malatyatso.org.tr www.bodto.org.tr www.gebzeticaretodasi.org.tr www.geto.org.tr www.mtso.org.tr www.manisatso.org.tr www.aydinticaretodasi.org.tr www.ayto.org.tr
www.tekirdagtso.org.tr www.tetso.org.tr www.corlutso.org.tr www.adana-to.org.tr www.antakyatso.org.tr www.iskenderuntso.org.tr www.itso.org.tr www.kmtso.org.tr www.kutso.org.tr www.balto.org.tr www.baso.org.tr www.canakkaletso.org.tr www.ctso.org.tr www.edirnetso.org.tr
www.etso.org.tr www.kirklarelitso.org.tr www.boluto.org.tr www.bolutso.org.tr www.duzcetso.org.tr www.zonguldaktso.org.tr www.ordutso.org.tr www.otso.org.tr www.giresuntso.org.tr www.gtso.org.tr www.rizetso.org.tr www.rtso.org.tr www.sivastso.org.tr www.stso.org.tr www.tokattso.org.tr www.corumtso.org.tr
www.amasyatso.org.tr www.erzurumtso.org.tr www.etso.org.tr www.erzincantso.org.tr www.elazigtso.org.tr www.sutso.org.tr www.sanliurfatso.org.tr www.martso.org.tr www.mardintso.org.tr www.batso.org.tr www.batmantso.org.tr www.vantso.org.tr www.vatso.org.tr www.adiyamantso.org.tr www.osmaniyetso.org.tr
www.nigdetso.org.tr www.nevsehirtso.org.tr www.aksaraytso.org.tr www.karamantso.org.tr www.kirsehirtso.org.tr www.yozgattso.org.tr www.kirikkaletso.org.tr www.afyontso.org.tr www.usaktso.org.tr www.utso.org.tr www.mutso.org.tr www.muglatso.org.tr www.fto.org.tr www.fto48.org.tr www.mto.org.tr
www.marmaristicaretodasi.org.tr www.altso.org.tr www.kuto.org.tr www.kusadasiticaretodasi.org.tr www.isparta-tso.org.tr www.itso32.org.tr www.burdurtso.org.tr www.butso.org.tr www.yalovatso.org.tr www.ytso.org.tr www.bilecikticaret.org.tr www.btso.tr www.inegoltso.org.tr www.itso.org www.bandirmatso.org.tr
www.bto.org.tr www.eskisehirto.org.tr www.karabuktso.org.tr www.kastamonutso.org.tr www.sinoptso.org.tr www.bartintso.org.tr www.cankiritso.org.tr www.tarsustso.org.tr www.karsiyakato.org.tr www.odto.org.tr www.nto.org.tr www.nazilliticaretodasi.org.tr www.soketso.org.tr www.akhisartso.org.tr www.turgutlutso.org.tr
www.siirttso.org.tr www.sirnaktso.org.tr www.bitlistso.org.tr www.mustso.org.tr www.bingoltso.org.tr www.agritso.org.tr www.karstso.org.tr www.igdirtso.org.tr www.artvintso.org.tr www.gumushanetso.org.tr www.baytso.org.tr www.kilisto.org.tr www.nizipto.org.tr www.gto.org.tr
www.fethiyeto.org.tr www.ereglitso.org.tr www.kdzereglitso.org.tr www.unyetso.org.tr www.fatsatso.org.tr www.bafratso.org.tr www.carsambatso.org.tr www.edremitto.org.tr www.ayvalikto.org.tr www.gonento.org.tr www.salihlitso.org.tr www.alasehirtso.org.tr www.somatso.org.tr www.lutso.org.tr www.kesantso.org.tr www.cerkezkoytso.org.tr""".split()


def _liste(R, u):
    q = lambda v: urllib.parse.quote(v, safe=":/?&=%+,;@#")
    try:
        if not R.permis(u):
            return f"[li] {u} : robots.txt {_robots(u)[:120]}"
        time.sleep(1.2)
        with urllib.request.urlopen(urllib.request.Request(q(u), headers=R.UA), timeout=60) as r:
            t = r.read(9000000).decode("utf-8", "replace")
    except urllib.error.HTTPError as e:
        return f"[li] {u} : HTTP {e.code}"
    except Exception as e:
        return f"[li] {u} : {type(e).__name__} {str(e)[:90]}"
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    fi = [h for h in dict.fromkeys(re.findall(r"""(?:href|src|data-pdf|data)=["']([^"']+)""", t)) if re.search(r"(?i)\.(xlsx?|csv|pdf|docx?)\b|drive\.google|docs\.google", h)]
    fr = [h for h in re.findall(r"""<i?frame[^>]*src=["']([^"']+)""", t) if "google" not in h]
    th = [re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", c)).strip()[:30] for c in re.findall(r"(?s)<th\b.*?</th>", t)][:12]
    pg = sorted({int(n) for n in re.findall(r"(?i)[?&;/](?:sayfa|page|p|s|start)[=/]([0-9]{1,6})\b", t)})[-4:]
    aj = list(dict.fromkeys(re.findall(r"""(?:url|fetch|ajax|post|get|open)\s*[:(]\s*["'`]([^"'`]{3,140})""", t, re.I)))[:8]
    tot = re.findall(r"(?i)(?:toplam\s*:?\s*[0-9][0-9.,]*|[0-9][0-9.,]*\s*(?:adet|kayıt|firma|üye|sonuç)\b)", x)[:4]
    ch = [(m[0], m[1]) for m in re.findall(r"""<(input|select)[^>]*name=["']([^"']+)""", t)][:12]
    return (f"[li] {u} : {len(t)} o ; tr {t.count('<tr')} ; LTD/AS {len(re.findall('(?i)ltd|limited|a[.] ?ş|anonim', x))} ; captcha {[c[60:150] for c in _captcha(t)][:2]} ; th {th} ; pages {pg} ; total {tot} ; "
            f"champs {ch} ; ajax {aj} ; iframes {fr[:3]} ; fichiers {len(fi)} {[f[-110:] for f in fi[:10]]}")


LI = """https://ub.tobb.org.tr/oda?odachc=MTMxMg==T1JEVSBU3UNBUkVUIFZFIFNBTkFZ3SBPREFTSQ== https://www.malatyatso.org.tr/uyelerimiz?sayfa=2 https://www.hataytso.org.tr/tr/uye-firmalar.html https://www.kmtso.org.tr/uye-sorgulama?unvan=tekstil
https://www.vantso.org.tr/guncel-uye-listesi https://www.burdurtso.org.tr/uyelik/uye-listesi https://kirsehirtso.org.tr/uyelerimiz-2/ https://www.sivastso.org.tr/tr/uyelerimiz https://gtso.org.tr/uye-listelerimiz/ https://dtso.org.tr/raporlar/uye-listeleri
https://www.osmaniyetso.org.tr/uye-listeleri-2/ https://adiyamantso.org.tr/firmalar https://adiyamantso.org.tr/firma-rehberi https://www.bolutso.org.tr/uyelerimiz/ https://erzincantso.org.tr/uye-firmalar https://www.karabuktso.org.tr/uye-firmalar https://www.kastamonutso.org.tr/uye-listesi/
https://www.sinoptso.org.tr/uyelistesi/ https://bartintso.org.tr/uyelerimiz https://www.iskenderuntso.org.tr/tr/uye-listesi https://www.ftso.org.tr/bilgi-bankasi/odaya-kayitli-uyelerimiz https://www.altso.org.tr/odamiz-hakkinda/uyelerimiz/ https://amasyatso.org.tr/uyelerimiz/ https://amasyatso.org.tr/firma-ara?iller=
https://www.kto.org.tr/uyelerimiz.php https://gso.org.tr/tr/uye-firmalar.html https://koto.org.tr/uyelerimiz https://www.mtso.org.tr/menu/e/kayitli-firmalar/kayitli-uye-arama https://www.mtso.org.tr/menu/e/kayitli-firmalar/sektorel-sorgulama https://samsuntso.org.tr/c/bilgi-bankasi/uye-bilgileri https://samsuntso.org.tr/c/bilgi-bankasi/sanayici-uyelerimiz
https://servis.duzcetso.org.tr/index.aspx?durum=1 https://www.bodto.org.tr/uyelerimiz/uyeler https://www.bodto.org.tr/bilgi-bankasi/firma-bilgi-sorgulama https://www.kutso.org.tr/tr/ihracat-yapan-uyelerimiz https://www.yozgattso.org.tr/ourmembers https://www.kso.org.tr/tr-TR/Company/Search/ https://www.adaso.org.tr/uye-arama-3101
https://www.resmigazete.gov.tr/eskiler/2025/12/20251220.htm https://www.resmigazete.gov.tr/ https://www.tobb.org.tr/Sayfalar/OdaBorsalar.php""".split()


def _forme(j, k=0):
    if isinstance(j, dict):
        return {c: _forme(v, k + 1) for c, v in list(j.items())[:30]} if k < 5 else "{}"
    if isinstance(j, list):
        return [len(j), _forme(j[0], k + 1)] if j else []
    return type(j).__name__


def sonde(R):
    p, n, g = R._chrome()
    for u in ("https://ub.tobb.org.tr/oda?odachc=MTMxMg==T1JEVSBU3UNBUkVUIFZFIFNBTkFZ3SBPREFTSQ==", "https://www.mtso.org.tr/menu/e/kayitli-firmalar/kayitli-uye-arama", "https://samsuntso.org.tr/c/bilgi-bankasi/uye-bilgileri", "https://www.kto.org.tr/uyelerimiz.php",
              "https://www.vantso.org.tr/guncel-uye-listesi", "https://www.altso.org.tr/odamiz-hakkinda/uyelerimiz/", "https://www.sivastso.org.tr/tr/uyelerimiz", "https://bartintso.org.tr/uyelerimiz", "https://koto.org.tr/uyelerimiz"):
        if not R.permis(u):
            print("[br] interdit", u, flush=True); continue
        rq = []
        def note(r):
            if r.request.resource_type in ("xhr", "fetch", "document") and not re.search("google|facebook|clarity", r.url):
                try:
                    x = r.text()
                except Exception:
                    x = ""
                try:
                    f = str(_forme(json.loads(x)))[:700]
                except Exception:
                    f = ""
                rq.append(f"{r.status} {r.request.method} {r.url[:230]} {str(r.request.post_data)[:200] if r.request.post_data else ''} {len(x)} {f}")
        g.on("response", note)
        try:
            g.goto(u, timeout=60000, wait_until="load"); g.wait_for_timeout(9000)
            ch = g.evaluate("[...document.querySelectorAll('input,select,button,textarea')].map(e=>[e.tagName,e.type,e.name||e.id,e.placeholder||(e.tagName=='BUTTON'?e.innerText:'')].join('|').slice(0,80)).slice(0,30)")
            print(f"[br] {u} : captcha {[c[:200] for c in _captcha(g.content())]} ; champs {ch} ; tr {g.locator('tr').count()} ; cadres {[f.url[:160] for f in g.frames][1:5]} ; th {[t[:30] for t in g.locator('th').all_inner_texts()][:12]} ; liens {g.evaluate('[...document.querySelectorAll(String.fromCharCode(97))].map(e=>e.href).filter(h=>/uye|firma|xls|pdf|grup/i.test(h)).slice(0,40)')}"[:3000], flush=True)
        except Exception as e:
            print(f"[br] {u} : {type(e).__name__} {str(e)[:150]}", flush=True)
        for q in rq[:12]:
            print("    ", q, flush=True)
        g.remove_listener("response", note)
    n.close(); p.stop()
    # Journal officiel : adresses des listes de certificats d'investissement
    for u in ("https://www.resmigazete.gov.tr/eskiler/2025/12/20251220.htm", "https://www.resmigazete.gov.tr/ilanlar/eskiilanlar/2025/12/20251220-4.htm"):
        t = _voir(R, u, 1500)

import re, time, json, urllib.request, urllib.error, urllib.parse, http.cookiejar

# 31.12 : registre central MERSIS et journal du registre : captcha ou compte. Aucune liste nationale ouverte.
# À la place : listes de membres publiées sans captcha par les chambres (inscription obligatoire pour les commerçants) et les unions d'exportateurs.
# Laissés de côté parce qu'ils demandent un captcha : ub.tobb.org.tr (membres de toutes les chambres), BTSO, ASO, İSO. Pazar : lu une fois, refus 403 ensuite (31.12), ne plus demander. OİB : tout est déjà dans UİB.


def _robots(u):
    q = urllib.parse.urlsplit(u)
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{q.scheme}://{q.netloc}/robots.txt", headers={"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}), timeout=30) as r:
            return repr(r.read(3000).decode("utf-8", "replace")[:300])
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:120]}"


def _captcha(t):
    return [t[max(0, m.start() - 90):m.end() + 90].replace("\n", " ") for m in list(re.finditer(r"(?i)captcha|turnstile|guvenlik ?kod|güvenlik ?kod|doğrulama kod", t))[:3]]


def _session(R):
    j = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar()))
    def f(u, d=None, h=None, n=60000000, delai=180):
        if not R.permis(u):
            raise RuntimeError("robots.txt : refus")
        time.sleep(1.1)
        b = urllib.parse.urlencode(d).encode() if isinstance(d, (dict, list)) else d
        with j.open(urllib.request.Request(urllib.parse.quote(u, safe=":/?&=%+,;@#[]"), data=b, headers={**R.UA, **(h or {})}), timeout=delai) as r:
            f.type = r.headers.get("Content-Type"); f.url = r.geturl(); b = r.read(n)
        if len(b) < 60000 and re.search(rb"(?i)just a moment|challenge-form|bot verification|sgcaptcha|imunify360", b):
            raise RuntimeError("contrôle anti-robot")
        if re.search(r"(?i)[.]pdf$", u) and not b.startswith(b"%PDF"):
            raise RuntimeError(f"pas un PDF : {f.type} {len(b)} o")
        return b
    return f


# ---------------------------------------------------------------- lecture complète
SOC = r"(?i)\b(L[İIiı]M[İIiı]TED|LTD|ANON[İIiı]M|A\.? ?[ŞS]|KOOPERAT[İIiı]F\w*|KOOP|KOLLEKT[İIiı]F|KOMAND[İIiı]T|VAKF\w*|DERNE\w*|BELED[İIiı]YE\w*|[ŞS][İIiı]RKET\w*|[ŞS]T[İIiı]|[İIiı][ŞS]LETMES[İIiı]|B[İIiı]RL[İIiı][ĞG][İIiı]|M[ÜU]D[ÜU]RL[ÜU][ĞG][ÜU]|ORTAKL[Iıİi][ĞG][Iıİi]|BANKASI|[ŞS]UBES[İIiı]|HOLD[İIiı]NG|GMBH|INC|LLC)(?!\w)"
VIDE = {"", "-", "nan", "none", "null", "0"}


def _net(x):
    import html as H
    x = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", str(x if x is not None else "")))).strip(" \u00a0")
    return None if x.lower() in VIDE else x


def _cle(n):   # nom comparable : lettres turques ramenées, formes juridiques abrégées
    n = n.replace("i", "İ").replace("ı", "I").upper().translate(str.maketrans("ÇĞİÖŞÜÂÎÛ", "CGIOSUAIU"))
    n = re.sub(r"\bLIMITED\b", "LTD", n); n = re.sub(r"\bANONIM (SIRKETI|STI)\b|\bA ?\. ?S\b\.?", "AS", n); n = re.sub(r"\bSIRKETI\b", "STI", n)
    n = re.sub(r"\bSANAYII?\b", "SAN", n); n = re.sub(r"\bTICARETI?\b", "TIC", n)
    return re.sub(r"[^A-Z0-9]", "", n)


def _tableaux(t):
    """Tables HTML : une liste de lignes (cellules nettes) par table."""
    return [[[_net(c) for c in re.findall(r"(?s)<t[dh]\b[^>]*>(.*?)</t[dh]>", l)] for l in re.split(r"(?i)<tr\b", b)[1:]] for b in re.findall(r"(?is)<table\b.*?</table>", t)]


COLONNES = (("ts", r"TICARET ?SICIL|TICARI ?SICIL|TIC\.? ?SIC"), ("sicil", r"(ODA|UYE).{0,6}SICIL|^SICIL|ODA NO|UYE NO"), ("nom", r"UNVAN|FIRMA|UYE ADI|ADI SOYADI"), ("adr", r"ADRES"), ("grp", r"MESLEK|GRUP|KOMITE"), ("nacet", r"(NACE|FAALIYET).{0,12}(ADI|TANIM|ACIK|KONU)"), ("nace", r"NACE|FAALIYET"), ("st", r"DURUM"), ("ilce", r"ILCE"))


def _lignes(rows, groupe=None):
    """Lignes d'un tableau dont l'en-tête est reconnu ; sinon colonnes devinées."""
    plat = lambda c: str(c or "").replace("i", "İ").replace("ı", "I").upper().translate(str.maketrans("ÇĞİÖŞÜ", "CGIOSU")).replace("\n", " ")
    out, tete = [], None
    for l in rows:
        l = [_net(c) for c in l]; p = [plat(c) for c in l]
        if any(re.search(r"^.{0,12}(UNVAN|FIRMA ADI|FIRMA UNVAN)", c) and len(c) < 40 for c in p):
            tete = {}
            for i, c in enumerate(p):
                for k, m in COLONNES:
                    if c and len(c) < 45 and k not in tete and re.search(m, c):
                        tete[k] = i; break
            continue
        if not tete or "nom" not in tete or tete["nom"] >= len(l) or not l[tete["nom"]]:
            continue
        d = {k: l[i] for k, i in tete.items() if i < len(l)}; d.setdefault("grp", groupe)
        if not re.search(r"[^\W\d_]{2}", d["nom"]) or len(d["nom"]) > 300:
            continue
        out.append(d)
    return out


def _classeur(R, b, groupe=None):
    import io
    out = []
    for f, d in R.pd.read_excel(io.BytesIO(b), header=None, dtype=str, sheet_name=None).items():
        out += _lignes(d.where(d.notna(), None).values.tolist(), groupe)
    return out


def _pdf(b, groupe=None):   # la tête de tableau n'est répétée que sur la première page
    import io, pdfplumber
    rows = []
    with pdfplumber.open(io.BytesIO(b)) as p:
        for g in p.pages:
            for t in g.extract_tables():
                rows += t
            g.close()
    return _lignes(rows, groupe)


def _grp(x):   # « 12-meslek-grubu… » dans l'adresse d'un fichier
    m = re.search(r"(?i)([0-9]{1,2})[.\s_-]*(?:nolu|meslek|grup|komite)", urllib.parse.unquote(x)); return f"{int(m.group(1))}. Meslek Grubu" if m else None


def _txt(b, enc="utf-8"):
    try:
        return b.decode(enc)
    except UnicodeDecodeError:
        return b.decode("cp1254", "replace")


def _base(S, t):
    m = re.search(r"""<base[^>]*href=["']([^"']+)""", t); return urllib.parse.urljoin(S.url, m.group(1)) if m else S.url


def _fichiers(S, page, motif):
    t = _txt(S(page)); u = _base(S, t)
    return list(dict.fromkeys(urllib.parse.urljoin(u, h) for h in re.findall(r"""(?:href|src|data)=["']([^"']+)""", t) if re.search(motif, h)))


def _arret(e):   # refus : on arrête ce site
    return "anti-robot" in str(e) or isinstance(e, urllib.error.HTTPError) and e.code in (401, 403, 418, 429)


def _suivre(S, urls, lire, nom):
    """Lit une suite de pages ; trois échecs de suite ou un refus = arrêt de ce site."""
    out, rate = [], 0
    for u in urls:
        try:
            r = lire(u); rate = 0
            if r is None:
                break
            out += r
        except Exception as e:
            rate += 1; print(f"[tr] {nom} : {type(e).__name__} {str(e)[:100]}", flush=True)
            if _arret(e) or rate >= 3:
                print(f"[tr] {nom} : arrêt", flush=True); break
            time.sleep(10)
    return out


def _sans_tete(rows, groupe=None):
    """Tableau sans en-tête : la colonne des noms est celle où les formes juridiques sont les plus fréquentes."""
    rows = [[_net(c) for c in l] for l in rows if l]
    if len(rows) < 15:
        return []
    n = max(len(l) for l in rows); part = [sum(1 for l in rows if i < len(l) and l[i] and re.search(SOC, l[i])) / len(rows) for i in range(n)]
    k = part.index(max(part))
    if part[k] < 0.08:
        return []
    return [{"nom": l[k], "grp": groupe} for l in rows if k < len(l) and l[k] and re.search(r"[^\W\d_]{2}", l[k]) and len(l[k]) < 300]


def _page_tables(t, groupe=None):
    out = []
    for b in _tableaux(t):
        out += _lignes(b, groupe) or _sans_tete(b, groupe)
    return out


def _izmir(R):
    """Chambre de commerce d'Izmir : export Excel offert par la page de recherche, un groupe de métiers à la fois."""
    from playwright.sync_api import TimeoutError as T
    u = "https://eportal.izto.org.tr/web/Uye_Firmalar_Yeni.aspx"
    if not R.permis(u):
        return []
    p, n, g = R._chrome(); g.on("dialog", lambda d: d.dismiss()); out = []; rate = 0; k = 1; nb = 85
    try:
        while k < nb:
            try:
                g.goto(u, timeout=90000); g.wait_for_selector("#ASPxPanel1_btnUyeSorgu", timeout=60000); g.wait_for_timeout(2500)
                if _captcha(g.content()):
                    print("[tr] izmir : captcha, arrêt", flush=True); break
                nb = g.evaluate("document.querySelector('[id*=MeslekGrubuSecHtml]').options.length")
                lib = g.evaluate("(k)=>{const e=document.querySelector('[id*=MeslekGrubuSecHtml]');e.selectedIndex=k;e.dispatchEvent(new Event('change',{bubbles:true}));return e.options[k].text}", k); g.wait_for_timeout(1000)
                with g.expect_response(lambda r: r.request.method == "POST", timeout=180000):
                    g.locator("#ASPxPanel1_btnUyeSorgu").click(timeout=30000)
                g.wait_for_load_state("load", timeout=180000); g.wait_for_timeout(3000)
                with g.expect_download(timeout=240000) as d:
                    g.locator("#ASPxPanel1_btnExcel").click(timeout=30000)
                d.value.save_as("/tmp/izto.xlsx"); l = _classeur(R, open("/tmp/izto.xlsx", "rb").read(), lib); out += l; rate = 0; print(f"[tr] izmir groupe {k}/{nb - 1} : {len(l)}", flush=True)
            except Exception as e:
                rate += 1; print(f"[tr] izmir groupe {k} : {type(e).__name__} {str(e)[:120]}", flush=True)
                if rate == 1:
                    time.sleep(20); continue
                if rate >= 4:
                    break
            k += 1
    finally:
        n.close(); p.stop()
    return out


def _konya(R, S):
    u = "https://www.kto.org.tr/uyelerimiz.php"; t = _txt(S(u)); c = re.search(r"""(?s)<select[^>]*id=["']usKomiteSelect.*?</select>""", t).group(0)
    lire = lambda k: [{"nom": _net(f.get("unvan")), "st": f.get("durum"), "grp": _net(f.get("komite_adi") or f.get("meslek_grubu"))} for f in json.loads(S(f"{u}?ajax=ara&arama_tipi=komite&komite={k}")).get("firmalar") or []]
    return _suivre(S, [k for k in re.findall(r"""<option[^>]*value=["']([^"']*)""", c) if k], lire, "konya")


def _kocaeli(R, S):
    vus = set()
    def lire(p):
        l = _page_tables(_txt(S("https://koto.org.tr/uyelerimiz", {"ajax_members": "1", "page": str(p), "per_page": "100"}))); c = {(d["nom"], d.get("adr")) for d in l}
        if not l or c <= vus:
            return None
        vus.update(c); return l
    return _suivre(S, range(1, 2000), lire, "kocaeli")


def _malatya(R, S):
    vus = set()
    def lire(p):
        t = _txt(S(f"https://www.malatyatso.org.tr/uyelerimiz?sayfa={p}")); out = []
        for l in re.split(r"<tr\b", t)[1:]:
            c = {k: _net(v) for k, v in re.findall(r"""(?s)<td[^>]*data-etiket="([^"]+)"[^>]*>(.*?)</td>""", l)}
            k = (c.get("Ünvan"), c.get("Oda Sicil No"))
            if k[0] and k not in vus:
                vus.add(k)
                out.append({"nom": c["Ünvan"], "sicil": c.get("Oda Sicil No"), "grp": c.get("Meslek Komitesi"), "nacet": c.get("Faaliyet Konusu")})
        return out or None
    return _suivre(S, range(1, 1000), lire, "malatya")


def _yii(S, base, nom):   # Hatay, Gaziantep : le numéro de la fiche est dans son adresse
    vus = set()
    def lire(p):
        out = []
        for l in re.split(r'<div class="col-lg-12 blog-list-two-block"', _txt(S(f"{base}?sayfa={p}")))[1:]:
            i = re.search(r"-([0-9]+)[.]html", l); n = re.search(r'(?s)class="title">(.*?)</h', l); a = re.search(r"(?s)</div>\s*<p>(.*?)</p>", l)
            if i and n and i.group(1) not in vus:
                vus.add(i.group(1)); out.append({"nom": _net(n.group(1)), "fiche": i.group(1), "adr": _net(a.group(1)) if a else None})
        return out or None
    return _suivre(S, range(1, 2000), lire, nom)


def _detay(S, base, nom):   # Erzincan, Karabük
    vus = set()
    def lire(p):
        out = []
        for h, n, l in re.findall(r"""(?s)<h3><a href="([^"]*uye-detay/[^"]+)">(.*?)</a></h3>\s*<ul>(.*?)</ul>""", _txt(S(f"{base}?page={p}"))):
            i = re.search(r"([0-9]+)$", h); s = [_net(x) for x in re.findall(r"(?s)<strong>(.*?)</strong>", l)]
            if h not in vus:
                vus.add(h); out.append({"nom": _net(n), "sicil": i.group(1) if i else None, "grp": s[0] if s else None, "nace": s[1] if len(s) > 1 else None})
        return out or None
    return _suivre(S, range(1, 2000), lire, nom)


def _adiyaman(R, S):
    vus = set(); base = "https://adiyamantso.org.tr/firmalar"; t = _txt(S(base)); m = re.search(r"[?&;](sayfa|page|p|s|start)=2\b", t); print(f"[tr] adiyaman : paramètre de page {m and m.group(1)}", flush=True)
    if not m:
        return []
    def lire(p):
        out = []
        for l in _txt(S(f"{base}?{m.group(1)}={p}")).split('class="px_company-card"')[1:]:
            n = re.search(r"(?s)<h3>(.*?)</h3>", l); h = re.search(r"/firma/([^\"']+)", l); a = re.search(r"(?s)px_company-category\">(.*?)</div>", l)
            if n and h and h.group(1) not in vus:
                vus.add(h.group(1)); out.append({"nom": _net(n.group(1)), "nacet": _net(a.group(1)) if a else None})
        return out or None
    return _suivre(S, range(1, 2000), lire, "adiyaman")


def _ebso(R, S):   # chambre d'industrie de l'Égée : une page par groupe de métiers
    import html as H
    u = "https://www.ebso.org.tr/uyeler/meslek-grubu"; t = _txt(S(u)); c = re.search(r"""(?s)<select[^>]*id=["']mgSelect.*?</select>""", t).group(0)
    def lire(o):
        out = []
        for l in re.findall(r"<tr\b[^>]*data-unvan=[^>]*>", _txt(S(f"{u}?oid={o}"))):
            a = {k: _net(H.unescape(v)) for k, v in re.findall(r'data-([a-z]+)="([^"]*)"', l)}
            out.append({"nom": a.get("unvan"), "sicil": a.get("sicilno"), "ts": a.get("ticaretsicilno"), "grp": a.get("mgname"), "adr": a.get("adres"), "nace": a.get("nace"), "nacet": a.get("naceaciklama")})
        return out
    return _suivre(S, [o for o in re.findall(r"""<option value=["']([0-9A-F]+)""", c)], lire, "ebso")


def _export(S, base, nom):   # unions d'exportateurs : nom et adresse, jamais le téléphone
    vus = set()
    def lire(p):
        out = []
        for n, a in re.findall(r"""(?s)<div class="bold">(.*?)</div>\s*<div class="small text-muted">(.*?)</div>""", _txt(S(f"{base}?q=&p={p}&b=&c="))):
            n, a = _net(n), _net(a)
            if n and (n, a) not in vus:
                vus.add((n, a)); out.append({"nom": n, "adr": a})
        return out or None
    return _suivre(S, range(1, 2000), lire, nom)


def _groupes(S, page, motif, nom, suite=None):   # une page HTML par groupe de métiers
    import html as H
    t = _txt(S(page)); u = _base(S, t); L = list(dict.fromkeys(urllib.parse.urljoin(u, H.unescape(h)) for h in re.findall(r"""href=["']([^"']+)""", t) if re.search(motif, urllib.parse.unquote(H.unescape(h))))); print(f"[tr] {nom} : {len(L)} groupes", flush=True)
    L = [page] + [v for v in L if urllib.parse.unquote(v).split("://")[1] != urllib.parse.unquote(page).split("://")[1]] if suite is None else L   # la page de départ peut elle-même être un groupe
    def lire(v):
        out = []; vus = set()
        for p in range(1, 400):
            q = _txt(S(v if p == 1 else f"{v}?{suite}={p}")); l = _page_tables(q, _grp(v)); c = {d["nom"] for d in l}
            if not l or c <= vus:
                break
            vus |= c; out += l
            if not suite:
                break
        return out
    return _suivre(S, L, lire, nom)


def _listes(R, S, page, motif, nom):   # fichiers Excel ou PDF, un par groupe de métiers
    L = [page] if re.search(r"(?i)[.](xlsx?|pdf)$", page) else _fichiers(S, page, motif); print(f"[tr] {nom} : {len(L)} fichiers", flush=True)
    return _suivre(S, L, lambda v: (_pdf if re.search(r"(?i)[.]pdf$", v) else lambda b, g: _classeur(R, b, g))(S(v), _grp(v)), nom)


IL = "ADANA ADIYAMAN AFYONKARAHİSAR AĞRI AKSARAY AMASYA ANKARA ANTALYA ARDAHAN ARTVİN AYDIN BALIKESİR BARTIN BATMAN BAYBURT BİLECİK BİNGÖL BİTLİS BOLU BURDUR BURSA ÇANAKKALE ÇANKIRI ÇORUM DENİZLİ DİYARBAKIR DÜZCE EDİRNE ELAZIĞ ERZİNCAN ERZURUM ESKİŞEHİR GAZİANTEP GİRESUN GÜMÜŞHANE HAKKARİ HATAY IĞDIR ISPARTA İSTANBUL İZMİR KAHRAMANMARAŞ KARABÜK KARAMAN KARS KASTAMONU KAYSERİ KIRIKKALE KIRKLARELİ KIRŞEHİR KİLİS KOCAELİ KONYA KÜTAHYA MALATYA MANİSA MARDİN MERSİN MUĞLA MUŞ NEVŞEHİR NİĞDE ORDU OSMANİYE RİZE SAKARYA SAMSUN SİİRT SİNOP SİVAS ŞANLIURFA ŞIRNAK TEKİRDAĞ TOKAT TRABZON TUNCELİ UŞAK VAN YALOVA YOZGAT ZONGULDAK".split()


def _lieu(a):
    a = (a or "").replace("i", "İ").replace("ı", "I").upper(); v = [(m.start(), i) for i in IL for m in re.finditer(rf"(?<!\w){i}(?!\w)", a[-45:])]
    return max(v)[1].replace("İ", "i").replace("I", "ı").capitalize() if v else None


def _sites(R):
    """code, nom de la chambre, ville, « actif » si la liste ne donne que des membres en activité, lecture."""
    s = lambda f: (lambda: f(_session(R)))
    return [
        ("izmir-to", "İzmir Ticaret Odası", "İzmir", None, lambda: _izmir(R)),
        ("ebso", "Ege Bölgesi Sanayi Odası", "İzmir", None, s(lambda S: _ebso(R, S))),
        ("konya-to", "Konya Ticaret Odası", "Konya", None, s(lambda S: _konya(R, S))),
        ("kocaeli-to", "Kocaeli Ticaret Odası", "Kocaeli", None, s(lambda S: _kocaeli(R, S))),
        ("malatya", "Malatya Ticaret ve Sanayi Odası", "Malatya", None, s(lambda S: _malatya(R, S))),
        ("hatay", "Hatay Ticaret ve Sanayi Odası", "Hatay", None, s(lambda S: _yii(S, "https://www.hataytso.org.tr/tr/uye-firmalar.html", "hatay"))),
        ("gaziantep-so", "Gaziantep Sanayi Odası", "Gaziantep", None, s(lambda S: _yii(S, "https://gso.org.tr/tr/uye-firmalar.html", "gaziantep"))),
        ("erzincan", "Erzincan Ticaret ve Sanayi Odası", "Erzincan", None, s(lambda S: _detay(S, "https://erzincantso.org.tr/uye-firmalar", "erzincan"))),
        ("karabuk", "Karabük Ticaret ve Sanayi Odası", "Karabük", None, s(lambda S: _detay(S, "https://www.karabuktso.org.tr/uye-firmalar", "karabuk"))),
        ("adiyaman", "Adıyaman Ticaret ve Sanayi Odası", "Adıyaman", None, s(lambda S: _adiyaman(R, S))),
        ("diyarbakir", "Diyarbakır Ticaret ve Sanayi Odası", "Diyarbakır", None, s(lambda S: _listes(R, S, "https://dtso.org.tr/up_files/pdf/liste-web.pdf", "", "diyarbakir"))),
        ("kirsehir", "Kırşehir Ticaret ve Sanayi Odası", "Kırşehir", None, s(lambda S: _page_tables(_txt(S("https://kirsehirtso.org.tr/uyelerimiz-2/"))))),
        ("sinop", "Sinop Ticaret ve Sanayi Odası", "Sinop", "actif", s(lambda S: _listes(R, S, "https://www.sinoptso.org.tr/uyelistesi/", r"(?i)faal[^/]*[.]xlsx", "sinop"))),
        ("bodrum", "Bodrum Ticaret Odası", "Muğla", None, s(lambda S: _listes(R, S, "https://www.bodto.org.tr/uyelerimiz/uyeler", r"(?i)nolu[.]xlsx", "bodrum"))),
        ("fethiye", "Fethiye Ticaret ve Sanayi Odası", "Muğla", None, s(lambda S: _listes(R, S, "https://www.ftso.org.tr/bilgi-bankasi/odaya-kayitli-uyelerimiz", r"(?i)grubu[^/]*[.]xlsx", "fethiye"))),
        ("sanliurfa", "Şanlıurfa Ticaret ve Sanayi Odası", "Şanlıurfa", None, s(lambda S: _listes(R, S, "https://www.sutso.org.tr/online-islemler/uye-firma-sorgulama", r"(?i)komiteler/.*[.]xlsx", "sanliurfa"))),
        ("tekirdag", "Tekirdağ Ticaret ve Sanayi Odası", "Tekirdağ", None, s(lambda S: _listes(R, S, "https://www.tekirdagtso.org.tr/Sayfalar/Detay/ccb79061-393a-4edd-92b4-e222ee11a2ac", r"(?i)Meslek-Komitesi[^/]*[.]xlsx", "tekirdag"))),
        ("iskenderun", "İskenderun Ticaret ve Sanayi Odası", "Hatay", None, s(lambda S: _listes(R, S, "https://www.iskenderuntso.org.tr/tr/uye-listesi", r"(?i)uye[-_]listesi[^/]*[.]pdf", "iskenderun"))),
        ("kastamonu", "Kastamonu Ticaret ve Sanayi Odası", "Kastamonu", None, s(lambda S: _listes(R, S, "https://www.kastamonutso.org.tr/uye-listesi/", r"(?i)FAAL[^/]*[.]pdf", "kastamonu"))),
        ("aksehir", "Akşehir Ticaret ve Sanayi Odası", "Konya", None, s(lambda S: _listes(R, S, "https://www.aksehirtso.org.tr/sayfa-358-uyelerimiz.html", r"(?i)meslek.{1,3}grubu[^/]*[.]xlsx", "aksehir"))),
        ("cayeli", "Çayeli Ticaret ve Sanayi Odası", "Rize", None, s(lambda S: _listes(R, S, "https://www.cayelitso.org.tr/sayfa/meslek-gruplarina-gore-uyelerimiz", r"(?i)^(?!.*(lobi|beyanname|nace)).*[.]xlsx?$", "cayeli"))),
        ("torbali", "Torbalı Ticaret Odası", "İzmir", "actif", s(lambda S: _listes(R, S, "https://torbalito.org.tr/sayfa/uye-firmalarimiz", r"(?i)faal[^/]*[.]xlsx", "torbali"))),
        ("bartin", "Bartın Ticaret ve Sanayi Odası", "Bartın", None, s(lambda S: _groupes(S, "https://bartintso.org.tr/uyelerimiz", r"bartintso.org.tr/uyelerimiz/[0-9]+-meslek-grubu$", "bartin"))),
        ("van", "Van Ticaret ve Sanayi Odası", "Van", None, s(lambda S: _groupes(S, "https://www.vantso.org.tr/guncel-uye-listesi", r"guncel-uye-listesi/[0-9][^?]*$", "van", "p"))),
        ("corlu", "Çorlu Ticaret ve Sanayi Odası", "Tekirdağ", None, s(lambda S: _groupes(S, "https://www.corlutso.org.tr/content-1426-2_meslek_grubu_uyeleri.html", r"(?i)meslek_grubu_uyeleri", "corlu"))),
        ("bilecik", "Bilecik Ticaret ve Sanayi Odası", "Bilecik", None, s(lambda S: _groupes(S, "https://bileciktso.org.tr/1MeslekGrubu%C3%9CyeFirmalar/tabid/21872/Default.aspx", r"(?i)grubu.{0,8}yefirmalar", "bilecik"))),
        ("tire", "Tire Ticaret Odası", "İzmir", None, s(lambda S: _groupes(S, "https://tireto.org.tr/uye-islemleri/meslek-gruplari/1-meslek-grubu-uye-listesi/", r"[0-9]+-meslek-grubu-uye-listesi", "tire"))),
        ("yalvac", "Yalvaç Ticaret ve Sanayi Odası", "Isparta", None, s(lambda S: _page_tables(_txt(S("https://yalvactso.org.tr/uye-bilgi-sorgulama"))))),
        ("simav", "Simav Ticaret ve Sanayi Odası", "Kütahya", None, s(lambda S: _page_tables(_txt(S("https://www.simavtso.org.tr/Anasayfa/uyelistesi/logo"))))),
        ("boyabat", "Boyabat Ticaret ve Sanayi Odası", "Sinop", None, s(lambda S: _page_tables(_txt(S("https://www.boyabattso.org.tr/sayfa/uye-listesi.html"))))),
        ("uib", "Uludağ İhracatçı Birlikleri", None, None, s(lambda S: _export(S, "https://uib.org.tr/tr/members", "uib"))),
    ]


def _forme_j(n):
    if not re.search(SOC, n):
        return None
    u = n.replace("i", "İ").replace("ı", "I").upper()
    for f, m in (("Limited Şirketi", r"L[İI]M[İI]TED|\bLTD"), ("Anonim Şirketi", r"ANON[İI]M|\bA\.? ?[ŞS]\b"), ("Kooperatif", r"KOOP"), ("Kollektif Şirket", r"KOLLEKT"), ("Komandit Şirket", r"KOMAND")):
        if re.search(m, u):
            return f
    return None


def assembler(R, lus):
    import hashlib
    L, cles, ids = [], set(), set()
    for (code, chambre, ville, statut), rows in lus:
        n0 = len(L)
        for d in rows:
            n = d.get("nom")
            if not n:
                continue
            soc = bool(re.search(SOC, n)); k = _cle(n); s = re.sub(r"[.]0$", "", d.get("sicil") or "") or None
            if not k:
                continue
            i = f"{code}-{s}" if s else f"{code}-f{d['fiche']}" if d.get("fiche") else f"{code}-{hashlib.sha1((k + '|' + _cle(d.get('adr') or '')).encode()).hexdigest()[:12]}"
            c = k if soc else f"{'export' if code in ('uib', 'oib') else code}|{k}"   # une société : une ligne ; un commerçant : son nom ne se compare que dans sa chambre
            if i in ids or c in cles:
                continue
            ids.add(i); cles.add(c); b = (d.get("st") or "").replace("i", "İ").upper()
            st = "radie" if re.search("S[İI]L[İI]N|TERK[İI]N|KAPA[LN]|[İI]PTAL", b) else "actif" if re.search("FAAL|AKT[İI]F", b) else statut or "autre"
            L.append({"id": f"tr:{i}", "pays": "tr", "numero": i, "nom": n, "forme_brute": _forme_j(n), "statut": st, "date_debut": None, "date_fin": None, "code_postal": None, "ville": ville or _lieu(d.get("adr")),
                      "activite_brute": d.get("nacet") or d.get("nace") or d.get("grp"), "source": f"{chambre}, liste publique des membres", "licence": "licence non précisée", "individuelle": not soc,
                      "x_registre": chambre, "x_oda_sicil": s, "x_ticaret_sicil": re.sub(r"[.]0$", "", d.get("ts") or "") or None, "x_nace": d.get("nace"), "x_meslek_grubu": d.get("grp"), "x_adresse": d.get("adr") if soc else None, "x_ilce": d.get("ilce"), "x_statut_brut": d.get("st")})
        print(f"[tr] {code} : {len(rows)} lignes lues, {len(L) - n0} gardées", flush=True)
    return R.pd.DataFrame(L)


def _tout(R, codes=None):
    import subprocess, sys
    from concurrent.futures import ThreadPoolExecutor
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl", "xlrd", "pdfplumber", "playwright"], check=False)
    def un(x):
        t0 = time.time()
        try:
            l = x[4]()
        except Exception as e:
            print(f"[tr] {x[0]} : {type(e).__name__} {str(e)[:150]}", flush=True); l = []
        print(f"[tr] {x[0]} : {len(l)} lignes en {int(time.time() - t0)} s", flush=True); return x[:4], l
    V = [x for x in _sites(R) if not codes or x[0] in codes]
    with ThreadPoolExecutor(len(V)) as p:
        return list(p.map(un, V))


def _lei(R, d):
    """LEI et numéro du registre du commerce (GLEIF, CC0) reliés par le nom ; les entités GLEIF absentes des listes sont ajoutées."""
    R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = R.pd.read_parquet("/tmp/lei.parquet")
    g = g[g["Entity.LegalAddress.Country"].eq("TR") & g["Entity.LegalName"].notna()].copy(); g["cle"] = g["Entity.LegalName"].map(_cle); u = g[g["cle"].ne("")].drop_duplicates("cle", keep=False).set_index("cle")
    k = d["nom"].map(_cle).where(~d["individuelle"]); bon = k.notna() & ~k.duplicated(keep=False); d = d.copy()
    d["lei"] = k.map(u["LEI"]).where(bon); d["numero_registre"] = k.map(u["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"]).where(bon); n = g[~g["LEI"].isin(set(d["lei"].dropna()))]
    a = R.pd.DataFrame({"id": "tr:" + n["LEI"], "pays": "tr", "numero": n["LEI"], "nom": n["Entity.LegalName"], "forme_brute": n["Entity.LegalName"].map(_forme_j), "statut": n["Entity.EntityStatus"].map({"ACTIVE": "actif", "INACTIVE": "radie"}).fillna("autre"),
                        "code_postal": n["Entity.LegalAddress.PostalCode"], "ville": n["Entity.LegalAddress.City"], "source": "GLEIF, Golden Copy (identifiants LEI)", "licence": "CC0 1.0", "individuelle": False, "lei": n["LEI"], "numero_registre": n["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"]})
    print(f"[tr] GLEIF : {len(g)} entités, {int(d['lei'].notna().sum())} reliées par le nom, {len(a)} ajoutées", flush=True)
    return R.pd.concat([d, a], ignore_index=True)


def sonde(R):   # İTO (Istanbul) : mesure. Lecture privée acceptée par Louis le 31.12.2026 (carte « cinq listes »), pour ce seul site
    P = R.Poli(pause=2, accord=("bilgibankasi.ito.org.tr",)); b0 = "https://bilgibankasi.ito.org.tr"
    def v(u, **k):
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"[ito] {u} : {c} {e.get('Content-Type')} {len(b)} o", flush=True); return t
    try:
        r = v(b0 + "/robots.txt"); print(r[:600], flush=True)
        t = v(b0 + "/tr/bilgi-bankasi/firma-bilgileri"); print(t[:3500], flush=True); print("captcha :", _captcha(t), flush=True)
        for s in list(dict.fromkeys(re.findall(r"""<script[^>]*src=["']([^"']+)""", t)))[:8]:
            u = urllib.parse.urljoin(b0 + "/", s)
            if urllib.parse.urlsplit(u).netloc != "bilgibankasi.ito.org.tr":
                print("[ito] autre site, non lu :", u, flush=True); continue
            x = v(u); print("  captcha", _captcha(x)[:6], flush=True); print("  adresses", list(dict.fromkeys(re.findall(r"""["'`]([^"'`\s]*(?:/api/|firma|uye|sicil|search|sorgu)[^"'`\s]{0,120})["'`]""", x, re.I)))[:80], flush=True)
    except R.Refus as e:
        print("[ito] refus :", e, flush=True)


def recolte(R):
    lus = _tout(R); vides = [x[0] for x, l in lus if not l]; d = _lei(R, assembler(R, lus))
    d = R.avec_ancienne("tr", d)   # titulaires de contrats, et chambres muettes ce jour-là
    R.ecrire("tr", d, {"source": "Chambres de commerce et d'industrie et unions d'exportateurs de Turquie, listes publiques de membres", "licence": "licence non précisée", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": f"{len(lus) - len(vides)} listes publiques de chambres et d'unions, pas le registre MERSIS (captcha ou compte) ; sans réponse : {', '.join(vides) or 'aucune'}"})

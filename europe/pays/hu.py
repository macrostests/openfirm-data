"""Hongrie : registres communaux des commerces (govcenter.hu), organismes bénéficiaires du 1 % (NAV), bénéficiaires d'aides européennes (atlatszo). Partiel."""
import hashlib, html as H, io, json, os, re, time, urllib.error, urllib.parse, urllib.request

MORTS = set()
BLOQUE = {}


def permis(R, u, regles={}):
    """Comme R.permis, mais lit aussi un robots.txt qui commence par une marque d'ordre des octets (sinon sa première règle est perdue)."""
    import urllib.robotparser
    if not R.permis(u):
        return False
    q = urllib.parse.urlsplit(u); b = f"{q.scheme}://{q.netloc}"
    if b not in regles:
        r = urllib.robotparser.RobotFileParser()
        try:
            time.sleep(1)
            with urllib.request.urlopen(urllib.request.Request(b + "/robots.txt", headers=R.UA), timeout=60) as x:
                t = "" if "html" in (x.headers.get("Content-Type") or "") else x.read(200000).decode("utf-8-sig", "replace")
        except urllib.error.HTTPError as e:
            t = "" if 400 <= e.code < 500 else "User-agent: *\nDisallow: /"
        except Exception:
            t = "User-agent: *\nDisallow: /"
        r.parse(t.splitlines()); r.modified(); regles[b] = r; print(f"[robots] {b} {t[:200]!r}", flush=True)
        BLOQUE[b] = [l for l in re.findall(r"(?im)^\s*disallow:\s*(/?\*.*|/\*.*)$", t)]
    if any(l.strip() in ("/*", "*") for l in BLOQUE.get(b, [])):   # « /* » = tout le site (forme que robotparser ne comprend pas)
        return False
    return regles[b].can_fetch(R.UA["User-Agent"], u)


def voir(R, u, n=3000000, pause=1.5, tete=False):
    hote = urllib.parse.urlsplit(u).netloc
    if hote in MORTS:
        return None, {}
    time.sleep(pause)
    if not permis(R, u):
        print(f"[hu] {u[:140]} : robots.txt interdit ou illisible", flush=True); return None, {}
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
            b = r.read(n); h = dict(r.headers); print(f"[hu] {r.status} {len(b)} {h.get('Content-Type')} cl={h.get('Content-Length')} {r.geturl()[:150]}", flush=True); return b, h
    except urllib.error.HTTPError as e:
        print(f"[hu] {u[:140]} : HTTP {e.code}", flush=True)
        if e.code in (403, 429):
            MORTS.add(hote)
    except Exception as e:
        print(f"[hu] {u[:140]} : {type(e).__name__} {str(e)[:100]}", flush=True)
    return None, {}


def txt(c):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def liens(x, rx, k=40):
    return sorted(set((H.unescape(a)[:170], txt(t)[:60]) for a, t in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search(rx, a + " " + txt(t), re.I)))[:k]


def voirc(R, u, n=6000000):
    """Page d'un serveur dont la chaîne de certificats est incomplète (certificat vérifié avec l'intermédiaire publié par l'autorité)."""
    hote = urllib.parse.urlsplit(u).hostname
    if hote in MORTS:
        return None, {}
    time.sleep(1.5)
    try:
        if not R.permis_chaine(u):
            print(f"[hu] {u[:120]} : robots.txt interdit ou illisible", flush=True); return None, {}
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=90, context=R.contexte_chaine(hote)) as r:
            b = r.read(n); print(f"[hu] {r.status} {len(b)} {r.headers.get('Content-Type')} {r.geturl()[:150]}", flush=True); return b, dict(r.headers)
    except urllib.error.HTTPError as e:
        print(f"[hu] {u[:140]} : HTTP {e.code}", flush=True)
        if e.code in (403, 429):
            MORTS.add(hote)
    except Exception as e:
        print(f"[hu] {u[:140]} : {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, {}


def cellules(l):
    return [txt(c) for c in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", l)]


def forme(v):
    return re.sub(r"[^\W\d_]", "x", re.sub(r"\d", "9", str(v)))[:45]


def sonde(R):
    import io
    G = "https://www.govcenter.hu/uzlet/Public/Uzleteklista.aspx?onk_id="
    b, h = voir(R, G + "33"); x = b.decode("utf-8", "replace"); t = re.findall(r"(?s)<table.*?</table>", x)[1]; L = re.findall(r"(?s)<tr.*?</tr>", t)
    print("   entêtes", cellules(L[0]), cellules(L[1]), flush=True); [print("   ", [forme(c) for c in cellules(l)], flush=True) for l in L[2:7]]
    print("   listes", re.findall(r'(?s)<select[^>]*(?:aktiv|darab)[^>]*>.*?</select>', x), re.findall(r"<input[^>]*(?:submit|button)[^>]*>", x)[:4], flush=True); print("   haut", [forme(v) if 0 else v for v in re.findall(r"(?i)[^<>]{0,60}(?:tal.lat|els. 200|darab)[^<>]{0,60}", x)][:6], flush=True)
    c = {k: H.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)"[^>]*value="([^"]*)"', x)}
    n = lambda s_: next(iter(re.findall(r'<(?:select|input)[^>]*name="([^"]*' + s_ + r')"', x)), None)
    o = re.search(r'(?s)<select[^>]*szurdarabDDL.*?</select>', x); v = re.findall(r'value="([^"]*)"[^>]*>([^<]*)', o.group(0)) if o else []; print("   options", v, flush=True)
    d = {**c, n("szurnevText"): "", n("szurcimText"): "", n("szuruzemeltetoText"): "", n("szuraktivDDL"): (re.findall(r'(?s)<select[^>]*szuraktivDDL.*?value="([^"]*)"', x) or [""])[0], n("szurtermekDDL"): (re.findall(r'(?s)<select[^>]*szurtermekDDL.*?value="([^"]*)"', x) or [""])[0], n("SzuresBtn"): (re.findall(r'<input[^>]*SzuresBtn[^>]*value="([^"]*)"', x) or [""])[0]}
    for val, lib in v[:3]:
        try:
            time.sleep(2); y = urllib.request.urlopen(urllib.request.Request(G + "33", data=urllib.parse.urlencode({**d, n("szurdarabDDL"): val}).encode(), headers=R.UA), timeout=120).read().decode("utf-8", "replace")
            q = re.findall(r"(?s)<table.*?</table>", y); print("   envoi", lib, len(y), [len(re.findall("<tr", z)) for z in q], flush=True)
        except Exception as e:
            print("   envoi", lib, type(e).__name__, str(e)[:100], flush=True)
    r = {}
    for i in list(range(3, 33)) + [40, 60, 80, 150, 200, 250, 300, 350, 400, 450, 550, 600, 700, 800, 900, 1100, 1500, 2000, 3000, 3100]:
        try:
            time.sleep(1); y = urllib.request.urlopen(urllib.request.Request(G + str(i), headers=R.UA), timeout=60).read().decode("utf-8", "replace"); r[i] = len(re.findall("<tr", y)) - 8
        except Exception as e:
            r[i] = type(e).__name__ + str(getattr(e, "code", ""))
    print("   lignes par onk_id", r, flush=True)
    N = "https://nav.gov.hu/pfile/file?path=/ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/"
    b, h = voir(R, N + "egyszaz_kiut_2026/Szja_1-os_felajanlasban_reszesult_regisztralt_civil_kedvezmenyezettek_2026.xlsx", 30000000)
    if b:
        d = R.pd.read_excel(io.BytesIO(b), header=None, dtype=str); print("   civil", d.shape, [[str(v)[:60] for v in l] for l in d.head(4).values.tolist()][:3], [forme(v) for v in d.iloc[len(d) // 2]], flush=True)
    for f in ("eu-kereso/eu.csv", "CartoDB/EU_2007_2013_tamogatas.csv"):
        b, h = voir(R, "https://raw.githubusercontent.com/atlatszo/data/master/" + f, 60000000)
        if b:
            l = b.decode("utf-8", "replace").splitlines(); print("   ", f, len(l), l[0][:500], "|", [forme(v) for v in re.split("[,;\t]", l[5])][:25], flush=True)
    for u in ("https://nav.gov.hu/adatbazisok/jovedekei_engedelyesek_1417768231425", "https://nav.gov.hu/adatbazisok/bejelentkezesi_kotelezettseget_elmulaszto_adozok", "https://nav.gov.hu/adatbazisok/adoslista/archiv_listak"):
        b, h = voir(R, u); x = (b or b"").decode("utf-8", "replace"); print("   scripts", [v for v in re.findall(r"""["'](https?://[^"' ]+|/[a-z][^"' ]{5,120})["']""", x) if re.search("(?i)adatb|csv|zip|xls|leker|kozzetetel|jovedek", v) and not v.startswith("/adatbazisok")][:20], len(re.findall("<table", x)), flush=True)
    b, h = voir(R, "https://www.enhat.mekh.hu/s/Nagyvallalati_regisztraciok_2021_20220215.xlsx", 9000000)
    if b:
        d = R.pd.read_excel(io.BytesIO(b), header=None, dtype=str); print("   mekh", d.shape, [[str(v)[:40] for v in l] for l in d.head(2).values.tolist()], flush=True)


G = "https://www.govcenter.hu/uzlet/Public/Uzleteklista.aspx?onk_id="
NAV = "https://nav.gov.hu"
GFO = {"113": "Kft.", "114": "Zrt./Nyrt.", "116": "Kkt.", "117": "Bt.", "121": "Szövetkezet", "124": "Szövetkezet", "141": "Európai részvénytársaság", "226": "Külföldi vállalkozás fióktelepe", "231": "Egyéni vállalkozó", "228": "Egyéni cég"}
RX = [("Kft.", r"\bkft\b|korl.tolt felel"), ("Bt.", r"\bbt\b|bet.ti t.rs"), ("Zrt./Nyrt.", r"\b(?:zrt|nyrt|rt)\b|r.szv.nyt.rs"), ("Kkt.", r"\bkkt\b|k.zkereseti"), ("Szövetkezet", r"sz.vetkezet|\bszov\b"), ("Alapítvány", r"alap.tv.ny"), ("Egyesület", r"egyes.let|\begylet|sz.vets.g|t.rsas.g|\bklub\b|\bk.r\b"),
      ("Egyéni cég", r"\be[.]? ?c[.]|egy.ni c.g"), ("Egyéni vállalkozó", r"\be[.]? ?v[.]?(?:$|[ ,)])|egy.ni v.llalkoz|v.llalkoz.$|.stermel")]


PUBLIC = re.compile(r"(?i).nkorm.nyzat|iskola|hivatal|int.zm.ny|.voda|egyh.z|pl.b.ni|k.rh.z|m.zeum|k.zpont|egyetem|kamara|k.nyvt.r|gimn.zium|koll.gium|t.rsash.z|minisz|m.vel.d|bizotts.g|gondoz|b.lcs.de|sz.vets.g")
S1 = "Registres communaux des commerces (210/2009. Korm. rendelet), govcenter.hu"
S2 = "NAV, civils bénéficiaires du 1 % de l'impôt"
S3 = "Bénéficiaires d'aides européennes 2004-2013, atlatszo.hu"


def cle_nom(n):
    """Nom ramené à une forme commune (« Korlátolt Felelősségű Társaság » = « Kft. »), sans accents ni ponctuation."""
    import unicodedata
    n = "".join(c for c in unicodedata.normalize("NFD", str(n).upper()) if not unicodedata.combining(c))
    for a, b in ((r"KORLATOLT FELEL\w+ TARSASAG", " KFT "), (r"(?:ZARTKOR\w+|NYILVANOSAN) MUKOD\w+ RESZVENYTARSASAG|RESZVENYTARSASAG|\b(?:ZRT|NYRT)\b", " RT "), (r"BETETI TARSASAG", " BT "), (r"KOZKERESETI TARSASAG", " KKT ")):
        n = re.sub(a, b, n)
    return re.sub(r"[^0-9A-Z]", "", n)


def finir(R, d):
    """Réunit les doublons entre sources (numéro de registre, puis nom et code postal), rattache les identifiants LEI, corrige les organismes publics."""
    pd = R.pd; d = d.reset_index(drop=True); d["_k"] = d["nom"].map(cle_nom); ind = d["individuelle"].fillna(False).astype(bool)
    m = ind & d["nom"].fillna("").str.contains(PUBLIC) & ~d["nom"].fillna("").str.contains(r"(?i)\be[.]? ?v[.]?$|egy.ni"); d.loc[m, "individuelle"] = False; d.loc[m & d["forme_brute"].eq("Egyéni vállalkozó"), "forme_brute"] = None; ind &= ~m; print("[hu] organismes remis en non individuels", int(m.sum()), flush=True)
    R.r2().download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); g = pd.read_parquet("/tmp/lei.parquet"); g = g[g["Entity.LegalAddress.Country"] == "HU"]
    cj = lambda s: s.fillna("").astype(str).str.replace(r"\D", "", regex=True).where(lambda v: v.str.len() == 10)
    gc = cj(g["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"]); lei_cj = dict(zip(gc[gc.notna()], g.loc[gc.notna(), "LEI"])); cj_lei = {v: k for k, v in lei_cj.items()}
    lei = d["lei"].copy() if "lei" in d else pd.Series(None, index=d.index, dtype=object); reg = cj(d["numero_registre"]) if "numero_registre" in d else pd.Series(None, index=d.index, dtype=object)
    reg = reg.fillna(cj(d["numero"])).fillna(lei.map(cj_lei)); d["lei"] = lei.fillna(reg.map(lei_cj)); print("[hu] GLEIF", len(g), "avec numéro de registre", len(lei_cj), "; lignes avec registre", int(reg.notna().sum()), "avec LEI", int(d["lei"].notna().sum()), flush=True)
    rang = d["source"].map({S1: 0, S2: 1}).fillna(2).where(d["source"] != S3, 3) + (~d["numero"].astype(str).str.fullmatch(r"\d{8}")) * 0.5
    n0 = len(d); d["_r"] = rang; d["_reg"] = reg; d = d.sort_values("_r", kind="stable"); garde = pd.Series(True, index=d.index); vers = {}
    def reunir(cle):   # la première ligne (meilleure source) reste ; les autres lui donnent leurs valeurs manquantes
        v = d[garde & cle.reindex(d.index).notna()]; k = cle.reindex(v.index); p = v.index.to_series().groupby(k).transform("first"); x = p[p != p.index]
        for c in ("lei", "numero_registre", "code_postal", "ville", "activite_brute", "date_debut", "date_fin", "_reg"):
            if c in d:
                y = d.loc[x.index, c]; y = y[y.notna()]; z = pd.Series(y.values, index=x[y.index].values); z = z[~z.index.duplicated()]; z = z[d.loc[z.index, c].isna().values]; d.loc[z.index, c] = z
        garde[x.index] = False; return len(x)
    ni = ~d["individuelle"].fillna(False).astype(bool) & d["_k"].str.len().gt(4) & d["forme_brute"].notna()
    a = reunir(d["_reg"]); b = reunir((d["_k"] + "|" + d["code_postal"].astype(object)).where(ni & d["code_postal"].notna()))
    c = 0; uni = d[garde & ni].groupby("_k").size(); ok = set(uni[uni == 2].index); faible = d["_r"] >= 2   # nom identique, deux lignes seulement, dont une sans numéro ou venue d'une autre source
    k2 = d["_k"].where(garde & ni & d["_k"].isin(ok)); f2 = faible.groupby(k2).transform("any"); reg2 = d["_reg"].groupby(k2).transform("nunique"); c = reunir(k2.where(f2.eq(True) & reg2.le(1)))
    d = d[garde]; print(f"[hu] doublons réunis : {a} par registre, {b} par nom et code postal, {c} par nom ; {n0} -> {len(d)}", flush=True)
    print("[hu] sources", d["source"].value_counts().to_dict(), "; formes de numéro", d["numero"].astype(str).str.replace(r"[0-9a-f]", "9", regex=True).str[:12].value_counts().head(8).to_dict(), flush=True)
    return d.drop(columns=[c for c in ("_k", "_r", "_reg") if c in d])


def forme_nom(n):
    return next((f for f, r in RX if re.search(r, str(n), re.I)), None)


def adoszam(v):
    """Racine de huit chiffres d'un numéro fiscal, si sa clé de contrôle est juste."""
    v = re.sub(r"\D", "", v)[:8]
    return v if len(v) == 8 and v != "00000000" and (10 - sum(int(a) * b for a, b in zip(v, (9, 7, 3, 1, 9, 7, 3))) % 10) % 10 == int(v[7]) else None


def lieu(a):
    m = re.match(r"\s*(?:H-?)?(\d{4})[ ,.]+(.*)", a or "")
    if not m:
        return None, None, None
    r = m.group(2).strip(); v = re.match(r"([^\W\d_][^\s,\d]*(?: [IVX]+[.]? ?ker[^ ,]*)?)[ ,]*(.*)", r)
    return m.group(1), (v.group(1).strip(" ,.").title() if v else None), (v.group(2) if v else None) or None


def boutiques(R):
    L, vides, communes = [], 0, 0
    for i in range(1, 3300):
        time.sleep(1)
        try:
            x = urllib.request.urlopen(urllib.request.Request(G + str(i), headers=R.UA), timeout=120).read().decode("utf-8", "replace")
        except urllib.error.HTTPError as e:
            if e.code in (403, 429):
                raise RuntimeError(f"govcenter répond {e.code}, arrêt")
            print(f"[hu] onk_id {i} : HTTP {e.code}", flush=True); vides += 1; continue
        except Exception as e:
            print(f"[hu] onk_id {i} : {type(e).__name__}", flush=True); vides += 1; continue
        t = re.findall(r"(?s)<table.*?</table>", x)
        if len(t) < 2:
            vides += 1
            if vides >= 500:
                break
            continue
        vides = 0; communes += 1
        if len(re.findall("<tr", t[1])) >= 200:   # « Első 200 találat mutatása » : Nem
            d = {k: H.unescape(v) for k, v in re.findall(r'<input type="hidden" name="([^"]+)"[^>]*value="([^"]*)"', x)}
            d.update({"szurnevText": "", "szurcimText": "", "szuruzemeltetoText": "", "szuraktivDDL": "Mind", "szurdarabDDL": "False", "SzuresBtn": "Szűrés", "szurtermekDDL": H.unescape((re.findall(r'(?s)<select[^>]*szurtermekDDL.*?value="([^"]*)"', x) or [""])[0])})
            time.sleep(1.5)
            try:
                y = urllib.request.urlopen(urllib.request.Request(G + str(i), data=urllib.parse.urlencode(d).encode(), headers=R.UA), timeout=300).read().decode("utf-8", "replace"); u = re.findall(r"(?s)<table.*?</table>", y); t = u if len(u) > 1 else t
            except Exception as e:
                print(f"[hu] onk_id {i} : liste entière non lue ({type(e).__name__} {getattr(e, 'code', '')}), 200 premières gardées", flush=True)
        tr = re.findall(r"(?s)<tr.*?</tr>", t[1])
        if communes == 1:
            print("   sous-entêtes", [cellules(l) for l in tr[1:3]], flush=True)
        L += [c[:30] for c in map(cellules, tr[3:]) if len(c) >= 22 and c[2].strip(" -.")]
        if communes % 10 == 0:
            print(f"[hu] {communes} communes, onk_id {i}, {len(L)} commerces", flush=True)
    print(f"[hu] {communes} communes, {len(L)} commerces", flush=True)
    return L


INFOS = {"source": f"{S1} ; {S2} ; {S3} ; TED et GLEIF", "licence": "licence non précisée (sources officielles) ; AGPL-3.0 (aides européennes) ; CC0 (GLEIF)", "partiel": True,
         "note": "listes officielles partielles : commerces de 136 communes environ, associations et fondations, bénéficiaires d'aides, marchés publics ; le registre (e-cegjegyzek.hu) est sous captcha"}


def recolte(R):
    pd = R.pd; lignes = []; st = R.r2_json("hu/stats.json") or {}
    if st.get("lu_le") == time.strftime("%Y-%m-%d") and st.get("total", 0) > 200000:   # base déjà lue aujourd'hui : remise au net seulement, les sites ne sont pas relus
        for f in ("entreprises", "details"):
            R.r2().download_file("openfirm-site", f"_state/europe/hu/{f}.parquet", f"/tmp/hu-{f}.parquet")
        d = pd.read_parquet("/tmp/hu-entreprises.parquet"); x = pd.read_parquet("/tmp/hu-details.parquet"); print("[hu] reprise de la base du jour", len(d), list(x.columns), flush=True)
        d = finir(R, d.merge(x.rename(columns=lambda c: c if c == "id" else "x_" + c), on="id", how="left")); R.ecrire("hu", d, {**INFOS, "lu_le": st["lu_le"]}); return
    if not permis(R, G + "1"):
        raise RuntimeError("govcenter.hu : robots.txt")
    par_cj = {}; brut = []; K = {"stat": 0, "fiscal": 0, "cj": 0, "autre": 0}
    for c in boutiques(R):
        ids = " | ".join(c[4:6]); st = re.search(r"\b(\d{8})-?(\d{4})-?(\d{3})-?(\d{2})\b", ids); cj = re.search(r"\b(\d{2})[- ](\d{2})[- ](\d{6})\b", ids)
        ad = adoszam(st.group(1)) if st else next((a for a in (adoszam(v) for v in re.findall(r"\b\d{8}(?:-\d-\d{2})?\b", ids)) if a), None); cj = "-".join(cj.groups()) if cj else None
        ev = re.search(r"\b(?:[A-Z]{2}-?\d{5,7}|\d{5,9})\b", ids); K["stat" if st else "fiscal" if ad else "cj" if cj else "autre"] += 1
        if ad and cj:
            par_cj[cj] = ad
        brut.append((c, st, ad, cj, ev.group(0) if ev else None))
    print("[hu] numéros", K, flush=True)
    for c, st, ad, cj, ev in brut:
        cp, ville, rue = lieu(c[3]); f = GFO.get(st.group(3)) if st else None; f = forme_nom(c[2]) or f; g = st.group(3) if st else ""
        ind = g in ("231", "232", "233", "234") or f == "Egyéni vállalkozó" or (not f and not cj and not g and not PUBLIC.search(c[2])); ad = ad or par_cj.get(cj)
        num = ad or cj or ("ev-" + ev if ev else "n-" + hashlib.sha1(f"{c[2].upper()}|{cp}".encode()).hexdigest()[:12])
        lignes.append({"numero": num, "nom": c[2].strip(), "forme_brute": f or ("Egyéni vállalkozó" if ind else None), "statut": "autre", "code_postal": cp, "ville": ville, "activite_brute": ("TEÁOR " + st.group(2)) if st and st.group(2) != "0000" else None, "source": S1, "licence": "licence non précisée (registre public communal)",
                       "individuelle": bool(ind), "numero_registre": cj, "x_adresse": None if ind else rue, "x_enseigne": c[6].strip(" -") or None})
    N = NAV + "/ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/"; vus = set()
    for a in range(2026, 2019, -1):
        fs = []
        for p in (f"egyszaz_kiut_{a}", f"felajanlasban-reszesult-szervezetek-{a}"):
            b, h = voir(R, N + p); x = (b or b"").decode("utf-8", "replace"); fs += [H.unescape(v) for v in re.findall(r'href="([^"]*/pfile/file[^"]*regisztralt_civil[^"]*)"', x) if not v.lower().endswith(".pdf")]
        if a == 2021:
            fs.append("/pfile/file?path=/ado/szja1_1/kimutatasok_elszamolasok/civil-szervezetek/felajanlasban-reszesult-szervezetek-2021/Szja_1-os_felajanlasban_reszesult_regisztralt_civil_kedvezmenyezettek_2021__")
        for f in dict.fromkeys(fs):
            b, h = voir(R, urllib.parse.urljoin(NAV, f), 40000000)
            if not b or b[:4] == b"%PDF":
                continue
            try:
                d = pd.concat(pd.read_excel(io.BytesIO(b), header=None, dtype=str, sheet_name=None).values())
            except Exception as e:
                print(f"[hu] civils {a} : {type(e).__name__} {str(e)[:100]}", flush=True); continue
            n0 = len(vus); lus = 0
            for l in d.fillna("").values.tolist():
                k = next((i for i, v in enumerate(l[:4]) if re.fullmatch(r"\d{8}(-\d-\d{2})?", str(v).strip())), None)
                if k is None:
                    continue
                r = [str(v).strip() for v in l[k + 1:] if re.search(r"[^\W\d_]", str(v))]; ad = str(l[k]).strip()[:8]; lus += 1
                if not r or ad in vus:
                    continue
                vus.add(ad); cp, ville, rue = lieu(r[1] if len(r) > 1 else "")
                lignes.append({"numero": ad, "nom": r[0], "forme_brute": forme_nom(r[0]), "statut": "actif" if a >= 2025 else "autre", "code_postal": cp, "ville": ville, "source": S2, "licence": "licence non précisée (publication officielle NAV)", "individuelle": False, "x_adresse": rue})
            print(f"[hu] civils {a} : {lus} lignes, {len(vus) - n0} nouvelles", flush=True); break
    d = pd.DataFrame(lignes); print("[hu] avant regroupement", len(d), d["source"].value_counts().to_dict(), flush=True)
    d["_p"] = d["statut"].ne("actif"); d = d.sort_values("_p", kind="stable"); ens = d.dropna(subset=["x_enseigne"]).groupby("numero")["x_enseigne"].agg(lambda s: " | ".join(dict.fromkeys(s))[:300]); nb = d[d["source"] == S1].groupby("numero").size()
    p = d.groupby("numero", sort=False)[[c for c in d.columns if c not in ("numero", "individuelle", "_p")]].first(); p["individuelle"] = d.groupby("numero")["individuelle"].all(); d = p.reset_index(); d["x_enseigne"] = d["numero"].map(ens); d["x_commerces"] = d["numero"].map(nb).map(lambda v: str(int(v)) if v == v else None)
    print("[hu] entités", len(d), "individuelles", int(d["individuelle"].sum()), flush=True)
    cle = lambda s: re.sub(r"[^\w]", "", str(s).upper())
    try:
        R.r2().download_file("openfirm-site", "_state/europe/hu/entreprises.parquet", "/tmp/hu0.parquet"); a = pd.read_parquet("/tmp/hu0.parquet"); print("[hu] base d'avant", len(a), a["source"].value_counts().head(8).to_dict(), a["numero"].fillna("").map(forme).value_counts().head(6).to_dict(), flush=True); connus = set(a.loc[a["source"] != S3, "nom"].map(cle))
    except Exception as e:
        print(f"[hu] base d'avant illisible : {type(e).__name__}", flush=True); raise
    connus |= set(d["nom"].map(cle)); eu = {}
    b, h = voir(R, "https://raw.githubusercontent.com/atlatszo/data/master/eu-kereso/eu.csv", 80000000)
    if b:
        e = pd.read_csv(io.BytesIO(b), dtype=str); print("[hu] aides", len(e), "bénéficiaires différents", e["nyertes"].nunique(), flush=True)
        for n, v in e[["nyertes", "varos"]].dropna(subset=["nyertes"]).values.tolist():
            f = forme_nom(n); k = cle(n)
            if f and k not in connus and k not in eu:
                eu[k] = {"numero": "eu-" + hashlib.sha1(k.encode()).hexdigest()[:12], "nom": n.strip(), "forme_brute": f, "statut": "autre", "ville": v if isinstance(v, str) else None, "source": S3, "licence": "AGPL-3.0 (dépôt atlatszo/data)", "individuelle": f == "Egyéni vállalkozó"}
        print("[hu] aides : ajoutées", len(eu), flush=True)
    d = pd.concat([d, pd.DataFrame(eu.values())], ignore_index=True); d["pays"] = "hu"; d["id"] = "hu:" + d["numero"]; d = R.avec_ancienne("hu", d); d = d.drop_duplicates("id")
    print("[hu] total", len(d), "noms vides", float(d["nom"].isna().mean()), "formes", d["forme_brute"].value_counts().head(14).to_dict(), "remplissage", {c: round(float(d[c].notna().mean()), 2) for c in d.columns}, flush=True)
    R.ecrire("hu", finir(R, d), {**INFOS, "lu_le": time.strftime("%Y-%m-%d")})

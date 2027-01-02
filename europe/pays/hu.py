"""Hongrie : registres communaux des commerces (govcenter.hu), organismes bénéficiaires du 1 % (NAV), bénéficiaires d'aides européennes (atlatszo), registre national des commerces (OKNYIR). Partiel."""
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


OK_HOTE = "oknyir.kh.gov.hu"   # registre national des commerces. 31.12.2026, 18 h 02 : Louis a autorisé cette lecture privée malgré le robots.txt (carte « Oui, ces cinq listes »). Ce seul hôte ; arrêt au premier refus ou captcha.


OK_LISTES = ("Uzlet", "Kereskedo", "TarsashazKezelo", "IngatlanKezelo", "IngatlanKozvetito", "IngatlanVagyonErtekelo", "Piac", "Vasar", "HelyiTermeloiPiac", "BevasarloKozpont")


def ok_page(P, nom):
    """Page de recherche d'un des registres : adresse de la liste, colonnes, cookies de la session ouverte par le site."""
    c, e, b = P.lire(f"https://{OK_HOTE}/Kereses/{nom}", timeout=90); x = b.decode("utf-8", "replace")
    if c != 200 or "captcha" in x.lower():
        raise RuntimeError(f"OKNYIR {nom} : HTTP {c} ou captcha, arrêt")
    ck = "; ".join(k.split(";")[0] for k in (e.get_all("Set-Cookie") or []))
    return x, re.search(r'"url":"(/Lista\?ListaKod=\d+)"', x).group(1), ck


def ok_liste(P, url, ck, page, n=200, filtre=""):
    q = urllib.parse.urlencode({"sort": "", "page": page, "pageSize": n, "group": "", "filter": filtre}).encode()
    c, e, b = P.lire(f"https://{OK_HOTE}{url}", data=q, entetes={"Cookie": ck, "X-Requested-With": "XMLHttpRequest", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}, timeout=180)
    return c, e, b


def ok_champs(x):
    """Champs de filtre de la recherche, lus dans la page (leurs noms changent) : {fonction du formulaire: nom du champ}, et valeur fixe envoyée par le formulaire."""
    f = {}
    for k, v in re.findall(r'"(k[0-9A-F]{20,})",\s*operators\.getByValue\(\d\)\.Op,\s*(Kereso\.\w+\(\)|"1")', x):
        f.setdefault(v.replace("Kereso.", "").strip('()"'), k)
    return f


def ok_choix(P, x, ck, fonction):
    """Valeurs d'une liste déroulante du formulaire (départements, arrondissements, types)."""
    i = re.search(r"\b%s:\s*function\s*\(\)\s*\{\s*return \$\(\"#(\w+)\"\)" % fonction, x).group(1); z = x[x.index(f'jQuery("#{i}").kendoDropDownList('):]
    u = re.search(r'"read":\{"url":"([^"]+)"', z).group(1).replace("\\u0026", "&"); O = []; p = 1
    while p < 200:
        c, e, b = P.lire(f"https://{OK_HOTE}{u}", data=urllib.parse.urlencode({"sort": "", "page": p, "pageSize": 32, "group": "", "filter": ""}).encode(), entetes={"Cookie": ck, "X-Requested-With": "XMLHttpRequest", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}, timeout=90); j = json.loads(b)
        O += [(str(r["Kod"]), r["Szoveg"]) for r in j.get("Data") or []]; p += 1
        if not j.get("Data") or len(O) >= (j.get("Total") or 0):
            break
    return [o for o in O if o[0] != "-1"]


class Oknyir:
    """Recherche publique d'OKNYIR, une commune à la fois. Le site montre 200 lignes par recherche et demande d'affiner : on affine donc par commune, puis par le tri
    et par des chiffres du numéro d'enregistrement (critères du formulaire), jamais en demandant une page que l'interface n'offre pas."""
    def __init__(self, R, attendre=None):
        self.R, self.P, self.attendre, self.S, self.req = R, R.Poli(pause=2, accord=(OK_HOTE,)), attendre, {}, 0

    def ouvrir(self, nom):
        x, url, ck = ok_page(self.P, nom); F = ok_champs(x); cs = re.findall(r'"(k[0-9A-F]{20,})",\s*operators\.getByValue\(8\)\.Op,\s*\$\("#([0-9A-F]+)"\)', x); num = None
        for k, i in cs:
            m = re.search(r'(?s)<label[^>]*for="%s"[^>]*>(.*?)</label>' % i, x); p = x.find(f'id="{i}"')
            if re.search("yilv.ntart.si sz.m$", (txt(m.group(1)) if m else re.sub(r"\s+", " ", txt(x[max(0, p - 900):p]))[-60:]).strip()):
                num = k
        if not num or "ddt" not in F or "1" not in F:
            raise RuntimeError(f"OKNYIR {nom} : formulaire changé, arrêt")
        self.S[nom] = {"x": x, "url": url, "ck": ck, "F": F, "num": num, "n": 0}; return self.S[nom]

    def demander(self, nom, kod, num="", tri="", zone="ddt"):
        for essai in range(3):
            s = self.S.get(nom)
            if not s or s["n"] >= 400:
                s = self.ouvrir(nom)
            s["n"] += 1; self.req += 1; f = f"{s['F']['1']}~eq~'1'~and~{s['F'][zone]}~eq~'{kod}'" + (f"~and~{s['num']}~contains~'{num}'" if num else "")
            q = urllib.parse.urlencode({"sort": tri, "page": 1, "pageSize": 200, "group": "", "filter": f}).encode(); err = ""
            if self.attendre:
                self.attendre()
            try:
                c, e, b = self.P.lire(f"https://{OK_HOTE}{s['url']}", data=q, entetes={"Cookie": s["ck"], "X-Requested-With": "XMLHttpRequest", "Content-Type": "application/x-www-form-urlencoded; charset=UTF-8"}, timeout=180)
                if b"captcha" in b.lower():
                    raise RuntimeError("OKNYIR : captcha, arrêt")
                err = e.get("x-oknyir-hiba") or ""; j = json.loads(b)
                if c == 200 and isinstance(j.get("Data"), list) and not err and "hiba" not in str(j.get("Message") or ""):
                    return j.get("Total") or 0, j["Data"]
            except (ValueError, OSError) as x:
                err = type(x).__name__
            print(f"[hu] {nom} : réponse inattendue ({H.unescape(err)[:80]}), essai {essai + 1}", flush=True); self.S.pop(nom, None); time.sleep(30 * (essai + 1))
        raise RuntimeError(f"OKNYIR {nom} : trois réponses inattendues, arrêt")

    def commune(self, nom, kod, zone="ddt"):
        """Toutes les lignes d'une commune : (total annoncé, {code: ligne})."""
        T = {}; cle = lambda r: next((v for k, v in r.items() if k.endswith("Kod") and k[:-3] == nom), None) or r["NyilvantartasiSzam"]
        def q(num, prof):
            n, l = self.demander(nom, kod, num, "", zone); T.update((cle(r), r) for r in l)
            if 200 < n and len(l) < n:
                if n <= 400:
                    for t in ("NyilvantartasiSzam-asc", "NyilvantartasiSzam-desc"):
                        l2 = self.demander(nom, kod, num, t, zone)[1]; T.update((cle(r), r) for r in l2)
                elif num and prof < 4:
                    for d in "0123456789":
                        q(d + num, prof + 1)
            return n
        n = q("", 0)
        if len(T) < n:
            for suite in (["%d/" % d for d in range(10)], ["%02d" % d for d in range(100)]):
                for c in suite:
                    if len(T) < 0.985 * n:   # au-delà, le reste coûterait cent demandes pour quelques lignes
                        q(c, 1)
        return n, T

    def communes(self, nom, zone="ddt"):
        s = self.S.get(nom) or self.ouvrir(nom); return ok_choix(self.P, s["x"], s["ck"], zone)


S4 = "OKNYIR, registre national des commerces (oknyir.kh.gov.hu)"
OK_LUES = {"Kereskedo": ("ddt", "Kereskedők nyilvántartása"), "IngatlanKezelo": ("ddj", "Ingatlankezelők nyilvántartása"), "TarsashazKezelo": ("ddj", "Társasházkezelők nyilvántartása"),
           "IngatlanVagyonErtekelo": ("ddj", "Ingatlanvagyon-értékelők nyilvántartása"), "IngatlanKozvetito": ("ddj", "Ingatlanközvetítők nyilvántartása"), "Uzlet": ("ddt", "Üzletek nyilvántartása")}
EV_FIN = re.compile(r"(?i)[ ,(]+(?:e[.]? ?v[.]?|egy.ni v.llalkoz.)\)?\s*$")


def base_et_details(R):
    for f in ("entreprises", "details"):
        R.r2().download_file("openfirm-site", f"_state/europe/hu/{f}.parquet", f"/tmp/hu-{f}.parquet")
    a = R.pd.read_parquet("/tmp/hu-entreprises.parquet"); x = R.pd.read_parquet("/tmp/hu-details.parquet")
    return a.merge(x.rename(columns=lambda c: c if c == "id" else "x_" + c), on="id", how="left")


def rattacher(R, a, V):
    """Relie les exploitants d'OKNYIR à la base. Lecture privée : pour une entreprise déjà connue, rien n'entre dans les champs communs, tout va dans x_oknyir_ville et
    x_oknyir_activite, à retirer avant un affichage. Les exploitants inconnus sont des lignes « ok- »."""
    pd = R.pd; n0 = len(a); a = a[a["source"] != S4].drop(columns=["x_registres", "x_oknyir_ville", "x_oknyir_activite"], errors="ignore").reset_index(drop=True)
    noms = {b for _, b in OK_LUES.values()}; m = a["activite_brute"].fillna("").map(lambda v: bool(v) and set(v.split(" | ")) <= noms); a.loc[m, "activite_brute"] = None; otes = int(m.sum())   # ancien mélange
    ind = a["individuelle"].fillna(False).astype(bool); ks = a["nom"].fillna("").map(cle_nom); kp = a["nom"].fillna("").map(lambda n: cle_nom(EV_FIN.sub("", n))) + "|" + a["ville"].fillna("").str.upper()
    soc = dict(zip(ks[~ind], a.index[~ind])); per = dict(zip(kp[ind], a.index[ind])); lig, deja = [], {}
    for k, (e, t, v, j, nb, ls) in V.items():
        p = k[0] == "p"; i = per.get(k[1:]) if p else soc.get(k[1:].split("|")[0]) if forme_nom(e) else None; reg = " | ".join(OK_LUES[n][1] for n in ls)
        if i is not None:
            deja[i] = (reg, v); continue
        h = "ok-" + hashlib.sha1(k.encode()).hexdigest()[:14]
        lig.append({"id": "hu:" + h, "pays": "hu", "numero": h, "nom": e, "forme_brute": t if p else forme_nom(e) or (t if t == "Költségvetési szerv" else None), "statut": "autre", "ville": v or None, "activite_brute": reg,
                    "source": S4, "licence": "licence non précisée (registre public officiel, lecture privée)", "individuelle": p, "x_commerces": str(nb) if nb and not p else None, "x_inscrit_depuis": None if p else j or None})
    a["x_oknyir_activite"] = a.index.map(lambda i: deja[i][0] if i in deja else None); a["x_oknyir_ville"] = a.index.map(lambda i: deja[i][1] or None if i in deja else None)
    d = pd.concat([a, pd.DataFrame(lig)], ignore_index=True).drop_duplicates("id")
    print(f"[hu] base d'avant {n0} ; exploitants déjà connus {len(deja)} ; activités retirées des champs communs {otes} ; ajoutés {len(lig)} dont individuels {sum(q['individuelle'] for q in lig)} ; total {len(d)} ; noms vides {d['nom'].isna().mean():.4f}", flush=True)
    return d


def villes_melees(R, d):
    """Une seule fois : villes d'OKNYIR entrées dans le champ commun avant le 2.01. OKNYIR ne donne jamais de code postal, les registres communaux et le fisc toujours ;
    les villes des aides européennes sont relues dans leur fichier ouvert."""
    pd = R.pd; m = d["source"].ne(S4) & d["ville"].notna() & d["code_postal"].isna() & d["ville"].eq(d["x_oknyir_ville"]) & ~d["individuelle"].fillna(False).astype(bool)
    print("[hu] villes venues sans doute d'OKNYIR", int(m.sum()), d.loc[m, "source"].value_counts().to_dict(), "; autres villes sans code postal", d.loc[~m & d["source"].ne(S4) & d["ville"].notna() & d["code_postal"].isna(), "source"].value_counts().to_dict(), flush=True)
    cle = lambda x: re.sub(r"[^\w]", "", str(x).upper()); b, h = voir(R, "https://raw.githubusercontent.com/atlatszo/data/master/eu-kereso/eu.csv", 80000000)
    if not b:
        raise RuntimeError("fichier des aides illisible, rien n'est écrit")
    e = pd.read_csv(io.BytesIO(b), dtype=str).dropna(subset=["nyertes", "varos"]); va = {}
    for n, v in zip(e["nyertes"], e["varos"]):
        va.setdefault(cle(n), v)
    d.loc[m, "ville"] = None; q = m & d["source"].eq(S3); d.loc[q, "ville"] = d.loc[q, "nom"].map(lambda n: va.get(cle(n))); print("[hu] villes des aides remises", int(d.loc[q, "ville"].notna().sum()), "sur", int(q.sum()), flush=True)
    return d


def oknyir(R):
    """Lecture d'OKNYIR en plusieurs passages ; chaque passage ajoute à la base ce qui est lu (repère stable tiré du nom). Le numéro fiscal n'est que dans les fiches, une par une : non lu."""
    L = R.Lente("hu", [], 0); E = L.e; V = E["vus"]; t0 = time.time(); budget = 1500 if not E["req"] else 4.2 * 3600; O = Oknyir(R)   # premier passage court : la base écrite se contrôle tout de suite
    E.setdefault("annonce", {}); E.setdefault("lu", {}); E.setdefault("ecartes", 0)
    try:
        if not E.get("pret"):
            zt, zj = O.communes("Kereskedo"), O.communes("Kereskedo", "ddj"); print("[hu] OKNYIR : communes", len(zt), "arrondissements", len(zj), flush=True)
            if len(zt) < 3000 or len(zj) < 150:
                raise RuntimeError("OKNYIR : listes de communes incomplètes, arrêt")
            E["file"] = [[n, k] for n, (z, _) in OK_LUES.items() for k, _ in (zt if z == "ddt" else zj)]; E["pret"] = True
        while E["file"] and time.time() - t0 < budget:
            nom, kod = E["file"][0]; n, T = O.commune(nom, kod, OK_LUES[nom][0]); E["annonce"][nom] = E["annonce"].get(nom, 0) + n; E["lu"][nom] = E["lu"].get(nom, 0) + len(T)
            for q in T.values():
                e = (q.get("KerNevTeljes") or q.get("SzolgaltatoNevTeljes") or "").strip(" -."); t = q.get("KereskedoTipusNev") or q.get("SzolgaltatoTipusNev") or ""; v = re.sub(r" \d+\. ker\.$", "", (q.get("TelepulesNev") or "").strip(" -")); j = (q.get("NyilvantartasbaVetelIdeje") or "")[:10]
                if t == "Természetes személy" or not e:   # simple particulier inscrit, pas un entrepreneur : non gardé
                    E["ecartes"] += 1; continue
                ind = t in ("Egyéni vállalkozó", "Kistermelő"); k = ("p" if ind else "s") + cle_nom(EV_FIN.sub("", e) if ind else e) + ("|" + v.upper() if ind or not forme_nom(e) else "")
                o = V.setdefault(k, [e, t, v, j, 0, []]); o[3] = min(x for x in (o[3], j) if x) if (o[3] or j) else ""; o[4] += nom == "Uzlet"
                if nom not in o[5]:
                    o[5].append(nom)
            E["file"].pop(0); E["req"] += O.req; O.req = 0
            if time.time() - L.sauve > 600:
                L.garder(); print(f"[hu] OKNYIR : {E['req']} demandes, {len(V)} exploitants, reste {len(E['file'])}", flush=True)
    except (R.Refus, RuntimeError) as x:
        E["arret"] = time.strftime("%Y-%m-%d") + " " + str(x)[:150]; print("[hu] ARRÊT", E["arret"], flush=True)   # un arrêt noté n'est jamais repris tout seul
    L.garder(); print("[hu] OKNYIR : demandes", E["req"], "; annoncées", E["annonce"], "; lues", E["lu"], "; particuliers écartés", E["ecartes"], "; exploitants", len(V), "; recherches restantes", len(E["file"]), flush=True)
    if not V:
        raise RuntimeError("OKNYIR : rien lu, base non touchée")
    a = base_et_details(R); n0 = len(a); d = rattacher(R, a, V)
    if len(d) < n0 * 0.99:
        raise RuntimeError("base plus petite qu'avant, rien n'est écrit")
    R.ecrire("hu", d, {**INFOS, "source": INFOS["source"] + " ; " + S4, "lu_le": time.strftime("%Y-%m-%d"), "oknyir": time.strftime("%Y-%m-%d") if not E["file"] else None, "oknyir_reste": len(E["file"]), "oknyir_a_part": True})
    if E.get("arret"):
        print("[hu] OKNYIR arrêté : ne pas relancer sans décision", flush=True)


def sonde(R):
    E = R.r2_json("hu-avance/etat.json") or {}; print("[hu] avancement", {k: v for k, v in E.items() if k not in ("file", "vus")}, "reste", len(E.get("file", [])), "exploitants", len(E.get("vus", {})), flush=True)
    a = base_et_details(R); d = villes_melees(R, rattacher(R, a, E["vus"])); print("[hu] essai de séparation, rien n'est écrit", len(a), "->", len(d), {c: int(d[c].notna().sum()) for c in d.columns}, flush=True)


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
    es = dict(zip(g["LEI"], g["Entity.EntityStatus"].where(g["Registration.RegistrationStatus"].isin(["ISSUED", "PENDING_TRANSFER", "PENDING_ARCHIVAL"])))); q = d["lei"].map(es).eq("ACTIVE") & d["statut"].eq("autre"); d.loc[q, "statut"] = "actif"; print("[hu] actives d'après GLEIF (inscription à jour)", int(q.sum()), flush=True)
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
    """OKNYIR d'abord, tant que sa lecture n'est pas finie (un passage par lancement) ; sinon les autres listes, et les lignes d'OKNYIR déjà dans la base restent."""
    e = R.r2_json("hu-avance/etat.json") or {}
    if not e.get("arret") and (not e.get("pret") or e.get("file")):
        oknyir(R); return
    st = R.r2_json("hu/stats.json") or {}
    if not st.get("oknyir_a_part") and e.get("vus"):   # une seule fois : sépare ce qui vient d'OKNYIR, sans relire le site
        a = base_et_details(R); d = villes_melees(R, rattacher(R, a, e["vus"]))
        if len(d) < len(a) * 0.99:
            raise RuntimeError("base plus petite qu'avant, rien n'est écrit")
        R.ecrire("hu", d, {**{k: v for k, v in st.items() if k not in ("pays", "total", "actives", "radiees")}, "oknyir_a_part": True}); return
    autres(R)


def autres(R):
    pd = R.pd; lignes = []; st = R.r2_json("hu/stats.json") or {}; INFOS.update({k: st[k] for k in ("oknyir", "oknyir_reste", "oknyir_a_part") if k in st}); INFOS["source"] += " ; " + S4
    if st.get("lu_le") == time.strftime("%Y-%m-%d") and st.get("total", 0) > 200000:   # base déjà lue aujourd'hui : remise au net seulement, les sites ne sont pas relus
        for f in ("entreprises", "details"):
            R.r2().download_file("openfirm-site", f"_state/europe/hu/{f}.parquet", f"/tmp/hu-{f}.parquet")
        d = pd.read_parquet("/tmp/hu-entreprises.parquet"); x = pd.read_parquet("/tmp/hu-details.parquet"); print("[hu] reprise de la base du jour", len(d), list(x.columns), flush=True)
        d = d.merge(x.rename(columns=lambda c: c if c == "id" else "x_" + c), on="id", how="left"); z = d["source"].eq(S4); d = pd.concat([finir(R, d[~z]), d[z]], ignore_index=True); R.ecrire("hu", d, {**INFOS, "lu_le": st["lu_le"]}); return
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
    for a in range(time.gmtime().tm_year, 2019, -1):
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
    d = finir(R, d[d["source"].ne(S4)]); V = (R.r2_json("hu-avance/etat.json") or {}).get("vus")   # les lignes d'OKNYIR restent hors du regroupement
    if not V:
        raise RuntimeError("OKNYIR : lecture gardée introuvable, rien n'est écrit")
    R.ecrire("hu", rattacher(R, d, V), {**INFOS, "lu_le": time.strftime("%Y-%m-%d")})

"""Bulgarie : liste publique des assujettis à la TVA (НАП, art. 169 ЗДДС) et autres listes officielles."""
import html, json, os, re, subprocess, time, urllib.parse

NAP = "https://nra.bg/wps/portal/nra/registers-i-spisuci/Spisuci/Spisuk-na-licata-registrirani-po-DDS"


def essai(R, u, n=500):
    try:
        p = R.permis(u)
        print("[bg]", u[:200], "| permis", p, flush=True)
        if not p:
            return ""
        time.sleep(1.2); b = R.get(u, 90); t = b.decode("utf-8", "replace")
        print("[bg]   200", len(b), re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S))[:n], flush=True)
        return t
    except Exception as e:
        print("[bg]   refus", u[:120], type(e).__name__, str(e)[:200], flush=True)
        return ""


def liens(t, motif):
    for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
        x = re.sub(r"<[^>]+>|\s+", " ", x).strip()
        if re.search(motif, h + " " + x, re.I):
            print("[bg]     lien", html.unescape(h)[:300], "|", x[:120], flush=True)


def cles(o, p="", s=None, n=0):
    s = {} if s is None else s
    if n < 9:
        if isinstance(o, dict):
            for k, v in o.items():
                s[p + "." + k] = s.get(p + "." + k, 0) + 1; cles(v, p + "." + k, s, n + 1)
        elif isinstance(o, list):
            for v in o[:300]:
                cles(v, p + "[]", s, n + 1)
    return s


def lisible(b):
    m = re.search(rb"charset=[\"']?([\w-]+)", b[:3000]); 
    for c in ([m.group(1).decode()] if m else []) + ["utf-8", "cp1251"]:
        try:
            return b.decode(c)
        except (UnicodeDecodeError, LookupError):
            pass
    return b.decode("utf-8", "replace")


def rangees(t):
    return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S | re.I)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I)]


masque = lambda c: re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", c))[:40]


def sonde(R):
    # ИСУН 2020 (2020.eufunds.bg) et dfz.bg : « Request Rejected » (31.12) : ces deux sites ne sont plus interrogés.
    import urllib.request, http.cookiejar
    from collections import Counter
    nombre = lambda t: len(set(x for x in re.findall(r"(?<!\d)\d{9}(?!\d)", t) if eik_valide(x)))
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://newregister.bcci.bg"
    ouvre = lambda u, d=None, h={}: (time.sleep(1.2), op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers={**R.UA, **h}), timeout=170).read().decode("utf-8", "replace"))[1]
    try:
        t = ouvre(B + "/edipub/"); f = t[t.index("<form"):t.index("</form>")]
        j = ouvre(B + re.search(r'src="(/edipub/bundles/custom[^"]+)"', t).group(1)); i = j.find("Generate: function"); print("[bg] bcci js", re.sub(r"\s+", " ", j[i:i + 2600]), flush=True)
        print("[bg] bcci page", [re.sub(r"\s+", " ", x)[:700] for x in re.findall(r"<script[^>]*>(.*?)</script>", t, re.S) if "Generate" in x][:2], flush=True)
        ch = {k: "" for k in re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', f)}; ch.update({"RegistrationAreaId": "VID", "BusinessAddressAreaId": "-1", "CountryForeignParticipationId": "-1", "__RequestVerificationToken": re.search(r'__RequestVerificationToken"[^>]*value="([^"]+)"', f).group(1)})
        x = ouvre(B + "/edipub/CompanyReports/Generate", ch, {"X-Requested-With": "XMLHttpRequest"}); L = rangees(x)
        print("[bg] bcci", len(x), len(L), nombre(x), [r for r in L[:2] if not re.search(r"\d{6}", " ".join(r))], [[masque(c) for c in r] for r in L[3:6]], Counter(re.sub(r"\d+", "N", h)[:90] for h in re.findall(r'(?:href|action|class)="([^"]+)"', x)).most_common(12), flush=True)
    except Exception as e:
        print("[bg] bcci", type(e).__name__, str(e)[:200], flush=True)
    def suivre(u, motif, n):
        try:
            if not R.permis(u):
                print("[bg] robots", u); return
            time.sleep(1.2); t = lisible(R.get(u, 90))
        except Exception as e:
            print("[bg] refus", u, str(e)[:100], flush=True); return
        vus = {}
        for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
            x = re.sub(r"<[^>]+>|\s+", " ", x).strip()
            if re.search(motif, h + " " + x, re.I):
                vus.setdefault(html.unescape(h), x)
        print("[bg] page", u, len(t), nombre(t), [(h[-110:], x[:90]) for h, x in vus.items()][:45], flush=True)
        for h in [h for h in vus if re.search(r"\.(?:xlsx?|csv|ods)(?:$|\?)", h, re.I)][:n]:
            try:
                time.sleep(1.2); v = urllib.parse.urljoin(u, h); b = R.get(urllib.parse.quote(v, safe=":/?&=%"), 120)
                import io
                d = R.pd.read_csv(io.BytesIO(b), dtype=str, sep=None, engine="python") if ".csv" in v else R.pd.concat(R.pd.read_excel(io.BytesIO(b), dtype=str, sheet_name=None, header=None).values())
                print("[bg]    fichier", h[-80:], d.shape, nombre(" ".join(d.fillna("").astype(str).agg(" ".join, axis=1))), flush=True)
            except Exception as e:
                print("[bg]    fichier", h[-80:], type(e).__name__, str(e)[:100], flush=True)
    M = r"регист|register|\.xlsx?|\.csv|списък"
    q = lambda u: urllib.parse.quote(u, safe=":/")
    suivre(q("https://www.bda.bg/bg/регистри/регистри-на-търговци-и-производители"), M + "|търгов|аптек|дрогер", 12)
    suivre("https://www.moew.government.bg/bg/otpaduci/registri/", M, 6)
    suivre("https://www.moew.government.bg/bg/ministerstvo/registri/", M, 4)
    suivre("https://crc.bg/bg/rubriki/136/publichni-registri", M, 6)
    suivre("https://www.mi.government.bg/registri/", M, 12)
    suivre("https://www.me.government.bg/themes-c305.html", M, 6)
    suivre("https://www.dker.bg/bg/registri/litsenzii.html", M, 6)
    suivre("https://rta.government.bg/bg/670", M + "|permits", 6)
    suivre("https://rta.government.bg/bg/671", M + "|permits|htm", 6)
    suivre("https://www.tourism.government.bg/kategorii/sektori-v-turizma", M, 8)


def eik_valide(n):
    """ЕИК de 9 chiffres avec sa clé. Dix chiffres = numéro personnel (ЕГН) : jamais gardé."""
    if not re.fullmatch(r"\d{9}", n) or n == "0" * 9:
        return False
    c = [int(x) for x in n]; k = sum((i + 1) * c[i] for i in range(8)) % 11
    if k == 10:
        k = sum((i + 3) * c[i] for i in range(8)) % 11 % 10
    return k == c[8]


def eik(v):
    n = re.sub(r"^BG|\s", "", str(v or "").upper())
    return n[:9] if re.fullmatch(r"\d{9}(\d{4})?", n) and eik_valide(n[:9]) else ""


FORMES = [("АДСИЦ", "АДСИЦ|ADSITS|ADSIC"), ("ЕООД", "ЕООД|EOOD"), ("ООД", "ООД|OOD"), ("ЕАД", "ЕАД|EAD"), ("АД", "АД|AD"), ("ДЗЗД", "ДЗЗД|DZZD"), ("КДА", "КДА"), ("СД", "СД"), ("КД", "КД"), ("ЕТ", "ЕТ|ET"), ("ДП", "ДП"), ("Кооперация", "КООПЕРАЦИЯ|ПК|ЗКПУ|ТПК|КООП"), ("ЕПК", "ЕПК")]


def forme(n):
    m = re.sub(r"[\"„“”'«»]", " ", str(n).upper())
    for f, x in FORMES:
        if re.search(rf"(?<!\w)(?:{x})\.?\s*$", m) or (f in ("ЕТ", "СД", "ДЗЗД", "ДП") and re.match(rf"\s*(?:{x})(?!\w)", m)):
            return f
    for f, x in FORMES[:6]:
        if re.search(rf"(?<!\w)(?:{x})(?!\w)", m):
            return f
    return None


def personne(n, f):
    """Nom de personne sans forme juridique (deux ou trois mots, terminaisons de nom de famille)."""
    m = str(n).strip()
    return f == "ЕТ" or (f is None and bool(re.fullmatch(r"[А-Яа-я-]+(?: [А-Яа-я-]+){1,3}", m)) and bool(re.search(r"(?:ов|ев|ова|ева|ски|ска|ин|ина)$", m.lower())))


def lire(R, L, u):
    import urllib.error
    for i in range(4):
        L.attendre()
        try:
            return R.get(u, 120)
        except urllib.error.HTTPError as e:
            if e.code in (401, 403, 429):
                L.stop(f"refus {e.code}, arrêt")
            if e.code == 404:
                return None
        except Exception as e:
            print("[bg] nouvel essai", type(e).__name__, flush=True)
        time.sleep(20 * (i + 1))
    L.stop("serveur sans réponse")


def noter(V, num, nom, jour, ville=None, cp=None, region=None, taille=None, adresse=None):
    n = eik(num); nom = re.sub(r"\s+", " ", html.unescape(str(nom or ""))).strip(" ;,")
    if not n or len(nom) < 2:
        return
    a = V.get(n)
    if a is None:
        V[n] = [nom, ville, cp, region, taille, adresse, jour]
    else:
        if jour > a[6]:
            a[0], a[6] = nom, jour
        for i, v in ((1, ville), (2, cp), (3, region), (4, taille), (5, adresse)):
            a[i] = a[i] or v


def marches(R):
    """ЦАИС ЕОП : fichiers quotidiens ouverts (contrats, et avis OCDS quand ils existent)."""
    import datetime
    fin = datetime.date.today(); d = [(fin - datetime.timedelta(days=i)).isoformat() for i in range(1, (fin - datetime.date(2020, 1, 1)).days + 1)]
    B = "https://storage.eop.bg/open-data-"
    if not R.permis(B):
        raise RuntimeError("bg : robots.txt")
    L = R.Lente("bg", d, 1.1); E, V = L.e, L.e["vus"]
    txt = lambda v: (str(v).strip() or None) if v not in (None, "") else None
    while L.tour():
        j = E["file"][0]; b = lire(R, L, f"{B}{j}/?list-type=2")
        for k in re.findall(r"<Key>(.*?)</Key>", (b or b"").decode("utf-8", "replace")):
            k = html.unescape(k); ocds = "OCDS" in k
            if not ocds and "договори" not in k:
                continue
            c = lire(R, L, f"{B}{j}/{urllib.parse.quote(k)}")
            try:
                o = json.loads(c or b"[]")
            except ValueError:
                E["illisibles"] = E.get("illisibles", 0) + 1; continue
            if ocds:
                for r in (o.get("releases") or []) if isinstance(o, dict) else []:
                    for q in r.get("parties") or []:
                        ro = q.get("roles") or []; f = forme(q.get("name")); a = q.get("address") or {}
                        if ({"supplier", "tenderer"} & set(ro) or f) and str(a.get("countryName") or a.get("country") or "BG").upper()[:2] in ("BG", "BU", "БЪ"):
                            noter(V, (q.get("identifier") or {}).get("id"), q.get("name"), j, txt(a.get("locality")), txt(a.get("postalCode")), txt(a.get("region")), None, txt(a.get("streetAddress")))
                continue
            for x in o if isinstance(o, list) else []:
                E["lignes"] = E.get("lignes", 0) + 1
                N = [y.strip() for y in str(x.get("supplierRegisterNumber") or "").split(";")]; M = [y.strip() for y in str(x.get("supplierName") or "").split(";")]
                P = [y.strip() for y in str(x.get("supplierNationality") or "").split(";")]; T = [y.strip() for y in str(x.get("supplierNutsCode") or "").split(";")]; S = [y.strip() for y in str(x.get("supplierCompanySizeCode") or "").split(";")]
                if len(N) == len(M):
                    for i, n in enumerate(N):
                        g = lambda Z: Z[i] if len(Z) == len(N) else (Z[0] if len(set(Z)) == 1 else "")
                        if (g(P) or "BG").upper()[:2] in ("BG", "БЪ", "BU"):
                            noter(V, n, M[i], j, region=g(T) or None, taille=g(S) or None)
                if forme(x.get("buyerName")):
                    noter(V, x.get("buyerRegistryNumber"), x.get("buyerName"), j)
        E["file"].pop(0)
    print("[bg] ЦАИС ЕОП :", E.get("lignes"), "lignes de contrats,", len(V), "numéros, fichiers illisibles", E.get("illisibles", 0), flush=True)
    return L


def transporteurs(R):
    """ИА « Автомобилна администрация » : licences valides de transport. La personne responsable (ПКЛ) et les sanctions ne sont pas lues."""
    V = {}
    for u, a in (("18918/mt.htm", "Международен превоз на товари"), ("18919/mp.htm", "Международен превоз на пътници"), ("18920/bt.htm", "Превоз на товари в страната"), ("18921/bp.htm", "Превоз на пътници в страната")):
        u = "https://rta.government.bg/upload/" + u
        if not R.permis(u):
            continue
        time.sleep(1.2); n = 0
        for r in rangees(lisible(R.get(u, 180))):
            if len(r) >= 7 and eik(r[2]):
                n += 1; e = V.setdefault(eik(r[2]), [r[1], r[5] or None, r[3] or None, r[6] or None, []]); e[4].append(a)
        print("[bg] transporteurs", u[-6:], n, flush=True)
    return V


def constructeurs(R):
    """КСБ : registre professionnel central du constructeur (numéro et nom par région et groupe de travaux)."""
    import urllib.request
    B = "https://register.ksb.bg/listFirms.php"; V = {}
    if not R.permis(B):
        return V
    t = lisible(R.get(B, 60)); G = sorted(set(g for g in re.findall(r'new Array\("(\d+)"', t) if int(g) % 10))
    P = {v: html.unescape(x).strip() for v, x in re.findall(r'<option value="(\d+)"[^>]*>([^<]*)', t)}
    try:
        for p in [v for v in P if int(v) <= 28]:
            for g in G:
                time.sleep(1.1); d = {"Pod": p, "GroupType": g, "Podphp": p, "GroupTypephp": g, "filter": "Покажи строителите"}
                with urllib.request.urlopen(urllib.request.Request(B, data=urllib.parse.urlencode(d).encode(), headers=R.UA), timeout=90) as z:
                    x = lisible(z.read())
                for r in rangees(x):
                    if len(r) >= 4 and eik(r[1]):
                        V.setdefault(eik(r[1]), [r[2], P[p]])
    except Exception as e:
        print("[bg] constructeurs : arrêt", type(e).__name__, str(e)[:100], flush=True)
    print("[bg] constructeurs", len(V), "régions", len(P), "groupes", len(G), flush=True)
    return V


def recolte(R):
    L = marches(R); V = L.e["vus"]; T = transporteurs(R); C = constructeurs(R)
    S = {"m": ("ЦАИС ЕОП, données ouvertes (storage.eop.bg)", "CC0 1.0 (déclarée dans les fichiers OCDS)"),
         "t": ("ИА Автомобилна администрация, licences valides", "licence non précisée"), "c": ("Камара на строителите в България, registre du constructeur", "licence non précisée")}
    D = []
    for n in {**V, **T, **C}:
        v, t, c = V.get(n), T.get(n), C.get(n); s = "m" if v else "t" if t else "c"; nom = (v or t or c)[0]; f = forme(nom) or next((forme(z[0]) for z in (t, c) if z and forme(z[0])), None); p = personne(nom, f)
        cp = re.search(r"(?<!\d)\d{4}(?!\d)", str(v[2] or "")) if v else None
        D.append({"id": "bg:" + n, "pays": "bg", "numero": n, "nom": nom, "forme_brute": f, "statut": "autre", "date_debut": None, "date_fin": None, "code_postal": cp.group(0) if cp else None,
                  "ville": (v and v[1]) or (t and re.sub(r"^\s*(?:гр|с)\.\s*", "", t[1] or "")) or None, "activite_brute": "; ".join(dict.fromkeys(t[4])) if t else "Строителство" if c else None, "source": S[s][0], "licence": S[s][1], "individuelle": p,
                  "x_adresse": None if p else (v and v[5]) or (t and t[3]) or None, "x_region": (t and t[2]) or (c and c[1]) or (v and v[3]) or None, "x_taille": v[4] if v else None, "x_dernier_marche": v[6] if v else None, "x_constructeur_inscrit": "oui" if c else None})
    df = R.pd.DataFrame(D); print("[bg] réunies", len(df), "formes", df["forme_brute"].value_counts(dropna=False).to_dict(), "individuelles", int(df["individuelle"].sum()), {c: round(float(df[c].notna().mean()), 3) for c in df.columns}, flush=True)
    df = R.avec_ancienne("bg", df)
    R.ecrire("bg", df, {"source": "ЦАИС ЕОП (marchés publics depuis 2020), ИА Автомобилна администрация, Камара на строителите в България", "licence": "CC0 1.0 pour les marchés publics ; non précisée pour les deux registres professionnels",
                        "lu_le": time.strftime("%Y-%m-%d"), "note": "titulaires de marchés publics, transporteurs et constructeurs inscrits ; le registre du commerce complet n'est pas lu, le statut n'est pas connu", "partiel": True})
    L.fini()

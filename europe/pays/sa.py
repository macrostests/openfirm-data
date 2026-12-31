"""Arabie saoudite : le registre du commerce est fermé. Base réunie à partir de listes officielles publiques d'établissements."""
import re, html, json, time, urllib.parse


def texte(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", s)))).strip()


def voir(R, P, u, mots=r"xlsx?\b|csv|zip|api|licen|list|open.?data|قائمة|دليل|بيانات|منش", n=25, maxi=6_000_000, timeout=45):
    try:
        c, e, b = P.lire(u, maxi=maxi, timeout=timeout)
    except R.Refus as x:
        print("  REFUS", x, u[:110], flush=True); return None
    except Exception as x:
        P.morts[urllib.parse.urlsplit(u).netloc] = "injoignable"; print("  échec", type(x).__name__, str(x)[:90], u[:110], flush=True); return None
    s = b.decode("utf-8", "replace"); t = re.search(r"(?s)<title[^>]*>(.*?)</title>", s)
    print(f"  {c} {len(b)} {e.get('Content-Type')} {u[:140]} titre {t and texte(t.group(1))[:80]!r} captcha={'captcha' in s.lower()}", flush=True)
    if n and "html" in (e.get("Content-Type") or ""):
        L = {}
        for a, x in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', s):
            if re.search(mots, a + " " + texte(x), re.I):
                L.setdefault(a, texte(x)[:50])
        for a, x in list(L.items())[:n]:
            print("     ", a[:150], "|", x)
    return s


B = "https://www.sfda.gov.sa/{}/licensed-establishments-list?page={}"
SFDA = "Saudi Food and Drug Authority (SFDA), liste des établissements autorisés"
TETES = {"ar": ["اسم المنشأة", "رقم السجل التجاري", "نوع الترخيص", "نوع النشاط", "رقم الترخيص"], "en": ["Company Name", "Commercial Registration Number", "License Type", "Sector Type", "License Number"]}


def lignes(s, lg):   # (nom, registre, type, secteur, licence, lien de la fiche) ; None si la page n'a pas la forme attendue
    if [texte(x) for x in re.findall(r"(?s)<th[ >].*?</th>", s)][:5] != TETES[lg]:
        return None
    r = []
    for x in re.findall(r"(?s)<tr[ >].*?</tr>", s):
        t = [texte(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", x)]
        if len(t) == 6:
            h = re.search(r'href="([^"]*details_data[^"]*)"', x); r.append(t[:5] + [html.unescape(h.group(1)) if h else ""])
    return r


def lire_sfda(R, budget):
    """Liste (arabe puis anglais), puis une fiche par numéro de registre : ville et échéance seulement. Téléphone et adresse électronique ne sont pas gardés."""
    P = R.Poli(); t0 = R.time.time(); s = P.lire(B.format("ar", 0))[2].decode("utf-8", "replace")
    der = max(int(x) for x in re.findall(r"licensed-establishments-list\?page=(\d+)", s) + re.findall(r'href="\?page=(\d+)', s) + ["0"])
    print(f"[sa] dernière page {der}", flush=True)
    if der < 1000:
        raise RuntimeError("pagination non reconnue")
    L = R.Lente("sa", [f"{lg}:{k}" for lg in ("ar", "en") for k in range(der + 1)], 1.1, budget); V = L.e["vus"]; ech = 0
    if not L.e.get("fiches"):
        L.e["fiches"] = {}
    def fiches():   # une seule fiche par numéro de registre
        d = {}
        for k, v in V.items():
            d.setdefault(v[1] or k, k)
        L.e["file"] = ["f:" + k for k in d.values()]; L.e["etape"] = "fiches"; L.garder(); print(f"[sa] listes lues : {len(V)} licences, {len(d)} numéros de registre ; fiches à lire {len(L.e['file'])}", flush=True)
    n = 0
    while True:
        if not L.e["file"]:
            if L.e.get("etape") == "fiches":
                L.garder(); return L, True
            fiches()
        if time.time() - t0 > budget:
            L.garder(); return L, False
        if time.time() - L.sauve > 600:
            L.garder(); print(f"[sa] {n} pages dans ce passage, {len(V)} licences, {len(L.e['fiches'])} fiches, reste {len(L.e['file'])}", flush=True)
        q = L.e["file"][0]; g, k = q.split(":", 1)
        u = B.format(g, k) if g != "f" else urllib.parse.urljoin("https://www.sfda.gov.sa/", V[k][5].replace(" ", "%20"))
        try:
            c, e, b = P.lire(u, timeout=60); s = b.decode("utf-8", "replace") if c == 200 else ""
        except R.Refus as x:
            print("[sa]", x, flush=True); L.garder(); return L, False
        except Exception as x:
            print("[sa] échec", type(x).__name__, flush=True); s = ""
        n += 1; ok = None
        if g != "f":
            r = lignes(s, g); ok = r or None
            for t in r or []:
                a = V.setdefault(t[4] or f"sans:{t[1]}:{t[0]}", ["", "", "", "", "", "", ""])
                for j, w in enumerate(t):
                    if j == 0 and g == "en":
                        a[6] = w
                    elif not a[j]:
                        a[j] = w
        elif re.search("رقم الترخيص|License Number", s):
            z = texte(s); m = re.search(r"(?:تاريخ انتهاء الترخيص|Expiry Date)\s*:?\s*([\d/.-]{8,10})", z); v = re.search(r"(?:المدينة|City)\s*:?\s*(.{0,60}?)\s*(?:رقم التواصل|Phone Number)", z)
            L.e["fiches"][V[k][1] or k] = [v.group(1).strip(" :") if v else "", m.group(1) if m else ""]; ok = True
        if ok:
            L.e["file"].pop(0); ech = 0
        else:
            ech += 1; L.e.setdefault("manques", {}); L.e["manques"][q] = L.e["manques"].get(q, 0) + 1
            if L.e["manques"][q] >= 3:
                L.e["file"].pop(0)
            if ech >= 12:
                print("[sa] douze pages de suite sans la forme attendue : arrêt", flush=True); L.garder(); return L, False
            time.sleep(10)


FORMES = [(r"^\s*مؤسس[ةه]|\bEST\b\.?|ESTABLISHMENT|\bFOUNDATION\b", "Establishment"), (r"مساهم[ةه] (?:مغلق|مقفل)|CLOSED JOINT|\bCJSC\b", "Closed Joint Stock Company"), (r"مساهم[ةه]|JOINT STOCK|\bJSC\b", "Joint Stock Company"),
          (r"شخص واحد|ONE PERSON|SINGLE PERSON", "Single Person Company"), (r"ذات مسؤولي[ةه]|ذات مسئولي[ةه]|محدود[ةه]|\bLTD\b|LIMITED|\bLLC\b|L\.L\.C", "Limited Liability Company"), (r"توصي[ةه]", "Limited Partnership"), (r"تضامن", "General Partnership")]


def forme(n):
    return next((f for m, f in FORMES if re.search(m, n, re.I)), None)


def date(s):
    m = re.fullmatch(r"(20\d\d)[/.-](\d\d?)[/.-](\d\d?)", s) ; m2 = None if m else re.fullmatch(r"(\d\d?)[/.-](\d\d?)[/.-](20\d\d)", s)
    a = m.groups() if m else m2.groups()[::-1] if m2 else None
    return "%04d-%02d-%02d" % tuple(map(int, a)) if a and int(a[1]) < 13 and int(a[2]) < 32 else None


def base_sfda(R, e):
    import collections
    G = collections.OrderedDict()
    for k, v in e["vus"].items():
        cr = re.sub(r"\D", "", v[1]); G.setdefault(cr if len(cr) == 10 else "SFDA-" + k, []).append((k, v))
    J = time.strftime("%Y-%m-%d"); O = []
    for num, L in G.items():
        n = next((v[0] for _, v in L if v[0]), "") or next((v[6] for _, v in L if v[6]), ""); en = next((v[6] for _, v in L if v[6] and v[6] != n), None)
        f = next((e["fiches"][c] for k, v in L for c in (v[1] or k,) if c in e["fiches"]), ["", ""]); d = date(f[1]); fb = forme(n) or forme(en or "")
        O.append({"id": f"sa:{num}", "pays": "sa", "numero": num, "nom": n, "forme_brute": fb, "statut": "actif" if d and d >= J else "autre", "date_debut": None, "date_fin": None, "code_postal": None, "ville": f[0] or None,
                  "activite_brute": " ; ".join(sorted({" / ".join(x for x in (v[3], v[2]) if x) for _, v in L})) or None, "source": SFDA, "licence": "licence non précisée", "individuelle": fb == "Establishment",
                  "x_nom_anglais": en, "x_licences": " ; ".join(k for k, v in L if v[4]), "x_nombre_licences": len(L), "x_echeance_licence": d})
    return R.pd.DataFrame(O)


def recolte(R):
    L, fini = lire_sfda(R, 4.4 * 3600)
    if any(q[:3] in ("ar:", "en:") for q in L.e["file"]):
        raise RuntimeError(f"listes non finies ({len(L.e['file'])} pages restantes), avancement gardé, base non touchée")
    d = base_sfda(R, L.e); d = d[d["nom"].fillna("") != ""].reset_index(drop=True)
    print("[sa] SFDA :", len(d), "établissements ; numéro de registre", int(d["numero"].str.fullmatch(r"\d{10}").sum()), "; premiers chiffres", d["numero"].str[:1].value_counts().to_dict(), "; statuts", d["statut"].value_counts().to_dict(),
          "; villes", int(d["ville"].notna().sum()), "; formes", d["forme_brute"].value_counts(dropna=False).to_dict(), "; échéances", d["x_echeance_licence"].str[:4].value_counts().to_dict(), "; manques", sum(v >= 3 for v in L.e.get("manques", {}).values()), flush=True)
    t = R.avec_ancienne("sa", d)
    R.ecrire("sa", t, {"source": SFDA, "licence": "licence non précisée", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "établissements autorisés dans l'alimentation, le médicament, les cosmétiques et les dispositifs médicaux ; actif : licence non échue ; villes et échéances " + ("complètes" if fini else "en cours de lecture")})


def structure(R, s):
    print("      th", [texte(x)[:30] for x in re.findall(r"(?s)<th[ >].*?</th>", s)][:20], "tr", len(re.findall("<tr", s)), "champs", re.findall(r"<(?:input|select)[^>]+name=.([^\"' ]+)", s)[:20],
          "pages", sorted({int(x) for x in re.findall(r"[?&;](?:page|p)=(\d+)", s)})[-3:], "scripts", [x[-70:] for x in re.findall(r"<script[^>]+src=.([^\"' ]+)", s)][-8:], "api", sorted(set(re.findall(r"[\"'](/?[\w/.:-]*api/[\w/.-]+)", s)))[:15])


def sonde(R):
    P = R.Poli()
    s = voir(R, P, "https://www.sfda.gov.sa/en/terms-of-use", n=0) or ""
    z = texte(s); print("   conditions :", [z[max(0, m.start() - 200):m.start() + 300] for m in list(re.finditer(r"(?i)copyright|reproduc|republish|re-use|scrap|robot", z))[:3]])
    s = voir(R, P, "https://www.sfda.gov.sa/en/open-data", n=0) or ""
    F = list(dict.fromkeys(re.findall(r'href="([^"]*/files/[^"]+\.(?:xlsx?|csv))"', s)))
    print("   fichiers", len(F))
    for u in F:
        if re.search("مصانع|مستودع|منش|شرك", urllib.parse.unquote(u)):
            print("   ", urllib.parse.unquote(u)[-80:])
            try:
                import io
                c, e, b = P.lire(urllib.parse.urljoin("https://www.sfda.gov.sa/", u)); d = R.pd.read_excel(io.BytesIO(b), dtype=str, header=None) if b[:2] in (b"PK", b"\xd0\xcf") else R.pd.read_csv(io.BytesIO(b), dtype=str, header=None, on_bad_lines="skip")
                print("     ", c, len(b), d.shape, [R.masque(x) if len(str(x)) > 30 else str(x) for x in d.iloc[0].tolist()][:15])
            except Exception as x:
                print("      ", type(x).__name__, str(x)[:80])
    for u, n in (("https://es.ncnp.gov.sa/v5/nonprofits", 5), ("https://es.ncnp.gov.sa/v5/nonprofits?page=2", 0), ("https://rega.gov.sa/organizations", 0), ("https://rega.gov.sa/organizations?page=2", 0), ("https://www.sama.gov.sa/ar-sa/Supervision/LicenseEntities/Pages/default.aspx", 30),
                 ("https://www.moh.gov.sa/Ministry/OpenData/Pages/Open-Data-Library.aspx", 40), ("https://tvtc.gov.sa/ar/OpenData/Pages/default.aspx", 30), ("https://public.scfhs.org.sa/", 10), ("https://sba.gov.sa/", 0), ("https://saso.gov.sa/", 0), ("https://cma.gov.sa/", 0), ("https://mewa.gov.sa/", 0),
                 ("https://momah.gov.sa/ar/open-data?page=1", 60), ("https://momah.gov.sa/ar/open-data?page=2", 60), ("https://etimad.sa/", 0), ("https://www.sfda.gov.sa/en/AllCosmeticList", 0), ("https://www.sfda.gov.sa/en/medical-equipment-list", 0), ("https://bluepages.com.sa/ar/directories", 5)):
        s = voir(R, P, u, n=n, mots=r"xlsx?\b|csv|pdf|licens|entit|رخص|مؤسس|شرك|منش")
        if s:
            structure(R, s)

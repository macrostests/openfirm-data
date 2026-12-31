"""Qatar : listes officielles réunies (CRA, QFCRA, bourse, QDB, ministère de la Santé). Le registre du commerce (MOCI) ne répond pas."""
import json, re, urllib.parse


import html as H
txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
MOPH = "https://www.moph.gov.qa/english/OurServices/eservices/Pages/Health-Facilities.aspx"


def champs(x):   # champs cachés et listes d'un formulaire ASP.NET
    f = {}
    for t in re.findall(r"<input\b[^>]*>", x):
        n = re.search(r'name="([^"]+)"', t); ty = re.search(r'type="([^"]+)"', t); v = re.search(r'value="([^"]*)"', t)
        if n and ty and ty.group(1).lower() == "hidden":
            f[H.unescape(n.group(1))] = H.unescape(v.group(1)) if v else ""
    for n, t in re.findall(r'(?s)<select[^>]*name="([^"]+)"(.*?)</select>', x):
        o = re.findall(r'<option([^>]*)value="([^"]*)"', t); f[H.unescape(n)] = H.unescape(next((v for a, v in o if "selected" in a), o[0][1] if o else ""))
    return f


CRA = "https://www.cra.gov.qa/en/Services/ICT-Business/ICT-Business-List/ICT-Business-Directory"
CLE = lambda n: re.sub(r"(WLL|LLC|QPSC|QSC|QFZLLC|SPC|COMPANY|CO|LTD|LIMITED)$", "", re.sub(r"[^\w]", "", re.sub(r"\(.*?\)", " ", str(n)).upper()))


def lire_cra(R, P):   # registre des entreprises du numérique (régulateur CRA) : numéro du registre du commerce publié
    import collections
    L, vus, etq, der, p = [], set(), collections.Counter(), 1, 1; trous = 0
    while p <= der and p <= 400:
        c, e, b = P.lire(f"{CRA}?page={p}"); x = b.decode("utf-8", "replace"); C = x.split('class="details-part"')[1:]
        if c != 200 or not C:
            print("[qa] cra : page", p, "HTTP", c, len(b), "sans fiche"); trous += 1; p += 1
            if trous > 2:
                break
            continue
        der = max([der] + [int(n) for n in re.findall(r"[?&]page=(\d+)", x)]); neuf = 0
        for t in C:
            s = {txt(a): txt(v) for a, v in re.findall(r'(?s)class="Subitem"[^>]*>\s*<p>(.*?)</p>\s*<h6>(.*?)</h6>', t)}; etq.update(s.keys())
            nom = txt((re.search(r"(?s)<h5[^>]*>(.*?)</h5>", t) or [0, ""])[1]); cr = next((v for k, v in s.items() if re.search(r"(?i)commercial reg", k)), "")
            act = list(dict.fromkeys(txt(a) for a in re.findall(r'(?s)class="bages-wraper"[^>]*>(.*?)</div>', t))); k = (nom, cr)
            if k not in vus:
                vus.add(k); neuf += 1; L.append({"nom": nom, "cr": re.sub(r"\s", "", cr), "act": act, "lic": next((v for q, v in s.items() if re.search(r"(?i)licen|permit", q)), "")})
        if not neuf:
            print("[qa] cra : page", p, "sans nouveauté, arrêt"); break
        p += 1
    print("[qa] cra :", len(L), "entreprises, pages lues", p - 1, "sur", der, "| champs", dict(etq), "| numéros RC", {R.masque(q["cr"]) for q in L}, flush=True)
    return [{"numero": q["cr"] if re.fullmatch(r"\d{1,7}(/\d+)?", q["cr"]) else "", "nom": q["nom"], "activite_brute": q["act"][0] if q["act"] else None, "x_activites": " ; ".join(q["act"]) or None, "x_licence_commerciale": q["lic"] or None, "source": "CRA (régulateur du numérique), annuaire des entreprises TIC"} for q in L]


def lire_qfcra(R, P):
    L = []
    for k in ("authorised", "dnfbp"):
        c, e, b = P.lire(f"https://www.qfcra.com/public_registers/search-{k}-firms"); x = b.decode("utf-8", "replace")
        for r in re.split(r"<tr[^>]*>", x[x.find('id="tableData"'):]):
            l = [txt(t) for t in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)]
            if len(l) >= 2 and l[0]:
                st = l[2] if len(l) > 4 else ""
                L.append({"numero": "QFC-" + l[1], "nom": l[0], "statut": "actif" if st == "Authorised" else "autre", "x_statut_agrement": st or None, "x_date_agrement": l[3] if len(l) > 4 else None, "activite_brute": "Services financiers" if k == "authorised" else "Profession désignée (DNFBP)", "source": "QFCRA, registre public des sociétés du Qatar Financial Centre"})
    print("[qa] qfcra :", len(L), R.pd.Series([q["x_statut_agrement"] for q in L]).value_counts().to_dict(), flush=True); return L


def lire_qe(R, P):
    c, e, b = P.lire("https://www.qe.com.qa/wp/mw_app/mw.php", data=b"f=MarketWatch", entetes={"Content-Type": "application/x-www-form-urlencoded"})
    L = [{"numero": "ISIN-" + str(q.get("ISIN") or q["Symbol"]), "nom": txt(q.get("CompanyLongEN") or q.get("CompanyEN")), "statut": "actif", "activite_brute": q.get("SectorEN"), "x_isin": q.get("ISIN"), "x_symbole": q.get("Symbol"), "x_nom_arabe": q.get("CompanyLongAR"), "source": "Qatar Stock Exchange, sociétés cotées"} for q in json.loads(b)["rows"] if q.get("CompType") in ("COMP", "QFC")]
    print("[qa] bourse :", len(L), flush=True); return L


def lire_qdb(R, P):   # ni dirigeant, ni téléphone, ni adresse électronique
    c, e, b = P.lire("https://www.qdb.qa/en/develop-your-business/access-to-global-markets/exporters-directory")
    d = json.loads(re.search(r'(?s)<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', b.decode("utf-8", "replace")).group(1))
    s = [q for q in d["props"]["pageProps"]["layoutData"]["sitecore"]["route"]["placeholders"]["jss-main"] if "exporter-set" in (q.get("fields") or {})][0]["fields"]["exporter-set"]; L = []
    for q in s:
        f = q["fields"]; v = lambda k: txt(str((f.get(k) or {}).get("value") or "")) if isinstance(f.get(k), dict) else ""
        tags = [txt(str(((t.get("fields") or {}).get("tag-name") or (t.get("fields") or {}).get("title") or {}).get("value") or t.get("displayName") or "")) for t in (f.get("exporter-category-tags") or []) if isinstance(t, dict)] if isinstance(f.get("exporter-category-tags"), list) else [v("exporter-category-tags")]
        L.append({"numero": "QDB-" + str(q["id"]).strip("{}").lower()[:13], "nom": v("exporter-name"), "activite_brute": next((t for t in tags if t), None), "x_type": v("exporter-type") or None, "x_adresse": v("address-value") or None, "x_codes_douaniers": v("hs-code-value") or None, "source": "Qatar Development Bank, annuaire des exportateurs"})
    print("[qa] exportateurs :", len(L), "avec secteur", sum(1 for q in L if q["activite_brute"]), flush=True); return L


def lire_moph(R, P):   # pages suivantes par les boutons du formulaire public, une à une
    import hashlib
    c, e, b = P.lire(MOPH); x = b.decode("utf-8", "replace"); L = {}; p = 1; total = vide = 0
    while p <= 400:
        n0 = len(L)
        for t in x.split("abroad-list-item")[1:]:
            total += 1
            nom, ty = (txt((re.search(rf"(?s)<{h}[^>]*>(.*?)</{h}>", t) or [0, ""])[1]) for h in ("h4", "h5")); zone = txt((re.search(r'(?s)fa-hospital".*?<span[^>]*>(.*?)</span>', t) or [0, ""])[1])
            if nom:
                L.setdefault(nom.upper(), {"numero": "MOPH-" + hashlib.sha1(nom.upper().encode()).hexdigest()[:12], "nom": nom, "activite_brute": ty or "Établissement de santé", "source": "Ministère de la Santé publique, établissements de santé"})
        G = [(H.unescape(h), txt(t)) for h, t in re.findall(r'(?s)<a\b[^>]*href="(javascript:WebForm_DoP[^"]*(?:rptPaging|lnk)[^"]*)"[^>]*>(.*?)</a>', x)]
        if p == 1:
            print("[qa] santé : boutons", [(re.sub(r".*?ctl00\$rpt", "rpt", re.search(r'"([^"]+)"', h).group(1)), t[:12]) for h, t in G], flush=True)
        g = next((h for h, t in G if t == str(p + 1)), None) or next((h for h, t in G if "lbtnNext" in h), None)
        vide = vide + 1 if len(L) == n0 else 0
        if p < 8:
            print("[qa] santé : page", p, "fiches", total, "noms", len(L), "numéros de page", [t for h, t in G], flush=True)
        if not g or vide > 5:
            break
        f = champs(x); f["__EVENTTARGET"] = re.search(r'"([^"]+)"', g).group(1); f["__EVENTARGUMENT"] = ""
        c, e, b = P.lire(MOPH, data=urllib.parse.urlencode(f).encode(), entetes={"Content-Type": "application/x-www-form-urlencoded"}); x = b.decode("utf-8", "replace"); p += 1
        if c != 200:
            print("[qa] santé : HTTP", c); break
    print("[qa] santé :", len(L), "noms,", total, "fiches,", p, "pages", flush=True); return list(L.values())


def assembler(R):
    P = R.Poli(); T = []
    for f in (lire_cra, lire_qfcra, lire_qe, lire_qdb, lire_moph):
        try:
            T += f(R, P)
        except Exception as z:
            print(f"[qa] {f.__name__} : {type(z).__name__} {str(z)[:160]}", flush=True)
    vus, S = {}, []
    for q in T:   # une société lue dans deux listes : une seule ligne, la première source prime
        k = CLE(q["nom"])
        if len(k) < 2:
            continue
        if not q["numero"]:
            import hashlib; q["numero"] = "CRA-" + hashlib.sha1(k.encode()).hexdigest()[:12]
        if k in vus:
            for c, v in q.items():
                if v and not vus[k].get(c):
                    vus[k][c] = v
            if q.get("statut") == "actif":
                vus[k]["statut"] = "actif"
            continue
        vus[k] = q; S.append(q)
    d = R.pd.DataFrame(S).drop_duplicates("numero"); d["pays"] = "qa"; d["id"] = "qa:" + d["numero"]; d["statut"] = d["statut"].fillna("autre"); d["licence"] = "licence non précisée"; d["individuelle"] = False
    d["numero_registre"] = d["numero"].where(d["source"].str.startswith("CRA") & ~d["numero"].str.startswith("CRA-")); print("[qa] réunion :", len(T), "lignes lues,", len(d), "sociétés", d["source"].value_counts().to_dict(), "| avec numéro du registre du commerce", int(d["numero_registre"].notna().sum()), "| noms vides", int((d["nom"] == "").sum()), flush=True)
    return d


def sonde(R):
    assembler(R)


def recolte(R):
    d = assembler(R)
    if d["source"].nunique() < 4 or len(d) < 400:
        raise RuntimeError("lecture incomplète, rien n'est écrit")
    R.ecrire("qa", R.avec_ancienne("qa", d), {"source": "CRA, QFCRA, Qatar Stock Exchange, Qatar Development Bank, ministère de la Santé, GLEIF", "licence": "licence non précisée (GLEIF : CC0)", "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "listes officielles réunies ; le registre du commerce (MOCI) n'est pas lisible"})

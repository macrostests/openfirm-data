"""Qatar : listes officielles réunies (QFCRA, bourse, QDB). Le registre du commerce (MOCI) ne répond pas ; CRA et ministère de la Santé coupent la lecture après quelques pages : non lus."""
import html as H, json, re, urllib.parse



txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", s or ""))).strip()
CLE = lambda n: re.sub(r"(WLL|LLC|QPSC|QSC|QFZLLC|SPC|COMPANY|CO|LTD|LIMITED)$", "", re.sub(r"[^\w]", "", re.sub(r"\(.*?\)", " ", str(n)).upper()))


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


def assembler(R):
    P = R.Poli(); T = []
    for f in (lire_qfcra, lire_qe, lire_qdb):
        try:
            T += f(R, P)
        except Exception as z:
            print(f"[qa] {f.__name__} : {type(z).__name__} {str(z)[:160]}", flush=True)
    vus, S = {}, []
    for q in T:   # une société lue dans deux listes : une seule ligne, la première source prime
        k = CLE(q["nom"])
        if len(k) < 2:
            continue
        if k in vus:
            for c, v in q.items():
                if v and not vus[k].get(c):
                    vus[k][c] = v
            if q.get("statut") == "actif":
                vus[k]["statut"] = "actif"
            continue
        vus[k] = q; S.append(q)
    d = R.pd.DataFrame(S).drop_duplicates("numero"); d["pays"] = "qa"; d["id"] = "qa:" + d["numero"]; d["statut"] = d["statut"].fillna("autre"); d["licence"] = "licence non précisée"; d["individuelle"] = False
    print("[qa] réunion :", len(T), "lignes lues,", len(d), "sociétés", d["source"].value_counts().to_dict(), "| noms vides", int((d["nom"] == "").sum()), flush=True)
    return d


def sonde(R):
    assembler(R)


def recolte(R):
    d = assembler(R)
    if d["source"].nunique() < 3 or len(d) < 400:
        raise RuntimeError("lecture incomplète, rien n'est écrit")
    R.ecrire("qa", R.avec_ancienne("qa", d), {"source": "QFCRA, Qatar Stock Exchange, Qatar Development Bank, GLEIF", "licence": "licence non précisée (GLEIF : CC0)", "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "listes officielles réunies ; le registre du commerce (MOCI) n'est pas lisible"})

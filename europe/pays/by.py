import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 40), **k)
    except R.Refus as x:
        print("[by] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[by] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[by]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif, base=""):
    L = sorted(set(re.findall(r'(?i)href="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:40], flush=True); return L


SPD, COL = "https://tech.eaeunion.org/spd2", "kbdallread.service-prop-35_1-conformityDocDetailsType"


def _dem(R, P, ch, q, t=170):
    import time
    d = time.time()
    try:
        c, e, b = P.lire(SPD + ch, data=json.dumps(q).encode(), entetes={"Content-Type": "text/plain", "Accept": "application/json"}, timeout=t)
    except Exception as x:
        print("[by] EAEU", type(x).__name__, str(x)[:120], f"{time.time() - d:.0f} s", flush=True); return None
    print("[by] EAEU", c, len(b), f"{time.time() - d:.1f} s", b.decode("utf-8", "replace")[:200] if c != 200 else "", flush=True)
    return json.loads(b).get("result") if c == 200 else None


FORMES = [(r"ОБЩЕСТВО С ДОПОЛНИТЕЛЬНОЙ ОТВЕТСТВЕННОСТЬЮ", "ОДО"), (r"ОБЩЕСТВО С ОГРАНИЧЕНН?ОЙ ОТВЕТСТВЕННОСТЬЮ", "ООО"), (r"ЗАКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО", "ЗАО"), (r"ОТКРЫТОЕ АКЦИОНЕРНОЕ ОБЩЕСТВО", "ОАО"),
          (r"ИНДИВИДУАЛЬНЫЙ ПРЕДПРИНИМАТЕЛЬ", "ИП"), (r"УНИТАРНОЕ ПРЕДПРИЯТИЕ", "УП"), (r"ПРОИЗВОДСТВЕННОЕ", "П"), (r"ПРЕДПРИЯТИЕ", "П"), (r"СЕЛЬСКОХОЗЯЙСТВЕННОЕ", "С"), (r"РЕСПУБЛИКАНСКОЕ", "Р"),
          (r"КОММУНАЛЬНОЕ", "К"), (r"ИНОСТРАННОЕ", "И"), (r"СОВМЕСТНОЕ", "С"), (r"ТОРГОВОЕ", "Т"), (r"ДОЧЕРНЕЕ", "Д"), (r"ЧАСТНОЕ", "Ч")]
IND = r"^(?:ИП|И\.\s?П\.|ИНДИВ\S* ПРЕДПР\S*|ПРЕДПРИНИМАТЕЛЬ|ГР\.|ГРАЖДАН(?:ИН|КА)|ФИЗ\S* ЛИЦО|РЕМЕСЛЕННИК|САМОЗАНЯТ\S*)(?=[\s\"«,.:]|$)|(?:^|[\s,(])(?:ИП|ИНДИВИДУАЛЬНЫЙ ПРЕДПРИНИМАТЕЛЬ)[\s)]*$"
PATR = r"(?:ВИЧ|ВНА|ЧНА|ШНА|ОГЛЫ|КЫЗЫ)\s*$"
SOC = r"(?<!\w)(?:ОДО|ОАО|ООО|СП|ЗАО|СЗАО|ИООО|СООО|\w{0,6}УП|УЧРЕЖД\S*|ПРЕДПРИЯТИ\S*|ОБЩЕСТВ\S*|КОМПАНИ\S*|ФИЛИАЛ|ЗАВОД|ФАБРИКА|LTD|LLC|GMBH|КООПЕРАТИВ|ХОЗЯЙСТВО|ТОВАРИЩЕСТВО)(?!\w)"
SOURCE = "Commission économique eurasiatique, registre unique des certificats et déclarations de conformité (documents délivrés au Bélarus)"
LICENCE = "licence non précisée (registre public officiel de l'UEEA)"


def _nom(v):
    return re.sub(r"\s+", " ", str(v or "").replace("\u00a0", " ")).strip(" ,;")


def _cle(n):
    n = re.sub(r"\s+", " ", n.upper().replace("Ё", "Е"))
    for a, b in FORMES:
        n = re.sub(a, b, n)
    return re.sub(r"[^\w]", "", n)


def _un(v):
    v = v[0] if isinstance(v, list) and v else v
    return None if isinstance(v, (list, dict)) else v


def lire(R, P):
    """Demandeurs et fabricants biélorusses des certificats et déclarations de conformité : nom, UNP s'il est donné, ville, code postal, rue ; jamais de personne ni de contact. Lots dans l'ordre des identifiants (un filtre par date ou un regroupement complet dépasse trois minutes chez eux)."""
    import time
    F = "technicalRegulationObjectDetails.manufacturerDetails"; AD = ("cityName", "settlementName", "postCode", "regionName", "districtName", "streetName", "buildingNumberId", "unifiedCountryCode"); G = {}
    proj = {"docStartDate": 1, **{f"{b}.{c}": 1 for b in ("applicantDetails", F) for c in ("businessEntityName", "businessEntityId", "businessEntityTypeName", "unifiedCountryCode")}, **{f"applicantDetails.subjectAddressDetails.{c}": 1 for c in AD}, **{f"{F}.addressV4Details.{c}": 1 for c in AD}}
    code = lambda o: (o.get("unifiedCountryCode") or {}).get("value") if isinstance(o.get("unifiedCountryCode"), dict) else None

    def dem(q):
        for e in range(4):
            r = _dem(R, P, f"/aggregate?collection={COL}", q, t=240)
            if r is not None:
                return r
            time.sleep(60 * (e + 1))
        return None

    def noter(o, ad, qui, jour):
        a = o.get(ad) or {}; a = a[0] if isinstance(a, list) and a else a; a = a if isinstance(a, dict) else {}; i = o.get("businessEntityId"); i = i[0] if isinstance(i, list) and i else i
        l = {"nom": _nom(_un(o.get("businessEntityName"))), "unp": _un(i.get("value")) if isinstance(i, dict) else _un(i), "type": _un(o.get("businessEntityTypeName")), "pays_dem": code(o) or code(a), "role": qui, "ville": _un(a.get("cityName")) or _un(a.get("settlementName")), "cp": _un(a.get("postCode")),
             "region": _un(a.get("regionName")), "district": _un(a.get("districtName")), "rue": _un(a.get("streetName")), "no": _un(a.get("buildingNumberId"))}
        c = (l["nom"], l["unp"], l["pays_dem"], qui, l["ville"], l["cp"]); v = G.setdefault(c, {**l, "docs": 0, "dernier": ""}); v["docs"] += 1
        if jour >= v["dernier"]:
            v.update(l); v["dernier"] = jour

    def ranger(r, delivre_by):
        for x in r:
            d = x.get("docStartDate"); jour = str((d.get("$date") if isinstance(d, dict) else d) or "")[:10]; a = x.get("applicantDetails"); a = a[0] if isinstance(a, list) and a else a
            if isinstance(a, dict) and (delivre_by or code(a) == "BY"):
                noter(a, "subjectAddressDetails", "demandeur", jour)
            f = (x.get("technicalRegulationObjectDetails") or {}); f = f[0] if isinstance(f, list) and f else f; f = f.get("manufacturerDetails") if isinstance(f, dict) else None
            for m in f if isinstance(f, list) else [f]:
                if isinstance(m, dict) and code(m) == "BY":
                    noter(m, "addressV4Details", "fabricant", jour)
    der, n, k = None, 0, 0
    while True:   # 1. documents délivrés au Bélarus
        r = dem([{"$match": {"unifiedCountryCode.value": "BY", **({"_id": {"$gt": der}} if der else {})}}, {"$sort": {"_id": 1}}, {"$limit": 5000}, {"$project": proj}])
        if r is None:
            raise RuntimeError("by : registre de l'UEEA sans réponse, rien n'est écrit")
        if not r:
            break
        ranger(r, True); n += len(r); der = r[-1]["_id"]; k += 1
        if k % 20 == 0:
            print(f"[by] {n} documents biélorusses, {len(G)} groupes", flush=True)
    print(f"[by] documents délivrés au Bélarus : {n}, {len(G)} groupes", flush=True)
    der, k, n, complet, t0 = None, 0, 0, False, time.time()
    while time.time() - t0 < 3 * 3600:   # 2. documents des autres pays : seulement ceux d'un demandeur ou d'un fabricant biélorusse
        b = {"_id": {"$gt": der}} if der else {}
        f = dem([{"$match": b}, {"$sort": {"_id": 1}}, {"$skip": 39999}, {"$limit": 1}, {"$project": {"_id": 1}}])
        if f is None:
            break
        fin = f[0]["_id"] if f else None; z = {"_id": {**({"$gt": der} if der else {}), **({"$lte": fin} if fin else {})}}; z = z if z["_id"] else {}
        r = dem([{"$match": z}, {"$match": {"unifiedCountryCode.value": {"$ne": "BY"}, "$or": [{"applicantDetails.unifiedCountryCode.value": "BY"}, {F + ".unifiedCountryCode.value": "BY"}]}}, {"$project": proj}])
        if r is None:
            break
        ranger(r, False); n += len(r); k += 1; der = fin
        if k % 20 == 0:
            print(f"[by] autres pays : {k * 40000} documents parcourus, {n} retenus, {len(G)} groupes", flush=True)
        if fin is None:
            complet = True; break
    print(f"[by] autres pays : fini={complet}, {k} lots, {n} documents retenus, {len(G)} groupes", flush=True)
    return R.pd.DataFrame(list(G.values()))


def _forme_nom(x):
    x = x.upper()
    for a, b in FORMES[:5]:
        if re.search(a, x):
            return b
    m = re.search(r"(?<!\w)(СООО|ИООО|ООО|ОДО|ОАО|СЗАО|ЗАО|[А-Я]{0,6}УП|ИП|КФХ|КХ|СПК)(?!\w)", x)
    return m.group(1) if m else ("УП" if "УНИТАРН" in x else None)


def base(R, d):
    import hashlib
    pd = R.pd; print("[by] groupes", len(d), "| pays", d["pays_dem"].fillna("absent").value_counts().head(8).to_dict(), flush=True)
    cp = d["cp"].fillna("").astype(str).str.replace(r"\D", "", regex=True); ok = cp.str.fullmatch(r"2[0-4]\d{4}"); by = d["pays_dem"].eq("BY") | (d["pays_dem"].isna() & (ok | (cp.str.len() != 6)))
    print("[by] codes postaux étrangers sans pays :", int((d["pays_dem"].isna() & ~by).sum()), "| longueurs", cp.str.len().value_counts().head(6).to_dict(), flush=True)
    d = d.assign(cp=cp.where(ok))[by & (d["nom"].str.len() > 2) & ~d["nom"].str.fullmatch(r"[\d\W]*")].copy()
    d["unp"] = d["unp"].fillna("").astype(str).str.strip().str.upper(); d.loc[~d["unp"].str.fullmatch(r"\d{9}|[A-Z]{2}\d{7}"), "unp"] = None
    d["cle"] = d["nom"].map(_cle); d = d[d["cle"].str.len() > 2]
    u = d.dropna(subset=["unp"]).groupby("cle")["unp"].agg(lambda s: s.value_counts().index[0]); d["unp"] = d["unp"].fillna(d["cle"].map(u))
    d["numero"] = d["unp"].fillna("N" + d["cle"].map(lambda k: hashlib.sha1(k.encode()).hexdigest()[:12].upper()))
    n = d.groupby("numero")["docs"].sum(); der = d.groupby("numero")["dernier"].max(); r = d.groupby("numero")["role"].agg(lambda s: ", ".join(sorted(set(s))))
    d = d.sort_values(["dernier", "docs"], ascending=False); g = d.groupby("numero", sort=True)[["nom", "ville", "cp", "region", "district", "rue", "no", "type"]].first().reset_index()
    h = g["nom"].str.upper()
    ind = h.str.contains(IND, regex=True) | (h.str.contains(PATR, regex=True) & ~h.str.contains(SOC, regex=True) & (h.str.split().str.len() <= 5)) | g["numero"].str.fullmatch(r"[A-Z]{2}\d{7}") | g["type"].fillna("").astype(str).str.contains(r"(?i)предпринимател|физическ")
    o = pd.DataFrame({"id": "by:" + g["numero"], "pays": "by", "numero": g["numero"], "nom": g["nom"], "forme_brute": g["nom"].map(_forme_nom), "statut": "autre", "date_debut": None, "date_fin": None, "code_postal": g["cp"], "ville": g["ville"].map(_nom).replace("", None),
                      "activite_brute": None, "source": SOURCE, "licence": LICENCE, "individuelle": ind.astype(bool)})
    ad = [_nom(" ".join(str(v) for v in t if isinstance(v, str))) or None for t in zip(g["rue"], g["no"])]
    o["x_adresse"] = pd.Series(ad, index=o.index).where(~ind); o["x_region"] = g["region"].where(~ind); o["x_district"] = g["district"].where(~ind)
    o["x_documents_conformite"] = g["numero"].map(n).astype(str); o["x_dernier_document"] = g["numero"].map(der).replace("", None); o["x_role"] = g["numero"].map(r)
    print("[by] base", len(o), "| numéros UNP", int(o["numero"].str.fullmatch(r"\d{9}").sum()), "| individuelles", int(ind.sum()), "| formes", o["forme_brute"].fillna("aucune").value_counts().head(14).to_dict(), "| villes", int(o["ville"].notna().sum()), "| codes postaux", int(o["code_postal"].notna().sum()), "| identifiants uniques", o["id"].is_unique, flush=True)
    return o


def recolte(R):
    # Registre des sociétés (egr.gov.by) muet depuis nos accès ; registre des contribuables (grp.nalog.gov.by) : 429 après cinq demandes, ne plus l'interroger ; registre des PME : captcha.
    import time
    o = base(R, lire(R, R.Poli())); neuf = len(o); o = R.avec_ancienne("by", o); print("[by] lues", neuf, "| avec la base d'avant", len(o), flush=True)
    R.ecrire("by", o, {"source": SOURCE, "licence": LICENCE, "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "demandeurs et fabricants biélorusses de documents de conformité, statut inconnu ; ce n'est pas le registre des sociétés ; sans UNP, le numéro est une empreinte du nom"})


def sonde(R):
    # 31.12, déjà vus : justbel.info (annonces de liquidation) : recherche ouverte par dates, mais robots.txt de core.justbel.info interdit la lecture ; data.gov.by, mart, bankrot, icetrade, goszakupki : muets.
    P = R.Poli(); r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "BY"}}, {"$count": "n"}]); print("[by] documents délivrés au Bélarus :", r, flush=True)
    B = "https://lkfl.portal.nalog.gov.by/debtor/debtoa/"; b = _essai(R, P, B + "debtoa.nocache.js?v=1.0.32").decode("utf-8", "replace"); H = sorted(set(re.findall(r"'([0-9A-F]{32})'", b))); print("    versions", len(H), flush=True)
    for h in H[:1]:
        t = _essai(R, P, B + h + ".cache.js").decode("utf-8", "replace"); print("    captcha", len(re.findall("(?i)captcha", t)), "| textes", [x[:160] for x in sorted(set(re.findall(r"'([^']*[а-я]{4}[^']*)'", t)))][:70], flush=True)
        print("    adresses", sorted(set(re.findall(r"'([\w/.?=&-]*(?:\.xls|\.csv|\.zip|[Dd]ownload|[Ss]ervlet|[Rr]eport|Service)[\w/.?=&-]*)'", t)))[:40], flush=True)
    try:
        R.telecharger("https://core.justbel.info/robots.txt", "/tmp/r.txt"); print("    règles de core.justbel.info :", re.sub(r"\s+", " ", open("/tmp/r.txt").read()), flush=True)
    except Exception as x:
        print("   ", type(x).__name__, flush=True)

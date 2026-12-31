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
    """Demandeurs et fabricants biélorusses des certificats et déclarations de conformité, regroupés : nom, ville, code postal, rue, numéro ; jamais de personne ni de contact."""
    L = []
    for x in ("tout",):   # un filtre par date change d'index chez eux et dépasse trois minutes ; tout d'un coup répond en vingt secondes
        for qui, ch, pre in (("demandeur", "$applicantDetails.", []),
                             ("fabricant", "$f.", [{"$project": {"f": "$technicalRegulationObjectDetails.manufacturerDetails", "docStartDate": 1}}, {"$unwind": "$f"}, {"$match": {"f.unifiedCountryCode.value": "BY"}}])):
            g = {"n": ch + "businessEntityName", "i": ch + "businessEntityId.value", "t": ch + "businessEntityTypeName", "p": ch + "unifiedCountryCode.value"}
            garde = {"a." + k: 1 for k in ("cityName", "settlementName", "postCode", "regionName", "districtName", "streetName", "buildingNumberId", "unifiedCountryCode")}
            r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"unifiedCountryCode.value": "BY"}}, *pre, {"$group": {"_id": g, "c": {"$sum": 1}, "d": {"$max": "$docStartDate"}, "a": {"$last": ch + ("subjectAddressDetails" if qui == "demandeur" else "addressV4Details")}}}, {"$project": {"c": 1, "d": 1, **garde}}])
            if r is None:
                raise RuntimeError(f"by : {qui} : pas de réponse, rien n'est écrit")
            print(f"[by] {qui} {x} : {len(r)} groupes, {sum(z['c'] for z in r)} documents", flush=True)
            for z in r:
                i = z["_id"]; a = z.get("a") or {}; a = a[0] if isinstance(a, list) and a else a; a = a if isinstance(a, dict) else {}
                d = z.get("d"); d = d.get("$date") if isinstance(d, dict) else d; p = a.get("unifiedCountryCode")
                L.append({"nom": _nom(_un(i.get("n"))), "unp": _un(i.get("i")), "type": _un(i.get("t")), "pays_dem": _un(i.get("p")) or (p.get("value") if isinstance(p, dict) else None), "docs": z["c"], "dernier": str(d or "")[:10], "role": qui,
                          "ville": _un(a.get("cityName")) or _un(a.get("settlementName")), "cp": _un(a.get("postCode")), "region": _un(a.get("regionName")), "district": _un(a.get("districtName")), "rue": _un(a.get("streetName")), "no": _un(a.get("buildingNumberId"))})
    return R.pd.DataFrame(L)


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
    P = R.Poli(); M = {"unifiedCountryCode.value": "BY"}; proj = {"docStartDate": 1, "applicantDetails.businessEntityName": 1, "applicantDetails.subjectAddressDetails.cityName": 1}; der = None
    for lim in (1000, 5000, 5000):   # par identifiant croissant
        r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {**M, **({"_id": {"$gt": der}} if der else {})}}, {"$sort": {"_id": 1}}, {"$limit": lim}, {"$project": proj}])
        print("[by] tri", lim, len(r or []), flush=True); der = r[-1]["_id"] if r else der
    for sk in (0, 5000, 300000):
        r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": M}, {"$skip": sk}, {"$limit": 5000}, {"$project": proj}]); print("[by] saut", sk, len(r or []), flush=True)
    r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": M}, {"$group": {"_id": {"n": "$applicantDetails.businessEntityName"}, "c": {"$sum": 1}}}]); print("[by] noms", len(r or []), sum(x["c"] for x in r or []), flush=True)
    if r:
        N = [x["_id"].get("n") for x in r if x["_id"].get("n")][:100]
        r = _dem(R, P, f"/aggregate?collection={COL}", [{"$match": {"applicantDetails.businessEntityName": {"$in": N}}}, {"$group": {"_id": "$applicantDetails.businessEntityName", "d": {"$max": "$docStartDate"}, "a": {"$first": "$applicantDetails.subjectAddressDetails"}}}]); print("[by] par noms", len(r or []), flush=True)

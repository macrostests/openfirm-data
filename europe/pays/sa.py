"""Arabie saoudite : le registre du commerce est fermé. Base réunie : fichiers ouverts de la SFDA (cosmétiques 2022, entrepôts), LEI, et sociétés déjà connues.
Listes en ligne non lues, leurs conditions interdisent la copie : établissements autorisés (SFDA), entités sans but lucratif (NCNP)."""
import hashlib, html, io, re, time, urllib.parse


def texte(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", s)))).strip()


FORMES = [(r"^\s*مؤسس[ةه]|\bEST\b\.?|ESTABLISHMENT|\bFOUNDATION\b", "Establishment"), (r"مساهم[ةه] (?:مغلق|مقفل)|CLOSED JOINT|\bCJSC\b", "Closed Joint Stock Company"), (r"مساهم[ةه]|JOINT STOCK|\bJSC\b", "Joint Stock Company"),
          (r"شخص واحد|ONE PERSON|SINGLE PERSON", "Single Person Company"), (r"ذات مسؤولي[ةه]|ذات مسئولي[ةه]|محدود[ةه]|\bLTD\b|LIMITED|\bLLC\b|L\.L\.C", "Limited Liability Company"), (r"توصي[ةه]", "Limited Partnership"), (r"تضامن", "General Partnership")]


def forme(n):
    return next((f for m, f in FORMES if re.search(m, n, re.I)), None)


def ouvertes(R, P):   # fichiers de la page « données ouvertes » de la SFDA seulement ; la recherche d'établissements du même site interdit la copie : non lue
    s = P.lire("https://www.sfda.gov.sa/en/open-data")[2].decode("utf-8", "replace"); D = {}
    for u in dict.fromkeys(re.findall(r'href="([^"]*/files/[^"]+\.xlsx?)"', s)):
        n = urllib.parse.unquote(u)
        if re.search("مصانع التجميل|المستودعات", n):
            c, e, b = P.lire(urllib.parse.urljoin("https://www.sfda.gov.sa/", u)); D["m" if "المستودعات" in n else "c"] = R.pd.read_excel(io.BytesIO(b), dtype=str)
    return D


def cle(s):   # rapprochement prudent : lettres seulement, variantes d'écriture arabes réunies
    s = re.sub(r"[\u064b-\u065f\u0640]", "", str(s or "").upper()); s = re.sub("[أإآٱ]", "ا", s).replace("ة", "ه").replace("ى", "ي")
    return re.sub(r"[\W_]+", "", s)


def region(s):
    s = re.sub("[أإآ]", "ا", str(s or "")).replace("ة", "ه").replace("ـ", "")
    return next((r for m, r in ((r"رياض|Riyadh", "Riyadh"), (r"مك|Makkah", "Makkah"), (r"شرقي|Eastern", "Eastern Province"), (r"مدينه|Madinah", "Madinah"), (r"قصيم|Qassim", "Qassim"), (r"عسير|Asir", "Asir"), (r"جازان|جيزان|Jazan", "Jazan"), (r"نجران|Najran", "Najran"),
                                (r"تبوك|Tabuk", "Tabuk"), (r"حائل|حايل|Hail", "Hail"), (r"جوف|Jawf", "Jawf"), (r"حدود|شمالي|Northern", "Northern Borders"), (r"باحه|Baha", "Al Bahah")) if re.search(m, s)), None)


def recolte(R):
    P = R.Poli(); D = ouvertes(R, P); c, m = D["c"].fillna(""), D["m"].fillna(""); G = {}; net = lambda x: re.sub(r"\s+", " ", str(x or "")).strip()
    for F, L in ((c, "Cosmétiques"), (m, "Entrepôt de médicaments ou de cosmétiques")):
        for t in F.to_dict("records"):
            W = "WarehouseArabicName" in t; n = net(t["WarehouseArabicName" if W else "EstablishmentArabicName"]); e = net(t["WarehouseEnglishName" if W else "EstablishmentEnglishName"]); g = region(t["WarehouseProvince" if W else "AddressProvinceEnglish"])
            if not cle(n or e):
                continue
            q = G.setdefault((cle(n or e), g), {"nom": n or e, "en": e, "act": [], "type": "", "orig": "", "ent": set()})
            if L not in q["act"]:
                q["act"].append(L)
            q["en"] = q["en"] or e; q["type"] = q["type"] or t.get("OrganizationTypeEnglish", ""); q["orig"] = q["orig"] or t.get("OrganizationOriginEnglish", "")
            if W and t["WarehouseCity"]:
                q["ent"].add(net(t["WarehouseCity"]))
    O = []
    for (k, g), q in G.items():
        num = "SFDA-" + hashlib.sha1(f"{k}|{g}".encode()).hexdigest()[:12].upper(); fb = "Establishment" if q["type"].startswith("Indiv") else forme(q["nom"]) or forme(q["en"])
        if q["type"] == "Company" and fb in (None, "Establishment"):
            fb = "(société, forme non précisée)"
        O.append({"id": "sa:" + num, "pays": "sa", "numero": num, "nom": q["nom"], "forme_brute": fb, "statut": "autre", "activite_brute": " ; ".join(q["act"]), "source": "Saudi Food and Drug Authority (SFDA), données ouvertes", "licence": "données ouvertes sans restriction (page de la SFDA), licence non précisée",
                  "individuelle": fb == "Establishment", "x_nom_anglais": q["en"] or None, "x_region": g, "x_origine_capital": q["orig"] or None, "x_villes_entrepots": " ; ".join(sorted(q["ent"])) or None})
    d = R.pd.DataFrame(O); d = d.reindex(columns=R.COLS + [x for x in d.columns if x.startswith("x_")]); n0 = len(d)
    print("[sa] SFDA :", len(c), "+", len(m), "lignes,", n0, "établissements ; identifiants distincts", d["id"].nunique(), "; noms distincts", d["nom"].map(cle).nunique(), "; formes", d["forme_brute"].value_counts(dropna=False).to_dict(), "; régions absentes", int(d["x_region"].isna().sum()), flush=True)
    d = R.avec_gleif("sa", d); s = d.iloc[:n0].copy(); g = d.iloc[n0:].copy()   # même société sous son nom anglais : le LEI passe sur la ligne de la SFDA
    a = s["x_nom_anglais"].map(cle); u = ~a.duplicated(keep=False) & a.str.len().gt(5) & s["lei"].isna(); I = dict(zip(a[u], s.index[u])); k = g["nom"].map(cle); ote = []
    for j, q in k[~k.duplicated(keep=False)].items():
        if q in I:
            for x in ("lei", "numero_registre", "statut", "ville"):
                s.loc[I[q], x] = g.loc[j, x]
            ote.append(j)
    d = R.pd.concat([s, g.drop(index=ote)], ignore_index=True); print("[sa] reliées par le nom anglais :", len(ote), flush=True)
    d["individuelle"] = d["individuelle"].eq(True); d = R.avec_ancienne("sa", d); d["individuelle"] = d["individuelle"].eq(True)
    print("[sa] total", len(d), "; doublons d'id", int(d["id"].duplicated().sum()), "; sans nom", int(d["nom"].isna().sum()), "; sources", d["source"].value_counts().to_dict(), "; statuts", d["statut"].value_counts().to_dict(), "; colonnes", {x: int(d[x].notna().sum()) for x in d.columns}, flush=True)
    if n0 < 7500 or d["id"].duplicated().any():
        raise RuntimeError("fichiers incomplets ou identifiants en double, rien n'est écrit")
    R.ecrire("sa", d, {"source": "SFDA (données ouvertes) ; GLEIF", "licence": "SFDA : données ouvertes sans restriction, licence non précisée ; GLEIF : CC0", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True,
                       "note": "listes de la SFDA (cosmétiques 2022, entrepôts, publiées en décembre 2023) et sociétés ayant un LEI ; le registre du commerce est fermé ; statut inconnu pour la SFDA"})


def sonde(R):   # les deux fichiers sont-ils toujours là, avec les mêmes colonnes ?
    for c, d in ouvertes(R, R.Poli()).items():
        print("  SFDA", c, len(d), {x: (int(d[x].notna().sum()), int(d[x].nunique())) for x in d.columns})

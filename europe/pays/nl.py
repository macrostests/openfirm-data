"""Pays-Bas : listes officielles ouvertes d'entreprises (le registre KVK est payant)."""
import json, re, time, urllib.parse, urllib.error, html

DOC = re.compile(r'(?i)(?:href|src|data-href)="([^"]+?(?:\.(?:xlsx?|csv|ods|zip|xml|json|pdf)\b|/download|/binaries/|rest/v|format=)[^"]*)"')


def page(R, u, voir=25):
    try:
        if not R.permis(u):
            print("[nl] robots interdit", u, flush=True); return ""
        time.sleep(1.1); b = R.get(u, 90); t = b.decode("utf8", "ignore"); L = list(dict.fromkeys(html.unescape(x) for x in DOC.findall(t)))
        print(f"[nl] 200 {u} {len(b)} o, {len(L)} documents : {[x[-150:] for x in L[:voir]]}", flush=True); return t
    except urllib.error.HTTPError as e:
        print("[nl] HTTP", e.code, u, flush=True)
    except Exception as e:
        print("[nl]", type(e).__name__, str(e)[:120], u, flush=True)
    return ""


def robots(R, h):
    try:
        time.sleep(1.1); t = R.get(f"https://{h}/robots.txt", 40).decode("utf8", "ignore"); print(f"[nl] robots {h} :", [l for l in t.splitlines() if l.strip() and not l.startswith("#")][:14] if "<html" not in t.lower() else "html", flush=True)
    except Exception as e:
        print(f"[nl] robots {h} :", type(e).__name__, str(e)[:80], flush=True)


def liens(R, u, motif):
    t = page(R, u, 6); L = list(dict.fromkeys(html.unescape(x) for x in re.findall(r"""["'(]((?:https?:/)?/[^"'()\s<>]{4,300})""", t))); L = [x for x in L if re.search(motif, x, re.I)]
    print("      liens :", [x[:170] for x in L[:25]], flush=True); return t


def fichier(R, u, f, **k):
    import os
    if not R.permis(u):
        print("[nl] robots interdit", u, flush=True); return None
    try:
        time.sleep(1.1); n = R.telecharger(u, f); print(f"[nl] fichier {u[-90:]} : {n} o, début {open(f,'rb').read(4)!r}", flush=True); return f
    except Exception as e:
        print("[nl] fichier", u[-90:], type(e).__name__, str(e)[:120], flush=True)


def forme(R, d, nom):
    print(f"[nl] {nom} : {len(d)} lignes, colonnes {[str(c)[:60] for c in d.columns]}, remplies {[int(d[c].notna().sum()) for c in d.columns]}, distinctes {[int(d[c].astype(str).nunique()) for c in d.columns]}", flush=True)


def masque(x):   # forme d'une adresse, sans son contenu
    return re.sub(r"[a-z]", "a", re.sub(r"[A-Z]", "A", re.sub(r"\\d", "9", x)))


RELAIS = "_state/europe/relais/nl-openkvk.parquet"


def adresses(R):
    """Plan du site d'openkvk.nl (publié pour les robots) : une adresse par établissement, « /x/nom-numéro KVK[-n° interne] ». 66 demandes, aucune fiche lue."""
    import gzip
    if not R.permis("https://openkvk.nl/sitemap.xml"):
        raise RuntimeError("nl : plan du site interdit par robots.txt")
    L = re.findall(r"<loc>(.*?)</loc>", R.get("https://openkvk.nl/sitemap.xml").decode()); T = []; perdus = 0; vus = 0
    for u in L:
        for k in range(3):
            try:
                time.sleep(1.2); b = R.get(u, 120); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429) or k == 2:
                    raise
                time.sleep(20)
        b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b
        for x, d in re.findall(r"<loc>https://openkvk\.nl/([^<]*)</loc>\s*(?:<lastmod>([^<]*)</lastmod>)?", b.decode("utf8", "ignore")):
            vus += 1; m = re.fullmatch(r"([^/]+)/(?:(.*?)-)?(\d{8})(?:-(\d{1,12}))?", x)
            if m:
                T.append((m[1], urllib.parse.unquote(m[2] or ""), m[3], m[4] or "", d[:10]))
            else:
                perdus += 1
    d = R.pd.DataFrame(T, columns=["tete", "slug", "kvk", "etab", "maj"]); print(f"[nl] plan du site : {len(L)} fichiers, {vus} adresses, {perdus} non lues, {d['kvk'].nunique()} numéros KVK", flush=True)
    return d


def cle(R, x):   # nom ramené à ses lettres et chiffres, comme dans une adresse de page
    import unicodedata
    x = x.fillna("").astype(str).str.replace("&amp;", "&").map(lambda v: unicodedata.normalize("NFKD", v)).str.replace(r"[\u0300-\u036f]", "", regex=True)
    return x.str.lower().str.replace(r"[^a-z0-9]", "", regex=True)


PETITS = set("van de der den het en in op te ten ter voor aan bij of tot met uit over onder 't".split())
SIGLES = {"bv": "B.V.", "nv": "N.V.", "vof": "V.O.F.", "ua": "U.A.", "ba": "B.A.", "cv": "C.V.", "wa": "W.A."}


def lisible(slug):   # « jansen-bouw-bv » -> « Jansen Bouw B.V. »
    m = [w for w in slug.split("-") if w]; r = []; fin = set(SIGLES) | {"in", "liquidatie", "oprichting", "io"}
    for i, w in enumerate(m):
        r.append(SIGLES[w] if w in SIGLES and i and set(m[i:]) <= fin else w if w in PETITS and i else w.upper() if len(w) > 1 and not re.search(r"[aeiouy]", w) and w.isalpha() and len(w) < 5 else w[:1].upper() + w[1:])
    return " ".join(r)[:300]


TETES = [("besloten-vennootschap", "Besloten Vennootschap"), ("europese-naamloze-vennootschap-se", "Europese Vennootschap (SE)"), ("naamloze-vennootschap", "Naamloze Vennootschap"), ("vereniging-van-eigenaars", "Vereniging van Eigenaars"), ("vereniging", "Vereniging"), ("stichting", "Stichting"), ("cooperatie", "Coöperatie"),
         ("kerkgenootschap", "Kerkgenootschap"), ("publiekrechtelijke-rechtspersoon", "Publiekrechtelijke Rechtspersoon"), ("onderlinge-waarborg-maatschappij", "Onderlinge Waarborgmaatschappij"), ("overige-privaatrechtelijke-rechtspersoon", "Overige Privaatrechtelijke Rechtspersoon")]
MORALE = r"(?i)\b(?:b\.? ?v|n\.? ?v|u\.? ?a|b\.? ?a)\b\.?|\b(?:stichting|stg|sticht|vereniging|ver|vve|cooperati\w*|coöperati\w*|besloten|naamloze|holding|beheer)\b"
OK_SRC = "OpenKVK (openkvk.nl), plan du site : personnes morales du Handelsregister, numéro KVK, forme et nom"
OK_LIC = "republication privée du Handelsregister (KVK), licence non précisée sur le site ; le même éditeur annonce CC BY-SA pour son API ; nom reconstitué depuis l'adresse de la page"


def digimv(R):
    """Comptes annuels publics des soignants (ministère de la Santé) : liens des fichiers du dernier jeu."""
    b = "https://www.jaarverantwoordingzorg.nl"; t = page(R, b + "/gegevens-bekijken/verantwoordingsgegevens-per-verslagjaar-datasets", 1); S = []
    for u in list(dict.fromkeys(re.findall(r"/documenten/20\d\d/\d\d/\d\d/[a-z0-9-]*dataset[a-z0-9-]*", t)))[:9]:
        p = page(R, b + u, 8); L = [html.unescape(x) for x in re.findall(r"""["'(]((?:https?://[^"'()\s]+)?/[^"'()\s<>]+?\.(?:xlsx|zip|csv|ods))""", p)]; S += [(u, urllib.parse.urljoin(b, x)) for x in dict.fromkeys(L)]
    print("[nl] digimv", len(S), [x[1][-110:] for x in S], flush=True); return S


def socle(R):
    """Une ligne par numéro KVK : l'établissement principal (adresse sans numéro interne) d'abord."""
    try:
        o = R.r2().head_object(Bucket="openfirm-site", Key=RELAIS); frais = time.time() - o["LastModified"].timestamp() < 20 * 86400
    except Exception:
        frais = False
    if frais:
        R.r2().download_file("openfirm-site", RELAIS, "/tmp/ok.parquet"); d = R.pd.read_parquet("/tmp/ok.parquet")
    else:
        d = adresses(R); d.to_parquet("/tmp/ok.parquet"); R.r2().upload_file("/tmp/ok.parquet", "openfirm-site", RELAIS)
    x = d["slug"].str.extract(r"^(?:(.*?)-)?(\d{8})$"); m = x[1].notna() & d["etab"].eq("")   # première lecture : numéro KVK resté dans le nom
    d.loc[m, "etab"] = d["kvk"][m]; d.loc[m, "kvk"] = x[1][m]; d.loc[m, "slug"] = x[0][m].fillna("")
    print(f"[nl] {len(d)} adresses, {int(d['etab'].eq('').sum())} sans numéro interne, {d['kvk'].nunique()} numéros KVK, noms par numéro {d.groupby('kvk')['slug'].nunique().value_counts().head(5).to_dict()}, sans nom {int(d['slug'].eq('').sum())}", flush=True)
    p = d[d["etab"].eq("")].drop_duplicates("kvk").set_index("kvk"); e = d[d["etab"].ne("")].copy(); h = e["slug"].str.startswith("hoofdvestiging-"); e["slug"] = e["slug"].str.replace(r"^(?:hoofdvestiging|nevenvestiging)-", "", regex=True)
    p["forme"] = None; p["ns"] = p["slug"]
    for t, f in reversed(TETES):   # la forme la plus précise en dernier
        m = p["slug"].str.startswith(t + "-"); p.loc[m, "forme"] = f; p.loc[m, "ns"] = p["slug"][m].str[len(t) + 1:]
    s = e[~e["kvk"].isin(p.index)].assign(_h=~h).sort_values("_h", kind="stable").drop_duplicates("kvk").set_index("kvk"); s["forme"] = None; s["ns"] = s["slug"]; d = R.pd.concat([p, s])[["ns", "forme", "maj"]]
    e["ns"] = e["kvk"].map(d["ns"]); g = e[e["slug"].ne(e["ns"])].drop_duplicates(["kvk", "slug"]); d["x_autres_noms"] = g.assign(a=g["slug"].map(lisible)).groupby("kvk")["a"].agg(lambda v: " ; ".join(list(v)[:6])).reindex(d.index)
    d["x_etablissements"] = e.groupby("kvk").size().reindex(d.index); print("[nl] formes", d["forme"].value_counts(dropna=False).to_dict(), "autres noms", int(d["x_autres_noms"].notna().sum()), flush=True); return d


def soins(R):
    """Déclarations publiques des soignants (DigiMV) : numéro KVK, nom, lieu, dernière année d'abord."""
    import xml.etree.ElementTree as E, zipfile
    T = []; L = [x for _, x in digimv(R) if re.search(r"part-1|2023_Multiple", x)][:3]
    q = lambda e: e.tag.split("}")[-1]; at = lambda e, n: next((v for k, v in e.attrib.items() if k.endswith("}" + n)), None)
    for u in L:
        if not R.permis(u):
            continue
        time.sleep(1.1); R.telecharger(u, "/tmp/dg.ods"); ici = tete = None; n0 = len(T); n1 = 0
        for ev, e in E.iterparse(zipfile.ZipFile("/tmp/dg.ods").open("content.xml"), events=("start", "end")):
            if ev == "start":
                if q(e) == "table":
                    ici = at(e, "name"); tete = None
                continue
            if q(e) == "table" and ici == "RowData_01":
                break
            if q(e) == "table-row":
                if ici == "RowData_01":
                    v = []
                    for c in e:
                        v += [" ".join("".join(p.itertext()) for p in c if q(p) == "p")] * min(int(at(c, "number-columns-repeated") or 1), 300)
                    if tete is None:   # les noms de colonnes ne sont pas toujours sur la première ligne
                        w = [c.strip().lower() for c in v]; n1 += 1
                        if "qnawkvk" not in w:
                            if n1 < 4:
                                print("     ligne", n1, len(v), "cases", [re.sub(r"\\d", "9", c)[:25] for c in v if re.search(r"(?i)kvk|naam$|postcode|plaats", c) and len(c) < 26][:12], flush=True)
                            continue
                        tete = w; I = {k: next((tete.index(x) for x in k.split("|") if x in tete), None) for k in ("qnawkvk", "qnawnaam", "qnawpostcodelrza", "qnawplaatslrza")}; print("     ", u[-60:], len(v), "colonnes", tete[:14], flush=True)
                    elif I["qnawkvk"] is not None:
                        T.append(tuple(v[i].strip() if i is not None and i < len(v) else "" for i in I.values()))
                e.clear()
        print("     ", len(T) - n0, "lignes", flush=True)
    d = R.pd.DataFrame(T, columns=["kvk", "nom", "cp", "ville"]); d["kvk"] = d["kvk"].str.replace(r"\D", "", regex=True); return d[d["kvk"].str.fullmatch(r"\d{8}") & d["nom"].ne("")].drop_duplicates("kvk")


def construire(R):
    import hashlib, zipfile
    pd = R.pd; d = socle(R); V = lambda x: x.fillna("").astype(str).str.replace(r"\s+", " ", regex=True).str.strip()
    try:   # comparaison avec les totaux ouverts du KVK (sans noms ni numéros)
        R.telecharger("https://www.kvk.nl/download/kvk-open-dataset-basis-bedrijfsgegevens.zip", "/tmp/k.zip"); k = pd.read_csv(zipfile.ZipFile("/tmp/k.zip").open("kvk-open-dataset-basis-bedrijfsgegevens.csv"), sep=";", dtype=str, usecols=["Actief", "Rechtsvorm"]); print("[nl] totaux du KVK", len(k), k.value_counts().head(20).to_dict(), flush=True)
    except Exception as e:
        print("[nl] totaux du KVK :", type(e).__name__, str(e)[:120], flush=True)
    L = []   # listes nommées avec numéro KVK
    f = "/tmp/fi.csv"; time.sleep(1.1); R.telecharger("https://www.rijksfinancien.nl/sites/default/files/bestanden/open_data/Financiele_instrumenten_2017-2024.csv", f); e = R.lire_csv(f); e = e[~V(e["Rechtsvorm"]).str.lower().isin(["particulier"])].sort_values("Begrotingsjaar", ascending=False)
    e = pd.DataFrame({"kvk": V(e["KVKnummer"]).str.replace(r"\.0$", "", regex=True), "nom": V(e["Ontvanger"]), "ville": V(e["Plaats"]), "cp": "", "forme": V(e["Rechtsvorm"])}); e["kvk"] = e["kvk"].where(e["kvk"].str.len().ge(7), "").str.zfill(8)
    e = e.assign(_v=e["ville"].eq("")).sort_values("_v", kind="stable").drop_duplicates("kvk"); L.append(e.assign(source="Ministère des Finances (rijksfinancien.nl), Financiële instrumenten 2017-2024", licence="domaine public (Public Domain Mark 1.0)"))
    u = "https://ind.nl/nl/openbaar-register-erkende-referenten/openbaar-register-arbeid"
    if R.permis(u):
        t = R.get(u).decode("utf8", "ignore"); T = re.findall(r"(?s)<tr[^>]*>\s*<t[hd][^>]*>(.*?)</t[hd]>\s*<t[hd][^>]*>\s*(\d{8})\s*</t[hd]>", t); L.append(pd.DataFrame([(b, html.unescape(re.sub(r"<[^>]+>", "", a)).strip(), "", "", "") for a, b in T], columns=["kvk", "nom", "ville", "cp", "forme"]).assign(source="IND, registre public des sponsors reconnus (travail)", licence="publication officielle, licence non précisée"))
    try:
        L.append(soins(R).assign(forme="", source="CIBG, Jaarverantwoording zorg (DigiMV), jeu de données public", licence="publication officielle, licence non précisée"))
    except Exception as x:
        print("[nl] soins non lus :", type(x).__name__, str(x)[:200], flush=True)
    c = pd.concat(L, ignore_index=True); c = c[c["kvk"].str.fullmatch(r"\d{8}") & c["kvk"].ne("00000000") & c["nom"].str.len().gt(1)]; print("[nl] listes avec numéro", c["source"].value_counts().to_dict(), "numéros", c["kvk"].nunique(), "hors socle", c[~c["kvk"].isin(d.index)]["kvk"].nunique(), flush=True)
    R.r2().download_file("openfirm-site", "_state/europe/nl/entreprises.parquet", "/tmp/nl0.parquet"); a = pd.read_parquet("/tmp/nl0.parquet"); a = a[~a["source"].fillna("").str.contains("ANBI|aides à l'emploi NOW", regex=True)].reset_index(drop=True); r = V(a["numero_registre"]).str.replace(r"^NL[- ]?|\D", "", regex=True); r = r.where(~r.str.fullmatch(r"\d{7}"), "0" + r); a["k"] = V(a["numero"]).where(V(a["numero"]).str.fullmatch(r"\d{8}"), r.where(r.str.fullmatch(r"\d{8}"), ""))
    a = a.assign(_l=a["lei"].isna(), _s=a["statut"].ne("actif")).sort_values(["_l", "_s"], kind="stable")
    N = now(R); A = anbi(R); rec = set(); an = pd.DataFrame(columns=["kvk", "nom"])
    try:   # lecture d'avant : ne pas prendre un nom reconstitué pour un nom officiel, garder les autres noms connus
        R.r2().download_file("openfirm-site", "_state/europe/nl/details.parquet", "/tmp/nld.parquet"); t = pd.read_parquet("/tmp/nld.parquet"); i = t["id"].str[3:]; rec = set(i[t["nom_reconstitue"].eq("oui")]) if "nom_reconstitue" in t else rec
        if "autres_noms" in t:
            an = pd.DataFrame({"kvk": i, "nom": t["autres_noms"].str.split(" ; ")}).dropna().explode("nom")
    except Exception as x:
        print("[nl] détails d'avant non lus :", type(x).__name__, str(x)[:100], flush=True)
    # orthographe officielle : même numéro d'abord, sinon même nom ; les noms tout en capitales ne servent pas
    d["cle"] = d["ns"].str.replace("-", "", regex=False); ecrits = pd.concat([a[~a["k"].isin(rec)][["k", "nom"]].rename(columns={"k": "kvk"}), c[["kvk", "nom"]], an, N[["nom"]].assign(kvk=""), A[["nom"]].assign(kvk="")], ignore_index=True); ecrits["nom"] = V(ecrits["nom"]); ecrits["cle"] = cle(R, ecrits["nom"]); ecrits = ecrits[ecrits["cle"].ne("")]
    B = ecrits[ecrits["nom"].map(lambda x: x != x.upper() and x != x.lower())]; M = dict(zip(B["cle"][::-1], B["nom"][::-1])); d["nom"] = d["cle"].map(M); d["x_nom_reconstitue"] = d["nom"].isna().map({True: "oui", False: None}); d["nom"] = d["nom"].fillna(d["ns"].map(lisible))
    x = ecrits[ecrits["kvk"].isin(d.index)]; x = x[x["cle"].ne(x["kvk"].map(d["cle"]))].drop_duplicates(["kvk", "cle"]).groupby("kvk")["nom"].agg(lambda v: " ; ".join(list(v)[:4])); y = x.reindex(d.index); d["x_autres_noms"] = d["x_autres_noms"].where(y.isna(), y.where(d["x_autres_noms"].isna(), d["x_autres_noms"].fillna("") + " ; " + y.fillna("")))
    d["x_autres_noms"] = d["x_autres_noms"].map(lambda v: " ; ".join({re.sub(r"\W", "", w).lower(): w for w in reversed(v.split(" ; "))}.values()) if isinstance(v, str) else None)
    o = pd.DataFrame({"numero": d.index, "nom": d["nom"].values, "forme_brute": d["forme"].values, "statut": "autre", "x_autres_noms": d["x_autres_noms"].values, "x_etablissements": d["x_etablissements"].map(lambda v: str(int(v)) if v == v and v else None).values, "x_nom_reconstitue": d["x_nom_reconstitue"].values, "source": OK_SRC, "licence": OK_LIC, "cle": d["cle"].values, "individuelle": False}, index=d.index)
    o["x_situation"] = d["ns"].str.contains(r"-in-liquidatie(?:-|$)", regex=True).map({True: "en liquidation (d'après le nom)", False: None})
    b = a[a["k"].ne("")].drop_duplicates("k").set_index("k"); com = b.reindex(o.index)
    for z in ("lei", "date_debut", "date_fin", "code_postal", "ville", "activite_brute"):
        o[z] = com[z]
    o["statut"] = com["statut"].where(com["statut"].eq("radie") & com["lei"].notna(), "actif")   # 31.12 : 1 297 328 BV et 2 599 NV au plan du site, 1 294 867 et 2 598 actives d'après le KVK : la liste est celle des personnes morales actives; o["forme_brute"] = o["forme_brute"].fillna(com["forme_brute"])
    j = c.drop_duplicates("kvk").set_index("kvk"); j2 = c[c["ville"].ne("")].drop_duplicates("kvk").set_index("kvk")["ville"]; j3 = c[c["cp"].ne("")].drop_duplicates("kvk").set_index("kvk")["cp"]
    vide = lambda s: s.where(s.fillna("").astype(str).str.strip().ne(""), None); seul = ~o["cle"].duplicated(keep=False)   # lieu pris par le nom : seulement si le nom est unique des deux côtés
    N["c"] = cle(R, N["nom"]); A["c"] = cle(R, A["nom"]); Nu = N[~N["c"].duplicated(keep=False)].set_index("c")["ville"]; Au = A[~A["c"].duplicated(keep=False)].set_index("c")
    for s in (j2.reindex(o.index), o["cle"].map(Au["ville"]).where(seul), o["cle"].map(Nu).where(seul)):
        o["ville"] = vide(o["ville"]).fillna(vide(s))
    o["code_postal"] = vide(o["code_postal"]).fillna(j3.reindex(o.index)); o["x_anbi_depuis"] = o["cle"].map(Au[Au["fin"].eq("")]["debut"]).where(seul); o["x_site"] = vide(o["cle"].map(Au["site"]).where(seul))
    print("[nl] socle", len(o), "nom officiel", int(o["x_nom_reconstitue"].isna().sum()), "ville", int(o["ville"].notna().sum()), "ANBI", int(o["x_anbi_depuis"].notna().sum()), "LEI", int(o["lei"].notna().sum()), flush=True)
    # hors socle : base d'avant, puis les listes avec numéro, puis les listes sans numéro
    connus = set(o["cle"]) | set(cle(R, pd.Series([v for t in d["x_autres_noms"].dropna() for v in t.split(" ; ")]))); ok = set(o["numero"])
    r1 = a[a["k"].ne("") & ~a["k"].isin(ok)]; r0 = a[a["k"].eq("") & (a["lei"].notna() | ~cle(R, a["nom"]).isin(connus))]; r1 = r1.assign(statut=r1["statut"].where(r1["source"].ne(OK_SRC), "autre")); ok |= set(r1["k"]); print("[nl] base d'avant hors socle", len(r1), "avec numéro,", len(r0), "sans", flush=True)
    r2 = c[~c["kvk"].isin(ok)].drop_duplicates("kvk"); fo = r2["forme"].replace("", None); r2 = pd.DataFrame({"numero": r2["kvk"], "nom": r2["nom"], "forme_brute": fo, "statut": "autre", "ville": vide(r2["ville"]), "code_postal": vide(r2["cp"]), "source": r2["source"], "licence": r2["licence"], "individuelle": fo.fillna("").str.contains("(?i)eenmanszaak") | (fo.isna() & ~r2["nom"].str.contains(MORALE + r"|\b(?:v\.?o\.?f|maatschap|c\.?v)\b", regex=True))})
    connus |= set(cle(R, pd.concat([r1["nom"], r0["nom"], r2["nom"]])))
    z = A[~A["c"].isin(connus) & ~A["nom"].str.contains(MORALE, regex=True)]; r3 = pd.DataFrame({"numero": "RSIN" + z["rsin"], "nom": z["nom"], "statut": "autre", "ville": vide(z["ville"]), "x_anbi_depuis": vide(z["debut"]).where(z["fin"].eq("")), "x_site": vide(z["site"]), "source": "Belastingdienst, organismes d'utilité publique (ANBI)", "licence": "CC0", "individuelle": False}); connus |= set(z["c"])
    z = N[~N["c"].isin(connus) & N["c"].str.len().gt(2)]; print("[nl] ANBI hors socle", int((~A["c"].isin(connus)).sum()) + len(r3), "dont gardés", len(r3), "; NOW hors socle", len(z), "dont personnes morales sous une autre écriture (non ajoutées)", int(z["nom"].str.contains(MORALE, regex=True).sum()), flush=True)
    z = z[~z["nom"].str.contains(MORALE, regex=True)]; soc = z["nom"].str.contains(r"(?i)\bv\.? ?o\.? ?f\b|\bmaatschap\b|\bfirma\b|\bc\.? ?v\b", regex=True); r4 = pd.DataFrame({"numero": "NOW-" + z["k"].map(lambda v: hashlib.sha256(v.encode()).hexdigest()[:12]), "nom": z["nom"], "statut": "autre", "ville": vide(z["ville"]), "forme_brute": z["nom"].str.contains(r"(?i)\bv\.? ?o\.? ?f\b", regex=True).map({True: "Vennootschap Onder Firma", False: None}), "source": "UWV, registre des aides à l'emploi NOW 2020-2022", "licence": "publication officielle, licence non précisée", "individuelle": ~soc})
    print("[nl] ajouts", {"listes avec numéro": len(r2), "ANBI": len(r3), "NOW": len(r4), "NOW sociétés de personnes": int(soc.sum())}, flush=True)
    n = pd.concat([o.reset_index(drop=True), r2, r3, r4], ignore_index=True); n["pays"] = "nl"; n["id"] = "nl:" + n["numero"]; n["numero_registre"] = n["numero"].where(n["numero"].str.fullmatch(r"\d{8}"), None)
    v = pd.concat([n, r1.reindex(columns=R.COLS), r0.reindex(columns=R.COLS)], ignore_index=True).drop_duplicates("id"); v = v[V(v["nom"]).ne("")].reset_index(drop=True)
    print("[nl] total", len(v), "ids uniques", v["id"].is_unique, v["source"].str[:45].value_counts().to_dict(), v["statut"].value_counts().to_dict(), "individuelles", int(v["individuelle"].fillna(False).astype(bool).sum()), flush=True)
    return v.reindex(columns=R.COLS + ["x_autres_noms", "x_etablissements", "x_nom_reconstitue", "x_situation", "x_anbi_depuis", "x_site"])


def sonde(R):
    construire(R)


def now(R):
    """Aide NOW (UWV) : employeurs aidés en 2020-2022, nom et lieu."""
    T = []
    for x in ("2022/register-eerste", "2022/register-tweede", "2021/register-derde", "2021/register-vierde", "2021/register-vijfde", "2022/register-zesde", "2022/register-zevende", "2022/register-achtste"):
        u = f"https://www.uwv.nl/nl/wet-open-overheid/documenten/{x}-aanvraagperiode-now"
        if not R.permis(u):
            return R.pd.DataFrame(columns=["nom", "ville"])
        time.sleep(1.1); L = re.findall(r"/assets-kai/files/[^\"']+?\.xlsx", R.get(u).decode("utf8", "ignore"))
        time.sleep(1.1); R.telecharger("https://www.uwv.nl" + L[0], "/tmp/now.xlsx"); d = R.pd.read_excel("/tmp/now.xlsx", dtype=str, header=None).iloc[:, :2]; d.columns = ["nom", "ville"]; i = d.index[d["nom"].fillna("").str.upper().eq("BEDRIJFSNAAM")]; T.append(d.loc[i[0] + 1:] if len(i) else d)
    d = R.pd.concat(T, ignore_index=True).dropna(subset=["nom"]); d["nom"] = d["nom"].str.replace(r"\s+", " ", regex=True).str.strip(); d["ville"] = d["ville"].fillna("").str.strip(); d["k"] = cle(R, d["nom"]) + "|" + cle(R, d["ville"]); return d[d["nom"].str.len().gt(2)].drop_duplicates("k")


def anbi(R):
    import xml.etree.ElementTree as E, zipfile
    u = "https://download.belastingdienst.nl/data/anbi/anbi.zip"
    if not R.permis(u):
        return R.pd.DataFrame(columns=["rsin", "nom", "ville", "debut", "fin", "site"])
    R.telecharger(u, "/tmp/anbi.zip"); T = []
    for _, e in E.iterparse(zipfile.ZipFile("/tmp/anbi.zip").open("anbi.xml")):
        if e.tag.split("}")[-1] == "beschikking":
            v = {c.tag.split("}")[-1]: (c.text or "").strip() for c in e.iter()}; T.append((v.get("fiscaalNummer", ""), re.sub(r"\s+", " ", v.get("naam", "")), v.get("vestigingsPlaats", ""), v.get("ingangsDatum", ""), v.get("eindDatum") or v.get("intrekkingsDatum") or "", v.get("webSite", ""))); e.clear()
    d = R.pd.DataFrame(T, columns=["rsin", "nom", "ville", "debut", "fin", "site"]); d = d.assign(_f=d["fin"].ne("")).sort_values("_f", kind="stable"); return d[d["rsin"].ne("") & d["nom"].ne("")].drop_duplicates("rsin")


def recolte(R):
    d = construire(R)
    R.ecrire("nl", d, {"source": "OpenKVK (numéros, formes et noms du Handelsregister), listes officielles ouvertes (Finances, IND, CIBG, fisc, UWV), GLEIF, TED", "licence": "mixte, voir chaque ligne ; OpenKVK : licence non précisée sur le site", "partiel": True, "registre": False,
                       "note": "personnes morales du Handelsregister d'après le plan du site d'openkvk.nl (nom reconstitué, sans accents ni ponctuation, quand aucune liste officielle ne l'écrit) ; données actives d'après la comparaison avec les totaux ouverts du KVK ; radiées absentes ; entreprises individuelles et sociétés de personnes seulement si une liste officielle les nomme"})

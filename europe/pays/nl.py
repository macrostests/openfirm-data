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
    m = [w for w in slug.split("-") if w]; r = []
    for i, w in enumerate(m):
        r.append(SIGLES[w] if w in SIGLES and i and i >= len(m) - 2 else w if w in PETITS and i else w.upper() if len(w) > 1 and not re.search(r"[aeiouy]", w) and w.isalpha() and len(w) < 5 else w[:1].upper() + w[1:])
    return " ".join(r)[:300]


FORMES = [(r"(?:^|-)stichting(?:-|$)", "Stichting"), (r"(?:^|-)(?:vereniging|vve|vereniging-van-eigenaars)(?:-|$)", "Vereniging"), (r"(?:-|^)(?:bv|b-v)(?:-in-liquidatie)?$", "Besloten Vennootschap"), (r"-(?:nv|n-v)$", "Naamloze Vennootschap"),
          (r"-(?:vof|v-o-f)$", "Vennootschap Onder Firma"), (r"(?:cooperatie|cooperatieve|cooperatief)|-ua$", "Coöperatie"), (r"^maatschap-|-maatschap$", "Maatschap")]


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
    d = d[d["slug"].ne("")]; d = d.assign(_p=d["etab"].ne("")).sort_values(["kvk", "_p", "etab"], kind="stable")
    g = d.drop_duplicates(["kvk", "slug"]).copy(); g["autre"] = g["slug"].map(lisible); g = g[g["kvk"].duplicated(keep="first")].groupby("kvk")["autre"].agg(lambda v: " ; ".join(list(v)[:5]))
    n = d.groupby("kvk").size(); d = d.drop_duplicates("kvk").set_index("kvk"); d["x_autres_noms"] = g.reindex(d.index); d["x_etablissements"] = n.reindex(d.index).astype(str); return d


def sonde(R):
    pd = R.pd; d = socle(R); print("[nl] formes", {f: int(d["slug"].str.contains(m, regex=True).sum()) for m, f in FORMES}, flush=True)
    R.r2().download_file("openfirm-site", "_state/europe/nl/entreprises.parquet", "/tmp/nl0.parquet"); a = pd.read_parquet("/tmp/nl0.parquet")
    f = lambda c: a[c].fillna("").astype(str).str.replace(r"[A-Z]", "A", regex=True).str.replace(r"\d", "9", regex=True).value_counts().head(6).to_dict()
    print("[nl] ancienne", len(a), "numero", f("numero"), "registre", f("numero_registre"), "lei", int(a["lei"].notna().sum()), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), "formes", a["forme_brute"].value_counts().head(8).to_dict(), flush=True)
    k = a["numero"].where(a["numero"].fillna("").str.fullmatch(r"\d{8}"), a["numero_registre"].fillna("").str.replace(r"\D", "", regex=True)); print("[nl] ancienne dans le socle : par numéro", int(k.isin(d.index).sum()), "avec numéro", int(k.str.fullmatch(r"\d{8}").sum()), "même nom", int((cle(R, a["nom"]) == k.map(d["slug"].str.replace("-", ""))).sum()), flush=True)
    noms = set(d["slug"].str.replace("-", ""))
    f = fichier(R, "https://www.rijksfinancien.nl/sites/default/files/bestanden/open_data/Financiele_instrumenten_2017-2024.csv", "/tmp/fi.csv"); e = R.lire_csv(f); v = e["KVKnummer"].fillna("").astype(str).str.replace(r"\.0$", "", regex=True); print("[nl] fi longueurs", v.str.len().value_counts().head(5).to_dict(), "au socle", v.str.zfill(8).drop_duplicates().isin(d.index).sum(), "sur", v.nunique(), "formes", e["Rechtsvorm"].value_counts().head(25).to_dict(), flush=True)
    N = now(R); print("[nl] now", len(N), "noms connus", int(cle(R, N["nom"]).isin(noms).sum()), flush=True)
    A = anbi(R); print("[nl] anbi", len(A), "noms connus", int(cle(R, A["nom"]).isin(noms).sum()), "finis", int(A["fin"].ne("").sum()), "longueur rsin", A["rsin"].str.len().value_counts().to_dict(), flush=True)
    for u, x in digimv(R)[:3]:
        f = fichier(R, x, "/tmp/dg")
        if f and x.endswith("xlsx"):
            for k, t in pd.read_excel(f, sheet_name=None, dtype=str, nrows=20).items():
                print("     ", k, [str(c)[:35] for c in t.columns[:40]], flush=True)
        elif f and x.endswith("zip"):
            import zipfile
            z = zipfile.ZipFile(f); print("     ", [(i.filename, i.file_size) for i in z.infolist()][:12], z.open(z.infolist()[0]).readline()[:600] if z.infolist()[0].filename.endswith("csv") else "", flush=True)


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
    raise RuntimeError("nl : pas encore de lecture")

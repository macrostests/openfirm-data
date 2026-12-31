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
    import collections, zipfile
    pd = R.pd; R.r2().download_file("openfirm-site", RELAIS, "/tmp/ok.parquet"); d = pd.read_parquet("/tmp/ok.parquet"); x = d["slug"].str.extract(r"^(?:(.*?)-)?(\d{8})$"); m = x[1].notna() & d["etab"].eq("")
    d.loc[m, "etab"] = d["kvk"][m]; d.loc[m, "kvk"] = x[1][m]; d.loc[m, "slug"] = x[0][m].fillna("")
    R.r2().download_file("openfirm-site", "_state/europe/nl/entreprises.parquet", "/tmp/nl0.parquet"); a = pd.read_parquet("/tmp/nl0.parquet"); n = a["numero"].where(a["numero"].fillna("").str.fullmatch(r"\d{8}"), a["numero_registre"].fillna("").str.strip()); a = a.assign(n=n)[n.str.fullmatch(r"\d{8}")].drop_duplicates("n").set_index("n"); a["k"] = cle(R, a["nom"])
    e = d[d["etab"].eq("")].drop_duplicates("kvk").set_index("kvk"); j = e.join(a[["k"]], how="inner"); C = collections.Counter(); C2 = collections.Counter()
    for k, q in zip(j["k"], j["slug"]):
        t = q.split("-")
        for i in range(1, len(t)):
            if "".join(t[i:]) == k:
                C["-".join(t[:i])] += 1; break
        else:
            C["?"] += 1
    print("[nl] préfixes", [(p, c) for p, c in C.most_common(60) if c > 4], flush=True)
    for w in range(2, 9):
        c = e["slug"].str.split("-").str[:w].str.join("-").value_counts(); print("     ", w, {p: int(v) for p, v in c.head(22).items() if v > 60}, flush=True)
    e2 = e["slug"].str.split("-").str[0]; print("[nl] premiers", e2.value_counts().head(20).to_dict(), "maj par an", d["maj"].str[:4].value_counts().to_dict(), "numéros sans adresse principale", d["kvk"].nunique() - len(e), flush=True)
    L = digimv(R)
    for u, f0 in L[:1] + L[4:5]:
        f = fichier(R, f0, "/tmp/dg.ods")
        if f:
            z = zipfile.ZipFile(f); n = 0; buf = b""; h = z.open("content.xml")
            while n < 60:   # noms de feuilles et premières lignes d'en-tête seulement
                c = h.read(1 << 22)
                if not c:
                    break
                buf = buf[-200:] + c; n += 1
                for m in re.finditer(rb'<table:table table:name="([^"]+)"[^>]*>', buf):
                    r = re.findall(rb"<text:p>([^<]{1,60})</text:p>", buf[m.end():m.end() + 9000]); print("     ", m[1].decode(), [v.decode("utf8", "ignore")[:30] for v in r[:45] if not re.search(rb"\d{4,}|B\.?V|tichting", v)], flush=True)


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

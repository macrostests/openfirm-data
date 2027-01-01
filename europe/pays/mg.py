"""Madagascar : listes officielles d'entreprises (fisc, zones franches, mines, tourisme, marchés publics)."""
import html, json, re, urllib.parse

MOTS = re.compile(r"(?i)list|entrepris|soci[eé]t|contribuable|nif|registre|r[eé]pertoire|annuaire|op[eé]rateur|agr[eé][eé]|agr[eé]ment|licenc|permis|titulaire|attributaire|franche|membre|adh[eé]rent|recherche|export|import|xls|csv|donn[eé]es|d[eé]faillant|immatricul|excel|[eé]tablissement|hotel|h[oô]tel|agence")
SITES = ["https://www.impots.mg/", "https://portal.impots.mg/", "https://nifonline.impots.mg/", "https://e-hetraonline.impots.mg/", "https://hetraonline.impots.mg/",
         "https://www.instat.mg/", "https://edbm.mg/", "https://www.armp.mg/", "https://siigmp.mg/", "https://www.douanes.gov.mg/", "https://www.bcmm.mg/", "https://bcmm.mg/", "https://portal.bcmm.mg/",
         "https://www.mines.gov.mg/", "https://www.mta.gov.mg/", "https://www.tourisme.gov.mg/", "https://www.artec.mg/", "https://www.cci.mg/", "https://ccia.mg/", "https://www.gem-madagascar.com/", "https://gem.mg/",
         "https://www.mica.gov.mg/", "https://www.commerce.gov.mg/", "https://data.gov.mg/", "https://opendata.mg/", "https://www.mef.gov.mg/", "https://www.tresorpublic.mg/", "https://eitimadagascar.org/", "https://www.agmed.mg/",
         "https://www.ccifm.mg/", "https://www.fivmpama.mg/", "https://www.sim.mg/", "https://www.csbf.mg/", "https://www.ome.mg/", "https://www.cnlegis.gov.mg/", "https://www.transport.gov.mg/", "https://www.cnaps.mg/", "https://www.acm.mg/", "https://www.ore.mg/", "https://www.mtp.gov.mg/"]


def liens(u, b):
    t = b.decode("utf-8", "replace"); V = {}
    for h, x in re.findall(r"(?is)<a\b[^>]*?href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", t):
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
        V.setdefault(urllib.parse.urljoin(u, html.unescape(h)), x)
    return V


def page(R, P, u, tout=False, n=45):
    try:
        c, e, b = P.lire(u, timeout=50)
        t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        V = liens(u, b); K = [(h, x) for h, x in V.items() if tout or MOTS.search(h.split("/", 3)[-1] + " " + x)]
        print(f"## {u} HTTP {c} {len(b)} o {e.get('content-type')} | {ti.group(1).strip()[:90] if ti else ''} | {len(V)} liens, {len(K)} utiles", flush=True)
        for h, x in K[:n]:
            print("   ", h[:170], "|", x[:80], flush=True)
        return c, e, b
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"## {u} {type(x).__name__} {str(x)[:130]}", flush=True)
    return None, None, b""


def medias(R, P, h, pages=30):
    n = 0
    try:
        for p in range(1, pages + 1):
            c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/media?per_page=100&page={p}&media_type=application&_fields=source_url,date", timeout=60)
            if c != 200 or b[:1] != b"[":
                print(f"[{h}] médias p{p} : HTTP {c}", flush=True); break
            L = json.loads(b); n += len(L)
            for x in L:
                if MOTS.search(x["source_url"].split("/uploads/")[-1]):
                    print(f"   [{h}] {x['source_url'].split('/uploads/')[-1][:140]}", flush=True)
            if len(L) < 100:
                break
        print(f"[{h}] {n} documents", flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"[{h}] {type(x).__name__} {str(x)[:120]}", flush=True)


def tableau(R, P, u, n=6):
    import io
    try:
        c, e, b = P.lire(u); print(f"## {u.split('/')[-1]} HTTP {c} {len(b)} o", flush=True)
        for nom, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print("  feuille", nom, d.shape); print(d.dropna(how="all").head(n).to_csv(index=False, header=False)[:900], flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"## {u} {type(x).__name__} {str(x)[:130]}", flush=True)


def texte(b, a=0, n=2500):
    t = re.sub(r"(?is)<(script|style|nav|header)\b.*?</\1>", " ", b.decode("utf-8", "replace")); t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))); print("TEXTE", len(t), t[a:a + n], flush=True)


def sonde(R):
    import urllib.request, urllib.error, time
    P = R.Poli()
    print("chercher", R.permis("https://edbm.mg/fr/avis-de-constitution/recherche"))
    c, e, b = P.lire("https://edbm.mg/fr/conditions-d-utilisation"); t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style).*?</\1>", " ", b.decode("utf-8", "replace"))))); i = t.find("1. Objet")
    for k in range(i, i + 4500, 1000):
        print("COND", t[k:k + 1000])
    for h in ["www.armp.mg", "annuaire.tourisme.gov.mg", "www.tourisme.gov.mg", "bcmm.mg", "www.artec.mg", "www.mef.gov.mg", "www.tresorpublic.mg", "www.cci.mg", "data.gov.mg", "micc.gov.mg", "www.ore.mg", "www.cnaps.mg", "www.sim.mg", "www.banky-foibe.mg", "www.justice.mg", "impots.mg", "armp.mg", "www.agmed.mg", "eitimadagascar.mg"]:
        for sc in ("https", "http"):
            time.sleep(1.2)
            try:
                with urllib.request.urlopen(urllib.request.Request(f"{sc}://{h}/robots.txt", headers=R.UA), timeout=30) as r:
                    x = r.read(3000); print(h, sc, r.status, r.geturl()[:80], r.headers.get("content-type"), x[:160], flush=True); ok = True
            except urllib.error.HTTPError as x:
                print(h, sc, "HTTP", x.code, flush=True); ok = x.code
            except Exception as x:
                print(h, sc, type(x).__name__, str(x)[:110], flush=True); ok = False
            if ok:
                break
        if ok is True or ok in (404, 410):
            c, e, b = page(R, P, f"{sc}://{h}/", n=40)
            if b"wp-content" in b and sc == "https":
                medias(R, P, h)
    for f in ["2023/07/20230531154815-1.xls", "2026/02/Bloc_1065c.xls", "2021/05/dt-27-05-2021-1.xls"]:
        tableau(R, P, "https://bcmm.mg/wp-content/uploads/" + f)

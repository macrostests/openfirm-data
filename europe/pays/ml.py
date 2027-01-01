import re, html, json, urllib.parse


def montre(P, R, u, motif=None, n=40, maxi=3_000_000, data=None, entetes=None, txt=300):
    try:
        c, e, b = P.lire(u, data=data, entetes=entetes, timeout=60, maxi=maxi)
    except Exception as x:
        print(f"## {u} : {type(x).__name__} {str(x)[:150]}", flush=True); return b""
    t = b.decode("utf-8", "replace"); k = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t))
    print(f"## {u} : {c} {e.get('Content-Type')} {len(b)} o ; {html.unescape(k[:txt])}", flush=True)
    H = [urllib.parse.urljoin(u, html.unescape(h)) for h in re.findall(r'(?i)(?:href|src|action)=["\']([^"\'#]+)', t)]
    H = [h for h in dict.fromkeys(H) if not re.search(r"(?i)\.(css|js|png|jpe?g|svg|woff2?|ico|webp)(\?|$)|facebook|twitter|linkedin|youtube|/feed/|wp-json|oembed", h)]
    if motif:
        H = [h for h in H if re.search(motif, h)]
    print("   liens", len(H), [h[:140] for h in H[:n]], flush=True)
    return b


def wp(P, base, types=("pages", "posts", "media"), q=None, pages=6):
    for t in types:
        n = 0; L = []
        for p in range(1, pages + 1):
            u = f"{base}/wp-json/wp/v2/{t}?per_page=100&page={p}&_fields=slug,link,source_url,title,date" + (f"&search={urllib.parse.quote(q)}" if q else "")
            try:
                c, e, b = P.lire(u, timeout=60); j = json.loads(b)
            except Exception as x:
                print(f"   wp {base} {t} p{p} : {type(x).__name__} {str(x)[:100]}"); break
            if not isinstance(j, list) or not j:
                break
            L += j; n = e.get("X-WP-Total")
            if len(j) < 100:
                break
        print(f"## wp {base} {t} q={q} : total {n}, lus {len(L)}", flush=True)
        yield t, L


def sonde(R):
    P = R.Poli()
    M = re.compile(r"(?i)list|annonc|contribuab|entrepr|societ|soci[eé]t|regist|r[eé]pert|immatric|nif|agr[eé]|adher|membre|attribut|fourniss|synth|reel|simplifi|csi|annuaire|شرك|لائحة|سجل|\.xlsx?|\.csv")
    for b in ("https://www.dgi.gouv.ml", "https://apimali.gov.ml", "https://www.armds.ml", "https://itie.ml", "https://www.cciam.mr", "https://apim.gov.mr"):
        for t, L in wp(P, b):
            for j in L:
                v = (j.get("source_url") or j.get("link") or "")
                if t == "pages" or M.search(urllib.parse.unquote(v) + str((j.get("title") or {}).get("rendered"))):
                    if not re.search(r"(?i)\.(png|jpe?g|webp|svg|mp4)$", v):
                        print("  ", t[:2], j.get("date", "")[:10], urllib.parse.unquote(v).replace(b, "")[:130], flush=True)
    for t, L in wp(P, "https://oapi.int", ("media",), "NC", 10):
        for j in L:
            if re.search(r"(?i)nc", str(j.get("source_url")).rsplit("/", 1)[-1]):
                print("  ", j["date"][:10], j["source_url"][-60:], flush=True)
    b = P.lire("https://impots.gov.mr/")[2]; print(b.decode("utf-8", "replace")[:1100])
    for u in ("https://cncmp.mr/", "https://ansade.mr/"):
        x = P.lire(u)[2].decode("utf-8", "replace")
        for s in re.findall(r'src="([^"]+\.js)"', x):
            try:
                y = P.lire(urllib.parse.urljoin(u, s))[2].decode("utf-8", "replace")
            except Exception as e:
                print(s, str(e)[:80]); continue
            print("##", u, s, len(y), sorted(set(re.findall(r'https?://[\w.:/-]+', y)))[:40], sorted(set(re.findall(r'["`](/?(?:api|public)[\w/${}.?=-]+)["`]', y)))[:80], sorted(set(re.findall(r'path:"([^"]+)"', y)))[:80], flush=True)
    for u in ("https://armp.mr/annonces", "https://armp.mr/rapports", "https://armp.mr/liste-rouge", "https://commerce.gov.mr/?q=node/1229", "https://itie.ml/liste-licences-miniers/", "https://itie.ml/sicam-cadastre-minier/", "https://apimali.sackone.com/fr/investment/map/search", "https://are.mr/index.php/telecommunications-fr/autorisations-generales", "https://instat-mali.org/fr/recherche", "https://sgg-mali.ml/fr/le-sgg/abonnements-au-journal-officiel.html", "https://cnss.mr/", "https://www.cnss.mr/", "https://www.inps.ml/", "https://inps.ml/", "https://www.malipages.com/", "https://www.treichville.org/", "https://www.tresor.mr/", "https://tresor.gov.mr/", "https://www.marchespublics.ml/", "https://marchespublics.ml/"):
        montre(P, R, u, n=25, txt=500)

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
    P = R.Poli(); pd = R.pd
    for p in ("reel", "s2", "s2_2", "synth_1", "synt_2", "synth_3", "synthe2", "listesynthetique2", "affichage-de-la-liste-file", "file", "liste-des-contribuables-actifs", "entreprise-nouvelle", "information-aux-contribuables-de-la-dge", "la-liste-des-contribuables-actifs-est-en-ligne"):
        try:
            c, e, b = P.lire(f"https://www.dgi.gouv.ml/{p}/", timeout=300); x = b.decode("utf-8", "replace"); L = R._lignes_html(x)
        except Exception as z:
            print("##", p, type(z).__name__, str(z)[:120], flush=True); continue
        D = [l for l in L if len(l) >= 3 and re.fullmatch(r"\d{6,10}[A-Z]?", l[0])]
        print("##", p, c, len(b), "lignes", len(L), "avec NIF", len(D), "distincts", len({l[0] for l in D}), "dernier mod", re.findall(r'dateModified":"(\d{4}-\d\d-\d\d)|modified_time" content="(\d{4}-\d\d-\d\d)', x)[:2], "tables", re.findall(r'(?i)wpdatatable[\w-]*|ninja_table[\w-]*|tablepress-id-\d+|admin-ajax[^"]{0,80}|<iframe[^>]{0,200}', x)[:6], flush=True)
        print("   têtes", [l for l in L if l not in D][:2], flush=True)
        for k in range(1, 7):
            if D and len(D[0]) > k:
                v = pd.Series([l[k] if len(l) > k else None for l in D]); print("   col", k, v.nunique(), v.value_counts().head(6).to_dict() if v.nunique() < 60 else "", flush=True)
        n = pd.Series([l[1] for l in D], dtype=str).str.upper()
        if len(n):
            print("   avec forme", int(n.str.replace(".", "", regex=False).str.contains(r"\b(?:SARL|SARLU|SURL|SA|SAS|SASU|GIE|SCI|SNC|COOP|SCOOPS?|ONG|ETS|ETABLISSEMENTS?|ENTREPRISE|SOCIETE|STE)\b").sum()), flush=True)
        if not D:
            t = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x)); k = t.find("contribuable"); print("   texte", t[1500:2300], [h for h in re.findall(r'href="([^"]+\.(?:pdf|xlsx?|csv))"', x)][:20], flush=True)
    for f in ("2021/01/CONTRIBUABLES-RIVE-DROITE-.pdf", "2021/01/CONTRIBUABLES-RIVE-GAUCHE.pdf", "2020/06/ESE-NOUVELLES-IMPOT-SYNTHETIQUE-OK.pdf"):
        try:
            b = P.lire("https://www.dgi.gouv.ml/wp-content/uploads/" + f)[2]; t = R._pdf_texte(b); l = [q for q in t.split("\n") if q.strip()]
            print("##", f, len(b), "pages", t.count("\f"), "lignes", len(l), "NIF", len(set(re.findall(r"\b\d{9}[A-Z]\b", t))), l[:3], [q[:150] for q in l[20:24]], flush=True)
        except Exception as z:
            print("##", f, type(z).__name__, str(z)[:100], flush=True)
    montre(P, R, "https://impots.gov.mr/DGI", txt=1000)
    montre(P, R, "https://impots.gov.mr/DGI/index.html", txt=1000)
    y = P.lire("https://cncmp.mr/static/js/main.e5efbe1b.js")[2].decode("utf-8", "replace")
    A = sorted(set(re.findall(r'\.(?:get|post)\(([^)]{3,110})', y)))
    for k in range(0, min(len(A), 200), 8):
        print("cncmp", A[k:k + 8], flush=True)
    print("routes", sorted(set(re.findall(r'(?:path|to):"([^"]{2,60})"', y)))[:60], flush=True)
    for u in ("2026/12/BOPI_12NC2026.pdf", "2025/09/BOPI_07NC2025.pdf"):
        try:
            b = P.lire("https://oapi.int/wp-content/uploads/" + u)[2]; t = R._pdf_texte(b)
            print("##", u, len(b), "pages", t.count("\f"), "n°", len(re.findall(r"sous le n", t)), "ML", len(re.findall(r"\(\s*ML\s*\)", t)), "MR", len(re.findall(r"\(\s*MR\s*\)", t)), flush=True)
        except Exception as z:
            print(u, type(z).__name__, str(z)[:100], flush=True)

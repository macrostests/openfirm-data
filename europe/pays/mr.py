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
    B = "https://cncmp.mr/cncmp-b/api/"; J = {"Accept": "application/json"}
    for u in ("filesTypes", "menus", "categories"):
        try:
            b = P.lire(B + u, entetes=J)[2]; print("##", u, len(b), b.decode("utf-8", "replace")[:2500], flush=True)
        except Exception as e:
            print(u, type(e).__name__, str(e)[:100])
    try:
        T = json.loads(P.lire(B + "filesTypes", entetes=J)[2]); T = T if isinstance(T, list) else next((v for v in T.values() if isinstance(v, list)), [])
        for t in T[:15]:
            k = t.get("id") if isinstance(t, dict) else t; b = P.lire(f"{B}files/{k}/1", entetes=J)[2]; print("   type", k, len(b), b.decode("utf-8", "replace")[:500], flush=True)
    except Exception as e:
        print("cncmp", type(e).__name__, str(e)[:150])
    t = P.lire("https://armp.mr/rapports")[2].decode("utf-8", "replace"); print("armp", list(dict.fromkeys(re.findall(r"[\w/.:%-]+\.(?:pdf|xlsx?)", t)))[:45], flush=True)
    t = P.lire("https://armp.mr/liste-rouge")[2].decode("utf-8", "replace"); print("liste rouge NIF", len(set(re.findall(r"NIF\s*:?\s*(?:<[^>]+>)*\s*(\d{6,})", t))))
    for u in ("https://admin.ansade.mr/wp-json/ansade/v1", "https://admin.ansade.mr/wp-json/wp/v2/media?per_page=100&search=entreprise&_fields=source_url", "https://admin.ansade.mr/wp-json/wp/v2/media?per_page=100&search=liste&_fields=source_url", "https://impots.gov.mr/DGI/teleservices.html", "https://eiti.org/countries/mauritania", "https://eiti.org/documents/mauritania-2023-eiti-report", "https://cnitie.mr/", "https://www.petrole.gov.mr/", "https://mines.gov.mr/", "https://www.peches.gov.mr/", "https://www.onispa.mr/", "https://finances.gov.mr/", "https://www.tresor.mr/fr/", "https://www.unpm.mr/", "https://patronat.mr/", "https://www.anrpts.gov.mr/"):
        montre(P, R, u, n=60, txt=300, entetes=J if "json" in u else None, motif=r"(?i)entrep|soci|list|titre|cadast|licen|agr|rapport|annex|xls|pdf|nif|v1/")
    for u in ("https://eiti.org/sites/default/files/2025_12_31_RAPPORT-ITIE-2023.pdf", "https://eiti.org/sites/default/files/2023-01/Rapport_2020_2021%20Mauritania_0.pdf", "https://api.eiti.org/sites/default/files/2023-10/Rapport2022_2.pdf", "https://eiti.org/sites/default/files/2022-04/rapport_itie_2019_mauritanie.pdf"):
        try:
            b = P.lire(u, timeout=200)[2]; t = R._pdf_texte(b); L = t.split("\n")
            print("##", u[-50:], len(b), "pages", t.count("\f"), re.sub(r"\s+", " ", t[:300]), "| SARL/SA", len(set(re.findall(r"(?m)[A-Z][\w&' .-]{2,40} (?:SARL|SA|Sarl|S\.A)\b", t))), "NIF", len(re.findall(r"NIF", t)), flush=True)
            print("   annexes", [re.sub(r"\s+", " ", l)[:110] for l in L if re.search(r"(?i)^\s*annexe\s*\d", l)][:60], flush=True)
        except Exception as e:
            print(u[-50:], type(e).__name__, str(e)[:100], flush=True)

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
    P = R.Poli(); B = "https://cncmp.mr/cncmp-b/api/"; J = {"Accept": "application/json"}
    b = P.lire(B + "files/proces-verbaux/1", entetes=J)[2]; j = json.loads(b); print(len(b), list(j), flush=True)
    f = j.get("files"); f = f.get("data", f) if isinstance(f, dict) else f
    print({k: v for k, v in (j["files"].items() if isinstance(j.get("files"), dict) else []) if k != "data"}, len(f), json.dumps(f[:3], ensure_ascii=False)[:1500])
    x = P.lire("https://cncmp.mr/static/js/main.e5efbe1b.js")[2].decode("utf-8", "replace")
    for m in list(re.finditer(r"/api/files/|/api/file/|storage/", x))[:8]:
        print("js", x[max(0, m.start() - 150):m.start() + 200].replace("\n", " "))
    cand = [v for q in f[:200:25] for v in q.values() if isinstance(v, str) and re.search(r"(?i)\.pdf", v)]; print(cand[:10])
    for v in cand[:8]:
        for base in ("https://cncmp.mr/cncmp-b/storage/", "https://cncmp.mr/cncmp-b/", "https://cncmp.mr/cncmp-b/storage/files/"):
            u = v if v.startswith("http") else base + urllib.parse.quote(v.lstrip("/"))
            try:
                c, e, b = P.lire(u)
            except Exception as z:
                print(u[-70:], type(z).__name__, str(z)[:80]); continue
            if b[:4] == b"%PDF":
                t = R._pdf_texte(b); print("PDF", u, len(b), "pages", t.count("\f"), "texte", len(t), "attrib", len(re.findall(r"(?i)attribu", t)), "montant", len(re.findall(r"(?i)MRU|TTC", t)), flush=True); print("    ", re.sub(r"[ \t]+", " ", t)[1200:3200].replace("\n", " / ")); break
            print("  non", u[-60:], c, e.get("Content-Type"))
    t = R._pdf_texte(P.lire("https://eiti.org/sites/default/files/2022-04/rapport_itie_2019_mauritanie.pdf")[2]); k = [m.start() for m in re.finditer(r"Annexe 1 - Liste|Annexe 2 : Permis|Annexe 3 . R", t)]
    print(k); print(t[k[-3]:k[-3] + 2500] if len(k) > 2 else ""); print(t[k[-2]:k[-2] + 1500] if len(k) > 2 else "")

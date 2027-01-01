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
    from collections import Counter
    P = R.Poli(); pd = R.pd; D = []
    for p in ("reel", "synth_1", "synt_2", "synth_3", "s2", "s2_2", "synthe2"):
        x = P.lire(f"https://www.dgi.gouv.ml/{p}/", timeout=300)[2].decode("utf-8", "replace")
        L = [l for l in R._lignes_html(x) if len(l) >= 6 and re.fullmatch(r"\d{6,10}[A-Z]?", l[0])]; D += [[p] + l[:6] for l in L]
    d = pd.DataFrame(D, columns=["page", "nif", "nom", "impot", "compte", "statut", "centre"]); d["nif_n"] = d["nif"].str.len()
    print(len(d), d["nif"].nunique(), d.drop_duplicates("nif")["page"].value_counts().to_dict(), d["nif_n"].value_counts().to_dict(), flush=True)
    d = d.drop_duplicates("nif"); N = d["nom"].fillna("").str.upper(); d["vg"] = N.str.contains(",")
    T = Counter(w for n in N[d["vg"]] for w in set(re.findall(r"[^\W\d_]{2,}", n)))
    print("virgule", d.groupby(["page", "vg"]).size().to_dict(), "vocabulaire", len(T))
    q = d[~d["vg"]].copy(); q["u"] = q["nom"].str.upper()
    def part(n):
        w = re.findall(r"[^\W\d_]{2,}", n); return bool(w) and all(T[a] >= 3 for a in w)
    q["pers"] = q["u"].map(part); print("sans virgule", len(q), "mots tous de personnes", int(q["pers"].sum()), q.groupby(["page", "pers"]).size().to_dict())
    print("avec un tiret ou parenthèse et virgule", d[d["vg"]]["nom"].str.contains(r"\(|/|ETS|SARL|ENTREPRISE|SERVICE").sum())
    for pg in ("reel", "synth_1"):
        for b in (False, True):
            z = q[(q["page"] == pg) & (q["pers"] == b)]; print(pg, "pers", b, z["nom"].sample(min(40, len(z)), random_state=3).tolist())
    f = d[d["vg"] & N.str.contains(r"\b(?:SARL|SA|SAS|GIE|ETS|SERVICES?|TRADING|GROUPE?)\b")]; print("virgule et forme", len(f), f["nom"].sample(min(25, len(f)), random_state=2).tolist())
    print("noms finissant par chiffres", int(N.str.contains(r"\D\d+$").sum()), "vides", int((N == "").sum()), "premiers chiffres NIF", d["nif"].str[:3].value_counts().head(12).to_dict())
    for f in ("2026/12/Annexes-ITIE-2025.xlsx", "2026/04/Annexes-ITIE-2024_Version-Definitive.xlsx", "2023/09/Fiche-2.3-Regitre-des-licences.xlsx", "2023/09/Fiche-2.2-Octroi-des-licences.xlsx"):
        try:
            b = P.lire("https://itie.ml/wp-content/uploads/" + f)[2]; open("/tmp/i.xlsx", "wb").write(b)
            for k, v in pd.read_excel("/tmp/i.xlsx", sheet_name=None, header=None, dtype=str).items():
                print("itie", f[-30:], k, v.shape, [str(c)[:30] for c in v.iloc[min(5, len(v) - 1)].tolist()[:9]] if len(v) else "")
        except Exception as e:
            print(f, type(e).__name__, str(e)[:100])
    for p in range(1, 9):
        j = json.loads(P.lire(f"https://oapi.int/wp-json/wp/v2/media?per_page=100&page={p}&search=NC&mime_type=application/pdf&_fields=source_url")[2])
        j = [z["source_url"] for z in j if re.search(r"(?i)\d\d_?NC_?\d{4}|NC_?\d", z["source_url"])]; print("bopi", p, len(j), [z[-28:] for z in j])
        if len(j) < 5:
            break
    t = P.lire("https://oapi.int/bopi/")[2].decode("utf-8", "replace"); print("bopi page", [h[-60:] for h in re.findall(r'href="([^"]+)"', t) if re.search(r"(?i)bopi|bulletin", h)][:40])
    for u in ("https://cncmp.mr/cncmp-b/api/filesTypes", "https://cncmp.mr/cncmp-b/api/menus", "https://cncmp.mr/cncmp-b/api/categories", "https://cncmp.mr/cncmp-b/api/home"):
        montre(P, R, u, txt=900, entetes={"Accept": "application/json"})
    t = P.lire("https://armp.mr/rapports")[2].decode("utf-8", "replace"); print("armp", list(dict.fromkeys(re.findall(r'(?:https?:)?[\w/.:%-]+\.(?:pdf|xlsx?)', t)))[:40])

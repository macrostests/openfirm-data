"""Afrique du Sud : listes publiées par le CIPC (registre des sociétés)."""
import re, json, time, urllib.request, urllib.error, html as H
B = "https://www.cipc.co.za"


def _lire(R, u, t=120):
    if not R.permis(u):
        raise RuntimeError("interdit par robots.txt : " + u)
    time.sleep(1.2)
    with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
        return r.read().decode("utf-8", "replace")


GARDE = re.compile(r"(?i)dereg|publication|[ab][-_ .]?list|conversion|proceeding|terminat|close.?corp|private|npc|public_comp|companies.*part|final.*20[12]")
PAS = re.compile(r"(?i)rescue.pract|BRP|taxonomy|bid|sbd|presentation|practice|[.](png|jpe?g|webp)$|media")


def _mediatheque(R):
    """Tous les documents de la bibliothèque du site (interface publique de WordPress)."""
    M = []; p = 1
    while p < 80:
        try:
            r = json.loads(_lire(R, f"{B}/index.php?rest_route=/wp/v2/media&per_page=100&page={p}&media_type=application&_fields=source_url,date,media_details,mime_type"))
        except urllib.error.HTTPError as e:
            print(f"[médiathèque] page {p} : HTTP {e.code}", flush=True); break
        M += [(m["date"][:10], m["source_url"].replace(".za//", ".za/"), (m.get("media_details") or {}).get("filesize") if isinstance(m.get("media_details"), dict) else None) for m in r]
        p += 1
    return M


CODE = re.compile(r"\b([A-Z]{1,3})? ?((?:18|19|20)\d\d)(\d{6})\b|\b((?:18|19|20)\d\d) ?/ ?(\d{4,7}) ?/ ?(\d\d)\b")
CACHE = "_state/europe/za-avance/textes/"
SAUTE = re.compile(r"(?i)notice[^/]*$|step|checklist|-APP|plan|strateg|report|rescue|procedure|_ACT_|Boards_of_SOC|Lapse|CONTRAVENING|Information_Sess|automation|TOR_|tender")
ARCHIVES = [("2025-01-10", f"https://web.archive.org/web/{t}id_/https://www.cipc.co.za/wp-content/uploads/2025/01/List-{k}.csv", None) for t, k in (("20261208113741", "15"), ("20250820202148", "17"), ("20250825121118", "J"))]


def _texte(ch):
    import subprocess, zipfile
    e = ch.rsplit(".", 1)[-1].lower()
    if e == "docx":
        x = zipfile.ZipFile(ch).read("word/document.xml").decode("utf-8", "replace")
        x = re.sub(r"</w:tc>", "\t", re.sub(r"</w:tr>", "\n", re.sub(r"</w:p>(?!</w:tc>)", "\n", re.sub(r"</w:p>(?=</w:tc>)", "", re.sub(r"<w:(tab|br)/>", " ", x)))))
        return H.unescape(re.sub(r"<[^>]+>", "", x))
    if e == "xlsx":
        import openpyxl
        return "\n".join("\t".join("" if c is None else str(c) for c in l) for w in openpyxl.load_workbook(ch, read_only=True).worksheets for l in w.iter_rows(values_only=True))
    if e == "csv":
        b = open(ch, "rb").read(); return b.decode("utf-8", "replace") if b[:2] not in (b"\xff\xfe",) else b.decode("utf-16", "replace")
    r = subprocess.run(["pdftotext", "-layout", ch, "-"], capture_output=True, timeout=1500); return r.stdout.decode("utf-8", "replace")


def _documents(R):
    """Télécharge une fois chaque publication (une demande à la fois) et garde son texte dans l'espace privé."""
    import subprocess, shutil, hashlib, gzip, os
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True)
    s3 = R.r2(); la = set()
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket="openfirm-site", Prefix=CACHE):
        la |= {o["Key"] for o in p.get("Contents", [])}
    M = _mediatheque(R); G = []; x = {}
    for m in M:
        n = m[1].split("/")[-1]
        if re.search(r"(?i)(proceeding|terminat).*xlsx$", n):
            k = "p" if re.search("(?i)proceeding", n) else "t"
            if k not in x:
                x[k] = 1; G.append(m)
        elif GARDE.search(n) and not PAS.search(n) and not SAUTE.search(n) and n.lower().endswith(("pdf", "docx")):
            G.append(m)
    try:   # liste trimestrielle des sociétés sans déclaration de bénéficiaires : liens affichés par le site, fichiers absents (404) le 31.12.2026, relus dès leur retour
        for q in dict.fromkeys(H.unescape(q) for q in re.findall(r'href="([^"]+/uploads/20\d\d/\d\d/[A-Z]{1,2}-[A-Z]{1,2}[^"/]*[.]xlsx)"', _lire(R, B + "/?page_id=4745"))):
            a = re.search(r"/(20\d\d)/(\d\d)/", q); G.append((f"{a[1]}-{a[2]}-01", q, "bo"))
    except Exception as e:
        print("[bénéficiaires]", type(e).__name__, str(e)[:100], flush=True)
    G += ARCHIVES; print(f"[médiathèque] {len(M)} documents, {len(G)} publications, {len(la)} textes déjà gardés", flush=True); t0 = time.time(); D = []; neufs = 0
    for m in G:
        k = CACHE + hashlib.md5(m[1].encode()).hexdigest() + ".txt.gz"
        if k in la:
            t = gzip.decompress(s3.get_object(Bucket="openfirm-site", Key=k)["Body"].read()).decode()
        else:
            if time.time() - t0 > 3.8 * 3600:
                print("[temps] passage terminé avant la fin", flush=True); break
            f = "/tmp/za_x." + m[1].rsplit(".", 1)[-1].lower()
            try:
                if not R.permis(m[1]):
                    print("robots", m[1][-60:], flush=True); continue
                time.sleep(1.5); R.telecharger(m[1], f); t = _texte(f)
            except urllib.error.HTTPError as e:
                print(m[1][-90:], "HTTP", e.code, flush=True)
                if e.code in (403, 429):
                    raise
                continue
            except Exception as e:
                print(m[1][-90:], type(e).__name__, str(e)[:120], flush=True); continue
            s3.put_object(Bucket="openfirm-site", Key=k, Body=gzip.compress(t.encode())); neufs += 1
            if neufs % 25 == 0:
                print(f"[lu] {neufs} documents, {time.time() - t0:.0f} s", flush=True)
        D.append((m[0], m[1], t))
    return D


MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
FORMES = {"06": "Public Company (Ltd)", "07": "Private Company (Pty) Ltd", "08": "Non-Profit Company (NPC)", "09": "Limited by guarantee", "10": "External Company", "12": "External Company", "21": "Personal Liability Company (Inc)", "22": "Unlimited Company", "23": "Close Corporation (CC)", "24": "Co-operative", "25": "Co-operative", "26": "Co-operative", "30": "State-Owned Company (SOC) Ltd"}
ENTETE = re.compile(r"(?i)\bpage\b|publication|enterprise|cipc|cipro|notice|^\W*(close corporations?|companies)\W*$|dti campus|call centre|registrar|commissioner|kennisgewing|www[.]|\bact\b")


def _date(h, n, d):
    m = re.search(r"\b(\d\d)/(\d\d)/(20\d\d)\b", h[:600])
    if m and int(m[2]) < 13:
        return f"{m[3]}-{m[2]}-{m[1]}"
    m = re.search(r"(?i)\b(\d{1,2})\s+([a-z]{3})[a-z]*\.?\s+(20\d\d)\b", h[:900])
    if m and m[2].lower() in MOIS and 0 < int(m[1]) < 32:
        return f"{m[3]}-{MOIS[m[2].lower()]:02d}-{int(m[1]):02d}"
    m = re.search(r"(?<!\d)(20[012]\d)", n)
    return min(d, m[1] + "-12-31") if m else d


def _type(h, n):
    h = re.sub(r"\s+", " ", h).upper(); n = n.upper(); no = re.search(r"NOTICE NO\.? ?(\d+)", h); no = no[1] if no else ""
    if "ACCOUNTING" in n or n.endswith("CSV"):
        return "inscrite"
    if re.search("RE-?INSTAT|RESTOR|ERRONEOUSLY PUBLISHED", h + n):
        return "retablie"
    if "LIQUIDATION PROCEEDINGS" in h:
        return "liquidation"
    if re.search(r"DEREGISTRATIONS? \(?FINAL|HAVE BEEN STRUCK|COR ?FINAL|AR[-_ ]FINAL|DEREGISTRATION-FINAL", h + " " + n):
        return "radiee"
    if re.search("PROCESS|REFERRED|WILL, UNLESS", h + n) or no in ("29", "48"):
        return "procedure"
    return "radiee" if "FINAL" in h + n else "procedure"


def _forme(n):
    for a, b in (("NPC|NON-PROFIT|NON_PROFIT", "08"), ("PUBLIC", "06"), ("INC", "21"), ("EXTERNAL", "10"), ("PERSONAL-LIAB", "21"), ("PRIVATE|PVT", "07")):
        if re.search(a, n.upper().split("PUBLICATION_TEMPLATE")[-1].replace("PUBLICATION", "").replace("INSTATEMENT", "")):
            return b
    return ""


def _construire(R):
    import collections
    pd = R.pd; E = []; types = {}; coop = None
    for d, u, t in _documents(R):
        n = u.split("/")[-1]
        if re.search(r"(?i)terminat", n):
            continue
        if re.search(r"(?i)^deregistration.?list", n):
            coop = max(coop or ("", "", ""), (d, u, t)); continue
        if re.search(r"(?i)proceeding.*xlsx$", n):
            for l in t.split("\n"):
                c = l.split("\t"); m = CODE.search(c[3]) if len(c) > 6 else None
                if m:
                    E.append((m[1], m[2], m[3], m[4], m[5], m[6], c[4], c[1][:10] if re.match(r"\d{4}-", c[1]) else d, "sauvetage", "", c[5].strip().title(), c[6].strip().title(), n))
            continue
        if re.match(r"[A-Z]{1,2}-[A-Z]{1,2}[^/]*xlsx$", n):
            for l in t.split("\n"):
                m = CODE.search(l)
                if m:
                    c = [x.strip() for x in l[m.end():].split("\t") if x.strip()]; x = l.lower()
                    E.append((m[1], m[2], m[3], m[4], m[5], m[6], c[0] if c else "", d, "active" if "in business" in x else "liquidation" if "liquidation" in x else "procedure" if "deregistration" in x else "inscrite", "", "", "", n))
            continue
        if re.search(r"(?i)conversion", n):
            for m in re.finditer(r"\d+[.]\s+([^()]{3,150}?)\s*\((\d{4})/?(\d{5,6})/(\d\d)", t):
                E.append(("", "", "", m[2], m[3], m[4], m[1], _date(t, n, d), "conversion", m[4], "", "", n))
            continue
        t = re.sub(r"(?m)^(\s*[KBM]\d{9})[ \t]*\n+\s*(\d)(?=\s)", r"\1\2", t); L = t.split("\n"); i0 = next((i for i, l in enumerate(L) if CODE.search(l)), None)
        if i0 is None:
            continue
        h = "\n".join(L[:i0]); da = _date(h, n, d); ty = _type(h, n); fo = _forme(n); types[n] = (ty, da); cur = None; col = 0
        for l in L[i0:]:
            m = CODE.search(l)
            if not m:
                x = l.strip()
                if x and re.search(r"(?i)have been struck off|re-?instatement of|restoration of", x) and cur is not None:
                    ty = "radiee" if "struck" in x.lower() else "retablie"
                if x and cur and ty != "retablie" and len(x) < 70 and not ENTETE.search(x) and len(l) - len(l.lstrip()) >= col - 2 and col > 8 and (not cur[6] or len(cur[6]) >= 22) and not re.search(r"\d{6}", x):
                    cur[6] = (cur[6] + " " + re.split(r"\t|\s{3,}", x)[0]).strip()
                if x:
                    cur = None
                continue
            r = l[m.end():]; q = re.sub(r"^[\s,:;.\-–—\"]+", "", r); col = m.end() + len(r) - len(q) if "\t" not in l else 0
            nom = re.split(r"\t|\s{3,}", q)[0]; nom = re.sub(r"\s+\d\d/\d\d?(/\d+)?$", "", nom.strip().strip('"')); nom = re.sub(r"\s+Pty\.?$", "", nom).strip(" ,-\r\"")
            cur = [m[1], m[2], m[3], m[4], m[5], m[6], nom, da, ty, fo, "", "", n]; E.append(cur)
    e = pd.DataFrame(E, columns=["p", "a", "s", "a2", "s2", "suf", "nom", "date", "etat", "fo", "ville", "region", "doc"]).fillna("")
    e["an"] = e["a"].where(e["a"].ne(""), e["a2"]); e["seq"] = e["s"].where(e["s"].ne(""), e["s2"].str.zfill(6)); y = pd.to_numeric(e["an"]); sq = pd.to_numeric(e["seq"])
    print(f"[za] {len(e)} mentions ; préfixes {e['p'].value_counts().head(8).to_dict()} ; suffixes {e['suf'].value_counts().head(12).to_dict()} ; types de publications {collections.Counter(v[0] for v in types.values())}", flush=True)
    print("[za] publications " + " ; ".join(f"{k[-34:]} {v[0]} {v[1]}" for k, v in list(types.items()) if re.search("(?i)list|AR|part|gazz|2010192", k))[:7000], flush=True)
    e.loc[~e["p"].isin(["K", "B", "M", "C", ""]), "p"] = ""; vide = e["p"].eq("")
    e.loc[vide, "p"] = "M"; e.loc[vide & ((y > 2011) | (y.eq(2011) & (sq >= 100000))), "p"] = "K"; e.loc[vide & e["suf"].eq("23"), "p"] = "B"; e.loc[vide & e["suf"].isin(["24", "25", "26"]), "p"] = "C"
    e = e[(y >= 1850) & (y <= 2026)]; e["numero"] = e["p"] + e["an"] + e["seq"]; e["nom"] = e["nom"].str.replace(r"\s+", " ", regex=True).str.strip()
    e.loc[~e["nom"].str.contains(r"[A-Za-z0-9]{2}", regex=True) | e["nom"].str.fullmatch(r"(?i)cc|\(?pty\)?( ltd)?|ltd|limited|\d+"), "nom"] = ""
    e["suf"] = e["suf"].where(e["suf"].ne(""), e["fo"]).where(e["p"].ne("B"), "23"); e["ordre"] = e["etat"].map({"inscrite": 0, "sauvetage": 1, "conversion": 2, "procedure": 3, "radiee": 4, "retablie": 5}).fillna(1)
    e = e.sort_values(["date", "ordre"], kind="stable"); g = e.groupby("numero"); o = g[["etat", "date", "doc"]].last(); nn = e[e["nom"].ne("")]
    bon = nn[nn["etat"].ne("retablie")].groupby("numero")["nom"].last(); o["nom"] = bon.reindex(o.index).fillna(nn.groupby("numero")["nom"].last().reindex(o.index))
    o["suf"] = e[e["suf"].isin(list(FORMES))].groupby("numero")["suf"].last().reindex(o.index); o["ville"] = e[e["ville"].ne("")].groupby("numero")["ville"].last().reindex(o.index); o["x_region"] = e[e["region"].ne("")].groupby("numero")["region"].last().reindex(o.index)
    sans = int(o["nom"].isna().sum()); o = o[o["nom"].notna()].reset_index(); print(f"[za] {len(o)} sociétés nommées, {sans} numéros sans nom écartés ; derniers états {o['etat'].value_counts().to_dict()}", flush=True)
    b = o["numero"].str.slice(1, 5) + "/" + o["numero"].str.slice(5); k = pd.DataFrame({"numero": o["numero"], "numero_registre": b + ("/" + o["suf"]).fillna(""), "nom": o["nom"], "forme_brute": o["suf"].map(FORMES).fillna("Company (type not stated)"),
        "statut": o["etat"].map({"radiee": "radie", "retablie": "actif", "sauvetage": "actif", "active": "actif"}).fillna("autre"), "date_fin": o["date"].where(o["etat"].eq("radiee")), "ville": o["ville"], "x_region": o["x_region"], "x_annee_inscription": b.str.slice(0, 4),
        "x_etat": o["etat"].map({"radiee": "radiation publiée", "retablie": "rétablie au registre", "sauvetage": "business rescue (procédure ouverte)", "conversion": "coopérative en conversion", "procedure": "radiation engagée (avis publié)", "active": "en activité (In Business)", "inscrite": "inscrite au registre à cette date", "liquidation": "avis lié à une liquidation"}), "x_date_etat": o["date"]})
    k["source"] = "Afrique du Sud, CIPC, publications officielles"
    if coop:
        L = coop[2].split("\n"); C = {}; print("[coop]", coop[1][-50:], [x.strip()[:90] for x in L[:80] if re.search(r"(?i)\b(name|date|number|datum|reg)\b", x) and not re.search(r"\d", x)][:4], flush=True)
        for i, l in enumerate(L):
            m = re.match(r"\s*(\S.{2,}?)\s{2,}(\d{1,5})\s+(\S*/\S*)\s+(\d\d)\.(\d\d)\.(\d{1,4})\b", l)
            if not m:
                continue
            f = L[i + 1] if i + 1 < len(L) else ""; f = f if not re.search(r"\d\d\.\d\d\.\d", f) else ""; an = m[6] + (re.search(r"(\d+)\s*$", f)[1] if len(m[6]) < 4 and re.search(r"(\d+)\s*$", f) else "")
            suite = re.match(r"\s{0,12}([A-ZÀ-Ü][^\d]{1,60}?)(?:\s{3,}|$)", f); nom = re.sub(r"\s+", " ", m[1] + (" " + suite[1] if suite else "")).strip(); dt = f"{an}-{m[5]}-{m[4]}"
            C.setdefault("COOP-" + m[2], []).append((nom, dt if re.fullmatch(r"(19|20)\d\d-(0[1-9]|1[0-2])-(0[1-9]|[12]\d|3[01])", dt) else None))
        dbl = sum(len({a for a, _ in v}) > 1 for v in C.values()); print(f"[coop] {len(C)} numéros, {dbl} avec plusieurs noms, {sum(v[0][1] is not None for v in C.values())} dates ; années {collections.Counter((v[0][1] or '')[:3] for v in C.values()).most_common(9)}", flush=True)
        c = pd.DataFrame([(a, v[-1][0], v[-1][1]) for a, v in C.items()], columns=["numero", "nom", "date_fin"]); c["forme_brute"] = "Co-operative"; c["statut"] = "radie"; c["x_etat"] = "coopérative radiée"; c["source"] = "Afrique du Sud, CIPC, liste des coopératives radiées"; k = pd.concat([k, c], ignore_index=True)
    k["id"] = "za:" + k["numero"]; k["pays"] = "za"; k["licence"] = "publication officielle, licence non précisée"; k["individuelle"] = False
    lg = k["nom"].str.len(); print(f"[za] base CIPC : {len(k)} ; ids uniques {k['id'].is_unique} ; longueurs de nom {lg.quantile([0, .01, .5, .99, 1]).tolist()} ; formes {k['forme_brute'].value_counts().to_dict()} ; années {k['x_annee_inscription'].value_counts().sort_index().tail(28).to_dict()} ; statuts {k['statut'].value_counts().to_dict()}", flush=True)
    return k


def _reunir(R, k):
    """La base d'avant (bâtiment, LEI) est réunie : une société de même nom garde sa ville et son LEI, les autres sont ajoutées."""
    pd = R.pd; R.r2().download_file("openfirm-site", "_state/europe/za/entreprises.parquet", "/tmp/anc.parquet"); a = pd.read_parquet("/tmp/anc.parquet"); print(f"[za] base d'avant : {len(a)} ; sources {a['source'].value_counts().head(6).to_dict()}", flush=True)
    cle = lambda s: s.fillna("").str.upper().str.replace(r"\(?\bRF\b\)?|\(?\b(PTY|PROPRIETARY|EDMS)\b\.?\)?|\b(LTD|LIMITED|BPK|NPC|CC|INC)\b\.?", " ", regex=True).str.replace("&", "AND").str.replace(r"[^\w]", "", regex=True)
    k = k.copy(); k["_c"] = cle(k["nom"]); a["_c"] = cle(a["nom"]); ko = k[~k["_c"].duplicated(keep=False) & k["_c"].str.len().gt(3)].set_index("_c")["id"]; n = a["numero_registre"].fillna("").str.extract(r"((?:18|19|20)\d\d)/(\d{6})"); a["_n"] = n[0].fillna("") + n[1].fillna("")
    ku = k[k["numero"].str.match(r"[KBM]\d")].assign(_n=lambda x: x["numero"].str.slice(1)); ku = ku[~ku["_n"].duplicated(keep=False)].set_index("_n")["id"]
    a["_i"] = a["id"].where(a["id"].isin(set(k["id"]))).fillna(a["_n"].where(a["_n"].ne("")).map(ku)).fillna(a["_c"].map(ko).where(~a["_c"].duplicated(keep=False)))
    # jamais relier une société radiée au registre à une inscription encore en cours sous le même nom
    rad = set(k.loc[k["statut"].eq("radie"), "id"]); a.loc[a["statut"].eq("actif") & a["_i"].isin(rad) & a["_n"].eq("") & a["id"].ne(a["_i"]), "_i"] = None
    m = a[a["_i"].notna()].drop_duplicates("_i").set_index("_i"); x = k["id"].map
    for c in ("ville", "code_postal", "lei"):
        k[c] = (k[c] if c in k else pd.Series(None, index=k.index, dtype=object)).fillna(x(m[c]))
    ok = x(m["statut"]).eq("actif") & k["statut"].eq("autre") & ~k["x_etat"].fillna("").str.contains("liquidation"); k.loc[ok, "statut"] = "actif"
    r = a[a["_i"].isna()]; print(f"[za] réunion : {int(a['_i'].notna().sum())} lignes d'avant reliées, {len(r)} gardées telles quelles, {int(ok.sum())} sociétés dites actives par l'autre registre, {int(k['lei'].notna().sum())} LEI", flush=True)
    o = pd.concat([k.drop(columns="_c"), r[[c for c in r.columns if c in R.COLS]]], ignore_index=True); print(f"[za] total {len(o)} ; ids uniques {o['id'].is_unique} ; statuts {o['statut'].value_counts().to_dict()} ; vides {o[['nom', 'ville', 'numero_registre', 'date_fin']].isna().mean().round(3).to_dict()}", flush=True)
    return o.drop_duplicates("id")


def sonde(R):
    u = "https://www.npo.gov.za/"
    if not (R.permis(u) and R.permis(u + "api/x")):
        print("robots", flush=True); return
    p, b, g = R._chrome(); hotes = set()
    def note(r):
        q = r.request
        if q.resource_type in ("xhr", "fetch"):
            print("   ", r.status, q.method, r.url[:230], flush=True); hotes.add(r.url.split("/")[2])
    g.on("response", note); g.goto(u, wait_until="load", timeout=90000); time.sleep(12)
    def etat(t):
        x = g.evaluate("document.body.innerText"); print(f"[{t}]", g.url[:150], len(x), "captcha", "captcha" in g.content().lower(), re.sub(r"\s+", " ", x)[:900], flush=True)
        print("   liens", g.evaluate("[...document.querySelectorAll('a,button')].map(a=>(a.innerText||'').trim().slice(0,40)+'>'+(a.getAttribute('href')||'')).filter(x=>x.length>2).slice(0,50)"), flush=True)
    etat("accueil"); print("   robots des services", {h: R.permis(f"https://{h}/api/x") for h in hotes}, flush=True)


def recolte(R):
    raise RuntimeError("sonde seulement")

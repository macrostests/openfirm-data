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


def sonde(R):
    pd = R.pd
    for h in ("stagemarkt.nl", "api.stagemarkt.nl", "www.kvk.nl", "web-api.kvk.nl", "insolventies.rechtspraak.nl", "www.landelijkregisterkinderopvang.nl", "webgate.ec.europa.eu", "www.afm.nl", "www.dnb.nl", "www.niwo.nl", "openkvk.nl", "overheid.io", "www.zoeken.lrza.nl", "zoeken.lrza.nl", "digimv10.desan.nl", "english.nvwa.nl"):
        robots(R, h)
    for x in ("2021/register-derde", "2022/register-achtste"):
        liens(R, f"https://www.uwv.nl/nl/wet-open-overheid/documenten/{x}-aanvraagperiode-now", "imagesdxa|binar|asset|media|xls|api|down|now")
    for u, m in (("https://ind.nl/nl/openbaar-register-erkende-referenten", "register|xls|csv"), ("https://ind.nl/nl/openbaar-register-erkende-referenten/openbaar-register-arbeid", "xls|csv|pdf|down"), ("https://data.overheid.nl/dataset/europese-landbouwsubsidies", "rvo|csv|xls|zip"), ("https://www.niwo.nl/", "register|vergunn|zoek"),
                 ("https://data.openstate.eu/dataset/", "dataset/"), ("https://www.jaarverantwoordingzorg.nl/", "gegevens|data|openbaar|raad"), ("https://www.afm.nl/nl-nl/sector/registers", "register"), ("https://www.skal.nl/", "zoek|bedrij|regist"), ("https://data.overheid.nl/dataset/jaarverantwoording--jeugd-zorg--verzameld-via-digimv-", "digimv|xls|csv|jaarver"),
                 ("https://data.overheid.nl/dataset/81336-provinciaal-arbeidsplaatsen-register--par--2024", "wfs|geo"), ("https://data.overheid.nl/dataset/ontvangers-ict-uitgaven-2015-2022", "xls|csv|ods"), ("https://webgate.ec.europa.eu/competition/transparency/public?lang=en", "transp|search")):
        liens(R, u, m)
    import zipfile
    f = fichier(R, "https://download.belastingdienst.nl/data/anbi/anbi.zip", "/tmp/anbi.zip")
    if f:
        z = zipfile.ZipFile(f); print("[nl] anbi", [(i.filename, i.file_size) for i in z.infolist()], flush=True)
        for i in z.namelist()[:2]:
            if i.lower().endswith("xlsx"):
                forme(R, pd.read_excel(z.open(i), dtype=str), "anbi " + i)
            else:
                print("     balises", sorted(set(re.findall(rb"<(\w+)", z.open(i).read(3000000))))[:30], flush=True)
    f = fichier(R, "https://www.rijksfinancien.nl/sites/default/files/bestanden/open_data/Financiele_instrumenten_2017-2024.csv", "/tmp/fi.csv")
    if f:
        try:
            forme(R, R.lire_csv(f), "instruments financiers")
        except Exception as e:
            print("[nl] fi", str(e)[:200], open(f, "rb").readline()[:400], flush=True)
    f = fichier(R, "https://opendata.rdw.nl/api/views/5k74-3jha/rows.csv?accessType=DOWNLOAD", "/tmp/rdw.csv")
    if f:
        forme(R, pd.read_csv(f, dtype=str), "rdw")
    f = fichier(R, "https://www.tenderned.nl/cms/sites/default/files/2026-10/Dataset_Tenderned-compleet-2021-01-01-2026-10-01.xlsx", "/tmp/tn.xlsx")
    if f:
        for k, d in pd.read_excel(f, sheet_name=None, dtype=str).items():
            forme(R, d, "tenderned " + k)
    f = fichier(R, "https://projecten.rvo.nl/sites/default/files/exported_projects_nl.csv", "/tmp/rvo.csv")
    if f:
        try:
            forme(R, R.lire_csv(f), "rvo projets")
        except Exception as e:
            print("[nl] rvo", str(e)[:200], flush=True)
    try:
        q = urllib.parse.urlencode({"query": "SELECT (COUNT(*) AS ?n) WHERE {?x wdt:P3220 ?k}", "format": "json"}); print("[nl] wikidata P3220", json.loads(R.get("https://query.wikidata.org/sparql?" + q))["results"]["bindings"], flush=True)
        j = json.loads(R.get("https://archive.org/advancedsearch.php?q=kvk+OR+openkvk+OR+handelsregister&fl%5B%5D=identifier&fl%5B%5D=title&fl%5B%5D=mediatype&rows=60&output=json")); print("[nl] archive.org", [(x["identifier"][:60], x.get("title", "")[:60]) for x in j["response"]["docs"] if x.get("mediatype") in ("data", "software", "other")], flush=True)
    except Exception as e:
        print("[nl] wd", str(e)[:100], flush=True)
    for q in ("openkvk", "kvk nummer dataset", "kvk open dataset", "kvk companies", "leerbedrijven", "now subsidie uwv"):
        try:
            j = json.loads(R.get("https://api.github.com/search/repositories?per_page=30&q=" + urllib.parse.quote(q), 60)); time.sleep(7); print("[nl] github", q, [(x["full_name"], x["size"]) for x in j["items"]], flush=True)
        except Exception as e:
            print("[nl] github", str(e)[:100], flush=True)
    vu = []; r = R._chrome(); p, n, g = r
    g.on("request", lambda r: r.resource_type in ("xhr", "fetch") and not re.search("google|cookie|hotjar", r.url) and vu.append((r.method, r.url[:200], (r.post_data or "")[:300])))
    for u in ("https://stagemarkt.nl/leerbedrijven", "https://www.uwv.nl/nl/wet-open-overheid/documenten/2022/register-achtste-aanvraagperiode-now", "https://www.kvk.nl/zoeken/"):
        try:
            if R.permis(u):
                g.goto(u, timeout=60000); time.sleep(8); t = g.inner_text("body"); print("[nl] chrome", u, len(t), "captcha" if re.search("captcha", g.content(), re.I) else "", vu[:15], [x for x in g.eval_on_selector_all("a", "e=>e.map(x=>x.href)") if re.search("xls|register|leerbedr|download", x)][:20], flush=True); vu.clear()
        except Exception as e:
            print("[nl] chrome", u, str(e)[:200], flush=True)


def recolte(R):
    raise RuntimeError("nl : pas encore de lecture")

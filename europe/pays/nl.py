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
    for x in ("2021/register-derde", "2021/register-vierde", "2021/register-vijfde", "2022/register-eerste", "2022/register-tweede", "2022/register-zesde", "2022/register-zevende", "2022/register-achtste"):
        t = R.get(f"https://www.uwv.nl/nl/wet-open-overheid/documenten/{x}-aanvraagperiode-now").decode("utf8", "ignore"); L = sorted(set(re.findall(r"/assets-kai/files/[^\"']+?\.xlsx", t))); print("[nl]", x, L, flush=True)
        for u in L[:1]:
            f = fichier(R, "https://www.uwv.nl" + u, "/tmp/now.xlsx")
            if f:
                for k, d in pd.read_excel(f, sheet_name=None, dtype=str, header=None).items():
                    print("     ", k, d.shape, [[str(v)[:40] for v in d.iloc[i]] for i in range(0, min(len(d), 5)) if i < 5 and not re.search(r"\d{3}", " ".join(str(v) for v in d.iloc[i]))], flush=True)
    f = fichier(R, "https://europese-subsidies.rvo.nl/nl/csv_export?year=210&regulation=All&page&_format=csv", "/tmp/eu.csv")
    if f:
        try:
            d = R.lire_csv(f); forme(R, d, "subsides européens")
        except Exception as e:
            print("[nl] eu", str(e)[:200], flush=True)
    d = pd.read_excel(fichier(R, "https://www.tenderned.nl/cms/sites/default/files/2025-03/Dataset_TenderNed_2010_2015.xlsx", "/tmp/tn.xlsx"), sheet_name=None, dtype=str)
    for k, v in d.items():
        print("[nl] tenderned", k, len(v), [(c, int(v[c].notna().sum())) for c in v.columns if re.search("(?i)gegund|onderneming|naam|kvk|identif|plaats|winn", str(c))], flush=True)
    t = page(R, "https://ind.nl/nl/openbaar-register-erkende-referenten/openbaar-register-arbeid"); print("[nl] ind", len(re.findall("<tr", t)), re.findall(r"<th[^>]*>(.{1,80}?)</th>", t)[:6], len(set(re.findall(r">\s*(\d{8})\s*<", t))), flush=True)
    for u in ("onderzoek", "studie", "uitwisseling"):
        t = page(R, "https://ind.nl/nl/openbaar-register-erkende-referenten/openbaar-register-" + u); print("[nl] ind", u, len(re.findall("<tr", t)), flush=True)
    for u, m in (("https://www.jaarverantwoordingzorg.nl/gegevens-bekijken/verantwoordingsgegevens-per-verslagjaar-datasets", "zip|xls|csv|dataset|digimv"), ("https://www.jaarverantwoordingzorg.nl/over-de-jaarverantwoording/gegevens-bekijken", "zip|xls|csv|dataset|digimv|bekijk"), ("https://openkvk.nl/", "."), ("https://overheid.io/", "."), ("https://openkvk.nl/sitemap.xml", "."), ("https://stagemarkt.nl/sitemap.xml", "."),
                 ("https://www.niwo.nl/nl/bedrijven-zoeken/zoek-vergunninghouders-wegvervoer", "api|zoek|vergunn"), ("https://www.niwo.nl/nl/bedrijven-zoeken/zoek-vihb-lijst", "api|down|lijst"), ("https://www.skal.nl/over-biologisch/zoek-biologische-bedrijven/", "api|zoek|down"), ("https://www.afm.nl/nl-nl/sector/registers/vergunningenregisters", "register|export")):
        t = liens(R, u, m); t.count("<loc>") and print("     loc", t.count("<loc>"), re.findall(r"<loc>(.*?)</loc>", t)[:4] if "sitemap" in t[:3000] else "", flush=True)
    f = fichier(R, "https://download.geodata-utrecht.nl/download/vector/c60f9763-5bfd-49c1-8a86-f3e9552860e6", "/tmp/par")
    if f:
        import zipfile
        print("[nl] par", [(i.filename, i.file_size) for i in zipfile.ZipFile(f).infolist()][:15] if open(f, "rb").read(2) == b"PK" else open(f, "rb").read(300), flush=True)
    p, n, g = R._chrome(); vu = []; rep = []
    def note(r):
        if r.request.resource_type in ("xhr", "fetch") and not re.search("google|cookie|hotjar|_nuxt|sentry|mopinion", r.url):
            try:
                x = r.text(); j = json.loads(x); k = lambda o, n=0: {a: k(b, n + 1) for a, b in list(o.items())[:30]} if isinstance(o, dict) and n < 5 else ([len(o)] + [k(o[0], n + 1)] if isinstance(o, list) and o else type(o).__name__ if not isinstance(o, (int, bool)) else o); rep.append((r.status, r.request.method, r.url[:260], (r.request.post_data or "")[:400], str(k(j))[:1500]))
            except Exception:
                rep.append((r.status, r.request.method, r.url[:260], (r.request.post_data or "")[:300]))
    g.on("response", note)
    for u in ("https://stagemarkt.nl/leerbedrijven/", "https://stagemarkt.nl/leerbedrijven/?locatie=Utrecht&page=2", "https://www.niwo.nl/nl/bedrijven-zoeken/zoek-vergunninghouders-wegvervoer", "https://webgate.ec.europa.eu/competition/transparency/public?lang=en", "https://www.jaarverantwoordingzorg.nl/gegevens-bekijken"):
        try:
            if R.permis(u):
                g.goto(u, timeout=60000); time.sleep(8); print("[nl] chrome", g.url, "captcha" if re.search("captcha", g.content(), re.I) else "", rep[:12], "champs", g.eval_on_selector_all("input,select,button", "e=>e.slice(0,25).map(x=>x.tagName+' '+(x.name||x.id||x.innerText||'').slice(0,40))"), [x for x in g.eval_on_selector_all("a", "e=>e.map(x=>x.href)") if re.search("leerbedrijf|xls|csv|dataset|page=|search", x)][:8], flush=True); rep.clear()
        except Exception as e:
            print("[nl] chrome", u, str(e)[:200], flush=True)


def recolte(R):
    raise RuntimeError("nl : pas encore de lecture")

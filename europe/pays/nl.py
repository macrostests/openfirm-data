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
            vus += 1; m = re.fullmatch(r"([^/]+)/(?:(.*)-)?(\d{8})(?:-(\d{1,12}))?", x)
            if m:
                T.append((m[1], urllib.parse.unquote(m[2] or ""), m[3], m[4] or "", d[:10]))
            else:
                perdus += 1
    d = R.pd.DataFrame(T, columns=["tete", "slug", "kvk", "etab", "maj"]); print(f"[nl] plan du site : {len(L)} fichiers, {vus} adresses, {perdus} non lues, {d['kvk'].nunique()} numéros KVK", flush=True)
    return d


def sonde(R):
    import collections, zipfile
    d = adresses(R); d.to_parquet("/tmp/ok.parquet"); R.r2() and R.r2().upload_file("/tmp/ok.parquet", "openfirm-site", RELAIS)
    print("[nl] têtes", d["tete"].nunique(), d["tete"].value_counts().head(4).to_dict() if d["tete"].nunique() < 50 else "", "sans n° interne", int(d["etab"].eq("").sum()), "sans nom", int(d["slug"].eq("").sum()), "noms par numéro", d.groupby("kvk")["slug"].nunique().value_counts().head(6).to_dict(), "début", d["kvk"].str[:1].value_counts().to_dict(), "années", d["maj"].str[:7].value_counts().head(8).to_dict(), flush=True)
    s = d["slug"]; print("[nl] numéros internes égaux au suivant", int(d["etab"].isin(set(d["kvk"])).sum()), "fins", s.str.extract(r"(-(?:bv|b-v|nv|n-v|vof|v-o-f|cv|ba|ua))$")[0].value_counts().to_dict(), "stichting", int(s.str.contains("stichting").sum()), "longueur max", int(s.str.len().max()), s.str.len().value_counts().sort_index().tail(3).to_dict(), flush=True)
    for h in ("https://www.kvk.nl/producten-bestellen/kvk-handelsregister-open-data-set/",):
        t = liens(R, h, "download|zip|csv")
        for u in dict.fromkeys(re.findall(r"""["']((?:https://www\.kvk\.nl)?/download/[^"']+?\.(?:zip|csv))""", t)):
            f = fichier(R, urllib.parse.urljoin(h, u), "/tmp/k.zip")
            if f:
                z = zipfile.ZipFile(f)
                for i in z.infolist()[:3]:
                    print("     ", i.filename, i.file_size, z.open(i).readline()[:500], flush=True)


def recolte(R):
    raise RuntimeError("nl : pas encore de lecture")

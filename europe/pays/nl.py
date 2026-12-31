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


def sonde(R):
    import collections, gzip
    txt = lambda t: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\\1>", "", t)))).strip()
    for h in ("openkvk.nl", "overheid.io"):
        t = R.get(f"https://{h}/robots.txt").decode(); print("[nl]", h, t.replace("\n", " / ")[-900:], flush=True)
    for u in ("https://overheid.io/voorwaarden", "https://overheid.io/algemene-voorwaarden", "https://overheid.io/over-overheid-io", "https://openkvk.nl/privacy", "https://openkvk.nl/voorwaarden", "https://overheid.io/abonnementen"):
        t = txt(page(R, u, 2)); print("    ", len(t), t[:200], [t[max(0, m.start() - 200):m.end() + 250] for m in re.finditer(r"(?i)(databank|scrap|licenti|hergebruik|kopi|bron van|afkomstig|crawl)", t)][:8], flush=True)
    t = R.get("https://openkvk.nl/sitemap.xml").decode(); L = re.findall(r"<loc>(.*?)</loc>", t); print("[nl] sitemap", len(L), re.findall(r"<lastmod>(.*?)</lastmod>", t)[:3], flush=True)
    for u in (L[0], L[1], L[len(L) // 2], L[-1]):
        time.sleep(1.1); b = R.get(u); b = gzip.decompress(b) if b[:2] == b"\x1f\x8b" else b; t = b.decode("utf8", "ignore"); U = re.findall(r"<loc>(.*?)</loc>", t)
        print("[nl]", u, len(U), len(t), "formes", collections.Counter(re.sub(r"a+", "a", masque(x.replace("https://openkvk.nl", "")))[:40] for x in U).most_common(6), "chiffres", collections.Counter(len(m) for x in U for m in re.findall(r"\d+", x)).most_common(6), "lastmod", re.findall(r"<lastmod>(.*?)</lastmod>", t)[:2], flush=True)
    t = R.get("https://stagemarkt.nl/sitemap.xml").decode(); L = re.findall(r"<loc>(.*?)</loc>", t); print("[nl] stagemarkt", L, flush=True)
    for u in L:
        if u.endswith("/1.xml") or "nuxt" in u:
            time.sleep(1.1); t = R.get(u).decode("utf8", "ignore"); U = re.findall(r"<loc>(.*?)</loc>", t); print("[nl]", u, len(U), collections.Counter(re.sub(r"a+", "a", masque(x.replace("https://stagemarkt.nl", "")))[:60] for x in U).most_common(4), sorted({x.split("/")[3] for x in U if len(x.split("/")) > 3})[:8], flush=True)
    p, n, g = R._chrome(); rep = []
    k = lambda o, n=0: {a: k(b, n + 1) for a, b in list(o.items())[:40]} if isinstance(o, dict) and n < 6 else ([len(o)] + [k(o[0], n + 1)] if isinstance(o, list) and o else type(o).__name__ if not isinstance(o, (int, bool)) else o)
    def note(r):
        if re.search("query-hub|atabase|/api/|_payload", r.url):
            try:
                rep.append((r.status, r.request.method, r.url[:300], (r.request.post_data or "")[:500], str(k(json.loads(r.text())))[:2500]))
            except Exception:
                rep.append((r.status, r.request.method, r.url[:300], (r.request.post_data or "")[:400]))
    g.on("response", note)
    for u in ("https://stagemarkt.nl/bedrijvenregister?type=2", "https://www.niwo.nl/nl/zoek-vergunninghouders", "https://www.niwo.nl/nl/zoek-vihblijst"):
        try:
            g.goto(u, timeout=60000); time.sleep(6); rep.clear() if "stage" in u else None
            if "stage" in u:
                g.locator("button:has-text('Zoek op bedrijfsnaam')").first.click(timeout=8000); time.sleep(1); g.keyboard.type("bakkerij", delay=60); time.sleep(3); g.keyboard.press("Enter"); time.sleep(3); g.locator("button:text-is('Zoeken')").first.click(timeout=8000); time.sleep(6)
            print("[nl] chrome", g.url, rep[-8:], flush=True); rep.clear()
        except Exception as e:
            print("[nl] chrome", u, str(e)[:300], rep[-6:], flush=True); rep.clear()


def recolte(R):
    raise RuntimeError("nl : pas encore de lecture")

"""Ouganda : listes officielles publiées par l'Uganda Registration Services Bureau (URSB)."""
import collections, io, json, os, re, subprocess, urllib.parse

B = "https://ursb.go.ug/wp-content/uploads/"
PDF = {"2026-08-03": B + "2026/08/FInal-Deregistered-Company-Names.pdf", "2025-02-07": B + "2025/02/Deregistered_List_For_Publishing-07_02_2025.pdf",
       "2023-08-14": B + "2025/06/companies-struck-off-the-register-by-notice-on-14th-august-2023-1691997495.pdf"}
PAGES = {"2026-06-18": "https://ursb.go.ug/companies-deregistered-from-the-register-on-18th-june-2026/", "2025-12-30": "https://ursb.go.ug/companies-deregistered-from-the-register-on-30th-december-2025/",
         "restaurees": "https://ursb.go.ug/companies-restored-to-the-registry-by-notice-on-1st-september-2025/", "avis": "https://ursb.go.ug/public-notices/"}


def texte(b):
    open("/tmp/ug.pdf", "wb").write(b)
    subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/ug.pdf /tmp/ug.txt", shell=True)
    return open("/tmp/ug.txt", encoding="utf8", errors="replace").read()


def sonde(R):
    P = R.Poli()
    try:
        for d, u in PDF.items():
            c, e, b = P.lire(u); print(f"[ug] {d} : {c} {e.get('Content-Type')} {len(b)} o", flush=True)
            if b[:4] == b"%PDF":
                t = texte(b); L = [l for l in t.splitlines() if l.strip()]
                f = collections.Counter(re.sub(r"a+", "a", re.sub(r"9+", "9", re.sub(r"\s+", " ", R.masque(l.strip()))))[:30] for l in L)
                print(f"   {t.count(chr(12))} pages, {len(L)} lignes, longs nombres {len(re.findall(r'8[0-9]{13}', t))} ; formes {f.most_common(8)}", flush=True)
                for l in L[:6] + L[len(L) // 2:len(L) // 2 + 6]:
                    print("   |", R.masque(re.sub(r"\s{3,}", " ~ ", l.strip())), flush=True)
        for d, u in PAGES.items():
            c, e, b = P.lire(u); h = b.decode("utf8", "replace")
            print(f"[ug] {d} : {c} {len(b)} o ; tr {h.count('<tr')} ; tables {re.findall(r'<table[^>]*>', h)[:3]} ; fichiers {sorted(set(re.findall(r'https?://[^\"<> ]+?[.](?:pdf|xlsx?|csv)', h)))[:20]} ; cadres {re.findall(r'<iframe[^>]*src=.([^\" >]+)', h)[:5]} ; liens {sorted(set(x for x in re.findall(r'href=.([^\" >]+)', h) if re.search('(?i)regist|struck|compan|notice', x)))[:25]}", flush=True)
    except R.Refus as x:
        print("[ug] refus :", x, flush=True)
    for h in ("eregistry.ursb.go.ug", "obrs-api.ursb.go.ug", "ursb.go.ug"):
        try:
            c, e, b = P.lire(f"https://{h}/robots.txt"); print(f"[ug] robots {h} : {c} {e.get('Content-Type')} {b[:400]!r}", flush=True)
        except Exception as x:
            print(f"[ug] robots {h} : {type(x).__name__} {str(x)[:100]}", flush=True)
    U = "https://eregistry.ursb.go.ug/deregistered-entities"
    if not R.permis(U):
        print("[ug] eregistry interdit", flush=True); return
    p, n, g = R._chrome(); vu = []

    def note(r):
        if r.request.resource_type in ("xhr", "fetch", "script", "document"):
            try:
                x = r.text() if r.request.resource_type in ("xhr", "fetch") else ""
            except Exception:
                x = ""
            j = ""
            try:
                j = json.loads(x); j = forme(j)
            except Exception:
                pass
            vu.append(f"{r.request.method} {r.status} {re.sub(r'(?i)(token|key|k)=[^&]+', r'\1=…', r.url)[:170]} {len(x)} {str(j)[:700]}")
    g.on("response", note)
    try:
        g.goto(U, wait_until="domcontentloaded", timeout=90000); g.wait_for_timeout(15000)
        t = g.locator("body").inner_text(); print(f"[ug] {g.url} texte {len(t)} : début {t[:250]!r} ; tr {g.locator('tr').count()} ; captcha {bool(re.search('(?i)captcha|turnstile', g.content()))}", flush=True)
        print("   champs", g.evaluate("()=>[...document.querySelectorAll('input,select,button,th')].map(e=>[e.tagName,e.type||'',e.placeholder||'',e.tagName=='INPUT'?'':(e.textContent||'').trim().slice(0,30)]).slice(0,40)"), flush=True)
    except Exception as x:
        print(f"[ug] {type(x).__name__} {str(x)[:150]}", flush=True)
    for v in vu:
        print("   ", v, flush=True)
    n.close(); p.stop()


def forme(j, n=0):
    if isinstance(j, dict):
        return {k: forme(v, n + 1) for k, v in list(j.items())[:30]} if n < 4 else "{}"
    if isinstance(j, list):
        return [len(j), forme(j[0], n + 1)] if j else []
    return j if isinstance(j, (int, bool)) and abs(j) < 10**7 else type(j).__name__

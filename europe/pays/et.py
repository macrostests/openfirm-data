"""Éthiopie : sources officielles publiques d'entreprises."""
import re, json, urllib.parse


def forme(R, u, c, e, b, liens=45):
    t = b.decode("utf-8", "replace"); ty = (e.get("Content-Type") or "")[:40]
    print(f"\n[et] {u} : HTTP {c} {ty} {len(b)} o ; captcha={'captcha' in t.lower()}", flush=True)
    if "html" in ty:
        ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t); print("   titre", ti and ti.group(1).strip()[:100], "; tableaux", t.count("<table"), "lignes", t.count("<tr"))
        L = sorted(set(re.findall(r'(?:href|src)=["\']([^"\'#]+)', t)))
        F = [x for x in L if re.search(r"(?i)\.(xlsx?|csv|zip|pdf|js)(\?|$)", x)]; print("   fichiers", [x[-110:] for x in F][:liens]); print("   liens", [x[:90] for x in L if x not in F and not re.search(r"(?i)\.(css|png|jpg|svg|ico|webp|woff2?)|fonts\.|facebook|twitter|mailto|tel:", x)][:liens])
    elif "json" in ty:
        try:
            j = json.loads(t); print("   json", type(j).__name__, list(j)[:20] if isinstance(j, dict) else (len(j), list(j[0])[:30] if j and isinstance(j[0], dict) else ""))
        except Exception as x:
            print("   json illisible", type(x).__name__)
    else:
        print("   début", R.masque(t[:60]))


def essai(R, P, U, **k):
    for u in U:
        try:
            c, e, b = P.lire(u, timeout=45, maxi=3000000); forme(R, u, c, e, b, **k)
        except Exception as x:
            print(f"[et] {u} : {type(x).__name__} {str(x)[:160]}", flush=True)


E = "https://www.eca.gov.et/wp-content/uploads/"
AM = "የኮንስትራክሽን-ምዝገባ-መረጃ-"


def medias(P):   # listes publiées par l'autorité : inscriptions d'entreprises de construction (pas les listes de professionnels, qui sont des personnes)
    G = {}
    for p in range(1, 6):
        c, e, b = P.lire(f"https://www.eca.gov.et/wp-json/wp/v2/media?per_page=100&page={p}&_fields=source_url,mime_type,date", timeout=90)
        if c != 200 or b[:1] != b"[":
            break
        for x in json.loads(b):
            u = urllib.parse.unquote(x["source_url"])
            if x["mime_type"] == "application/pdf" and re.search(r"(?i)contractor|consultant|system-report|web-report|ምዝገባ", u):
                G[u] = x["date"][:10]
    return G


def tables(b):   # rangées du PDF, cellules telles que tracées
    import subprocess, sys
    try:
        import pdfplumber
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "-q", "install", "pdfplumber"], check=True); import pdfplumber
    import io
    with pdfplumber.open(io.BytesIO(b)) as d:
        for p in d.pages:
            for t in p.extract_tables():
                for r in t:
                    yield [re.sub(r"\s+", " ", str(c or "")).strip() for c in r]
            p.close()


def sonde(R):
    import collections, time
    P = R.Poli()
    for u in ("https://mfrpublic.moh.gov.et/developers", "https://mfrpublic.moh.gov.et/data-request/facilities", "https://mfrpublic.moh.gov.et/search"):
        c, e, b = P.lire(u, timeout=60); t = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace")))
        print("\n[et]", u, c, len(t), [t[max(0, m.start() - 100):m.end() + 700] for m in re.finditer(r"(?i)acceptable use|bulk|scrap|reviewed", t)][:6] if "search" not in u else [re.sub(r"\d", "9", m.group(0)) for m in re.finditer(r"(?i)page \d+ of [\d,]+|[\d,]+ (?:facilities|results)", t)][:5])
    G = medias(P); print("[et] listes", len(G), flush=True)
    for u, d in G.items():
        t0 = time.time(); n = 0; F = collections.Counter(); H = []; V = collections.defaultdict(collections.Counter); ex = {}
        try:
            c, e, b = P.lire(urllib.parse.quote(u, safe=":/"), timeout=300)
            for r in tables(b):
                n += 1; F[len(r)] += 1
                if re.search(r"(?i)\bname\b", " ".join(r)) and len(H) < 3:
                    H.append(r)
                for i, v in enumerate(r):
                    V[(len(r), i)][v[:40]] += 1
                ex.setdefault(len(r), []).append([R.masque(v)[:28] for v in r]) if n % 97 == 5 else None
            print(f"\n[et] {u.split('/')[-1][:70]} {d} : {n} rangées, largeurs {F.most_common(5)}, {int(time.time() - t0)} s ; entêtes {H}", flush=True)
            w = F.most_common(1)[0][0]
            print("   vides", [V[(w, i)][""] for i in range(w)], "distinctes", [len(V[(w, i)]) for i in range(w)], "formes", ex.get(w, [])[:3])
            for i in range(w):
                if len(V[(w, i)]) < 30:
                    print("   colonne", i, [(k, v) for k, v in V[(w, i)].most_common(12) if v > 5])
        except Exception as x:
            print(u[-50:], type(x).__name__, str(x)[:150])

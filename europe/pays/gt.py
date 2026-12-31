"""Guatemala : listes officielles d'entreprises."""
import collections, html as H, json, re, urllib.parse


def liens(t, u):
    return sorted({(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(b))).strip()[:50], urllib.parse.urljoin(u, H.unescape(a))[:170]) for a, b in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', t)})


def essai(P, u, f, **k):
    try:
        c, e, b = P.lire(u, timeout=60, **k); print(f"[gt] {u[:170]} HTTP {c} {e.get('Content-Type')} {len(b)}", flush=True)
        if c == 200:
            f(b)
        return b if c == 200 else None
    except Exception as x:
        print(f"[gt] {u[:170]} {type(x).__name__} {str(x)[:140]}", flush=True)


def page(u, motif=None, n=70):
    def f(b):
        t = b.decode("utf-8", "replace"); L = liens(t, u); print("   titre", re.findall(r"(?s)<title[^>]*>(.*?)</title>", t)[:1], len(L), "liens", [x for x in L if not motif or re.search(motif, " ".join(x), re.I)][:n], "scripts", re.findall(r'<script[^>]+src=["\']([^"\']+)', t)[-6:], flush=True)
    return f


def ckan(b):
    j = json.loads(b); r = j["result"]; print("   total", r["count"], flush=True)
    for d in r["results"]:
        print("   -", d.get("name", "")[:90], "|", (d.get("organization") or {}).get("name"), "|", d.get("license_id"), "|", [(x.get("format"), x.get("size"), (x.get("name") or "")[:40], (x.get("url") or "")[-90:]) for x in d.get("resources", [])][:3], flush=True)


def noms(u, m=None, n=200):   # adresses seules, compactes
    def f(b):
        t = b.decode("utf-8", "replace"); L = sorted({(x[0][:45], x[1].replace("https://", "")) for x in liens(t, u) if not m or re.search(m, " ".join(x), re.I)})
        for i in range(0, min(len(L), n), 6):
            print("   ", " | ".join(f"{a} > {c}" for a, c in L[i:i + 6]), flush=True)
    return f


def wp(b):
    for d in json.loads(b):
        print("   ", (d.get("date") or "")[:10], d.get("mime_type") or d.get("subtype") or d.get("type"), H.unescape((d.get("title") or {}).get("rendered", "") if isinstance(d.get("title"), dict) else str(d.get("title")))[:80], (d.get("source_url") or d.get("url") or d.get("link") or "").replace("https://", "")[:150], flush=True)


def tableur(b, R):   # feuilles, dimensions et en-têtes ; les valeurs sont masquées
    import io
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl", "xlrd"], check=False)
    try:
        S = R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str)
    except Exception as e:
        print("   illisible", type(e).__name__, str(e)[:100], b[:4], flush=True); return
    for k, d in list(S.items())[:12]:
        print("   feuille", R.masque(k), d.shape, "remplissage", [int(d[c].notna().sum()) for c in d.columns[:14]], "distincts", [int(d[c].nunique()) for c in d.columns[:14]], flush=True)
        for i in range(min(4, len(d))):
            print("      ligne", i, [R.masque(x)[:28] for x in d.iloc[i].tolist()[:14]], flush=True)


def pdf(b, R, pages=2):   # nombre de pages, forme des premières lignes, comptes
    import subprocess
    if not b[:5].startswith(b"%PDF"):
        print("   pas un PDF", b[:4], flush=True); return ""
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/gt.pdf", "wb").write(b); i = subprocess.run(["pdfinfo", "/tmp/gt.pdf"], capture_output=True, text=True).stdout
    t = subprocess.run(["pdftotext", "-layout", "/tmp/gt.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); L = [l for l in t.splitlines() if l.strip()]
    print("  ", re.findall(r"(?:Pages|CreationDate|ModDate):\s*(.*)", i), "lignes", len(L), "avec NIT", sum(bool(re.search(r"\b\d{4,9}-?[\dK]\b", l)) for l in L), "S.A.", len(re.findall(r"SOCIEDAD\s+AN[OÓ]NIMA|S\.\s?A\.", t, re.I)), flush=True)
    for p in t.split("\f")[:pages]:
        for l in [l for l in p.splitlines() if l.strip()][:12]:
            print("     ", re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", l))[:200], flush=True)
    return t


def sonde(R):
    P = R.Poli(); S = "https://portal.sat.gob.gt/portal/"
    R.r2().download_file("openfirm-site", "_state/europe/gt/entreprises.parquet", "/tmp/anc.parquet"); a = R.pd.read_parquet("/tmp/anc.parquet")
    print("[gt] base", len(a), a["source"].value_counts().to_dict(), "numero", a["numero"].map(R.masque).value_counts().head(5).to_dict(), "registre", a["numero_registre"].fillna("").map(R.masque).value_counts().head(12).to_dict(), "statut", a["statut"].value_counts().to_dict(), "formes", a["forme_brute"].value_counts().head(8).to_dict(), flush=True)
    W = "https://www.inacop.gob.gt/wp-content/uploads/2024/08/LISTADO-DE-COOP.-DE-"
    for g in ("PRIMER", "SEGUNDO", "TERCER"):
        essai(P, W + g + "-GRADO.pdf", lambda b: pdf(b, R, 1))
    D = "https://medicamentos.mspas.gob.gt/phocadownload/"
    for f in ("210313%20LISTADO%20DE%20FARMACIAS.xlsx", "laboratorios/laboratorios-farmaceuticos-cumplen-con-bpm-28-nov-2025.xlsx", "laboratorios/laboratorios-naturales-14-may-2024.xlsx", "laboratorios/terceros-autorizados/laboratorios-terceros-autorizados-febrero-2026.xlsx"):
        essai(P, D + f, lambda b: tableur(b, R))
    def afines(b):
        t = b.decode("utf-8", "replace")
        for u in re.findall(r'href="([^"]*listado-de-inscripciones-vigentes[^"]*)"', t)[:1]:
            u = urllib.parse.urljoin(D, u); print("   ", len(u)); c, e, x = P.lire(u); print("   ", c, len(x)); tableur(x, R)
    essai(P, "https://medicamentos.mspas.gob.gt/index.php/consultas/listado-de-productos-medicos", afines)
    for h in ("imprentas-inscritas/", "transparencia/listado-de-contribuyentes-morosos/", "certificador-de-dte/", "operador-economico-autorizado/", "auxiliares-de-la-funcion-publica/", "sistemas-web/retencioneswebiva/", "consulta-publica-retencion-liberacion/", "registro-de-exportadores-en-agencia-virtual/"):
        essai(P, S + h, lambda b, h=h: (noms(S, r"descarga/|\.(pdf|xlsx?|csv|zip|ods)", 40)(b), print("    lignes", len(re.findall(rb"<tr", b)), "iframes", re.findall(rb"<iframe[^>]+src=.([^\"']+)", b)[:4], flush=True)))
    def forme(u):
        def f(b):
            t = b.decode("utf-8", "replace"); x = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", t); L = liens(t, u)
            print("   titre", re.findall(r"(?s)<title[^>]*>(.*?)</title>", t)[:1], "lignes", len(re.findall("<tr", t)), "champs", [q[:140] for q in re.findall(r"<(?:form|input|select|iframe)[^>]*>", x) if "VIEWSTATE" not in q][:14], "captcha", bool(re.search("captcha", t, re.I)), "texte", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()[:700], flush=True)
            for i in range(0, min(len(L), 40), 8):
                print("   ", " | ".join(f"{a} > {c}" for a, c in L[i:i + 8]), flush=True)
        return f
    for h in ("https://registro.inguat.gob.gt/", "https://rem.mineco.gob.gt/rem-web/publico/inicio.xhtml", "http://siadreg.mspas.gob.gt/consulta/", "https://www.mineco.gob.gt/empresas-precalificadas", "https://datos.conred.gob.gt/", "https://tramites.disercomi.gob.gt/", "https://www.dgac.gob.gt/", "https://www.rpi.gob.gt/", "https://dca.gob.gt/robots.txt", "https://www.marn.gob.gt/robots.txt"):
        essai(P, h, forme(h))


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

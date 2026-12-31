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
    essai(P, S + "project/agentes-de-retencion-iva-2/", lambda b: pdf(b, R))
    essai(P, "https://www.inacop.gob.gt/cooperativas-activas-y-registradas/", noms("https://www.inacop.gob.gt/", r"\.(pdf|xlsx?|csv)|activas|registrad", 40))
    essai(P, "https://registro-ext.inacop.gob.gt/Visitor.aspx", page("https://registro-ext.inacop.gob.gt/"))
    M = "https://medicamentos.mspas.gob.gt/index.php/"
    for q in ("consultas/lfv", "descargas/listado-de-laboratorios-clinicos-autorizados", "consultas/listado-de-laboratorios-de-productos-farmaceuticos", "descargas/listado-de-laboratorios-afines-y-su-cumplimiento-de-bpm", "consultas/listado-de-laboratorios-naturales-y-su-cumplimiento-de-bpm", "consultas/listado-de-laboratorios-terceros-autorizados", "consultas/listado-de-productos-medicos", "servicios/sustancias-controladas/pasos-para-el-registro-de-empresas"):
        essai(P, M + q, lambda b, u=M + q: (noms(u, r"download|\.(pdf|xlsx?|csv|zip)", 40)(b), print("    tables", len(re.findall(rb"<table", b)), "lignes", len(re.findall(rb"<tr", b)), "iframes", re.findall(rb"<iframe[^>]+src=.([^\"']+)", b)[:4], flush=True)))
    essai(P, "http://siadreg.mspas.gob.gt/consulta/", page("http://siadreg.mspas.gob.gt/consulta/"))
    for q in ("listado", "consolidadoras", "transportistas", "agentes", "depositos", "importadores", "empresas", "certificadores", "retencion", "imprentas"):
        essai(P, S + "wp-json/wp/v2/search?per_page=50&search=" + urllib.parse.quote(q), wp)
    for h in (S + "project/terceros-autorizados/", S + "libre-acceso-la-informacion-publica/", S + "transparencia/"):
        essai(P, h, noms(S, r"(?:pdf|xlsx?|csv|zip|ods)\b", 60))
    for h in ("https://rem.mineco.gob.gt/rem-web/publico/inicio.xhtml", "https://rmvm.gob.gt", "https://rgm.gob.gt/", "https://www.mineco.gob.gt/transparencia/tu-gobierno-en-numeros", "https://www.mineco.gob.gt/informacion-publica/informacion-publica-de-oficio", "https://diacoenlineav2.diaco.gob.gt/"):
        essai(P, h, noms(h, r"list|empres|direct|abiert|emisor|\.xlsx?|merc|registr|29|numeral", 60))


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

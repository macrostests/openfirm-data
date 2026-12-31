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


def entete(b, R):   # ligne de titres (textes généraux) : la première ligne qui a au moins trois cellules courtes, sans chiffre
    import io, subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl", "xlrd"], check=False)
    for k, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
        for i in range(min(12, len(d))):
            L = [str(x) for x in d.iloc[i].dropna()]
            if len(L) >= 3 and re.search(r"(?i)nombre|direcci|empresa|registro|licencia|titular|establecim", " ".join(L)):
                print("   titres, ligne", i, [re.sub(r"\s+", " ", x)[:40] for x in L], "suite", [[R.masque(x)[:45] for x in d.iloc[j]] for j in (i + 1, i + 50) if j < len(d)], flush=True); break


def sonde(R):
    P = R.Poli(); S = "https://portal.sat.gob.gt/portal/"; D = "https://medicamentos.mspas.gob.gt/phocadownload/"; M = "https://medicamentos.mspas.gob.gt/index.php/"
    for f in ("210313%20LISTADO%20DE%20FARMACIAS.xlsx", "laboratorios/laboratorios-farmaceuticos-cumplen-con-bpm-28-nov-2025.xlsx", "laboratorios/laboratorios-naturales-14-may-2024.xlsx"):
        essai(P, D + f, lambda b: entete(b, R))
    vus = set()
    def fichiers(b):
        for u in re.findall(r'href="([^"]*phocadownload/[^"]*\.xlsx?)"', b.decode("utf-8", "replace")):
            u = urllib.parse.quote(urllib.parse.urljoin(D, H.unescape(u)), safe=":/%?=&")
            if u not in vus and "FORMA" not in u and "F-S" not in u:
                vus.add(u); essai(P, u, lambda x: entete(x, R))
    for q in ("consultas/listado-de-productos-medicos", "consultas/listado-actualizado-de-productos-cancelados", "consultas/listado-de-productos-vencidos-a-la-fecha", "consultas/comites-de-etica-en-investigacion", "consultas/productos-con-patente-vigente"):
        essai(P, M + q, fichiers)
    essai(P, "https://medicamentos.mspas.gob.gt/servicios/consultas/registros/sanitarios-y-reconocimiento-mutuo", lambda b: (fichiers(b), noms(M, r"registro|consulta", 30)(b)))
    essai(P, "https://www.inacop.gob.gt/wp-content/uploads/2024/08/LISTADO-DE-COOP.-DE-PRIMER-GRADO.pdf", page("https://www.inacop.gob.gt/", None, 5))
    essai(P, "https://www.inacop.gob.gt/wp-json/wp/v2/media?per_page=60&_fields=date,mime_type,title,source_url&search=listado", wp)
    def aux(b):
        for u in sorted(set(re.findall(r'href="([^"]*/auxiliares-de-la-funcion-publica/9\d+/[^"]*)"', b.decode("utf-8", "replace")))):
            print("  ", u[-70:]); essai(P, u, lambda x: pdf(x, R, 1) if x[:4] == b"%PDF" else entete(x, R))
    essai(P, S + "auxiliares-de-la-funcion-publica/", aux)
    essai(P, "https://rem.mineco.gob.gt/rem-web/publico/entes-inscritos.xhtml", lambda b: print("   lignes", len(re.findall(rb"<tr", b)), "titres", [re.sub(r"<[^>]+>", "", x)[:40] for x in re.findall(r"(?s)<th[^>]*>(.*?)</th>", b.decode("utf-8", "replace"))][:15], re.findall(rb"(?:rowCount|total)[^,;]{0,30}", b)[:4]))
    for q in ("listado", "empresas", "licencias", "registro", "establecimientos"):
        essai(P, "https://marn.gob.gt/wp-json/wp/v2/media?per_page=30&_fields=date,mime_type,title,source_url&search=" + q, wp)
    essai(P, "https://dca.gob.gt/", noms("https://dca.gob.gt/", r"edict|legal|sumario|public|avis|anunci|sociedad", 60))
    essai(P, "https://eportal.registromercantil.gob.gt/", lambda b: print("   texte", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf-8", "replace"))))[:900], "captcha", b"captcha" in b.lower(), re.findall(rb'(?:href|src|action)="([^"]+)"', b)[:50]))
    essai(P, "https://sedevirtual.registromercantil.gob.gt/", lambda b: print("   ", b.decode("utf-8", "replace")[:810]))


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

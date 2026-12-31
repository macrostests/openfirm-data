"""Panama : listes officielles du Registro Público (sociétés suspendues et dissoutes, Excel), de la DGI et de la Gaceta Oficial."""
import re, html, urllib.parse


def liens(b, base):
    t = b.decode("utf-8", "replace")
    return sorted({urllib.parse.urljoin(base, html.unescape(x)) for x in re.findall(r"""(?:href|src|action)=["']([^"']+)""", t)})


def titre(b):
    t = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def essai(R, P, u, n=700, tous=False, **k):
    try:
        c, e, b = P.lire(u, **k)
    except Exception as x:
        print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
    print(f"[pa] {u} : HTTP {c}, {e.get('Content-Type')}, {len(b)} o, longueur {e.get('Content-Length')}", flush=True)
    if "html" in (e.get("Content-Type") or ""):
        L = liens(b, u); F = [x for x in L if re.search(r"(?i)[.](xlsx?|csv|zip|pdf|ods|txt|rar)|download|descarg|list", x)]
        print("   texte :", titre(b)[:n], "\n   fichiers :", F[:80], flush=True)
        if tous:
            print("   liens :", [x for x in L if x not in F][:80], flush=True)
    return b


RP = "https://registro-publico.gob.pa/descargarfoliossuspendidos/"
FICHIERS = ("Listado_PJ_a_Disolver_Bloque1.xlsx", "Listado_PJ_Disueltas_Bloque1.xlsx", "Listado_Disolver_Bloque2.xlsx", "Listado_PJ_Disueltas_Bloque2.xlsx", "Listado_PJ_a_Disolver_Etapa2-Bloque1_Ley52.xlsx")


def feuilles(R, P, f):   # une seule lecture par fichier, toutes les feuilles, sans en-tête supposé
    import io, openpyxl
    c, e, b = P.lire(RP + f, timeout=600)
    if c != 200 or b[:2] != b"PK":
        raise RuntimeError(f"{f} : HTTP {c}, {len(b)} o, pas un classeur")
    w = openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True); print(f"[pa] {f} : {len(b)} o, modifié {e.get('Last-Modified')}, feuilles {len(w.sheetnames)}", flush=True)
    return [(s.title, [list(l) for l in s.iter_rows(values_only=True) if any(x is not None for x in l)]) for s in w.worksheets]


DGI = "https://dgi.mef.gob.pa/"
CNBC = "https://cnbc.mef.gob.pa/wp-content/uploads/2023/04/"


def pdf(P, u):
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    c, e, b = P.lire(urllib.parse.quote(u, safe=":/%?=&"), timeout=600)
    if c != 200 or b[:5] != b"%PDF-":
        raise RuntimeError(f"HTTP {c}, {len(b)} o, pas un PDF")
    open("/tmp/pa.pdf", "wb").write(b); r = subprocess.run(["pdftotext", "-layout", "/tmp/pa.pdf", "-"], capture_output=True, timeout=900)
    return len(b), r.stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli()
    c, e, b = P.lire("https://registro-publico.gob.pa/foliossuspendidos/static/js/main.87858171.chunk.js"); t = b.decode("utf-8", "replace")
    print("[pa] application des folios :", c, len(b), sorted(set(re.findall(r"""["'`]((?:https?:/)?/[^"'`\\s]{3,140})""", t)))[:40], "captcha" in t.lower(), [t[max(0, m.start() - 200):m.end() + 300] for m in re.finditer(r"fetch\(|axios[.]|[.]post\(|[.]get\(", t)][:4], flush=True)
    for u in ("robots.txt",):
        print("[pa] robots :", P.lire("https://registro-publico.gob.pa/robots.txt")[2][:900], flush=True)
    for u in [DGI + f"Novedades/Anexo-R-201-324{k}.pdf" for k in (0, 1, 2)] + ["https://cnbc.mef.gob.pa/wp-content/uploads/2023/05/Resolucion-201-3241-abril-2023.pdf"]:
        try:
            n, t = pdf(P, u); L = [l for l in t.splitlines() if l.strip()]
            print(f"[pa] {u[-70:]} : {n} o, {t.count(chr(12))} pages, {len(L)} lignes, {sum(bool(re.search(r'[0-9]+-[0-9]+-[0-9]{2,}', l)) for l in L)} avec RUC", flush=True)
        except Exception as x:
            print(f"[pa] {u[-70:]} : {type(x).__name__} {str(x)[:120]}", flush=True)
    for u in ("resolucion-de-disolucion-de-personas-juridicas-suspendidas-2019/",):
        c, e, b = P.lire("https://cnbc.mef.gob.pa/" + u); print("[pa]", u, c, [x for x in liens(b, "https://cnbc.mef.gob.pa/") if ".pdf" in x or "juridica" in x][:40], flush=True)

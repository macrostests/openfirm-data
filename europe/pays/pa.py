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


CEDULE = re.compile(r"^(?:0?[1-9]|1[0-3]|PE|E|N|EE|NT)(?:-?(?:AV|PI|N|NT|E))?-[0-9]+-[0-9]+$")
RUC = r"[0-9A-Z]{1,14}(?:-[0-9A-Z]{1,6})?-[0-9]{1,6}-[0-9]{1,10}(?:-[0-9]{1,6})?"


def lignes_pdf(t):   # numéro d'ordre facultatif, RUC, chiffre de contrôle facultatif, nom ; la suite d'un nom coupé n'est pas reprise
    S = []
    for l in t.splitlines():
        m = re.match(r"^\s*(?:([0-9][0-9.,]*)\s+)?(" + RUC + r")\s+(?:(?:DV\s*)?([0-9]{1,2})\s{2,})?(\S.*?)\s*$", l)
        if m and re.search(r"[^\W\d_]", m.group(4)):
            S.append((m.group(1), m.group(2), re.split(r"\s{3,}", m.group(4))[0]))
    return S


def sonde(R):
    import collections
    P = R.Poli(); F = lambda x: re.sub("a+", "a", re.sub("9+", "9", R.masque(x)))
    R.r2().download_file("openfirm-site", "_state/europe/pa/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); o = a[a["source"].str.startswith("Achats")]
    print("[pa] numéros des achats :", collections.Counter(R.re.sub("(9|a)+", "x", R.masque(x)) for x in o["numero"]).most_common(12), flush=True)
    c, e, b = P.lire("https://registro-publico.gob.pa/foliossuspendidos/static/js/main.87858171.chunk.js"); t = b.decode("utf-8", "replace")
    k = t.find("api.rp.gob.pa"); print("[pa] application des folios :", re.sub(r"[^\x20-\x7e]", " ", t[max(0, k - 900):k + 900]), flush=True); k = t.find("anotacionapi"); print("[pa]", t[max(0, k - 500):k + 1500], flush=True)
    for u in ("ListadoM", "ListadoSocied", "Ruc-moroso/listado", "CCIC/Lis-CC"):
        try:
            c, e, b = P.lire(DGI + u); t = titre(b); k = max(0, t.find("201-") - 200)
            print(f"[pa] {u} : HTTP {c}, {len(b)} o ; {t[k:k + 800]} ; {[x for x in liens(b, DGI + u) if re.search('(?i)[.]pdf|xls', x)][:30]}", flush=True)
        except Exception as x:
            print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True)
    for u in ("resolucion-de-disolucion-de-personas-juridicas-2021/", "resolucion-de-disolucion-de-personas-juridicas-2022/", "resolucion-de-disolucion-de-personas-juridicas-suspendidas-2019/", "resolucion-de-personas-juridicas-suspendidas-2023/", "resoluciones-de-disolucion-de-personas-juridicas-2018/", "resoluciones-de-personas-juridicas-suspendidas-por-tasa-unica-2017/"):
        try:
            c, e, b = P.lire("https://cnbc.mef.gob.pa/" + u); L = [x for x in liens(b, "https://cnbc.mef.gob.pa/") if ".pdf" in x and "uploads" in x]; print(f"[pa] {u} : HTTP {c}, {len(L)} fichiers", flush=True)
            for x in L:
                print("      ", x.split("/uploads/")[1].replace("-", "_"), flush=True)
        except Exception as x:
            print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True)
    for u in ("Novedades/Listado-Ruc-201-3607.pdf", "pdf/ListadoRuc.pdf", "Ruc-moroso/Anexo 1 Ruc con Duplicidad.pdf", "Ruc-moroso/Anexo 2 Ruc no identificados en el Registro Público.pdf", "itbms/Pdf-Retencion/LISTADO AGENTES DE RETENCION 2026.pdf", "itbms/Pdf-Retencion/LISTA NUEVOS DESIGNADOS PERIODO-2027.pdf",
              "graco/gcf/Listado de Grandes Contribuyentes 2023 - PUBLICACIÓN FINAL.pdf", "Novedades/Anexo-R-201-3240.pdf", "LDRd/Resoluciones/Resolución N° 201-3447-ANEXO TOMO I-15 de abril de 2025.pdf", "pdf/Empresas Inscrita-Agencia Panamá Pacifico al 19-01-2026.pdf"):
        try:
            n, t = pdf(P, DGI + u); L = [l for l in t.splitlines() if l.strip()]; S = lignes_pdf(t); r = [x[1] for x in S]
            print(f"[pa] {u[-60:]} : {n} o, {t.count(chr(12))} pages, {len(L)} lignes, {len(S)} lues, {len(set(r))} RUC distincts, {sum(bool(CEDULE.match(x)) for x in r)} de forme personnelle", flush=True)
            print("      formes", collections.Counter(re.sub("9+", "9", R.masque(x)).replace("-", "_") for x in r).most_common(12), "; non lues", collections.Counter(F(l.strip())[:60] for l in L if not lignes_pdf(l)).most_common(8), flush=True)
            print("      milieu", [re.sub(" {2,}", lambda m: f"<{len(m.group())}>", R.masque(l)).replace("-", "_") for l in L[len(L) // 2:len(L) // 2 + 3]], flush=True)
        except Exception as x:
            print(f"[pa] {u[-60:]} : {type(x).__name__} {str(x)[:120]}", flush=True)

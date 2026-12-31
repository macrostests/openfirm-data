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
    import collections
    P = R.Poli(); vus = {}
    R.r2().download_file("openfirm-site", "_state/europe/pa/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
    print("[pa] numero_registre :", collections.Counter(re.sub("a+", "a", R.masque(x)) for x in a["numero_registre"].dropna()).most_common(15), flush=True)
    for u in ("https://registro-publico.gob.pa/foliossuspendidos/", DGI + "_7facturaelectronica/Listadofe", DGI + "graco/graco-lista", DGI + "EmpresasInscritas", DGI + "CCIC/ListadoCC", DGI + "Noved", DGI + "Juridico/acerca", "https://cnbc.mef.gob.pa/page-sitemap.xml"):
        try:
            c, e, b = P.lire(u); t = b.decode("utf-8", "replace")
            print(f"[pa] {u} : HTTP {c}, {len(b)} o ; {titre(b)[:900] if 'registro' in u else ''} ; formulaires {re.findall(r'(?i)<(?:form|input|iframe|select)[^>]{0,160}', t)[:8]}", flush=True)
            for x in [x for x in liens(b, u) if x not in vus and re.search(r"(?i)[.](pdf|xlsx?|csv|js)|suspend|jurid", x) and not re.search(r"(?i)jquery|bootstrap|wp-incl|plugins", x)][:40]:
                vus[x] = 1; print("     ", x[:200], flush=True)
        except Exception as x:
            print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True)
    for u in [DGI + "LDRd/Resoluciones/RESOLUCIÓN No.201-7109 de 01 DE SEPTIEMBRE DE 2025 listado RUC SUSPENDIDOS.pdf", DGI + "LDRd/Resoluciones/Resolución N° 201-3447-ANEXO TOMO I-15 de abril de 2025.pdf", DGI + "LDRd/Resoluciones/Resolución 201-3346 del 13 de abril de 2023.pdf",
              DGI + "LDRd/Resoluciones/Resolución 201-4488 del 4 de junio de 2025 actualización.pdf", DGI + "itbms/Pdf-Retencion/LISTA NUEVOS DESIGNADOS PERIODO-2027.pdf", DGI + "itbms/Pdf-Retencion/2026_LISTADO NUEVOS DESIGNADOS PERIODO V.2.pdf", DGI + "itbms/Pdf-Retencion/Resolución-201-8066-24-08-2023-Nuevos-agentes-retención-ITBMS-2024.pdf",
              DGI + "ITBMS/Pdf-Retencion/Resolución 201-6793.pdf", DGI + "pdf/Empresas Inscrita-Agencia Panamá Pacifico al 19-01-2026.pdf", "https://mici.gob.pa/wp-content/uploads/2026/05/Listado-de-Empresas-Sem-y-Emma-Mayo-2026.pdf",
              CNBC + "RESOLUCION-No.201-2412-DE-26-DE-MARZO-DE-2021.pdf", CNBC + "RESOLUCION-No.201-2413-DE-26-DE-MARZO-DE-2021.pdf", CNBC + "RESOLUCION-No.201-0676-12-DE-MARZO-DE-2019.pdf", CNBC + "RESOLUCION-No.201-0677-12-DE-MARZO-DE-2019.pdf"] + [CNBC + f"RESOLUCION-No.201-573{k}-29-DE-AGOSTO-DE-2018.pdf" for k in (2, 3, 5)] + [DGI + "graco/gcf/Listado de Grandes Contribuyentes Abril 2026.pdf"]:
        try:
            n, t = pdf(P, u); L = [l for l in t.splitlines() if l.strip()]
            print(f"[pa] {u[-70:]} : {n} o, {t.count(chr(12))} pages, {len(t)} car., {len(L)} lignes, {sum(bool(re.search(r'[0-9]+-[0-9]+-[0-9]{2,}', l)) for l in L)} avec RUC ; {[re.sub('a+', 'a', re.sub('9+', '9', R.masque(l.strip()))) for l in L[len(L) // 2:len(L) // 2 + 4]]}", flush=True)
        except Exception as x:
            print(f"[pa] {u[-70:]} : {type(x).__name__} {str(x)[:120]}", flush=True)

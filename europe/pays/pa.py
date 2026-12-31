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
    c, e, b = P.lire(urllib.parse.quote(u, safe=":/%?=&"), timeout=600)
    if c != 200 or b[:5] != b"%PDF-":
        raise RuntimeError(f"HTTP {c}, {len(b)} o, pas un PDF")
    open("/tmp/pa.pdf", "wb").write(b); r = subprocess.run(["pdftotext", "-layout", "/tmp/pa.pdf", "-"], capture_output=True, timeout=900)
    return len(b), r.stdout.decode("utf-8", "replace")


def sonde(R):
    import collections
    P = R.Poli(); vus = {}
    try:
        R.r2().download_file("openfirm-site", "_state/europe/pa/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print(f"[pa] base actuelle : {len(a)} ; {a.notna().sum().to_dict()} ; sources {a['source'].value_counts().to_dict()} ; licences {a['licence'].value_counts().to_dict()}", flush=True)
        print("   numéros :", collections.Counter(R.masque(x).replace("-", "_") for x in a["numero"].dropna()).most_common(12), a["statut"].value_counts().to_dict(), a["individuelle"].value_counts(dropna=False).to_dict(), flush=True)
    except Exception as x:
        print("[pa] base :", type(x).__name__, str(x)[:150], flush=True)
    for u in ("https://registro-publico.gob.pa/", DGI + "_7facturaelectronica/Listadofe", DGI + "EmpresasInscritas", DGI + "EmpresasInscritas.php", DGI + "ITBMS/Reglamentaria", DGI + "graco/graco-lista", DGI + "Listado/LTL", DGI + "CCIC/ListadoCC", DGI + "Noved", DGI + "MapS",
              "https://cnbc.mef.gob.pa/wp-sitemap.xml", "https://mici.gob.pa/", "https://www.acodeco.gob.pa/", "https://www.atp.gob.pa/", "https://www.superseguros.gob.pa/"):
        try:
            c, e, b = P.lire(u)
        except Exception as x:
            print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); continue
        L = [x for x in liens(b, u) if x not in vus]; vus.update(dict.fromkeys(L, 1))
        F = [x for x in L if re.search(r"(?i)[.](xlsx?|csv|zip|pdf|ods|rar)", x) and re.search(r"(?i)list|ruc|jur|empres|contrib|suspen|anexo|tomo|regist|direct|hosped|agencia|corred|asegur|DESIGN|agente|emisor", x)] + [x for x in L if re.search(r"(?i)list|direct|empresa|padron|consult|folio|suspen|sitemap|agencia|compan|corredor", x) and not re.search(r"(?i)[.](pdf|css|js|png|jpg|svg|xlsx)", x)]
        print(f"[pa] {u} : HTTP {c}, {len(b)} o, {len(L)} liens neufs, {b.count(b'<tr')} lignes de tableau ; fin du texte {titre(b)[-200:]!r}" if c == 200 and b.count(b"<tr") < 30 else f"[pa] {u} : HTTP {c}, {len(b)} o, {b.count(b'<tr')} lignes de tableau, titres {[titre(x) for x in re.findall(b'(?s)<th.*?</th>', b)[:12]]} {titre(b)[-300:] if c != 200 else ''}", flush=True)
        for x in F[:60]:
            print("     ", x[:230], flush=True)
    for u in [DGI + "LDRd/Resoluciones/RESOLUCIÓN No.201-7109 de 01 DE SEPTIEMBRE DE 2025 listado RUC SUSPENDIDOS.pdf", DGI + "LDRd/Resoluciones/Resolución N° 201-3447-ANEXO TOMO I-15 de abril de 2025.pdf", DGI + "LDRd/Resoluciones/Resolución 201-3346 del 13 de abril de 2023.pdf",
              DGI + "LDRd/Resoluciones/Resolución 201-4488 del 4 de junio de 2025 actualización.pdf", DGI + "itbms/Pdf-Retencion/LISTA NUEVOS DESIGNADOS PERIODO-2027.pdf", DGI + "itbms/Pdf-Retencion/2026_LISTADO NUEVOS DESIGNADOS PERIODO V.2.pdf", DGI + "itbms/Pdf-Retencion/Resolución-201-8066-24-08-2023-Nuevos-agentes-retención-ITBMS-2024.pdf",
              DGI + "ITBMS/Pdf-Retencion/Resolución 201-6793.pdf", DGI + "pdf/Empresas Inscrita-Agencia Panamá Pacifico al 19-01-2026.pdf", "https://mici.gob.pa/wp-content/uploads/2026/05/Listado-de-Empresas-Sem-y-Emma-Mayo-2026.pdf",
              CNBC + "RESOLUCION-No.201-2412-DE-26-DE-MARZO-DE-2021.pdf", CNBC + "RESOLUCION-No.201-2413-DE-26-DE-MARZO-DE-2021.pdf", CNBC + "RESOLUCION-No.201-0676-12-DE-MARZO-DE-2019.pdf", CNBC + "RESOLUCION-No.201-0677-12-DE-MARZO-DE-2019.pdf"] + [CNBC + f"RESOLUCION-No.201-573{k}-29-DE-AGOSTO-DE-2018.pdf" for k in (2, 3, 5)]:
        try:
            n, t = pdf(P, u); L = [l for l in t.splitlines() if l.strip()]
            print(f"[pa] {u[-70:]} : {n} o, {t.count(chr(12))} pages, {len(t)} car., {len(L)} lignes, {sum(bool(re.search(r'[0-9]+-[0-9]+-[0-9]{2,}', l)) for l in L)} avec RUC ; {[re.sub('a+', 'a', re.sub('9+', '9', R.masque(l.strip()))) for l in L[len(L) // 2:len(L) // 2 + 4]]}", flush=True)
        except Exception as x:
            print(f"[pa] {u[-70:]} : {type(x).__name__} {str(x)[:120]}", flush=True)
    D = "https://www.datosabiertos.gob.pa"
    for j in ("ampyme-registros-de-empresas-ano-2018", "css-depto-inscripcion-agencias-administrativas-a-nivel-nacional-iv-trim-2024", "css-informe-trimestral-de-auditoria-a-empresas-ano-2026", "css-inscripcion-de-empresas-con-sus-salarios-de-las-coordinaciones-del-interior-2do-trim-2022", "caja-de-ahorros-comercios-adquirientes-2023"):
        try:
            c, e, b = P.lire(f"{D}/dataset/{j}"); F = [x for x in liens(b, D) if "/download/" in x]; lic = re.search(r"(?i)creativecommons[^\"']+|licencia[^<]{0,80}", b.decode("utf-8", "replace"))
            print(f"[pa] {j} : HTTP {c}, {len(F)} fichiers, licence {lic and lic.group(0)}", flush=True)
            for x in F[:2]:
                c, e, b = P.lire(x)
                import io
                T = R.pd.read_excel(io.BytesIO(b), header=None, dtype=str, sheet_name=None) if b[:2] in (b"PK", b"\xd0\xcf") else {"csv": R.pd.read_csv(io.BytesIO(b), header=None, dtype=str, encoding="latin-1", sep=None, engine="python")}
                print("     ", x[-60:], {k: v.shape for k, v in list(T.items())[:4]}, [R.masque(v) if len(str(v)) > 40 else str(v) for v in next(iter(T.values())).iloc[0].tolist()[:14]], flush=True)
        except Exception as x:
            print(f"[pa] {j} : {type(x).__name__} {str(x)[:120]}", flush=True)

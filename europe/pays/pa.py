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
    import collections, json, io, openpyxl
    P = R.Poli(); F = lambda x: re.sub("a+", "a", re.sub("9+", "9", R.masque(x))).replace("-", "_")
    for u in ("pdf/RUC_INACTIVOS_TU.xlsx", "pdf/Anexo1.xlsx"):
        try:
            c, e, b = P.lire(DGI + u, timeout=600); print(f"[pa] {u} : HTTP {c}, {len(b)} o, modifié {e.get('Last-Modified')}", flush=True)
            for f in openpyxl.load_workbook(io.BytesIO(b), read_only=True, data_only=True).worksheets:
                L = [l for l in f.iter_rows(values_only=True) if any(x is not None for x in l)]; print("   feuille", R.masque(f.title), len(L), "lignes ; formes", [[F(x) for x in l] for l in L[:6]], flush=True)
                for j in range(len(L[0]) if L else 0):
                    v = [str(l[j]) for l in L if j < len(l) and l[j] is not None]; print(f"   col {j} : {len(v)}, {len(set(v))} distinctes, {collections.Counter(F(x)[:20] for x in v).most_common(6)}", flush=True)
        except Exception as x:
            print(f"[pa] {u} : {type(x).__name__} {str(x)[:150]}", flush=True)
    c, e, b = P.lire(DGI + "LDRd/R1"); print("[pa] tomes :", [x[-90:] for x in liens(b, DGI + "LDRd/R1") if re.search("344[789]|398[345]|324[012]|561\\d|TOMO", x)], flush=True)
    A = "https://api.rp.gob.pa/folioanotacionapi/v1/BuscarAnotacion"
    try:
        print("[pa] api, permis :", R.permis(A), flush=True)
        for q in ({"RUC": "", "Folio": "300000", "Nombre_Sociedad": ""}, {"RUC": "", "Folio": "300001", "Nombre_Sociedad": ""}, {"RUC": "", "Folio": "", "Nombre_Sociedad": "ZAPATO"}):
            c, e, b = P.lire(A, data=json.dumps(q).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}); t = b.decode("utf-8", "replace"); print(f"[pa] api : HTTP {c}, {len(b)} o, {e.get('Content-Type')}", flush=True)
            try:
                j = json.loads(t); d = j.get("data") if isinstance(j, dict) else j; print("   champs", list(j)[:9] if isinstance(j, dict) else "", type(d).__name__, len(d) if hasattr(d, "__len__") else "", [{k: F(v) for k, v in x.items()} for x in d[:2]] if isinstance(d, list) else R.masque(t[:200]), flush=True)
                if isinstance(d, list) and d and isinstance(d[0], dict):
                    print("   états", collections.Counter(str(x.get("Status")) for x in d).most_common(8), collections.Counter(str(x.get("Modulo")) for x in d).most_common(5), flush=True)
            except ValueError:
                print("  ", titre(b)[:200], flush=True)
    except Exception as x:
        print(f"[pa] api : {type(x).__name__} {str(x)[:150]}", flush=True)

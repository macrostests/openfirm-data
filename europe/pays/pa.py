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


API = "https://api.rp.gob.pa/folioanotacionapi/v1/BuscarAnotacion"


def chercher(P, nom="", folio="", ruc=""):   # recherche publique des folios suspendus et dissous (sans compte ni captcha)
    import json
    c, e, b = P.lire(API, data=json.dumps({"RUC": ruc, "Folio": folio, "Nombre_Sociedad": nom}).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=300)
    j = json.loads(b)
    if c == 404 and isinstance(j, dict) and j.get("success") is False:
        return []
    if c != 200 or not isinstance(j.get("data"), list):
        raise RuntimeError(f"recherche : HTTP {c}, {len(b)} o")
    return j["data"]


def sonde(R):
    import collections, time
    P = R.Poli(); cle = lambda x: re.sub(r"[^A-Z0-9]", "", str(x).upper())
    for q in ("ZAPATOS", "zapato", "ZAPA", "ZAP", "QU", "ZA", "XY", "FOUNDATION", "ACERO ", "ZZ"):
        try:
            t = time.time(); d = chercher(P, q); n = [str(x["Nombre_Sociedad"]).upper() for x in d]
            print(f"[pa] nom {q!r} : {len(d)} en {time.time() - t:.1f} s ; commencent {sum(x.startswith(q.upper()) for x in n)}, contiennent {sum(q.upper() in x for x in n)} ; {len(set((x['Numero_Folio_Real'], x['Modulo'], x['Nombre_Sociedad']) for x in d))} distinctes ; états {dict(collections.Counter(x['Status'] for x in d))} ; modules {collections.Counter(x['Modulo'] for x in d).most_common(8)} ; types {collections.Counter(x['Tipo_Registro'] for x in d).most_common(6)} ; dates {collections.Counter(R.masque(x['Fecha_Constitucion']) for x in d).most_common(4)}, premier nombre au plus {max([int(re.match('[0-9]+', str(x['Fecha_Constitucion'])).group()) for x in d if re.match('[0-9]+/[0-9]+/', str(x['Fecha_Constitucion']))] or [0])}", flush=True)
        except Exception as x:
            print(f"[pa] nom {q!r} : {type(x).__name__} {str(x)[:150]}", flush=True)
    for f in ("3000", "999999"):
        try:
            print("[pa] folio", f, [(x["Status"], x["Modulo"], len(str(x["Numero_Folio_Real"]))) for x in chercher(P, folio=f)][:8], flush=True)
        except Exception as x:
            print(f"[pa] folio : {type(x).__name__} {str(x)[:150]}", flush=True)

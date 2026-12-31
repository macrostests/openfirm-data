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


def sonde(R):
    P = R.Poli()
    essai(R, P, "https://registro-publico.gob.pa/descargarfoliossuspendidos/", 3000, True)
    for u in ("https://dgi.mef.gob.pa/LDRd/R1", "https://dgi.mef.gob.pa/listados-moroso/", "https://dgi.mef.gob.pa/", "https://www.panamaemprende.gob.pa/", "https://mici.gob.pa/",
              "https://www.datosabiertos.gob.pa/dataset?q=empresas", "https://www.datosabiertos.gob.pa/dataset?q=aviso+de+operacion", "https://www.zonalibredecolon.gob.pa/", "https://www.panamacompra.gob.pa/", "https://www.gacetaoficial.gob.pa/"):
        essai(R, P, u, 500, True)
    for u in ("https://www.gacetaoficial.gob.pa/pdfTemp/29257/GacetaNo_29257_20210407.pdf", "https://cnbc.mef.gob.pa/wp-content/uploads/2023/04/RESOLUCION-No.201-2412-DE-26-DE-MARZO-DE-2021.pdf"):
        essai(R, P, u, maxi=2000)

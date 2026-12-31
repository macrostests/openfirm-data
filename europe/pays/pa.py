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


def sonde(R):
    import collections
    P = R.Poli()
    for f in FICHIERS:
        try:
            for nom, L in feuilles(R, P, f):
                print(f"[pa]   feuille {R.masque(nom)} : {len(L)} lignes ; formes {[[R.masque(x) for x in l] for l in L[:2]]}", flush=True)
                t = next((k for k, l in enumerate(L[:15]) if sum(isinstance(x, str) and bool(re.search(r"(?i)folio|ruc|nombre|raz|fecha|ficha|persona", x)) for x in l) >= 2), None)
                if t is not None:
                    print("   colonnes :", t, L[t], flush=True)
                for j in range(max(len(l) for l in L[:50])):
                    v = [l[j] for l in L[(t or 0) + 1:] if j < len(l) and l[j] is not None]
                    print(f"   col {j} : {len(v)} remplies, {len(set(map(str, v)))} distinctes, formes {collections.Counter(re.sub('a+', 'a', R.masque(x))[:24] for x in v).most_common(5)}", flush=True)
        except Exception as x:
            print(f"[pa] {f} : {type(x).__name__} {str(x)[:200]}", flush=True)
    vus = {}
    for u in ("https://dgi.mef.gob.pa/LDRd/R1", "https://dgi.mef.gob.pa/", "https://dgi.mef.gob.pa/CCIC/ListadoCC.php", "https://dgi.mef.gob.pa/Listado/LTL.php", "https://dgi.mef.gob.pa/graco/graco-lista.php", "https://dgi.mef.gob.pa/listados-moroso/listado-PN-PJ.php",
              "https://dgi.mef.gob.pa/Cob/Cob.php", "https://dgi.mef.gob.pa/LDRd/R1.php", "https://cnbc.mef.gob.pa/", "https://cnbc.mef.gob.pa/robots.txt", "https://cnbc.mef.gob.pa/wp-sitemap.xml", "https://mici.gob.pa/panama-emprende/", "https://www.zolicol.gob.pa/", "https://zolicol.gob.pa/",
              "https://www.panamapacifico.gob.pa/", "https://www.acodeco.gob.pa/", "https://www.atp.gob.pa/", "https://supervalores.gob.pa/", "https://www.superseguros.gob.pa/", "https://www.dgcp.gob.pa/", "https://www.css.gob.pa/"):
        try:
            c, e, b = P.lire(u)
        except Exception as x:
            print(f"[pa] {u} : {type(x).__name__} {str(x)[:120]}", flush=True); continue
        L = [x for x in liens(b, u) if x not in vus]; vus.update(dict.fromkeys(L, 1))
        F = [x for x in L if re.search(r"(?i)[.](xlsx?|csv|zip|pdf|ods|txt|rar)", x) and re.search(r"(?i)list|ruc|jur|empres|contrib|2412|241\d|067\d|573\d|3607|7109|324\d|344\d|suspen|anexo|tomo|regist|RES", x)] + [x for x in L if re.search(r"(?i)list|direct|empresa|padron|consult", x) and not re.search(r"(?i)[.](pdf|css|js)", x)]
        print(f"[pa] {u} : HTTP {c}, {len(b)} o, {len(L)} liens neufs ; texte {titre(b)[600:900]!r}", flush=True)
        for x in F[:45]:
            print("     ", x[:230], flush=True)
    for q in ("empresas", "proveedores", "sociedades", "contribuyentes", "registro publico", "comercios", "directorio"):
        for n in (1, 2):
            try:
                c, e, b = P.lire(f"https://www.datosabiertos.gob.pa/dataset/?q={urllib.parse.quote_plus(q)}&page={n}")
                N = sorted({x.split("/dataset/")[1] for x in liens(b, "https://www.datosabiertos.gob.pa/") if re.search(r"/dataset/[a-z0-9_-]+$", x)}); N = [x for x in N if x not in vus]; vus.update(dict.fromkeys(N, 1))
                print(f"[pa] données ouvertes {q} {n} : HTTP {c} ; {' '.join(N)}", flush=True)
            except Exception as x:
                print(f"[pa] données ouvertes : {type(x).__name__} {str(x)[:120]}", flush=True); break

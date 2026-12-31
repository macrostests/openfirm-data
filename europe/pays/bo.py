"""Bolivie : voies publiques vers une liste de sociétés (gazette du commerce, listes du fisc, licences)."""
import re, html, json, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[bo] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[bo] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[bo] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def page(R, P, u, mots="."):
    c, b = lire(R, P, u); s = b.decode("utf-8", "replace")
    if c != 200 or b[:4] == b"%PDF":
        return s
    t = re.search(r"(?is)<title[^>]*>(.*?)</title>", s); print("   titre", t and html.unescape(t.group(1)).strip()[:100], "; captcha" if "captcha" in s.lower() else "")
    L = sorted({urllib.parse.urljoin(u, html.unescape(a)) for a in re.findall(r'(?i)(?:href|src|action)=["\']([^"\'#]+)', s)})
    print("   liens", len(L), [a[:130] for a in L if re.search(mots, a, re.I)][:45], flush=True)
    return s


def medias(R, P, base, cherche):
    for q in cherche:
        c, b = lire(R, P, f"{base}/wp-json/wp/v2/media?per_page=100&_fields=source_url,mime_type,date&search={urllib.parse.quote(q)}")
        if c == 200:
            try:
                J = json.loads(b); print(f"   « {q} » {len(J)}", [(x["source_url"].split("/uploads/")[-1][:90], x["date"][:10]) for x in J][:60], flush=True)
            except Exception as x:
                print("   illisible", type(x).__name__)


def pdf(b):
    """Texte d'un PDF, page par page (mise en page gardée ligne à ligne)."""
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return [p.get_text("text", sort=True) for p in pymupdf.open(stream=b, filetype="pdf")]


def fichiers_sin(R, P):
    N = {}
    for q in ("RND", "anexo", "graco", "pdf"):
        for pg in range(1, 15):
            c, b = lire(R, P, f"https://www.impuestos.gob.bo/wp-json/wp/v2/media?per_page=100&page={pg}&_fields=source_url,media_details,title&search={q}")
            J = json.loads(b) if c == 200 else []
            for x in J:
                N[x["source_url"]] = (x.get("media_details") or {}).get("filesize") or 0
            if len(J) < 100:
                break
    return N


SIN = "https://www.impuestos.gob.bo/wp-content/uploads/"


PAGES = ["https://www.impuestos.gob.bo/index.php/proveedores/", "https://www.defensoria.gob.bo/documentos/36", "https://www.dab.gob.bo/index.php/n-mina-de-proveedores", "https://www.economiayfinanzas.gob.bo/nomina-proveedores", "https://www.minedu.gob.bo/index.php?option=com_content&view=article&id=3623&Itemid=1154", "https://www.att.gob.bo/index.php/es/node/989", "https://www.att.gob.bo/index.php/en/nomina-de-proveedores-0", "https://www.asfi.gob.bo/proveedores", "https://www.aduana.gob.bo/lista-de-proveedores", "https://www.aduana.gob.bo/OPE_listaprios", "https://www.aduana.gob.bo/oea/content/empresas-oac", "https://mintrabajo.gob.bo/index.php/proveedores/", "https://www.oopp.gob.bo/contrataciones-consultores-proveedores-y-pac/", "https://www.asfi.gob.bo/la/empresas-supervisadas", "https://www.asfi.gob.bo/la/entidades-intermediacion-financiera-licencia-funcionamiento", "https://www.asfi.gob.bo/pb/entidades-inscritas-registro-del-mercado-valores", "https://www.asfi.gob.bo/pb/registro-firmas-auditoria-externa-autorizadas"]
DIRECTS = ["https://www.bcb.gob.bo/webdocs/contrataciones/rptProveedoresBCB_32.pdf", "https://www.bcb.gob.bo/webdocs/contrataciones/rptProveedoresBCB_30.pdf", "https://www.bcb.gob.bo/webdocs/contrataciones/rptProveedoresBCB_29.pdf", "https://www.impuestos.gob.bo/wp-content/uploads/2025/09/PROVEEDORES-2024.pdf", "http://web.defensoria.gob.bo/uploads/files/lista-de-proveedores-2024.pdf", "https://agetic.gob.bo/sites/default/files/2025-09/NOMINA%20PROVEEDORES%20-%20GESTION%202024.pdf", "https://agetic.gob.bo/sites/default/files/2025-09/NOMINA%20PROVEEDORES%20-%20GESTION%202025.pdf",
           "https://www.ine.gob.bo/index.php/descarga/214/informacion-administrativa/61877/nomina-de-proveedores.pdf", "https://cancilleria.gob.bo/mre/wp-content/uploads/2026/08/LISTA-DE-PROVEEDORES-2026.pdf", "https://www.aduana.gob.bo/sites/default/files/oea/pdfOEA/EMPRESAS%20CERTIFICADAS%20OEA%20AL%2028-04-2026.pdf", "https://gestora.bo/archivos/bajar?id=5597", "https://www.att.gob.bo/sites/default/files/archivos_listados_pdf/2021-07-26/OPERADORES%20DE%20SERVICIOS%20PUBLICOS%20DE%20TELECOMUNICACIONES.pdf"]


def tableaux(b):
    """Lignes de tableau d'un PDF (cellules), toutes pages."""
    pdf(b"") if False else None
    import pymupdf
    L = []
    for p in pymupdf.open(stream=b, filetype="pdf"):
        for t in p.find_tables().tables:
            L += [[re.sub(r"\s+", " ", c or "").strip() for c in r] for r in t.extract()]
    return L


def sonde(R):   # listes de fournisseurs (publication obligatoire) et d'entreprises agréées
    P = R.Poli(); D = list(DIRECTS); pdf(b"%PDF-1.4") if False else None
    try:
        import pymupdf
    except ImportError:
        import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True)
    for u in PAGES:
        c, b = lire(R, P, u); s = b.decode("utf-8", "replace")
        l = sorted({urllib.parse.urljoin(u, html.unescape(a)).replace(" ", "%20") for a in re.findall(r'(?i)href=["\']([^"\'#]+)', s)})
        d = [x for x in l if re.search(r"(?i)\.(pdf|xlsx?|csv)$|/descarga|download", x)]; pg = [x[-60:] for x in l if "page=" in x]
        print("   docs", len(d), "tr", len(re.findall("(?i)<tr", s)), "pages", pg[-3:], "iframes", re.findall(r'(?i)<iframe[^>]+src="([^"]+)', s)[:3], flush=True)
        D += [x for x in d if re.search(r"(?i)proveed|empresa|entidad|licencia|operador|prio|regist|emisor|firmas|n[oó]mina|oac|supervis|autoriz", urllib.parse.unquote(x)) and not re.search(r"(?i)reglam|manual|requisit|formular", x)]
    D = list(dict.fromkeys(D)); print("[bo] documents", len(D), flush=True)
    for u in D[:110]:
        c, b = lire(R, P, u)
        if c != 200:
            continue
        if b[:4] != b"%PDF":
            print("   type", b[:4]); continue
        try:
            T = pdf(b); L = tableaux(b); h = next((r for r in L if re.search(r"(?i)raz[oó]n|empresa|nombre|proveedor|entidad|operador", " ".join(r)) and not re.search(r"\d{5}", " ".join(r))), None)
            print("   pages", len(T), "texte", sum(map(len, T)), "lignes", len(L), "NIT", len(set(re.findall(r"\b\d{7,12}\b", " ".join(T)))), "02x", len(set(re.findall(r"\b\d{4,9}02\d\b", " ".join(T)))), "colonnes", [x[:28] for x in h or []][:12], "largeurs", collections.Counter(map(len, L)).most_common(3), flush=True)
        except Exception as x:
            print("   ", type(x).__name__, str(x)[:80], flush=True)

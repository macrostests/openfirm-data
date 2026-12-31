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


def sonde(R):   # annexes du fisc : lesquelles sont des listes ? ; médicaments, finances, télécoms : listes d'entreprises
    P = R.Poli(); N = fichiers_sin(R, P); vus = set()
    F = [u for u in sorted(N, key=lambda u: -N[u]) if u.lower().endswith(".pdf") and re.search(r"(?i)10-?(20|21|22|23|24|25|26)0000|graco|prico|anexo|rnd-?10-", u)]
    print("[bo] fichiers", len(N), "à regarder", len(F))
    for u in F:
        try:
            c, e, b = P.lire(u, timeout=90)
            if c != 200 or b[:4] != b"%PDF" or hash(b) in vus:
                continue
            vus.add(hash(b)); T = pdf(b)
        except R.Refus as x:
            print("  ", x); break
        except Exception as x:
            print("  ", type(x).__name__, u[-60:]); continue
        t = "\n".join(T); k = set(re.findall(r"\b\d{7,12}\b", t))
        if len(k) > 30 or len(t) < 120 * len(T):
            print("   F", re.sub(r"(\d{6})(\d)", r"\1_\2", u.split("/uploads/")[-1]), "octets", len(b), "pages", len(T), "texte", len(t), "numéros", len(k), "sociétés(02x)", sum(bool(re.search(r"02\d$", x)) for x in k), flush=True)
    page(R, P, "https://www.agemed.gob.bo/", ".")
    for u in ("https://www.asfi.gob.bo/la/empresas-supervisadas", "https://www.asfi.gob.bo/pb/registros", "https://www.asfi.gob.bo/pb/registro-mercado-valores", "https://www.asfi.gob.bo/proveedores"):
        page(R, P, u, r"pdf|xls|entidad|licencia|registro|casas|empresas|proveedor")
    page(R, P, "https://www.att.gob.bo/", ".")
    for u in ("https://www.att.gob.bo/index.php/en/nomina-de-proveedores-0", "https://www.autoridadempresas.gob.bo/?page_id=1067", "https://www.anh.gob.bo/", "https://www.minsalud.gob.bo/", "https://www.mintrabajo.gob.bo/", "https://www.aps.gob.bo/", "https://www.mmaya.gob.bo/", "https://www.ibce.org.bo/", "https://www.cainco.org.bo/", "https://www.cadexbolivia.org.bo/", "https://www.oopp.gob.bo/", "https://www.produccion.gob.bo/", "https://siip.produccion.gob.bo/", "https://www.produccionybienestar.gob.bo/", "https://www.aduana.gob.bo/", "https://www.minedu.gob.bo/", "https://www.dgac.gob.bo/"):
        page(R, P, u, r"xls|csv|directorio|empresa|operador|padron|registro|lista|consulta|afiliad|socios|asociad|exportador|proveedor|importador")

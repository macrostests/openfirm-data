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


def sonde(R):   # forme des listes du fisc ; bases SIIP et douane
    P = R.Poli(); N = fichiers_sin(R, P)
    C = re.compile(r"(?i)ANEXO-NIT|ANEXO\.pdf|ANEXO-I-CONTRIB|graco-lpz|101800|102100000019|1022000000(10|11|24)|1023000000(19|20|22)|1024000000(03|04|05|12|25|41)|RND-10-011-14-a|RND-10-0009-16A|RND10-(0026-11|0023-10|0018-09|0047-05|0007-10|0023-06|0001-11|0002-06|0029-11|0009-06)|RND-10-009-14-a|2025/1[01]/(ANEXO-)?RND-\d{12}(-ANEXO-1)?\.pdf")
    vus = set()
    for u in sorted(N, key=lambda u: -N[u]):
        if not C.search(u):
            continue
        try:
            c, e, b = P.lire(u, timeout=90)
            if c != 200 or hash(b) in vus:
                continue
            vus.add(hash(b)); T = pdf(b)
        except R.Refus as x:
            print("  ", x); break
        except Exception as x:
            print("  ", type(x).__name__); continue
        t = "\n".join(T); k = set(re.findall(r"\b\d{7,12}\b", t)); so = sum(bool(re.search(r"02\d$", x)) for x in k)
        if so < 40:
            continue
        L = [re.sub(r"\s+", " ", l).strip() for l in t.split("\n")]; D = [l for l in L if re.search(r"\b\d{7,12}\b", l)]
        F = collections.Counter(re.sub(r"A{1,}", "A", re.sub(r"[^\W\d_]", "A", re.sub(r"\d+", "9", l)))[:70] for l in D)
        noms = sum(len(re.sub(r"[^A-Za-zÁÉÍÓÚÑ]", "", l)) > 8 for l in D)
        H = [l[:150] for l in L if re.search(r"(?i)raz[oó]n social|\bN\.?I\.?T\.?\b.*(nombre|contrib|depend|estado)|^nit$", l) and len(l) < 160 and not re.search(r"\d{5}", l)]
        print("F", re.sub(r"(\d{6})(\d)", r"\1_\2", u.split("/uploads/")[-1]), "p", len(T), "n", len(k), "soc", so, "lignes", len(D), "avec texte", noms, "\n    formes", F.most_common(3), "\n    têtes", collections.Counter(H).most_common(3), "\n    objet", [l[:140] for l in L if re.search(r"(?i)^\W*(anexo|asunto|padr[oó]n|listado|n[oó]mina|relaci[oó]n de|contribuyentes)\b", l) and not re.search(r"\d{7}", l)][:4], flush=True)
    for u in ("https://siip.produccion.gob.bo/repSIIP2/empresas-vigentes.php", "https://siip.produccion.gob.bo/baseempresarial/index.html", "https://data-bolivia.produccion.gob.bo/informacion-empresarial/empresas-activas", "https://siip.produccion.gob.bo/repSIIP2/lista-biblioteca.php?q=directorio", "https://portal.aduana.gob.bo/infosuma/operadores.php", "https://www.aduana.gob.bo/OPE_listaprios", "https://www.aduana.gob.bo/lista-de-proveedores", "https://inicio.aduana.gob.bo/consultas/", "https://www.asfi.gob.bo/pb/entidades-supervisadas-if", "https://www.asfi.gob.bo/pb/entidades-supervisadas-mv", "https://www.asfi.gob.bo/pb/entidades-inscritas-registro-del-mercado-valores"):
        s = page(R, P, u, r"xls|csv|json|api|php|js$|2026|directorio|empresa|operador|padron|datos|licencia")
        x = re.sub(r"(?is)<(script|style).*?</\1>", " ", s); print("   lignes de tableau", len(re.findall("(?i)<tr", x)), "th", [re.sub("<[^>]+>|\\s+", " ", h).strip()[:30] for h in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)][:14], "champs", re.findall(r'(?i)<(?:input|select)[^>]*name="([^"]+)', x)[:12])
        print("   api", sorted(set(re.findall(r'["\'`]((?:https?://|/|\.\./|\./)?[\w./-]*(?:api|json|csv|ajax|\.php|xlsx)[\w./?=&-]*)["\'`]', s)))[:25], flush=True)

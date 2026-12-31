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


def sonde(R):
    P = R.Poli()
    try:
        a = R.r2(); a.download_file("openfirm-site", "_state/europe/bo/entreprises.parquet", "/tmp/a.parquet"); d = R.pd.read_parquet("/tmp/a.parquet")
        print("[bo] base actuelle", len(d), d["source"].value_counts().head(6).to_dict(), d["statut"].value_counts().to_dict())
    except Exception as x:
        print("[bo] base", type(x).__name__, str(x)[:80])
    for u in ("https://www.gacetadecomercio.gob.bo/robots.txt", "https://www.gacetadecomercio.gob.bo/", "https://gacetadecomercio.gob.bo/"):
        s = page(R, P, u)
        for j in re.findall(r'src=["\']?([^"\' >]+\.js)', s)[:12]:
            c, b = lire(R, P, urllib.parse.urljoin(u, j)); y = b.decode("utf-8", "replace")
            print("   api", sorted(set(re.findall(r'https?://[a-zA-Z0-9./_-]*gob\.bo[a-zA-Z0-9./_-]*', y)))[:20], sorted(set(re.findall(r'["`](/?[a-zA-Z0-9_/${}.-]*(?:publicaci|empresa|busca|consulta)[a-zA-Z0-9_/?=&${}.-]*)["`]', y)))[:50], flush=True)
    page(R, P, "https://www.impuestos.gob.bo/", "xls|csv|padron|padrón|lista|contribuyente|consulta|factur")
    medias(R, P, "https://www.impuestos.gob.bo", ["anexo", "listado", "contribuyentes", "RND-1024", "xlsx", "gracos", "padron"])
    page(R, P, "http://usi.abt.gob.bo/abt/modulos/registro_empresas")
    medias(R, P, "https://senavex.gob.bo", ["empresas", "exportadores", "directorio", "ruex"])
    page(R, P, "https://www.sidunea.aduana.gob.bo/", "lista|empresa|operador|padron|xls|oea|despach")
    for u in ("https://www.agemed.gob.bo/", "https://www.att.gob.bo/", "https://www.asfi.gob.bo/", "https://www.anh.gob.bo/", "https://www.senasag.gob.bo/", "https://probolivia.gob.bo/", "https://www.sicoes.gob.bo/portal/index.php", "https://www.autoridadempresas.gob.bo/", "https://www.bbv.com.bo/"):
        page(R, P, u, "lista|empresa|operador|padron|xls|registr|directorio|consulta|licencia|provee")


def sonde(R):   # scripts de la gazette ; annexes du fisc
    import subprocess
    P = R.Poli(); B = "https://gacetadecomercio.gob.bo/"
    c, b = lire(R, P, B); s = b.decode("utf-8", "replace"); T = ""
    for j in sorted(set(re.findall(r'js/[\w.-]+\.js', s))):
        if "vendors" not in j:
            c, b = lire(R, P, B + j); T += b.decode("utf-8", "replace") if c == 200 else ""
    for m in re.finditer(r"(?:publicaciones|get\(|seprec\.gob\.bo/api|captcha|limite|pagina)", T):
        pass
    print("   captcha", len(re.findall("(?i)captcha", T)), "; turnstile", len(re.findall("(?i)turnstile", T)))
    for m in list(re.finditer(r'\$http|axios|baseUrl|VUE_APP|/publicaciones|limite:', T))[:30]:
        print("   >", re.sub(r"\s+", " ", T[max(0, m.start() - 100):m.start() + 250]), flush=True)
    N = []
    for q in ("RND", "anexo", "graco"):
        for pg in range(1, 9):
            c, b = lire(R, P, f"https://www.impuestos.gob.bo/wp-json/wp/v2/media?per_page=100&page={pg}&_fields=source_url,media_details,title&search={q}")
            J = json.loads(b) if c == 200 else []
            N += [(x["source_url"], (x.get("media_details") or {}).get("filesize") or 0) for x in J]
            if len(J) < 100:
                break
    N = sorted(set(N), key=lambda x: -x[1]); print("[bo] fichiers", len(N))
    F = [u for u, _ in N if re.search(r"(?i)10(21|22|23|24|25|26)0000|graco|anexo", u) and u.lower().endswith(".pdf")]
    print("[bo] à regarder", len(F))
    for u in F:
        try:
            c, e, b = P.lire(u, timeout=90)
        except Exception as x:
            print("  ", type(x).__name__, u[-60:]); 
            if isinstance(x, R.Refus):
                break
            continue
        if c != 200 or b[:4] != b"%PDF":
            continue
        open("/tmp/x.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/x.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
        n = len(re.findall(r"(?m)^\s*\d{1,5}\s+\d{7,12}\b", t)); k = len(set(re.findall(r"\b\d{9,10}\b", t)))
        if n > 20 or k > 40 or len(t) < 500:
            print("   F", u.split("/uploads/")[-1].replace("0000", "_"), len(b), "texte", len(t), "lignes NIT", n, "numéros", k, flush=True)

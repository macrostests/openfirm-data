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

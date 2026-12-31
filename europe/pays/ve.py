"""Venezuela : le registre du commerce (SAREN) n'a pas de consultation ouverte. Essai des listes officielles d'entreprises."""
import io, re, json, time, urllib.parse


def voir(R, P, u, liens=r"(?i)empres|contrat|provee|regist|listad|consult|autoriz|operador|\.pdf|\.xls|\.csv|\.ods|busc", n=45, muet=False, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 45), **k)
    except R.Refus as x:
        print(f"[ve] {u} : REFUS {x}", flush=True); return b""
    except Exception as x:
        print(f"[ve] {u} : {type(x).__name__} {str(x)[:110]}", flush=True); return b""
    t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[ve] {u} : {c} {e.get('Content-Type')} {len(b)} o ; {(ti.group(1).strip()[:90] if ti else '')} ; RIF {len(re.findall(r'[JG]-?[0-9]{8}-?[0-9]', t))}", flush=True)
    if not muet and c == 200:
        L = [q for q in dict.fromkeys(re.findall(r'''(?:href|action|src)=["']([^"'#]+)''', t)) if re.search(liens, q) and not re.search(r"\.(?:css|png|jpe?g|svg)|wp-includes|wp-content/(?:plugins|themes)", q)]
        if L:
            print("     liens", len(L), [q[:130] for q in L[:n]], flush=True)
        F = re.findall(r'''<(?:input|select)[^>]*name=["']([^"']+)''', t)
        F and print("     champs", F[:25], flush=True)
    return b


def chaine(R, *hotes):
    """Serveurs qui n'envoient pas leur certificat intermédiaire : vérification entière avec l'intermédiaire publié par l'autorité, puis lecture ordinaire."""
    import http.client, urllib.request
    C = {}
    for h in hotes:
        try:
            C[h] = R.contexte_chaine(h)
        except Exception as x:
            print("[ve] chaîne", h, type(x).__name__, str(x)[:120], flush=True)
    class H(urllib.request.HTTPSHandler):
        def https_open(self, r):
            c = C.get(r.host.split(":")[0]); return self.do_open(http.client.HTTPSConnection, r, **({"context": c} if c else {}))
    urllib.request.install_opener(urllib.request.build_opener(H))


def sonde(R):
    chaine(R, "www.bcv.org.ve", "bcv.org.ve"); P = R.Poli()
    voir(R, P, "https://www.bcv.org.ve/robots.txt", muet=True)
    S = r"(?i)dicom|subasta|sicad|sicot|adjudic|resultado|listado"
    vus = set(); f = ["https://www.bcv.org.ve/", "https://www.bcv.org.ve/sistema-de-divisas/dicom", "https://www.bcv.org.ve/c5/dicom/", "http://www.bcv.org.ve/c5/dicom/pdf/resultados/ADJUDICADOS-SUBASTA-CS-SO-004-17.pdf", "https://www.bcv.org.ve/system/files/resultadosubasta/no_adjudicados_subasta_cs-so-005-17.pdf",
                      "https://www.bcv.org.ve/system/files/resultadosubasta/adjudicados_subasta_cs-so-005-17.pdf", "https://www.bcv.org.ve/sitemap.xml", "https://www.bcv.org.ve/system/files/documentos/comunicado_resultados_subasta_18_15.06.18_0.pdf"]; n = 0
    while f and n < 45:
        u = f.pop(0)
        if u in vus:
            continue
        vus.add(u); n += 1; b = voir(R, P, u, liens=S, n=60, timeout=60)
        if b[:4] == b"%PDF" or not b:
            continue
        t = b.decode("utf-8", "replace")
        f += [v for v in dict.fromkeys(urllib.parse.urljoin(u, q) for q in re.findall(r'''href=["']([^"'#]+)''', t) if re.search(S, q)) if v not in vus and "bcv.org.ve" in v and not v.lower().endswith((".pdf", ".xls", ".xlsx"))]
        if n == 1:
            print("   menu", [q[:90] for q in dict.fromkeys(re.findall(r'''href=["']([^"'#]+)''', t))][:120], flush=True)
    W = dict(liens=r"(?i)empres|regist|listad|autoriz|operador|\.pdf|\.xls|\.csv|habilit|sujetos|sociedad|corretaj|directorio|institucion|page=|rtn|prestador|agencia", n=70)
    for u in ("https://www.sudeaseg.gob.ve/sujetos-regulados", "https://sudeban.gob.ve/index.php/wp-json/wp/v2/pages?per_page=100&_fields=slug,link", "https://conatel.gob.ve/wp-json/wp/v2/pages?per_page=100&_fields=slug,link", "https://www.mintur.gob.ve/rtn", "https://www.mintur.gob.ve/licencia", "https://turismonac.mintur.gob.ve", "https://www.mintur.gob.ve/categorizacion",
              "http://www.bancoex.gob.ve/", "http://www.minec.gob.ve/", "https://conatel.gob.ve/telecomunicaciones/", "https://www.inac.gob.ve/index.php/wp-json/wp/v2/pages?per_page=100&_fields=slug,link", "https://www.sundde.gob.ve/index.php?rest_route=/wp/v2/pages&per_page=100&_fields=slug,link",
              "https://sudeban.gob.ve/index.php/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url&search=listado", "https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search=habilit&_fields=source_url", "https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search=listado&_fields=source_url", "https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search=operador&_fields=source_url"):
        b = voir(R, P, u, **W)
        if "wp" in u and b[:1] == b"[":
            try:
                print("    ", [(x.get("slug") or x.get("source_url", ""))[-70:] for x in json.loads(b)], flush=True)
            except Exception:
                pass
    for u in ("https://www.sudeaseg.gob.ve/api/access", "https://www.sudeaseg.gob.ve/otros-registros", "https://www.sudeaseg.gob.ve/sujetos-regulados"):
        t = voir(R, P, u, muet=True).decode("utf-8", "replace")
        if t[:1] == "{":
            print("    collections", list(json.loads(t).get("collections", {})), flush=True)
        else:
            print("    clés", sorted({k: 0 for k in re.findall(r'\\"([a-zA-Z_]{3,30})\\":', t)})[:120], "h", re.findall(r"<h[1-4][^>]*>([^<]{3,60})<", t)[:15], "lignes", t.count("<tr"), "fichiers", len(set(re.findall(r"/api/media/file/[^\"\\]+", t))), flush=True)


def recolte(R):
    raise RuntimeError("ve : pas de source")

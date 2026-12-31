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


def pdft(b):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt", shell=True)
    return open("/tmp/g.txt", encoding="utf8", errors="replace").read()


def flux(t):   # données de la page (Next.js) remises bout à bout
    return "".join(json.loads('"' + q + '"') for q in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))


def objets(s, cle):
    """Listes JSON qui suivent la clé donnée."""
    d = json.JSONDecoder()
    for m in re.finditer(r'"%s":(?=\[)' % cle, s):
        try:
            yield m.start(), d.raw_decode(s, m.end())[0]
        except ValueError:
            pass


def forme(R, o, p="", n=0):
    if isinstance(o, dict):
        return "{" + ", ".join(f"{k}:{forme(R, v, k, n + 1)}" for k, v in list(o.items())[:30]) + "}"
    if isinstance(o, list):
        return f"[{len(o)}×{forme(R, o[0], p, n + 1) if o else ''}]"
    return R.masque(o)[:25] if isinstance(o, str) else type(o).__name__


def sonde(R):
    P = R.Poli()
    for u in ("https://www.sudeaseg.gob.ve/sujetos-regulados", "https://www.sudeaseg.gob.ve/otros-registros"):
        s = flux(voir(R, P, u, muet=True).decode("utf-8", "replace")); print("   flux", len(s), "J-", len(re.findall(r"\bJ-?\d{7,9}", s)), flush=True)
        for k in ("titulo", "totalRegistrados", "tipoSujeto", "tipoPersona"):
            print("   ", k, R.pd.Series(re.findall(r'"%s":("[^"]*"|\d+)' % k, s)).value_counts().head(40).to_dict() if k != "tipoSujeto" else len(re.findall(k, s)), flush=True)
        for k in ("registros", "juridicas", "contenido", "categorias", "informacion", "especiales"):
            for i, l in objets(s, k):
                print("   ", k, i, len(l), forme(R, l[0])[:500] if l else "", flush=True)
        for m in list(re.finditer(r'"(?:registros|juridicas|naturales|informacion)":', s))[:12]:
            print("    près", R.masque(s[m.start():m.end() + 30]), flush=True)
    L = json.loads(voir(R, P, "https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search=PARA-LA-WEB&_fields=source_url", muet=True) or b"[]") + json.loads(voir(R, P, "https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search=Operadores-EERT&_fields=source_url", muet=True) or b"[]")
    L = [x["source_url"] for x in L if x["source_url"].endswith((".pdf", ".xls", ".xlsx"))]; print("   conatel", len(L), flush=True)
    vu = set()
    for u in L[:14]:
        b = voir(R, P, u, muet=True); t = pdft(b) if b[:4] == b"%PDF" else ""
        print("    ", u[-60:], "pages", t.count("\f"), "car.", len(t), "RIF", len(set(re.findall(r"[JG]\s?-?\s?\d{8}\s?-?\s?\d", t))), "C.A.", len(re.findall(r"C\.?\s?A\.?\b", t)), [R.masque(l)[:60] for l in t.splitlines() if l.strip()][6:10], flush=True)
        l = [x for x in t.splitlines()[:25] if re.search(r"(?i)nombre|raz[oó]n|rif|operador", x)]; print("      en-tête", [re.sub(r"\s+", " ", x)[:150] for x in l[:2]], flush=True)
    t = voir(R, P, "https://conatel.gob.ve/telecomunicaciones/", muet=True).decode("utf-8", "replace")
    print("   conatel fichiers", [q[-75:] for q in dict.fromkeys(re.findall(r'href="([^"]+\.(?:pdf|xlsx?|csv|ods))"', t)) if not re.search("GUIA|Guia", q)][:60], flush=True)
    for sl in ("casas-de-cambio", "sociedades-de-garantia", "sociedades-de-capitalizacion", "oficinas-de-representacion", "instituciones-de-tecnologia-financiera-del-sector-bamcario", "registro-proveedores-puntos-de-venta", "entidad-en-proceso-de-liquidacion", "bancario", "organismos-del-estado", "operadores-cambiarios-fronterizos", "registro-de-profesionales-externos", "directorio-bancario-intra"):
        t = voir(R, P, f"https://sudeban.gob.ve/index.php/{sl}/", muet=True).decode("utf-8", "replace")
        print("     tr", t.count("<tr"), "C.A.", len(re.findall(r"C\.\s?A\.", t)), "titres", len(re.findall(r"<h[2-6]", t)), "fichiers", [q[-60:] for q in dict.fromkeys(re.findall(r'href="([^"]+\.(?:pdf|xlsx?))"', t))][:8], flush=True)
    for u in ("https://www.inac.gob.ve/index.php/empresas/", "https://www.inac.gob.ve/index.php/certificados/", "https://www.inac.gob.ve/index.php/certificaciones-aeronauticas/"):
        t = voir(R, P, u, liens=r"(?i)empres|listad|\.pdf|xls").decode("utf-8", "replace"); print("     tr", t.count("<tr"), "C.A.", len(re.findall(r"C\.\s?A\.", t)), flush=True)
    voir(R, P, "https://www.mintur.gob.ve/rtn", liens=".")
    t = voir(R, P, "https://sapi.gob.ve/", muet=True).decode("utf-8", "replace"); print("   sapi", [q[:90] for q in dict.fromkeys(re.findall(r'href="([^"#]+)', t)) if not re.search(r"\.(?:css|png|jpg|svg|webp)", q)][:110], flush=True)
    for u in ("https://webpi.sapi.gob.ve/", "https://sapi.gob.ve/boletines/", "https://sapi.gob.ve/wp-json/wp/v2/pages?per_page=100&_fields=slug", "https://sapi.gob.ve/wp-json/wp/v2/media?per_page=100&search=boletin&_fields=source_url", "http://www.imprentanacional.gob.ve/", "http://www.gacetaoficial.gob.ve/gacetas/filtro-avanzado"):
        b = voir(R, P, u, liens=r"(?i)bolet|\.pdf|marca|consult"); 
        if b[:1] == b"[":
            print("    ", [list(x.values())[0][-70:] for x in json.loads(b)], flush=True)


def recolte(R):
    raise RuntimeError("ve : pas de source")

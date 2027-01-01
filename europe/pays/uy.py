"""Uruguay : sources ouvertes d'entreprises (RUT, dénomination)."""
import json, re, html, urllib.parse


def sonde(R):
    P = R.Poli()
    txt = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))).strip()
    def voir(u, n=900, liens=r"(?i)\.(?:csv|xlsx?|zip|ods|txt|json|pdf)|consulta|emisor|avisos"):
        try:
            c, e, b = P.lire(u, timeout=60, maxi=3000000)
        except Exception as x:
            print("!!", u, type(x).__name__, str(x)[:160]); return ""
        t = b.decode("utf-8", "replace")
        print("==", c, len(b), e.get("Content-Type"), u)
        if "html" in (e.get("Content-Type") or ""):
            print("   ", txt(t)[:n]); print("   L", [l for l in dict.fromkeys(re.findall(r'href="([^"]+)"', t)) if re.search(liens, l)][:40])
        else:
            print("   ", t[:n])
        return t
    B = "https://catalogodatos.gub.uy"
    print("api permise", R.permis(B + "/api/3/action/package_search?q=a"), R.permis(B + "/dataset/a"))
    vus = {}
    for q in ("empresas", "empresa RUT", "razon social", "proveedores", "RUPE", "compras adjudicaciones", "registro empresas", "contribuyentes", "sociedades", "operadores turisticos", "establecimientos", "habilitaciones comerciales", "importadores", "exportadores", "industrias", "transporte empresas", "farmacias", "cooperativas", "telecomunicaciones licencias", "DGI", "BPS empresas", "certificado pyme", "asociaciones civiles", "padron comercios", "prestadores"):
        try:
            c, e, b = P.lire(B + "/api/3/action/package_search?" + urllib.parse.urlencode({"q": q, "rows": 60}), timeout=60)
            j = json.loads(b)["result"]
        except Exception as x:
            print("!!", q, type(x).__name__, str(x)[:150])
            if type(x).__name__ == "Refus": break
            continue
        nv = [p for p in j["results"] if p["id"] not in vus]
        print("##", q, j["count"])
        for p in nv:
            vus[p["id"]] = 1; rs = p["resources"]
            print(f"- {p['name'][:70]} | {(p.get('organization') or {}).get('name')} | {p.get('license_id')} | {p['metadata_modified'][:10]} | {len(rs)} " + ",".join(sorted({str(r.get('format')) for r in rs})))
    voir("https://www.efactura.dgi.gub.uy/"); voir("https://www.efactura.dgi.gub.uy/principal/ampliacion-de-contenido/empresas-en-regimen?es")
    voir("https://www.gub.uy/direccion-general-impositiva/comunicacion/publicaciones/nomina-entidades-desafiliadas-del-regimen-comprobantes-fiscales")
    voir("https://www.gub.uy/direccion-general-impositiva/datos-y-estadisticas/datos")
    voir("https://www.impo.com.uy/"); voir("https://www.impo.com.uy/robots.txt"); voir("https://www.impo.com.uy/diariooficial/2026/12/15"); voir("https://www.impo.com.uy/avisos/")
    voir("https://www.gub.uy/ministerio-industria-energia-mineria/politicas-y-gestion/directorio-empresas-industriales-dei-0")
    voir("https://www.gub.uy/ministerio-interior/comunicacion/publicaciones/listado-empresas-registradas")

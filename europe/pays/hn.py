"""Honduras : essais de sources officielles (fisc, achats publics, licences, portail de transparence)."""
import html as H, io, json, re, subprocess, urllib.parse

PAGES = """https://oncae.gob.hn/proveedores-certificados/ https://oncae.gob.hn/mapa-interactivo-de-proveedores/ https://oncae.gob.hn/datos-abiertos/ https://datosabiertos.oncae.gob.hn/ https://oncae.gob.hn/como-ser-proveedor/registro-de-proveedores/ https://registro.oncae.gob.hn/consulta https://oncae.gob.hn/sello-empresa-mujer/ http://h1.honducompras.gob.hn/Proveedores/Default.aspx
https://oficinavirtual.sar.gob.hn/imprentas-certificadas/ https://www.sar.gob.hn/laboratorio-de-datos/ https://www.conatel.gob.hn/avisos?tipo=operadores http://sitae.conatel.gob.hn:127/Registros/InformesSINRE.aspx https://arsateca.arsa.hn/categoria/listados/ https://registrospublicos.cnbs.gob.hn/ https://datos.cnbs.gob.hn/ https://centrodinamicodedatos.cnbs.gob.hn/ https://pdihonduras.gob.hn/consulta/ https://consultas.centrex.hn:8095/inicio.aspx
https://www.iht.hn/es/DET https://www.sefin.gob.hn/registro-publico-sirep/ https://www.sefin.gob.hn/exoneraciones/ https://www.sefin.gob.hn/exoneraciones-y-franquicias-pameh/ https://www.sefin.gob.hn/datos-abiertos/ https://consucoop.hn/detalle-de-cooperativas-de-ahorro-y-credito-supervisadas/ https://apps.senasa.gob.hn/senasa/exportacion/ https://miempresaenlinea.org/ https://ccichonduras.org/registro-mercantil/ https://hub.ccichonduras.org/empresas/ https://www.ccit.hn/directoriomise https://www.sit.gob.hn/""".split()


def sonde(R):
    P = R.Poli()
    for u in PAGES:
        try:
            c, e, b = P.lire(u, timeout=60)
        except Exception as x:
            print("PAGE", u, type(x).__name__, str(x)[:150]); continue
        t = b.decode("utf-8", "replace"); L = {}
        for a, k in re.findall(r'(?is)<(?:a|iframe|script|form|link)[^>]*?(?:href|src|action)=["\']([^"\'#]+)["\'][^>]*>(.*?)</(?:a|iframe|script|form)>', t):
            k = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()[:60]; a = H.unescape(a)
            if not re.search(r"(?i)wp-includes|\.css|facebook|twitter|instagram|jquery|bootstrap|elementor|plugins/|wp-json|fonts|mailto|tel:|youtube", a):
                L.setdefault(urllib.parse.urljoin(u, a), k if len(k) < 60 else "")
        x = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|noscript|svg)[ >].*?</\1>", "", t))))
        m = re.search(r"(?is)<(?:main|article|div[^>]*(?:entry-content|elementor-location-single|data-elementor-type=.wp-page))", t); corps = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|noscript|svg)[ >].*?</\1>", "", t[m.start():] if m else t))))
        print("PAGE", u, c, len(b), "tables", t.count("<table"), "tr", t.count("<tr"), "iframes", re.findall(r"(?i)<iframe[^>]*src=[\"']([^\"']+)", t)[:5], "API", sorted(set(re.findall(r"[\"'](/?api/[^\"']{2,80}|https?://[^\"']*(?:api|ajax|powerbi|tableau|datastudio|lookerstudio|docs\.google)[^\"']{0,120})[\"']", t)))[:8])
        print("   TEXTE", corps[:700]); F = [(k, a) for a, k in L.items()]; F.sort(key=lambda q: not re.search(r"(?i)\.(xlsx?|csv|pdf|zip|json)|download|descarg|list", q[1]))
        print("   LIENS", len(F), " ; ".join(f"{k}={a}" for k, a in F)[:3000])

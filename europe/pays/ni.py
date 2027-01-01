"""Nicaragua : registre des fournisseurs de l'État (SISCAE), annuaire des exportateurs (VUCEN), listes officielles."""
import re, html, urllib.parse

S = "https://www.gestion.nicaraguacompra.gob.ni/siscae/portal/"


def liens(b, base):
    t = b.decode("utf-8", "replace")
    return sorted({urllib.parse.urljoin(base, html.unescape(x)) for x in re.findall(r"""(?:href|src|action)=["']([^"']+)""", t)})


def titre(b):
    t = re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))).strip()


def essai(P, u, n=600, **k):
    try:
        c, e, b = P.lire(u, **k)
    except Exception as x:
        print(f"## {u} : {type(x).__name__} {str(x)[:150]}"); return b""
    print(f"## {u} : HTTP {c}, {e.get('Content-Type')}, {len(b)} o")
    if "html" in (e.get("Content-Type") or ""):
        print("   texte :", titre(b)[:n])
        L = liens(b, u)
        print("   liens :", [x for x in L if not re.search(r"(?i)[.](css|png|jpe?g|gif|svg|ico|woff2?)([?]|$)", x)][:60])
        t = b.decode("utf-8", "replace")
        for f in re.findall(r"(?s)<form.*?</form>", t)[:5]:
            print("   form :", re.findall(r"<form[^>]*>", f), [re.sub(r"\s+", " ", x)[:160] for x in re.findall(r"<(?:input|select|button)[^>]*>", f)][:30])
    return b


def sonde(R):
    P = R.Poli()
    for r in ("proveedores-gestion/busqueda?accion=init", "proveedores-gestion/busquedaPorProveedor", "difusion/nuevosProveedores", "difusion/nuevosProveedoresMunic", "proveedores-gestion/registrooferenteme/busquedapub?accion=init"):
        essai(P, S + r, 1500)
    for u in ("https://web.vucen.gob.ni/", "https://web.vucen.gob.ni/directorio-de-exportadores/", "https://www.dgi.gob.ni/", "https://www.registropublico.gob.ni/", "https://www.bcn.gob.ni/", "https://www.mem.gob.ni/", "https://www.intur.gob.ni/", "https://www.telcor.gob.ni/", "https://www.siboif.gob.ni/", "https://www.mific.gob.ni/", "https://www.managua.gob.ni/", "https://www.lagaceta.gob.ni/", "https://www.minsa.gob.ni/", "https://cnzf.gob.ni/", "https://www.ipsa.gob.ni/"):
        essai(P, u, 300)

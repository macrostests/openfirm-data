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


def champs(f):   # champs d'un formulaire JSF : cachés et texte avec leur valeur ; listes et boutons à part
    a = lambda x, n: html.unescape((re.search(rf'\b{n}="([^"]*)"', x) or [0, ""])[1])
    v, boutons, listes = {}, [], {}
    for x in re.findall(r"<input[^>]*>", f):
        if a(x, "type") in ("submit", "button", "image", "reset"):
            boutons.append((a(x, "name"), a(x, "value"), a(x, "type"), a(x, "onclick")[:200]))
        elif a(x, "name"):
            v[a(x, "name")] = a(x, "value")
    for n, c in re.findall(r'(?s)<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', f):
        o = re.findall(r'<option value="([^"]*)"([^>]*)>([^<]*)', c); listes[n] = [(k, l) for k, s, l in o]; v[n] = next((k for k, s, l in o if "selected" in s), o[0][0] if o else "")
    return v, boutons, listes


def formulaire(t, ident):
    m = re.search(rf'(?s)<form id="{re.escape(ident)}".*?</form>', t)
    return (html.unescape(re.search(r'action="([^"]+)"', m[0])[1]), *champs(m[0])) if m else None


def ouvrir(P):
    c, e, b = P.lire(S + "proveedores-gestion/busqueda?accion=init")
    ck = "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])
    return b.decode("iso-8859-1"), {"Cookie": ck} if ck else {}


def poster(P, url, v, h):
    c, e, b = P.lire(url, data=urllib.parse.urlencode(v, encoding="iso-8859-1").encode(), entetes={**h, "Content-Type": "application/x-www-form-urlencoded"}, timeout=300)
    return c, e, b.decode("iso-8859-1")


def sonde(R):
    P = R.Poli()
    t, h = ouvrir(P); u, v, bt, li = formulaire(t, "inicioRegForm")
    print("cookies", [x.split("=")[0] for x in h.get("Cookie", "").split("; ")], "\nchamps", v, "\nboutons", bt, "\nlistes", li)
    k = next(n for n in li if "persona" in n); v[k] = next(a for a, l in li[k] if "Jur" in l)
    b = next(x for x in bt if re.search("(?i)buscar|consult", x[1]) and x[2] != "reset"); v[b[0]] = b[1]
    c, e, r = poster(P, u, v, h); print("POST", c, len(r), e.get_all("Set-Cookie"))
    i = r.find("Criterios"); print(titre(r.encode())[500:3500]); print("=====", r[max(0, i - 200):i + 9000])
    j = r.rfind("listadoProvForm_SUBMIT"); print("===== fin", r[j - 7000:j + 800])

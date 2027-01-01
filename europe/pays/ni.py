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


LF = "mostrarResultadoView:listadoProvForm"


def lignes(t):
    out = []
    for l in re.split(r'<tr class="grid-(?:impar|par)">', t)[1:]:
        g = lambda k: (lambda m: re.sub(r"\s+", " ", html.unescape(html.unescape(m[1]))).strip() if m else None)(re.search(rf'(?s)listadoProveedores_\d+:{k}"[^>]*>(.*?)</span>', l))
        out.append((g("rucColV"), g("nombreRazonV"), g("tipoProvV"), g("estadoV")))
    return out


def chercher(P, chemin, choix):
    t, h = ouvrir(P); u, v, bt, li = formulaire(t, "inicioRegForm")
    v.update(choix); b = next(x for x in bt if x[1] == "Buscar"); v[b[0]] = b[1]
    return poster(P, u, v, h)[2], h


def page(P, t, h, quoi):   # quoi : suffixe du lien de pagination (idx2, next, last...)
    u, v, bt, li = formulaire(t, LF); v[LF + ":paginador"] = quoi; v[LF + ":_link_hidden_"] = LF + ":paginador" + quoi
    return poster(P, u, v, h)[2]


def sonde(R):
    P = R.Poli(); pers = "inicioRegForm:personaId"
    t, h = chercher(P, "", {pers: "JURIDICA"})
    liens_ = lambda t: [(a, re.sub("<.*?>", "", b)) for a, b in re.findall(r'(?s)id="' + LF + r':paginador([^"]*)"[^>]*>(.*?)</a>', t)]
    L = lignes(t); print(len(L), liens_(t), titre(t[t.rfind("grid-par"):].encode())[-500:])
    act = re.findall(r'<a [^>]*?id="([^"]*listadoProveedores_2:[^"]*)"', t); print("actions", act, re.findall(r"(?s)listadoProveedores_2:.{0,40}__id1[67].{0,900}", t)[:2])
    t2 = page(P, t, h, "idx2"); print("p2", len(lignes(t2)), liens_(t2), lignes(t2)[:3])
    f = [a for a, b in liens_(t) if a in ("last", "ultimo", "lst")] or [a for a, b in liens_(t) if not a.startswith("idx")][-1:]
    if f:
        t3 = page(P, t2, h, f[0]); print("fin", f, len(lignes(t3)), liens_(t3), lignes(t3)[-2:])
    for k in ("ENTIDADPUBLICA",):
        t4, h4 = chercher(P, "", {pers: k}); print(k, len(lignes(t4)), liens_(t4), lignes(t4)[:3])
    t, h = chercher(P, "", {pers: "JURIDICA", "inicioRegForm:estadoProveedorPublicaId": "2"}); print("vigentes", len(lignes(t)), liens_(t), lignes(t)[:2])
    if act:
        u, v, bt, li = formulaire(t, LF); v[LF + ":_link_hidden_"] = act[0]; d = poster(P, u, v, h)[2]; x = titre(d.encode()); print("détail", len(d), re.sub(r"\d", "9", x)[400:3500])
    for u in ("https://nicaraguaexporta.mific.gob.ni/", "https://pml.mific.gob.ni/", "https://www.dgi.gob.ni/Enlaces", "https://www.mem.gob.ni/wp-content/uploads/2024/03/LISTA-CONCESIONES-MINERAS-Marzo-2024.pdf", "https://rpi.mific.gob.ni", "https://www.minsa.gob.ni/", "https://cnzf.gob.ni/", "https://www.ipsa.gob.ni/", "https://www.lagaceta.gob.ni/", "https://www.inss.gob.ni/"):
        essai(P, u, 500)

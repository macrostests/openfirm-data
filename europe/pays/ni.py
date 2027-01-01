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


def pdf(P, u):
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    c, e, b = P.lire(u, timeout=600); open("/tmp/ni.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/ni.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    import time, traceback
    P = R.Poli(); pers = "inicioRegForm:personaId"; es = "inicioRegForm:estadoProveedorPublicaId"
    def q1():
        t, h = chercher(P, "", {pers: "JURIDICA", es: "2"}); act = re.findall(r'<a [^>]*?id="([^"]*listadoProveedores_2:[^"]*)"', t)
        u, v, bt, li = formulaire(t, LF); v[LF + ":_link_hidden_"] = act[0]; d = poster(P, u, v, h)[2]
        x = re.sub(r"(?s)<(script|style).*?</\1>", "", d); print("libellés", [re.sub("<.*?>", "", a) + " => " + R.masque(re.sub("<.*?>", "", b).strip())[:40] for a, b in re.findall(r"(?s)<label[^>]*>(.*?)</label>(.*?)</t[dr]>", x)])
        print("liens détail", [re.sub("<.*?>", "", a) for a in re.findall(r"(?s)<a [^>]*>(.*?)</a>", x)][-15:])
    def q2():
        for k in ("8", "1", "2", "3", "4", "5", "9"):
            t0 = time.time(); t, h = chercher(P, "", {pers: "JURIDICA", es: k}); n = len(lignes(t)); f = "last" if f'{LF}:paginadorlast"' in t else None
            if f: t = page(P, t, h, "last")
            print("état", k, n, "dernière", re.findall(LF + r':paginadoridx(\d+)"', t)[-1:], len(lignes(t)), {R.masque(l[0]) for l in lignes(t) if l[0]}, round(time.time() - t0, 1), "s", re.findall(r'(?s)<td[^>]*>\s*<a[^>]*id="' + LF + r':paginadoridx\d+"[^>]*>', t)[-1:][0][:30] if f else "")
    def q3():
        u0 = S + "proveedores-gestion/registrooferenteme/busquedapub?accion=init"; c, e, b = P.lire(u0); h = {"Cookie": "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])}
        u, v, bt, li = formulaire(b.decode("iso-8859-1"), "inicioRegForm"); print(bt); v[bt[0][0]] = bt[0][1]; c, e, r = poster(P, u, v, h); i = r.find("textPanelData"); print("oferentes", c, len(r), titre(r.encode())[350:1500]); print([m[:90] for m in re.findall(r'id="[^"]*paginador[^"]*"', r)][-5:])
        for g in re.findall(r"<form[^>]*>", r): print(g[:400])
        print(re.sub(r"\d", "9", r[r.find('<tbody id'):][:3000]))
    def q4():
        for u in ("http://karplus.minsa.net.ni/kp-public/consultapublica/registroestablecimiento/indexConsultaLicencia.xhtml", "https://nicaraguaexporta.mific.gob.ni/Participantes.aspx", "https://energiayminas.mem.gob.ni/"):
            essai(P, u, 900)
        b = P.lire("https://cnzf.gob.ni/")[2]; print("cnzf", [x for x in liens(b, "https://cnzf.gob.ni/") if re.search("(?i)direct|empres|parque|usuari|oper", x)][:30])
    def q5():
        x = pdf(P, "https://www.mem.gob.ni/wp-content/uploads/2024/03/LISTA-CONCESIONES-MINERAS-Marzo-2024.pdf"); print("mem", len(x), x[:2500])
        x = pdf(P, "https://nicaraguaexporta.mific.gob.ni/2026/EspOfertaExportable.pdf"); print("offre", len(x), x[:1500])
    for q in (q1, q2, q3, q4, q5):
        try:
            q()
        except Exception:
            traceback.print_exc()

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


def courante(t):   # page affichée : sa case est colorée
    m = re.search(r'<td[^>]*background:#A0CFEC[^>]*>\s*<a[^>]*id="' + LF + r':paginadoridx(\d+)"', t)
    return int(m[1]) if m else 1


def indices(t):
    return [int(x) for x in re.findall(r'id="' + LF + r':paginadoridx(\d+)"', t)]


def aller(P, t, h, n):   # rejoint la page n par les numéros visibles
    for _ in range(400):
        c = courante(t)
        if c == n:
            return t
        k = max([x for x in indices(t) if x <= n], default=0)
        t = page(P, t, h, f"idx{k}" if k > c else "next")
        if courante(t) <= c:
            raise RuntimeError("pagination bloquée")
    raise RuntimeError("page non atteinte")


def lire_tout(R, P, persona):
    import time
    c = {"inicioRegForm:personaId": persona}; t, h = chercher(P, "", c); f = page(P, t, h, "last"); fin = max(indices(f)); nf = len([x for x in lignes(f) if x[0]])
    print(f"[ni] {persona} : {fin} pages, {nf} lignes sur la dernière", flush=True)
    L, n, rates, t = {}, 1, 0, None
    while n <= fin:
        try:
            if t is None:
                t, h = chercher(P, "", c)
            t = aller(P, t, h, n); x = [l for l in lignes(t) if l[0] or l[1]]
            if not x or (n < fin and len(x) < 15):
                raise RuntimeError(f"page {n} : {len(x)} lignes")
            L[n] = x; n += 1
            if n % 50 == 0:
                print(f"[ni] page {n}/{fin}, {sum(map(len, L.values()))} lignes", flush=True)
        except R.Refus:
            raise
        except Exception as e:
            rates += 1; print(f"[ni] page {n} : {type(e).__name__}, reprise {rates}", flush=True); t = None
            if rates > 12:
                raise
            time.sleep(30)
    return [l for k in sorted(L) for l in L[k]]


def recolte(R):
    P = R.Poli(); L = [(*l, k) for k in ("JURIDICA", "ENTIDADPUBLICA") for l in lire_tout(R, P, k)]; pd = R.pd
    d = pd.DataFrame(L, columns=["ruc", "nom", "ville", "etat", "type"]); print("[ni] lignes", len(d), "états", d["etat"].value_counts().to_dict(), flush=True)
    d["ruc"] = d["ruc"].fillna("").str.upper().str.replace(r"[^0-9A-Z]", "", regex=True); print("[ni] formes de numéro", d["ruc"].map(R.masque).value_counts().head(12).to_dict(), "J :", int(d["ruc"].str.fullmatch(r"J\d{13}").sum()), flush=True)
    d = d[d["ruc"].str.fullmatch(r"J\d{13}|\d{10}")]   # RUC de société (J) ou ancien RUC à dix chiffres ; un numéro de cédula n'est pas gardé
    d["nom"] = d["nom"].fillna("").str.replace(r"^[\s\"'.,;-]+|[\s\"',;-]+$", "", regex=True).str.replace(r"\s+", " ", regex=True); d = d[d["nom"].str.contains(r"[^\W\d_]{2}")]
    d["_o"] = d["etat"].map({"Vigente": 0, "En Actualización": 1, "Vencido": 2}).fillna(3); d = d.sort_values("_o", kind="stable").drop_duplicates("ruc"); print("[ni] numéros uniques", len(d), flush=True)
    src = "SISCAE, Registro de Proveedores del Estado (Ministerio de Hacienda y Crédito Público)"; lic = "licence non précisée (registre public officiel)"
    o = pd.DataFrame({"id": "ni:" + d["ruc"], "pays": "ni", "numero": d["ruc"], "nom": d["nom"], "forme_brute": None, "statut": d["etat"].map({"Vigente": "actif"}).fillna("autre"), "date_debut": None, "date_fin": None,
                      "code_postal": None, "ville": d["ville"], "activite_brute": None, "source": src, "licence": lic, "individuelle": False, "x_etat_fournisseur": d["etat"], "x_type": d["type"].map({"JURIDICA": "Persona jurídica", "ENTIDADPUBLICA": "Entidad pública"})})
    o = R.avec_ancienne("ni", o)
    R.ecrire("ni", o, {"source": src, "licence": lic, "lu_le": R.time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "Personnes morales et entités publiques inscrites ou ayant demandé leur inscription au registre des fournisseurs de l'État ; « actif » = inscription en vigueur, « autre » = expirée, annulée, refusée ou en cours. Ce n'est pas le registre du commerce."})


def sonde(R):
    import traceback
    P = R.Poli()
    def q1():
        for u in ("https://cnzf.gob.ni/Directorio-Zonas-Francas.html", "https://cnzf.gob.ni/ver-directorio/"):
            b = essai(P, u, 2500); print(re.findall(r"(?i)[\w./:-]+\.(?:json|csv|xlsx?|pdf|js)\b", b.decode("utf-8", "replace"))[:60])
    def q2():
        for u in ("EstacionesServicio.aspx", "Hidrocarburos.aspx", "Minas.aspx"):
            b = essai(P, "https://energiayminas.mem.gob.ni/" + u, 1500)
        print(sorted({x for x in liens(P.lire("https://www.mem.gob.ni/")[2], "https://www.mem.gob.ni/") if "page_id" in x or ".pdf" in x}))
    def q3():
        x = pdf(P, "https://www.mem.gob.ni/wp-content/uploads/2024/03/LISTA-CONCESIONES-MINERAS-Marzo-2024.pdf")
        n = [m[1].strip() for m in re.finditer(r"(?m)^ *\d+ +\d+ +\S+(?: \S+)* +\d+ {2,}(\S+(?: \S+)*) {2,}", x)]; s = {a for a in n if re.search(r"(?i)s\. ?a|cooperativa|ltda|r\. ?l|c[ií]a|compa", a)}; print("titulaires", len(n), len(set(n)), "sociétés", len(s))
        x = pdf(P, "https://nicaraguaexporta.mific.gob.ni/2026/CatalogoExpositoresEsp2026.pdf"); print("catalogue", len(x), R.masque(x[:60]), x[:1500])
    for q in (q1, q2, q3):
        try:
            q()
        except Exception:
            traceback.print_exc()

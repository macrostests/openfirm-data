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


def repare(s):   # page des zones franches : le huitième bit des octets UTF-8 est perdu (« ó » devenu « C3 »), remis quand le contexte ne laisse pas de doute
    s = re.sub(r"b[\x00-\x1f][\x00-\x3f]", " ", s or "")
    s = re.sub(r"C([\x00-\x1f])", lambda m: bytes([0xC3, ord(m[1]) | 0x80]).decode(), s)
    return re.sub(r"\s+", " ", re.sub(r"(?<=[a-z])C([!)\-31:<])(?=[a-z]|\b|$)", lambda m: bytes([0xC3, ord(m[1]) | 0x80]).decode(), s)).strip(" -:\n")


def zones_franches(R, P):   # annuaire officiel des zones franches (CNZF) : ni gérants, ni contacts, ni téléphones
    import json
    c, e, b = P.lire("https://cnzf.gob.ni/Directorio-Zonas-Francas.html"); t = b.decode("utf-8", "replace")
    z, _ = json.JSONDecoder(strict=False).raw_decode(t[re.search(r"EMPRESAS[^\w\[]{1,8}(?=\[\{)", t).end():]); pd = R.pd
    d = pd.DataFrame([{k: repare(str(x.get(k) or "")) or None for k in ("ruc", "nombre", "estatus", "tipo", "departamento", "municipio", "sector", "clasificacion", "pais", "fechaAprobacion", "direccion")} for x in z])
    d["ruc"] = d["ruc"].fillna("").str.upper().str.replace(r"[^0-9A-Z]", "", regex=True); print("[ni] zones franches", len(d), "états", d["estatus"].value_counts().to_dict(), "formes", d["ruc"].map(R.masque).value_counts().head(6).to_dict(), "restes", int(d["nombre"].fillna("").str.contains(r"[a-z]C[^\w\s]|[\x00-\x1f]").sum()), flush=True)
    return d[d["ruc"].str.fullmatch(r"J\d{13}") & d["nombre"].notna()].drop_duplicates("ruc")


def recolte(R):
    P = R.Poli(); Z = zones_franches(R, P); L = [(*l, k) for k in ("JURIDICA", "ENTIDADPUBLICA") for l in lire_tout(R, P, k)]; pd = R.pd
    d = pd.DataFrame(L, columns=["ruc", "nom", "ville", "etat", "type"]); print("[ni] lignes", len(d), "états", d["etat"].value_counts().to_dict(), flush=True)
    d["ruc"] = d["ruc"].fillna("").str.upper().str.replace(r"[^0-9A-Z]", "", regex=True); print("[ni] formes de numéro", d["ruc"].map(R.masque).value_counts().head(12).to_dict(), "J :", int(d["ruc"].str.fullmatch(r"J\d{13}").sum()), flush=True)
    d = d[d["ruc"].str.fullmatch(r"J\d{13}|\d{10}")]   # RUC de société (J) ou ancien RUC à dix chiffres ; un numéro de cédula n'est pas gardé
    d["nom"] = d["nom"].fillna("").str.replace(r"^[\s\"'.,;-]+|[\s\"',;-]+$", "", regex=True).str.replace(r"\s+", " ", regex=True); d = d[d["nom"].str.contains(r"[^\W\d_]{2}")]
    d["_o"] = d["etat"].map({"Vigente": 0, "En Actualización": 1, "Vencido": 2}).fillna(3); d = d.sort_values("_o", kind="stable").drop_duplicates("ruc"); print("[ni] numéros uniques", len(d), flush=True)
    src = "SISCAE, Registro de Proveedores del Estado (Ministerio de Hacienda y Crédito Público)"; lic = "licence non précisée (registre public officiel)"
    o = pd.DataFrame({"id": "ni:" + d["ruc"], "pays": "ni", "numero": d["ruc"], "nom": d["nom"], "forme_brute": None, "statut": d["etat"].map({"Vigente": "actif"}).fillna("autre"), "date_debut": None, "date_fin": None,
                      "code_postal": None, "ville": d["ville"], "activite_brute": None, "source": src, "licence": lic, "individuelle": False, "x_etat_fournisseur": d["etat"], "x_type": d["type"].map({"JURIDICA": "Persona jurídica", "ENTIDADPUBLICA": "Entidad pública"})})
    sz = "CNZF, Directorio de Zonas Francas"; Z["x_zone"] = "Zona franca : " + Z["tipo"].fillna("")
    z = pd.DataFrame({"id": "ni:" + Z["ruc"], "pays": "ni", "numero": Z["ruc"], "nom": Z["nombre"], "statut": Z["estatus"].map(lambda s: "actif" if s == "Activo" else "autre"), "ville": Z["municipio"].where(~Z["municipio"].fillna("").str.contains("/")), "activite_brute": Z["clasificacion"].fillna(Z["sector"]), "source": sz, "licence": lic, "individuelle": False,
                      "x_type": "Persona jurídica", "x_regime": Z["x_zone"], "x_adresse": Z["direccion"], "x_region": Z["departamento"], "x_secteur": Z["sector"], "x_pays_capital": Z["pais"], "x_date_zone_franche": Z["fechaAprobacion"]}).set_index("id")
    o = o.set_index("id"); k = o.index.intersection(z.index); print("[ni] zones franches", len(z), "dont déjà inscrites au registre des fournisseurs", len(k), flush=True)
    for c in [c for c in z.columns if c.startswith("x_") and c not in o.columns] + ["activite_brute"]:
        o[c] = z[c].reindex(o.index)
    o.loc[k[z.loc[k, "statut"] == "actif"], "statut"] = "actif"
    o = pd.concat([o, z[~z.index.isin(o.index)]]).reset_index(); print("[ni] états", o["statut"].value_counts().to_dict(), "sources", o["source"].value_counts().to_dict(), flush=True)
    o = R.avec_ancienne("ni", o)
    R.ecrire("ni", o, {"source": src + " ; " + sz, "licence": lic, "lu_le": R.time.strftime("%Y-%m-%d"), "registre": False, "partiel": True,
                       "note": "Sociétés des zones franches (annuaire CNZF), et personnes morales et entités publiques inscrites ou ayant demandé leur inscription au registre des fournisseurs de l'État ; « actif » = inscription en vigueur, « autre » = expirée, annulée, refusée ou en cours. Ce n'est pas le registre du commerce."})


def sonde(R):
    P = R.Poli(); t = P.lire("https://cnzf.gob.ni/Directorio-Zonas-Francas.html")[2].decode("utf-8", "replace"); print(len(t), [repr(t[m.start() - 20:m.end() + 30]) for m in re.finditer("EMPRESAS", t)][:4])
    Z = zones_franches(R, P); print(len(Z), Z["nombre"].head(25).tolist(), Z["municipio"].value_counts().head(25).to_dict(), Z["clasificacion"].value_counts().head(20).to_dict(), Z["direccion"].head(4).tolist())

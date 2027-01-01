"""Salvador : essais des sources officielles."""
import html as H, io, json, re, subprocess, urllib.parse


def sonde(R):
    P = R.Poli()
    T = "https://transparencia.gob.sv/"
    def lire(u, data=None, h=None, t=120, maxi=None, dit=True):
        try:
            c, e, b = P.lire(u, timeout=t, data=data, entetes=h, maxi=maxi)
        except Exception as x:
            print("ERR", u[:140], type(x).__name__, str(x)[:120]); return b""
        if dit: print("==", c, len(b), str(e.get("Content-Type"))[:50], u[:170])
        return b
    txt = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", b, flags=re.S))).strip()
    h = {"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest"}
    def liste(ins, est, m="", p=1):
        return json.loads(lire(T + "documentosListar.php", urllib.parse.urlencode({"id_estandar": est, "id_institucion": ins, "page": p, "busqueda": m, "year": ""}).encode(), h, dit=False))
    r = liste(39, 50, "sociedades"); i = r["html"].find("Ver detalle"); print("HTML", r["html"][:200], "...", re.sub(r"\s+", " ", r["html"][max(0, i-2500):i+2500]))
    b = lire(T + "institucionesBuscar.php", urllib.parse.urlencode({"dataBusqueda": "sociedades inscritas", "tipoBusqueda": "2"}).encode(), h).decode("utf8", "replace")
    k = b.find("<tbody"); print("TBODY", re.sub(r"\s+", " ", b[k:k+4500]))
    vus = {}
    for m in ("directorio de unidades económicas", "directorio económico", "matrículas de empresa", "sociedades inscritas", "sociedades mercantiles", "base de datos de empresas", "listado de sociedades", "empresas inscritas", "empresas registradas", "listado de matr", "nómina de empresas", "listado de proveedores", "registro de proveedores", "grandes contribuyentes", "agentes de retención", "contribuyentes inscritos", "registro de comercio"):
        b = lire(T + "institucionesBuscar.php", urllib.parse.urlencode({"dataBusqueda": m, "tipoBusqueda": "2"}).encode(), h).decode("utf8", "replace")
        tr = re.findall(r"<tr[^>]*>(.*?)</tr>", b, re.S); print("  ##", m, len(tr)); n = 0
        for x in tr:
            a = re.search(r"descarga_archivo\w*\.php\?id=\w+=*(?:&amp;|&)inst=(\d+)", x)
            if a and a.group(1) not in vus:
                vus[a.group(1)] = 1; n += 1
                if n <= 25: print("   ", a.group(1), re.sub(r"(Ver detalle|Descargar|Compartir|Facebook|X \(Twitter\)|WhatsApp|Copiar enlace|Resultados:|Vigente)", "", txt(x))[:260])
    t = lire("https://www.srs.gob.sv/?cat=10").decode("utf8", "replace")
    for a, x in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S):
        if re.search(r"cat=|p=\d{4,}|uploads|download", a): print("    srs", a[:160], "|", txt(x)[:90])
    j = lire("https://www.comprasal.gob.sv/js/app.3a0682cf.js").decode("utf8", "replace")
    a = sorted(set(re.findall(r'["\'`]((?:\$\{\w+\})?/?[\w/${}.-]*(?:publi|proveedor)[\w/${}.?=&-]*)["\'`]', j, re.I))); print("PUB", [x for x in a if "/" in x][:260])
    for m in list(re.finditer(r"baseURL|VUE_APP\w+", j))[:12]: print("  base", j[max(0, m.start()-80):m.end()+160])

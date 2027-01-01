"""Salvador : essais des sources officielles."""
import html as H, io, json, re, subprocess, urllib.parse


def sonde(R):
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    T = "https://transparencia.gob.sv/"
    def lire(u, data=None, h=None, t=90, maxi=None):
        try:
            c, e, b = P.lire(u, timeout=t, data=data, entetes=h, maxi=maxi)
        except Exception as x:
            print("ERR", u[:140], type(x).__name__, str(x)[:120]); return b""
        print("==", c, len(b), str(e.get("Content-Type"))[:50], u[:170]); return b
    txt = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", b.decode("utf8", "replace"), flags=re.S)))
    for f in ("Directorio_de_Unidades_Economicas_2011_2012.pdf", "Directorio_Unidades_Economico_2011_2012_resumen.pdf"):
        b = lire("https://www.bcr.gob.sv/documental/public/docs/" + f)
        if b[:4] == b"%PDF":
            open("/tmp/a.pdf", "wb").write(b); s = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout
            print("   pages", s.count("\f"), "car", len(s)); print(re.sub(r"\s+", " ", s)[:900]); print("   milieu", s[len(s)//2:len(s)//2+900])
    for site in ("https://www.comprasal.gob.sv", "https://dinac.gob.sv"):
        t = lire(site + "/").decode("utf8", "replace")
        for s in re.findall(r'src="(/[^"]+\.js)"', t):
            j = lire(site + s).decode("utf8", "replace")
            print("   URL", sorted(set(re.findall(r'https?://[\w.-]+\.sv[\w./?=&-]*', j)))[:80])
            print("   API", [x[:110] for x in sorted(set(re.findall(r'["\'`](/?(?:api|v\d)/[^"\'`\s]{2,110})', j)))][:150])
            print("   PROV", sorted(set(re.findall(r'["\'`]([^"\'`\s]{0,70}(?:proveedor|provider|supplier|empresa|adjudic|contrat)[^"\'`\s]{0,70})["\'`]', j, re.I)))[:120])
            print("   CHUNK", sorted(set(re.findall(r'["\'`]([\w./-]*(?:roveedor|Consulta|Public|Contrat)[\w.-]*\.js)', j)))[:60])
    t = lire(T).decode("utf8", "replace")
    print(re.findall(r"<form.*?</form>", t, re.S)[:1][0][:2500])
    i = t.find("function buscarFormInstitucion"); print("   fn", t[i:i+1200] if i >= 0 else re.findall(r'src="([^"]+\.js[^"]*)"', t))
    h = {"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest"}
    for m in ("directorio de unidades económicas", "matrículas de empresa", "sociedades inscritas", "listado de empresas", "proveedores", "contribuyentes", "establecimientos"):
        b = lire(T + "institucionesBuscar.php", urllib.parse.urlencode({"dataBusqueda": m, "tipoBusqueda": "2"}).encode(), h)
        print("   ", m, "->", txt(b)[:700])
    for s, mots in (("39-45", ("", "listado", "sociedades", "empresas")), ("39-50", ("", "matrícula", "sociedades")), ("39-28", ("",)), ("29-50", ("", "directorio")), ("29-45", ("",))):
        ins, est = s.split("-")
        for m in mots:
            b = lire(T + "documentosListar.php", urllib.parse.urlencode({"id_estandar": est, "id_institucion": ins, "page": 1, "busqueda": m, "year": ""}).encode(), h)
            try:
                r = json.loads(b); print("   ", s, m, {k: v for k, v in r.items() if k != "html"}, txt(str(r.get("html")).encode())[:900])
            except Exception as x:
                print("   ?", b[:200])
    b = lire("https://www.srs.gob.sv/?p=1829").decode("utf8", "replace")
    for m in re.finditer(r"Listados de Establecimientos|Listados Oficiales", b): print("   srs", b[max(0, m.start()-500):m.end()+100])

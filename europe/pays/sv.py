"""Salvador : essais des sources officielles."""
import collections, html as H, io, json, re, subprocess, time, urllib.parse, zipfile


T = "https://transparencia.gob.sv/"
AJ = {"Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest"}
txt = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", b, flags=re.S))).strip()


def chercher(P, m):
    c, e, b = P.lire(T + "institucionesBuscar.php", data=urllib.parse.urlencode({"dataBusqueda": m, "tipoBusqueda": "2"}).encode(), entetes=AJ, timeout=180); o = []
    for x in re.findall(r"<tr id=\"fila-(\d+)\"[^>]*>(.*?)</tr>", b.decode("utf8", "replace"), re.S):
        td = [txt(y) for y in re.findall(r"<td[^>]*>(.*?)</td>", x[1], re.S)]
        o.append((x[0], td[1], td[3], td[4], td[6], re.findall(r'href="(https://transparencia\.gob\.sv/descarga_archivo[^"]*)"', x[1])))
    return o


def tableaux(R, b, nom=""):
    """Feuilles d'un fichier : (nom, lignes)."""
    if b[:4] == b"PK\x03\x04":
        z = zipfile.ZipFile(io.BytesIO(b)); n = z.namelist()
        if "[Content_Types].xml" not in n:
            for f in n:
                if not f.endswith("/"):
                    yield from tableaux(R, z.read(f), nom + "/" + f)
            return
        if not any(f.startswith("xl/") for f in n):
            yield nom + ":doc", []; return
    if b[:4] in (b"PK\x03\x04", b"\xd0\xcf\x11\xe0"):
        try:
            for k, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
                yield nom + ":" + str(k), d.fillna("").values.tolist()
        except Exception as x:
            yield nom + ":illisible " + type(x).__name__, []
    elif b[:4] == b"%PDF":
        open("/tmp/a.pdf", "wb").write(b); s = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
        yield nom + ":pdf%d" % s.count("\f"), [re.split(r" {2,}", l.strip()) for l in s.split("\n") if l.strip()]
    else:
        yield nom + ":" + repr(b[:8]), [l.split(",") for l in b.decode("latin1").split("\n")[:200000]] if b.count(b"\n") > 300 and b[:1] != b"<" else []


def sonde(R):
    t0 = time.time(); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli(); docs = {}
    for m in ("sociedades", "empresas", "directorio de unidades", "directorio económico", "directorio de empresas", "matrícula", "registro de comercio", "comerciantes", "balances", "establecimientos comerciales", "contribuyentes", "listado de proveedores", "personas jurídicas", "asociaciones cooperativas", "fundaciones", "importadores", "exportadores"):
        try:
            r = chercher(P, m)
        except Exception as x:
            print("ERR", m, type(x).__name__, x); continue
        for i, ins, an, est, nom, l in r:
            if l and "Anexos" in est and re.search(r"Centro Nacional de Reg|Econom|Banco Central|Micro y|Impuestos|Hacienda|Gobernaci", ins) or (l and re.search("Nacional de Compras", ins) and "PROVEEDORES" in nom.upper()):
                docs.setdefault(i, (ins, an, nom, l))
        print("##", m, len(r), len(docs), flush=True)
    print(collections.Counter(v[0][:30] for v in docs.values())); types = collections.Counter()
    for i, (ins, an, nom, l) in sorted(docs.items(), key=lambda x: -int(x[0])):
        if time.time() - t0 > 3300:
            print("temps écoulé à", i); break
        for u in dict.fromkeys(l):
            try:
                c, e, b = P.lire(H.unescape(u), timeout=180)
                if c != 200:
                    types[f"HTTP {c}"] += 1; continue
                for k, li in tableaux(R, b):
                    types[re.sub(r"^.*:(pdf)?.*", r"\1", k) or "feuille"] += 1
                    if len(li) < 250: continue
                    large = collections.Counter(len([y for y in x if str(y).strip()]) for x in li[:400]).most_common(1)[0][0]
                    tete = next((x for x in li[:25] if len([y for y in x if str(y).strip()]) >= max(2, large - 1)), li[0])
                    soc = sum(bool(re.search(r"S\.? ?A\.?,? DE C\.? ?V|SOCIEDAD|LTDA", " ".join(map(str, x)), re.I)) for x in li)
                    print("*", i, ins[:22], an, nom[:110], "|", len(b), k[:60], "lignes", len(li), "soc", soc, "| tête", [str(y)[:28] for y in tete if str(y).strip()][:16], "| forme", [R.masque(y)[:24] for y in li[min(len(li)-1, 60)] if str(y).strip()][:12], flush=True)
            except R.Refus as x:
                print("REFUS", x); return
            except Exception as x:
                types[type(x).__name__] += 1
    print(types)

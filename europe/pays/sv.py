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


def dl(i, anexo=False):
    import base64
    return f"{T}descarga_archivo{'_anexo' if anexo else ''}.php?id={urllib.parse.quote(base64.b64encode(str(i).encode()).decode())}&inst={i}"


SOC = re.compile(r"(?i)\bS\.? ?A\.?\b.{0,8}C\.? ?V|SOCIEDAD|LTDA|\bS\.? ?A\.? ?S\b")


def montre(R, i, b, n=6):
    for k, li in tableaux(R, b):
        if len(li) < 100:
            print("   -", i, k[:70], len(li)); continue
        ns = [sum(bool(str(x[c]).strip()) for x in li if c < len(x)) for c in range(min(20, max(map(len, li[:50]))))]
        print("*", i, k[:70], "lignes", len(li), "remplies", ns)
        for x in li[:5]: print("      T", [str(y)[:40] for y in x if str(y).strip()][:16])
        s = [x for x in li if SOC.search(" ".join(map(str, x)))]
        for x in s[200:200 + n] or s[:n]: print("      S", [str(y)[:60] for y in x][:16])
        a = [x for x in li[5:] if any(str(y).strip() for y in x) and not SOC.search(" ".join(map(str, x)))]
        for x in a[100:100 + n]: print("      M", [R.masque(y)[:40] for y in x][:16])
        print("      non vides", len(a) + len(s), "sociétés", len(s), flush=True)


def sonde(R):
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    for i in (670410, 664084, 662454, 662441, 662393, 642375, 634501, 624630, 535770):
        try:
            b = P.lire(dl(i, i != 535770), timeout=300)[2]
            for k, li in tableaux(R, b):
                print("*", i, k[:60], len(li)); s = [x for x in li if SOC.search(" ".join(map(str, x)))]
                for x in li[:9] + s[300:303]: print("    ", [str(y)[:70] for y in x][:18])
                if len(li) > 30000: print("     uniques", [len({x[c] for x in li if c < len(x)}) for c in range(min(14, len(li[5])))])
        except R.Refus as x:
            print("REFUS", x); return
        except Exception as x:
            print("ERR", i, type(x).__name__, x)
    for k, li in tableaux(R, P.lire(dl(388670), timeout=300)[2]):
        v = [str(x[0]).strip() for x in li]; m = [j for j, x in enumerate(v) if x in ("GRANDES", "MEDIANOS", "OTROS")]
        print("*DGII", k, len(v), "marques", len(m), "écarts", collections.Counter(b - a for a, b in zip(m, m[1:])).most_common(8), v[:2])
        for j in m[1000:1400]:
            if SOC.search(v[j - 1]): print("    ", [y[:45] for y in v[j - 1:j + 7]])
            if j > m[1060]: break
    for u in ("https://www.srs.gob.sv/wp-content/uploads/2026/08/LISTADO-DE-ESTABLECIMIENTOS-AUTORIZADOS-2025-SRS.pdf", "https://www.srs.gob.sv/wp-content/uploads/2025/10/LISTADO-DE-ESTABLECIMIENTOS-INSCRITOS-2024.pdf"):
        for k, li in tableaux(R, P.lire(u)[2]):
            print("* srs", k, len(li)); [print("    ", [str(y)[:50] for y in x][:10]) for x in li[:14]]

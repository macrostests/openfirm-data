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
    t0 = time.time(); subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    for i in (388670, 343021, 333729, 413444, 616217, 600436, 535770, 434915, 393517, 249410, 576085, 398341, 313868, 671622):
        try:
            montre(R, i, P.lire(dl(i), timeout=300)[2])
        except R.Refus as x:
            print("REFUS", x); return
        except Exception as x:
            print("ERR", i, type(x).__name__, x)
    vu = set()
    for m in ("empresas", "directorio", "sociedades", "base de datos", "unidades económicas", "registro de empresas", "entidades registradas", "ONG", "cooperativas inscritas", "centros educativos privados"):
        try:
            r = chercher(P, m)
        except Exception as x:
            print("ERR", m, type(x).__name__, x); continue
        print("##", m, len(r), flush=True)
        for i, ins, an, est, nom, l in r:
            if i in vu or not (an.isdigit() and int(an) >= 2024): continue
            la = [H.unescape(u) for u in l if "_anexo" in u or ("Resoluciones" not in est and re.search(r"(?i)listado|directorio|entidades|registro|anexo", nom + est) and re.search(r"Banco Central|Nacional de Reg|Econom|Micro|Gobernac|Cooperat|Impuestos|Hacienda|Compras|Trabajo|Turismo|Sanitaria", ins))]
            if la: vu.add(i)
            for u in dict.fromkeys(la):
                if time.time() - t0 > 2400: return
                try:
                    for k, li in tableaux(R, P.lire(u, timeout=200)[2]):
                        if len(li) >= 300:
                            soc = sum(bool(SOC.search(" ".join(map(str, x)))) for x in li)
                            if soc > 60 or re.search("Gobernac|Cooperat", ins): print("+", i, "A" if "_anexo" in u else "", ins[:30], an, est[:25], nom[:90], "|", k[:50], len(li), "soc", soc, [str(y)[:25] for y in (li[0] + li[1] + li[2]) if str(y).strip()][:14], flush=True)
                except R.Refus as x:
                    print("REFUS", x); return
                except Exception as x:
                    print("ERR", i, type(x).__name__)
    for p in (14620, 11879, 14217):
        try:
            c, e, b = P.lire(f"https://www.srs.gob.sv/?p={p}"); t = b.decode("utf8", "replace"); print("srs", p, c, sorted({a for a in re.findall(r'(?:href|src|data-downloadurl)="([^"]+)"', t) if re.search(r"(?i)download|wpdm|\.(pdf|xlsx?)|drive|docs\.google", a) and not re.search("antisob|regalos|etica|\\.css|\\.js|CartaD", a)})[:25])
        except Exception as x:
            print("ERR srs", type(x).__name__, x)

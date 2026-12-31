# Kazakhstan : recherche d'une liste officielle plus large que le centre financier d'Astana.
# BIN = numéro d'une société ; IIN = numéro d'une personne : un IIN n'est jamais gardé.
import io, json, re, urllib.parse


def _texte(b):
    x = b.decode("utf-8", "replace")
    return x, re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", x))).strip()


def _classeur(R, nom, b, n=4):
    import openpyxl
    if b[:2] != b"PK":
        print(f"[{nom}] pas un xlsx, début {b[:4]!r}"); return
    w = openpyxl.load_workbook(io.BytesIO(b), read_only=True)
    for f in w.worksheets[:n]:
        L = list(f.iter_rows(values_only=True)); k = sum(1 for l in L if any(re.fullmatch(r"\d{12}", str(c or "").strip()) for c in l))
        print(f"[{nom}] feuille {R.masque(f.title)} {len(L)} lignes, {k} avec un numéro de 12 chiffres, largeur {max([len(l) for l in L] or [0])}")
        for l in L[:6]:
            print("   ", [R.masque(c)[:30] for c in l[:12] if c is not None])


def _page(R, P, nom, u, motif=r"xlsx?|zip|csv|spis|reestr|registry|download", texte=0, t=60):
    try:
        c, e, b = P.lire(u, timeout=t)
    except R.Refus as x:
        print(f"[{nom}] REFUS {x}"); return None
    except Exception as x:
        print(f"[{nom}] {type(x).__name__} {str(x)[:100]}"); return None
    ty = e.get("Content-Type") or ""; x, tx = _texte(b)
    print(f"[{nom}] HTTP {c} {ty} {len(b)} o ; captcha={'captcha' in x.lower()}")
    if "html" in ty:
        l = sorted(set(h for h in re.findall(r'href=["\']([^"\']+)', x) if re.search(motif, h, re.I) and not re.search(r"\d{12}|/show_supplier/|\.css", h)))
        print("    titre", re.findall(r"<title>([^<]*)", x)[:1], "liens", l[:25])
        if texte:
            print("    texte", tx[:texte])
    return b


def _forme(R, x):
    x = re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", x)
    print("    formulaires", re.findall(r"<form[^>]*>", x)[:4], "champs", re.findall(r"<(?:input|select)[^>]*name=[\"']([^\"']+)", x)[:40])
    for n, o in re.findall(r"(?s)<select[^>]*name=[\"']([^\"']+)[^>]*>(.*?)</select>", x):
        print("    choix", n, re.findall(r"value=[\"']([^\"']*)[\"'][^>]*>\s*([^<]*)", o)[:45])
    print("    total", re.findall(r"(?i)(?:показано|всего|записей|из)[^<]{0,60}\d[\d ]*[^<]{0,40}", re.sub(r"\d{12}", "", x))[:6], "pages", sorted({int(p) for p in re.findall(r"page=(\d+)", x)})[-4:])
    for t in re.findall(r"(?s)<table.*?</table>", x)[:3]:
        L = re.findall(r"(?s)<tr.*?</tr>", t); c = lambda l: [re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", v)).strip() for v in re.findall(r"(?s)<t[hd][^>]*>(.*?)</t[hd]>", l)]
        print("    tableau", len(L), "lignes", [v[:40] for v in c(L[0])] if L and "<th" in L[0] else "")
        for l in L[1:4]:
            print("       ", [R.masque(v) for v in c(l)], [R.masque(h) for h in re.findall(r'href="([^"]+)', l)])


def sonde(R):
    import openpyxl, warnings; warnings.simplefilter("ignore")
    P = R.Poli(); G = "https://stat.gov.kz/api/sbr/download?bucket=SBR&guid="
    for g in ("60451b9460048e000137742f", "5f8cb2fd57ae1300014cfea9", "603bdf1325b24400010a4223"):
        c, e, b = P.lire(G + g, timeout=180); w = openpyxl.load_workbook(io.BytesIO(b), read_only=True)
        for f in w.worksheets:
            f.reset_dimensions(); L = list(f.iter_rows(values_only=True)); print(f"[sbr] {f.title} {len(L)} lignes, première {[str(v)[:30] for v in L[0] if v]}")
            for k, l in enumerate(L[1:7]):
                print("   ", [R.masque(v) for v in l])
            for l in L[:8]:
                if any("ОКЭД" in str(v) or "БИН" in str(v) for v in l):
                    print("    colonnes", [str(v)[:60] for v in l]); break
            print("    régions (deux premiers signes du code KATO)", R.pd.Series([str(v)[:2] for l in L for v in l if re.fullmatch(r"\d{9}", str(v or ""))]).value_counts().head(5).to_dict())
    c, e, b = P.lire("https://old.goszakup.gov.kz/robots.txt"); print("[gz] robots", c, b[:500])
    B = "https://old.goszakup.gov.kz/ru/registry/supplierreg"
    for q in ("", "?count_record=50&page=200", "?count_record=2000&page=2", "?count_record=2000&page=30"):
        try:
            c, e, b = P.lire(B + q, timeout=180)
        except R.Refus as x:
            print("[gz] REFUS", x); break
        x = b.decode("utf-8", "replace"); print(f"[gz] {q} HTTP {c} {len(b)} o"); _forme(R, x) if q in ("", "?count_record=2000&page=30") else print("    lignes", len(re.findall("<tr", x)), "pages", sorted({int(p) for p in re.findall(r"page=(\d+)", x)})[-4:])


def recolte(R):
    raise RuntimeError("aucune source retenue")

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


def sonde(R):
    P = R.Poli(); G = "https://stat.gov.kz/api/sbr/download?bucket=SBR&guid="
    b = _page(R, P, "etr", "https://stat.gov.kz/api/iblock/element/358492/file/ru/", t=180)
    if b:
        _classeur(R, "etr", b, 8)
    for g in ("60451b9460048e000137742f", "5f8cb2fd57ae1300014cfea9", "603bdf1325b24400010a4223"):
        b = _page(R, P, "sbr", G + g, t=180)
        if b:
            try:
                _classeur(R, "sbr", b)
            except Exception as x:
                print("[sbr]", type(x).__name__, b[:4])
    for n, u in (("sbr-api", "https://stat.gov.kz/ru/juridical/api/instruction/"), ("open", "https://stat.gov.kz/ru/open-data/")):
        _page(R, P, n, u, r"juridical|sbr|xlsx|open-data")
    for n, u in (("kgd", "https://kgd.gov.kz/ru/section/spiski-platelshchikov"), ("kgd-vko", "https://vko.kgd.gov.kz/ru/services/ndspayer_search"), ("kgd-portal", "https://portal.kgd.gov.kz/ru/pages/info-services/find-nds-payer-service")):
        _page(R, P, n, u, texte=400)
    for n, u in (("gz", "https://goszakup.gov.kz/ru/registry/supplierreg"), ("gz-old", "https://old.goszakup.gov.kz/ru/registry/supplierreg"), ("sk", "https://zakup.sk.kz/"), ("sk-xls", "https://sk.kz/upload/iblock/7e7/7e784370a52edb7d0e4ae4804837b803.xls"),
                 ("elic", "https://elicense.kz/"), ("gosreestr", "https://www.gosreestr.kz/"), ("kase", "https://kase.kz/ru/issuers/"), ("atameken", "https://atameken.kz/")):
        _page(R, P, n, u)
    for q in ("kazakhstan companies", "kazakhstan", "kazakhstan bin", "stat.gov.kz", "kz companies", "казахстан"):
        try:
            c, e, b = P.lire("https://huggingface.co/api/datasets?limit=100&search=" + urllib.parse.quote(q)); print("[hf]", q, [d["id"] for d in json.loads(b)][:60])
        except Exception as x:
            print("[hf]", q, type(x).__name__, str(x)[:90])
    for q in ("stat.gov.kz", "kazakhstan companies", "kazakhstan bin iin", "goszakup", "egov.kz", "adata.kz", "юридических лиц казахстан"):
        try:
            c, e, b = P.lire("https://api.github.com/search/repositories?per_page=40&q=" + urllib.parse.quote(q)); print("[gh]", q, [(d["full_name"], d["size"], (d["license"] or {}).get("spdx_id"), d["pushed_at"][:7]) for d in json.loads(b).get("items", [])])
        except Exception as x:
            print("[gh]", q, type(x).__name__, str(x)[:90])
    for q in ("kazakhstan companies", "kazakhstan enterprises register", "kazakhstan firms"):
        try:
            c, e, b = P.lire("https://zenodo.org/api/records?size=20&type=dataset&q=" + urllib.parse.quote(q)); print("[zen]", q, [(d["id"], d["metadata"]["title"][:70], (d["metadata"].get("license") or {}).get("id")) for d in json.loads(b)["hits"]["hits"]])
        except Exception as x:
            print("[zen]", q, type(x).__name__, str(x)[:90])


def recolte(R):
    raise RuntimeError("aucune source retenue")

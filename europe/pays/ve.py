"""Venezuela : le registre du commerce (SAREN) n'a pas de consultation ouverte. Essai des listes officielles d'entreprises."""
import io, re, json, time, urllib.parse


def voir(R, P, u, liens=r"(?i)empres|contrat|provee|regist|listad|consult|autoriz|operador|\.pdf|\.xls|\.csv|\.ods|busc", n=45, muet=False, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 45), **k)
    except R.Refus as x:
        print(f"[ve] {u} : REFUS {x}", flush=True); return b""
    except Exception as x:
        print(f"[ve] {u} : {type(x).__name__} {str(x)[:110]}", flush=True); return b""
    t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[ve] {u} : {c} {e.get('Content-Type')} {len(b)} o ; {(ti.group(1).strip()[:90] if ti else '')} ; RIF {len(re.findall(r'[JG]-?[0-9]{8}-?[0-9]', t))}", flush=True)
    if not muet and c == 200:
        L = [q for q in dict.fromkeys(re.findall(r'''(?:href|action|src)=["']([^"'#]+)''', t)) if re.search(liens, q) and not re.search(r"\.(?:css|png|jpe?g|svg)|wp-includes|wp-content/(?:plugins|themes)", q)]
        if L:
            print("     liens", len(L), [q[:130] for q in L[:n]], flush=True)
        F = re.findall(r'''<(?:input|select)[^>]*name=["']([^"']+)''', t)
        F and print("     champs", F[:25], flush=True)
    return b


def pdft(b):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt", shell=True)
    return open("/tmp/g.txt", encoding="utf8", errors="replace").read()


def flux(t):   # données de la page (Next.js) remises bout à bout
    return "".join(json.loads('"' + q + '"') for q in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', t))


def objets(s, cle):
    """Listes JSON qui suivent la clé donnée."""
    d = json.JSONDecoder()
    for m in re.finditer(r'"%s":(?=\[)' % cle, s):
        try:
            yield m.start(), d.raw_decode(s, m.end())[0]
        except ValueError:
            pass


def forme(R, o, p="", n=0):
    if isinstance(o, dict):
        return "{" + ", ".join(f"{k}:{forme(R, v, k, n + 1)}" for k, v in list(o.items())[:30]) + "}"
    if isinstance(o, list):
        return f"[{len(o)}×{forme(R, o[0], p, n + 1) if o else ''}]"
    return R.masque(o)[:25] if isinstance(o, str) else type(o).__name__


def pdft(b):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt", shell=True)
    return open("/tmp/g.txt", encoding="utf8", errors="replace").read()


def sonde(R):
    P = R.Poli(); D = {}
    for p in ("boletines", "historico-boletines-sapi", "boletin-de-la-propiedad-intelectual", "concedidas", "otros-documentos-de-interes", "marcas"):
        t = voir(R, P, f"https://sapi.gob.ve/{p}/", muet=True).decode("utf-8", "replace")
        L = [q for q in dict.fromkeys(re.findall(r'''["'(=]((?:https?:)?[^"'()\s<>]{4,300}\.(?:pdf|zip|rar))\b''', t))]; D[p] = L
        print("   ", p, "fichiers", len(L), [q[-80:].replace("/", "|") for q in L[:25]], flush=True)
        print("      autres", [q[:110] for q in dict.fromkeys(re.findall(r'href="([^"#]+)', t)) if re.search(r"(?i)drive|mega|bolet|mediafire|webpi|download", q)][:30], flush=True)
    j = json.loads(voir(R, P, "https://sapi.gob.ve/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url", muet=True) or b"[]"); print("   medias", [x["source_url"][-60:] for x in j], flush=True)
    t = voir(R, P, "https://webpi.sapi.gob.ve/", liens=".").decode("latin-1"); print("   ", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", t)))[:900], flush=True)
    U = []
    for p, L in D.items():
        for q in L:
            if re.search(r"(?i)bolet|tomo|conced", q):
                U.append(urllib.parse.urljoin("https://sapi.gob.ve/", q))
    U = list(dict.fromkeys(U)); print("   bulletins", len(U), flush=True)
    for u in U[:2] + U[len(U) // 2:len(U) // 2 + 1] + U[-1:]:
        u = urllib.parse.quote(u, safe=":/%?=&"); b = voir(R, P, u, muet=True, timeout=300)
        if b[:4] != b"%PDF":
            continue
        t = pdft(b); print("      ", u[-60:], "pages", t.count("\f"), "car.", len(t), {k: len(re.findall(k, t)) for k in (r"C\. ?A\.", "VENEZUELA", "(?i)domicilio", "(?i)titular", "(?i)solicitante", "(?i)solicitada por", r"\(73\)", r"\(71\)", r"\(730\)")}, flush=True)
        l = [re.sub(r" +", " ", R.masque(re.sub(r"\s{2,}", " | ", x)))[:60] for x in t.splitlines() if x.strip()]; m = len(l) // 2; print("       ", l[m:m + 30], flush=True)
        c = R.pd.Series(re.findall(r"(?m)^\s*([A-ZÁÉÍÓÚÑ(][\w() .ÁÉÍÓÚÑáéíóúñ]{2,28}:)", t)).value_counts().head(25); print("        étiquettes", {k: int(v) for k, v in c.items() if v > 20}, flush=True)
    b = P.lire("https://conatel.gob.ve/wp-json/wp/v2/media?per_page=100&search=CONATEL&mime_type=application/pdf&_fields=source_url")[2]
    print("   conatel", [x["source_url"].split("uploads/")[1].replace("/", "|")[:110] for x in json.loads(b)], flush=True)


def recolte(R):
    raise RuntimeError("ve : pas de source")

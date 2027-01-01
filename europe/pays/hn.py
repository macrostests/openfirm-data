"""Honduras : essais de sources officielles (fisc, achats publics, licences, portail de transparence)."""
import html as H, io, json, re, subprocess, urllib.parse



def forme(j, p=""):   # chemins et types d'un JSON, sans valeur
    o = {}
    def v(x, c):
        if isinstance(x, dict):
            for k, y in x.items():
                v(y, c + "." + k)
        elif isinstance(x, list):
            for y in x[:5]:
                v(y, c + "[]")
        else:
            o[c] = o.get(c, 0) + 1
    v(j, p); return o


def vue(u, b):
    t = b.decode("utf-8", "replace"); x = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|noscript|svg)[ >].*?</\1>", "", t))))
    print("VUE", u, len(b), x[:900]); print("   FORM", re.findall(r"(?is)<form[^>]*>", t)[:4], [q[:170] for q in re.findall(r"(?is)<(?:input|select|textarea)[^>]*>", t)][:25]); print("   SRC", re.findall(r'(?i)src=["\']([^"\']+\.js[^"\']*)', t)[:15], "captcha" in t.lower())
    print("   JS", re.findall(r"""(?i)["'`](?:https?:)?/?[\w./-]*(?:api|consulta|buscar|search|\.php|\.jsp|\.do)[\w./?=&-]*["'`]""", t)[:30])


def sonde(R):
    import collections
    P = R.Poli()
    for u in ("https://sure.sinap.hn/imagenes/consInscripcionPub.jsp", "https://registromercantil.ccichonduras.org/app/consulta-registro-mercantil/", "https://registromercantil.ccichonduras.org/app/consulta-registro-mercantil/calculadora.html", "https://registromercantil.ccichonduras.org/", "https://registrospublicos.cnbs.gob.hn/IntermediariosSegurosFianzas", "https://registrospublicos.cnbs.gob.hn/Reaseguros", "https://registrospublicos.cnbs.gob.hn/Valuadores"):
        try:
            c, e, b = P.lire(u, timeout=60); print(c); vue(u, b)
        except Exception as x:
            print("VUE", u, type(x).__name__, str(x)[:130])
    try:
        c, e, b = P.lire("https://www.sefin.gob.hn/exoneraciones/", timeout=90); t = b.decode("utf-8", "replace")
        print("EXO", re.findall(r'(?is)<input[^>]*(?:wdt|wpdatatable)[^>]*>', t)[:12]); print("EXO2", [H.unescape(q)[:2500] for q in re.findall(r"(?is)<input[^>]*_desc[^>]*value=[\"'](.*?)[\"'] ?/?>", t)][:2]); print("EXO3", re.findall(r"(?is)<table[^>]*>", t)[:3])
    except Exception as x:
        print("EXO", type(x).__name__, str(x)[:130])
    try:
        c, e, b = P.lire("https://www.sefin.gob.hn/exoneraciones-y-franquicias-pameh/", timeout=90); t = b.decode("utf-8", "replace")
        for k, q in enumerate(re.findall(r"(?is)<table.*?</table>", t)):
            L = [[re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", z))).strip()[:90] for z in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", q)]
            print("PAMEH", k, q[:200], len(L)); [print("    ", l) for l in L[:3] + L[3::max(1, len(L) // 6)]]
        A = re.findall(r'(?is)<a[^>]*href="([^"]+)"[^>]*>(.*?)</a>', t); print("PAMEH liens", collections.Counter(re.sub(r"[^/]*$", "", a)[:90] for a, k in A).most_common(12)); print([(a[-90:], re.sub(r"<[^>]+>|\s+", " ", k).strip()[:80]) for a, k in A[60::130]])
    except Exception as x:
        print("PAMEH", type(x).__name__, str(x)[:130])
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    def doc(u):
        c, e, b = P.lire(u, timeout=90); t = ""
        if b[:4] == b"%PDF":
            open("/tmp/d.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/d.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
        print("DOC", u[-90:], c, e.get("Content-Type"), len(b), b[:4], "car", len(t), "pages", t.count("\f"), "\n" + t[:1500])
    for p, motif in (("https://consucoop.hn/detalle-de-cooperativas-de-ahorro-y-credito-supervisadas/", r"/download/13045"), ("https://consucoop.hn/documentos-de-interes/", r"/download/"), ("https://arsateca.arsa.hn/listados-de-certificados-de-bpm-de-medicamentos-y-cosmeticos-vigentes/", r"\.(?:pdf|xlsx?)|drive\.google|/download"), ("https://www.conatel.gob.hn/avisos?tipo=operadores", r"storage|\.pdf|/avisos/|uploads")):
        try:
            c, e, b = P.lire(p, timeout=60); t = b.decode("utf-8", "replace"); A = [H.unescape(a) for a in dict.fromkeys(re.findall(r'(?:href|src|data)=["\']([^"\'#]+)', t)) if re.search(motif, a)]; print("PAGE", p, len(A), A[:12]); doc(urllib.parse.urljoin(p, A[0]))
        except Exception as x:
            print("PAGE", p, type(x).__name__, str(x)[:130])

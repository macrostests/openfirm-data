"""Uruguay : sources ouvertes d'entreprises (RUT, dénomination)."""
import json, re, html, urllib.parse


def sonde(R):
    P = R.Poli()
    txt = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))).strip()
    def voir(u, n=900, liens=r"(?i)\.(?:csv|xlsx?|zip|ods|txt|json|pdf)|consulta|emisor|avisos"):
        try:
            c, e, b = P.lire(u, timeout=60, maxi=3000000)
        except Exception as x:
            print("!!", u, type(x).__name__, str(x)[:160]); return ""
        t = b.decode("utf-8", "replace")
        print("==", c, len(b), e.get("Content-Type"), u)
        if "html" in (e.get("Content-Type") or ""):
            print("   ", txt(t)[:n]); print("   L", [l for l in dict.fromkeys(re.findall(r'href="([^"]+)"', t)) if re.search(liens, l)][:40])
        else:
            print("   ", t[:n])
        return t
    B = "https://catalogodatos.gub.uy"
    b = P.lire(B + "/robots.txt")[2].decode("utf-8", "replace"); print(b[:1500])
    vus = {}
    for q in ("empresas", "RUT", "razon social", "proveedores", "RUPE", "adjudicaciones", "contribuyentes", "sociedades", "operadores turisticos", "establecimientos", "habilitaciones", "importadores", "exportadores", "industrias", "transporte", "farmacias", "cooperativas", "licencias", "impositiva", "certificado pyme", "asociaciones civiles", "comercios", "prestadores"):
        for pg in (1, 2, 3):
            u = B + "/dataset?" + urllib.parse.urlencode({"q": q, "page": pg})
            try:
                t = P.lire(u, timeout=60)[2].decode("utf-8", "replace")
            except Exception as x:
                print("!!", q, type(x).__name__, str(x)[:150]); break
            k = re.findall(r'(?s)<h\d class="[^"]*heading[^"]*">.*?<a href="(/[^"]*dataset/[^"]+)"[^>]*>(.*?)</a>', t) or re.findall(r'<a href="(/dataset/[^"/]+)"[^>]*>([^<]+)</a>', t)
            if pg == 1: print("##", q, len(t), re.findall(r"(?i)[\d.]+ (?:conjuntos? de datos|datasets?)[^<]{0,30}", t)[:1])
            for a, n in k:
                if a not in vus: vus[a] = 1; print("-", a[:80], "|", txt(n)[:90])
            if len(k) < 15: break
        if B[8:] in P.morts: break
    Q = R.Poli(pause=10.5)   # robots.txt : Crawl-Delay 10
    for a in ("2026/12/15/avisos.pdf", "2026/12/15/indice.pdf", "2012/05/23/avisos.pdf"):
        u = "https://www.impo.com.uy/diariooficial/" + a
        try:
            c, e, b = Q.lire(u, timeout=90)
        except Exception as x:
            print("!!", a, type(x).__name__, str(x)[:150]); continue
        print("==", c, len(b), e.get("Content-Type"), a)
        if b[:4] == b"%PDF":
            import subprocess; open("/tmp/a.pdf", "wb").write(b)
            try:
                import fitz; d = fitz.open("/tmp/a.pdf"); t = "\n".join(p.get_text() for p in d); print("fitz", len(d))
            except ImportError:
                try: t = subprocess.run(["pdftotext", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
                except FileNotFoundError: t = ""; print("pas de lecteur pdf")
            print(len(t)); L = [l.strip() for l in t.splitlines()]
            print([l for l in L if re.fullmatch(r"[A-ZÁÉÍÓÚÑ ,.Y]{8,60}", l)][:60])
            for m in list(re.finditer(r"(?i)sociedades de responsabilidad|estatutos|disoluci|S\.?A\.?S\b", t))[:12]: print("   ~", re.sub(r"\s+", " ", t[max(0, m.start() - 60):m.start() + 130]))

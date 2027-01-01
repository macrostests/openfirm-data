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
    import subprocess, sys, io, csv, zipfile
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    P = R.Poli(pause=10.5)   # robots.txt des deux sites : Crawl-Delay 10
    B = "https://catalogodatos.gub.uy"
    for a in ("2026/12/15/avisos.pdf", "2012/05/23/avisos.pdf", "2003/05/22/avisosdeldia.pdf"):
        u = "https://www.impo.com.uy/diariooficial/" + a
        try:
            c, e, b = P.lire(u, timeout=90)
        except Exception as x:
            print("!!", a, type(x).__name__, str(x)[:150]); continue
        print("==", c, len(b), e.get("Content-Type"), a)
        if b[:4] == b"%PDF":
            d = pymupdf.open(stream=b, filetype="pdf"); t = "\n".join(p.get_text() for p in d)
            print("pages", len(d), "texte", len(t)); L = [l.strip() for l in t.splitlines()]
            print([l for l in L if re.fullmatch(r"[A-ZÁÉÍÓÚÑ ,.Y()]{8,70}", l) and not re.search("JUZGADO|LETRADO", l)][:70])
            for m in list(re.finditer(r"SOCIEDADES DE|Sociedades de Resp|DISOLUCI|Disoluci[oó]n|ESTATUTOS|S\.?A\.?S\.?\b|S\.R\.L", t))[:25]: print("   ~", re.sub(r"\s+", " ", t[max(0, m.start() - 90):m.start() + 200]))
    for n in ("arce-registro-unico-de-proveedores-del-estado-rupe-2026", "arce-registro-unico-de-proveedores-del-estado-rupe-2024", "acce-registro-unico-de-proveedores-del-estado-rupe-2020", "acce-rupe-2018", "arce-datos-historicos-de-compras", "intendencia-montevideo-empresas-alimentarias", "intendencia-montevideo-habilitacion-registro-de-locales-y-empresas-alim", "defensa-del-consumidor-sanciones-a-empresas", "ministerio-de-turismo-registro-de-operadores-turisticos-para-inmobiliar", "inau-entidades", "agesic-creacion-de-empresas-a-traves-de-empresa-en-el-dia"):
        try:
            t = P.lire(B + "/dataset/" + n, timeout=60)[2].decode("utf-8", "replace")
        except Exception as x:
            print("!!", n, str(x)[:150]); continue
        F = list(dict.fromkeys(re.findall(r'href="([^"]+/download/[^"]+)"', t))); print("##", n, len(F), [x.split("/")[-1] for x in F][:45], txt(" ".join(re.findall(r"(?i)licen[cs]ia[^<]{4,120}", t)))[:200])
        print("   ressources sans fichier", len(set(re.findall(r'href="(/dataset/[^"]+/resource/[^"]+)"', t))))
        G = [x for x in F if x.lower().endswith((".csv", ".zip"))]
        for x in (G[:1] if "historicos" not in n else G[:1] + G[-1:]):
            try:
                c, e, b = P.lire(urllib.parse.urljoin(B, x), timeout=90, maxi=300000)
                print("   >", c, e.get("Content-Length"), e.get("Content-Type"), x.split("/")[-1]); print("\n".join(b.decode("latin-1").splitlines()[:3])[:1200] if b[:2] != b"PK" else "zip")
            except Exception as y:
                print("!!", str(y)[:150])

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
    import collections, io, zipfile, random
    B = "https://catalogodatos.gub.uy"; FIN = re.compile(r"(\d{1,2})\)\s*(?:\$\s*[\d.,]+|\([^)]{2,30}\))\s+(\d+)/p\s+(\d+)\s+[A-Z][a-z]{2}\s*\d+\s*-\s*[A-Z][a-z]{2}\s*\d+")
    from concurrent.futures import ThreadPoolExecutor
    def impo():
        o = []
        for a in ("2001/06/12/avisosdeldia", "2003/05/22/avisos", "2006/03/14/avisosdeldia", "2009/04/14/avisosdeldia", "2012/05/23/avisosdeldia", "2016/06/02/avisos", "2022/03/04/avisos", "2026/12/15/avisosdeldia", "1999/06/15/avisosdeldia", "2002/01/01/avisosdeldia"):
            try:
                c, e, b = P.lire("https://www.impo.com.uy/diariooficial/" + a + ".pdf", timeout=90)
            except Exception as x:
                o.append(f"!! {a} {type(x).__name__} {str(x)[:150]}"); continue
            o.append(f"== {c} {len(b)} {a}")
            if b[:4] != b"%PDF": o.append("   " + txt(b.decode("latin-1"))[:200]); continue
            d = __import__("pymupdf").open(stream=b, filetype="pdf"); t = "\n".join(p.get_text() for p in d); p0 = 0; C = collections.defaultdict(list)
            for m in FIN.finditer(t):
                C[m.group(1)].append(t[p0:m.start()].strip()); p0 = m.end()
            o.append(f"   pages {len(d)} texte {len(t)} ; avis par rubrique { {k: len(v) for k, v in sorted(C.items())} }")
            for k in ("03", "3", "06", "6", "22", "28", "26", "23"):
                for v in C.get(k, [])[:4 if k in ("22", "28") else 2]: o.append(f"   [{k}] " + repr(v[:260]))
        return o
    def cat():
        o = []
        t = P.lire(B + "/dataset/arce-datos-historicos-de-compras", timeout=60)[2].decode("utf-8", "replace"); o.append(txt(t)[700:2200])
        F = {x.split("/")[-1]: x for x in re.findall(r'href="([^"]+/download/[^"]+)"', t)}
        for n in ("ocds-2002.zip", "ocds-2014.zip"):
            b = P.lire(urllib.parse.urljoin(B, F[n]), timeout=300)[2]; z = zipfile.ZipFile(io.BytesIO(b)); N = z.namelist(); o.append(f"{n} {len(b)} {N[:5]} {len(N)}")
            C = collections.Counter(); S = {}; n1 = 0
            for m in N:
                if not m.endswith(".json"): continue
                j = json.loads(z.read(m)); L = j.get("releases") or [r.get("compiledRelease") or r for r in j.get("records", [])] if isinstance(j, dict) else j
                if n1 == 0: o.append("clés " + str(list(j)[:12] if isinstance(j, dict) else type(j)) + str(list(L[0])) + json.dumps(L[0], ensure_ascii=False)[:1500])
                n1 += len(L)
                for r in L:
                    for p in r.get("parties") or []:
                        C[str(p.get("roles"))] += 1
                        if "supplier" in str(p.get("roles")): S[p.get("id")] = p
                    for a in r.get("awards") or []:
                        for p in a.get("suppliers") or []: S.setdefault(p.get("id"), p)
            o.append(f"{n1} publications ; rôles {C.most_common(8)} ; fournisseurs {len(S)} ; ids {collections.Counter(R.masque(k) for k in S).most_common(8)}"); o += [json.dumps(p, ensure_ascii=False)[:400] for p in list(S.values())[:5]]
        for n in ("ministerio-de-turismo-registro-de-operadores-turisticos-para-inmobiliar", "ursec-titularidad_de_servicios_de_difusion_de_contenido_audiovisual", "agesic-creacion-de-empresas-a-traves-de-empresa-en-el-dia"):
            t = P.lire(B + "/dataset/" + n, timeout=60)[2].decode("utf-8", "replace"); L = list(dict.fromkeys(re.findall(r'href="([^"]*(?:/resource/|download|\.csv)[^"]*)"', t))); o.append(f"## {n} {len(t)} {L[:4]}{L[-3:]} " + txt(t)[600:1200])
        return o
    def divers():
        o = []
        for u in ("https://consulta-dei.miem.gub.uy/", "https://www.gub.uy/ministerio-economia-finanzas/sociedadesanonimas", "https://www.gub.uy/unidad-reguladora-control-datos-personales/", "https://portal.dgr.gub.uy/", "https://www.dgr.gub.uy/", "https://www.inacoop.org.uy/", "https://servicios.dgi.gub.uy/serviciosenlinea", "https://www.gub.uy/ministerio-educacion-cultura/datos-y-estadisticas/datos", "https://www.gub.uy/ministerio-turismo/datos-y-estadisticas/datos", "https://www.impo.com.uy/condiciones-de-uso/", "https://www.bvm.com.uy/"):
            try:
                c, e, b = P.lire(u, timeout=45, maxi=900000); t = b.decode("utf-8", "replace"); z = txt(t); o.append(f"== {c} {len(b)} {u} | {z[-900:-300] if 'gub.uy/m' in u else z[:500]} | " + str([x for x in dict.fromkeys(re.findall(r'href="([^"]+)"', t)) if re.search(r"(?i)listad|nomina|registro|\.xls|\.csv|condicion|terminos|datos-y-estadisticas/datos/|consulta", x)][:25]))
            except Exception as x: o.append(f"!! {u} {type(x).__name__} {str(x)[:120]}")
        return o
    def sur(f):
        try: return f()
        except Exception as x:
            import traceback; return [traceback.format_exc()[-900:]]
    import subprocess, sys; subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    P = R.Poli(pause=10.5)
    with ThreadPoolExecutor(3) as ex:
        for r in ex.map(sur, (impo, cat, divers)): print("\n".join(r)); print("-----")

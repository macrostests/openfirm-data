"""Salvador : essais des sources officielles."""
import html as H, io, json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    T = "https://transparencia.gob.sv"
    def page(u, n=0, motif=None, data=None, h=None, brut=0):
        try:
            c, e, b = P.lire(u, timeout=60, data=data, entetes=h)
        except R.Refus as x:
            print("REFUS", u[:120], x); return ""
        except Exception as x:
            print("ERR", u[:120], type(x).__name__, str(x)[:120]); return ""
        t = b.decode("utf8", "replace")
        ti = re.search(r"<title[^>]*>(.*?)</title>", t, re.S)
        print("==", c, len(b), str(e.get("Content-Type"))[:50], u[:150], "|", H.unescape(ti.group(1)).strip()[:80] if ti else "")
        vus = set()
        for a, x in re.findall(r'<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t, re.S):
            x = H.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()
            if n and a not in vus and (motif is None or re.search(motif, a + " " + x, re.I)):
                vus.add(a); print("   ", a[:200], "|", x[:100])
                if len(vus) >= n: break
        if brut:
            print("   TXT", re.sub(r"\s+", " ", H.unescape(re.sub(r"<(script|style).*?</\1>|<[^>]+>", " ", t, flags=re.S)))[:brut])
        return t
    page("https://onec.bcr.gob.sv/directorio-de-unidades-economicas-2011-2012/", 80, r"uploads|directorio|xls|pdf|zip|drive|econom", brut=1500)
    page("https://onec.bcr.gob.sv/", 200, r"^(?!.*(facebook|twitter))")
    page("https://www.srs.gob.sv/?p=1829", 120, brut=1500)
    page("https://ssf.gob.sv/servicios/inf-publico/", 120, r"ssf", brut=800)
    page("https://transparencia.mh.gob.sv/es/Temas/Ley_de_Acceso_a_la_Informacion_Publica/Marco_Presupuestario/Registro_de_ofertantes_y_contratistas.html", 60, r"download|xls|pdf", brut=1500)
    t = page("https://www.comprasal.gob.sv/", 60)
    print("   SCR", re.findall(r'<script[^>]+src="([^"]+)"', t))
    print("   URL", sorted(set(re.findall(r'https?://[\w./-]+', t)))[:60])
    t = page("https://dinac.gob.sv/", 60); print(t[:1300])
    t = page(T + "/documentos/39-45", 0)
    for s in re.findall(r"<script(?![^>]+src)[^>]*>(.*?)</script>", t, re.S):
        if re.search(r"fetch|ajax|file_url", s): print("   JS", re.sub(r"\s+", " ", s)[:7000])
    t = page(T + "/", 0)
    for s in re.findall(r"<script(?![^>]+src)[^>]*>(.*?)</script>", t, re.S):
        if re.search(r"fetch|ajax|categoria", s): print("   JS0", re.sub(r"\s+", " ", s)[:5000])

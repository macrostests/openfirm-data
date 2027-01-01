"""Cap-Vert : Boletim Oficial (INCV, boe.incv.cv) : avis de constitution des sociétés."""
import re, html


def txt(b):
    b = re.sub(r"(?is)<(script|style).*?</\1>", " ", b); return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b))).strip()


def sonde(R):
    import socket, ssl
    for h in ("boe.incv.cv", "kiosk.incv.cv", "incv.cv", "portondinosilha.cv", "portondinosilhas.gov.cv", "ine.cv", "www.arap.cv", "www.ecompras.cv", "dados.gov.cv", "www.igci.cv", "gue.gov.st", "www.cossil.st", "www.cfe.gw", "armp.gw", "www.mf.gov.cv", "www.governo.cv"):
        try:
            a = sorted({x[4][0] for x in socket.getaddrinfo(h, 443)})
        except Exception as e:
            print(h, "DNS", e); continue
        try:
            with socket.create_connection((a[0], 443), 15) as c:
                with ssl.create_default_context().wrap_socket(c, server_hostname=h) as t:
                    print(h, a, "TLS ok", t.version())
        except Exception as e:
            print(h, a, type(e).__name__, str(e)[:200])

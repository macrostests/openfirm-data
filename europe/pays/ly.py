"""Libye : essais."""
import json, re, io, urllib.parse


def sonde(R):
    P = R.Poli()
    def t(u, n=1500, **k):
        try:
            c, e, b = P.lire(u, timeout=60, **k); s = b.decode("utf8", "replace")
            x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s))
            print("##", u, c, e.get("content-type"), len(b), "|", x[:n]); return s, e
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:200]); return "", {}
    def liens(u, s):
        L = sorted({urllib.parse.urljoin(u, h) for h in re.findall(r"""(?:href|src|action)=["']([^"'#]+)""", s) if not re.search(r"\.(css|png|jpg|svg|woff2?|ico|webp)", h)})
        print("   liens", len(L)); [print("   ", urllib.parse.unquote(h)[:160]) for h in L[:90]]
    for u in ("https://www.eidc.gov.ly/", "https://es.eidc.gov.ly/", "https://fc.eidc.gov.ly/", "https://ejraat.gov.ly/", "https://tcci.ly/", "https://cr.gov.ly/", "https://economy.gov.ly/", "https://tax.gov.ly/", "https://noc.ly/", "https://fda.gov.ly/", "https://fdcc.gov.ly/", "https://www.lsm.ly/", "https://lsm.gov.ly/", "https://pib.gov.ly/", "https://investinlibya.ly/", "https://mchamber.ly/", "https://bcci.ly/", "https://guccl.ly/", "https://etimad.gov.ly/", "https://ppa.gov.ly/"):
        s, e = t(u, 500)
        if s: liens(u, s)
    for base in ("https://cbl.gov.ly/wp-json/wp/v2/media", "https://cbl.gov.ly/en/wp-json/wp/v2/media"):
        s, e = t(base + "?per_page=100&mime_type=application/pdf&_fields=id,date,title,source_url", 200)
        print("total", e.get("x-wp-total"), e.get("x-wp-totalpages"))
        try: [print(q["date"][:10], urllib.parse.unquote(q["source_url"])[-130:]) for q in json.loads(s)]
        except Exception as x: print(x)
    try:
        c, e, b = P.lire("https://cbl.gov.ly/micifaf/2021/11/28Oct-3Nov2021.pdf"); print(c, len(b))
        open("/tmp/a.pdf", "wb").write(b)
        import subprocess; print(subprocess.run("pdfinfo /tmp/a.pdf; pdftotext -layout -l 1 /tmp/a.pdf - | head -40; pip list 2>/dev/null | grep -i pdf", shell=True, capture_output=True, text=True).stdout)
    except Exception as x: print(x)

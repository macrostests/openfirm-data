"""Libye : essais."""
import json, re, io, subprocess, urllib.parse


def sonde(R):
    P = R.Poli()
    def t(u, n=800):
        try:
            c, e, b = P.lire(u, timeout=60); s = b.decode("utf8", "replace").replace("\0", "")
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:200]); return ""
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s))
        print("##", u, c, e.get("content-type"), len(b), "|", x[:n]); print("   ", [urllib.parse.unquote(h)[:120] for h in re.findall(r"""(?:href|src|action)=["']([^"'#]+)""", s)][:60]); print("   form", re.findall(r"<(?:form|input|select)[^>]*>", s)[:20])
        return s
    for u in ("https://cr.eidc.gov.ly/", "https://cl.eidc.gov.ly/", "https://in.eidc.gov.ly/", "https://insurance.eidc.gov.ly/", "https://ca.eidc.gov.ly/regulations", "https://cca.gov.ly/ar/trademarks", "https://pts.eidc.gov.ly/", "https://e-trade.ltnet.gov.ly/", "https://ltnet.gov.ly/"): t(u)

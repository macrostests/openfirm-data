"""Tadjikistan : registre d'État unique des personnes morales (comité fiscal), marchés publics, licences."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def sonde(R):
    P = R.Poli()
    for u in ("https://registry.andoz.tj/legal.aspx?lang=ru", "https://registry.andoz.tj/", "http://registry.andoz.tj/legal.aspx?lang=ru", "https://eprocurement.gov.tj/en/register/supplierreg", "https://eprocurement.gov.tj/en/register/contract", "https://ijozat.tj/", "https://nbt.tj/en/base", "https://tpp.tj/en-US/Competition",
              "https://tajtrade.tj/", "https://stat.ww.tj/", "https://www.stat.tj/", "https://tajinvest.tj/", "https://andoz.tj/"):
        try:
            c, e, b = P.lire(u, timeout=60); x = b.decode("utf-8", "replace")
            print(f"== {u} : {c} {len(b)} {e.get('Content-Type')} ; {txt(x)[:1500]}")
            if "registry" in u or "register" in u:
                print("  champs", [(n, len(v)) for n, v in re.findall(r'<input[^>]*name="([^"]+)"[^>]*value="([^"]*)"', x)][:40]); print("  script", re.findall(r"(?s)(?:ASPx\.createControl|new ASPxClient|aspxCreate|dxo\.)[^\n]{0,400}", x)[:12])
            print("  liens", sorted({h for h in re.findall(r'href="([^"#]+)"', x) if not re.search(r"\.(css|js|png|ico|svg)", h)})[:70])
        except Exception as z:
            print(f"== {u} : {type(z).__name__} {str(z)[:200]}")

"""Andorre : Butlletí Oficial del Principat d'Andorra."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', t)[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def sonde(R):
    P = R.Poli()
    c, e, b = P.lire("https://www.bopa.ad/static/js/main.9edcf698.js"); j = re.sub(r"code=[\w\-=]{20,}", "code=(clé du site)", b.decode("utf-8", "replace"))
    print(j[829900:831600])
    c, e, b = P.lire("https://bopaazurefunctions.azurewebsites.net/api/GetNewPaginatedNewsletter", data=json.dumps({"sizePage": 25, "datesList": [], "skipToken": None, "anys": [], "numButlleti": None}).encode(), entetes={"Content-Type": "application/json"})
    print(c, len(b), b[:1500])

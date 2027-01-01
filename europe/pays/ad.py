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
    print(sorted(set(re.findall(r'api/[A-Z][^"\'`]{2,160}', j))))
    for m in re.finditer(r"documents\.bopa\.ad|GetDocumentByFileName|sumaris/|\.xml\b|GetMonthButlletins|GetDocumentsByBOPA", j):
        print("..", m.start(), j[max(0, m.start() - 250):m.start() + 450].replace("\n", " "))
    for m in list(re.finditer(r"(?i)av[ií]s legal|reutilitz|condicions d.?[úu]s|dades obertes|web ?scrap|propietat intel", j))[:20]:
        print("CGU", m.start(), j[max(0, m.start() - 200):m.start() + 900].replace("\n", " "))

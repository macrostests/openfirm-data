"""Comores : recherche de listes officielles d'entreprises."""
import importlib.util, os


def voisin(n):
    s = importlib.util.spec_from_file_location("pays_" + n, os.path.join(os.path.dirname(os.path.abspath(__file__)), n + ".py")); o = importlib.util.module_from_spec(s); s.loader.exec_module(o); return o


def sonde(R):
    import re
    D = voisin("dj"); P = R.Poli(); A = "https://uccia.km/fr/services-aux-entreprises/services-annuaire-des-entreprises"
    r = R.robots(A); print("delai", r.delai); c, e, b = P.lire("https://uccia.km/robots.txt"); print("robots", c, b[:600])
    c, e, b = P.lire(A); t = b.decode("utf-8", "replace"); i = t.find("/fr/directory/"); print(len(t), t.count("/fr/directory/"))
    f = t.rfind("<form", 0, i); print(t[f:f + 3500]); print("-----CARTE"); print(t[i - 3500:i + 700]); j = t.rfind("/fr/directory/"); print("-----FIN"); print(t[j:j + 7000])
    print([x for x in re.findall(r"""href=["']([^"'#]+)""", t) if re.search(r"(?i)page=|mention|condition|legal|confiden|cgu", x)][:30])
    u = "https://uccia.km" + re.findall(r"/fr/directory/[\w-]+", t)[0]; c, e, b = P.lire(u); z = b.decode("utf-8", "replace"); m = z.find("<main"); print("-----FICHE", c, len(z)); print(z[m:m + 9000] if m > 0 else z[-9000:])
    for q in ("?page=2",):
        c, e, b = P.lire(A + q); w = b.decode("utf-8", "replace"); F = lambda s: re.findall(r"/fr/directory/[\w-]+", s); print(q, c, len(w), len(F(w)), "communs", len(set(F(w)) & set(F(t))))
    try:
        c, e, b = P.lire("https://banque-centrale.dj/les-etablissements-agrees/"); x = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", b.decode("utf-8", "replace")); x = re.sub(r"<[^>]+>", "|", x); x = re.sub(r"[\s|]*\|[\s|]*", " | ", x); print("BCD", x[x.find("agréés"):][:5000])
    except Exception as z:
        print(type(z).__name__, z)

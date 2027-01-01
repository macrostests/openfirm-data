"""Comores : recherche de listes officielles d'entreprises."""
import importlib.util, os


def voisin(n):
    s = importlib.util.spec_from_file_location("pays_" + n, os.path.join(os.path.dirname(os.path.abspath(__file__)), n + ".py")); o = importlib.util.module_from_spec(s); s.loader.exec_module(o); return o


def sonde(R):
    import re, urllib.parse
    D = voisin("dj"); P = R.Poli()
    D.page(R, P, "https://uccia.km/fr/services-aux-entreprises/services-annuaire-des-entreprises", 3000, True)
    t = D.page(R, P, "https://banque-comores.km/", 50); L = sorted({urllib.parse.urljoin("https://banque-comores.km/", x) for x in re.findall(r"""href=["']([^"'#]+)""", t)}); print([x for x in L if "article/show" not in x])
    for u in [x for x in L if re.search(r"(?i)credit|financier|intermed", x)][:4]:
        D.page(R, P, u, 2500)
    for u in ["https://finances.gouv.km/wp-content/uploads/2026/12/Liste-des-marches-et-beneficiaires-effectifs-2025-2026.pdf", "https://finances.gouv.km/wp-content/uploads/2025/11/MARCHES_BENEFICIAIRES-EFFECTIFS.pdf"]:
        c, e, b = P.lire(u); y = D.pdf(b); L = y.splitlines(); print("==", u, c, len(b), "lignes", len(L)); print("\n".join(l[:190] for l in (L[45:] if "2026" in u.split("/")[-1] else L)[:190]))

"""Comores : recherche de listes officielles d'entreprises."""
import importlib.util, os


def voisin(n):
    s = importlib.util.spec_from_file_location("pays_" + n, os.path.join(os.path.dirname(os.path.abspath(__file__)), n + ".py")); o = importlib.util.module_from_spec(s); s.loader.exec_module(o); return o


def sonde(R):
    D = voisin("dj"); P = R.Poli()
    D.page(R, P, "https://uccia.km/fr/", 1500, True); D.page(R, P, "https://uccia.km/fr/articles/", 1500)
    for u in ["https://uccia.km/sitemap.xml", "https://uccia.km/fr/annuaire", "https://uccia.km/fr/annuaire-des-entreprises", "https://banque-comores.km/", "https://douane.gov.km/douane-comorienne/", "https://finances.gouv.km/", "https://anrtic.km/"]:
        D.page(R, P, u, 1200, "sitemap" in u or "banque" in u or "douane" in u)

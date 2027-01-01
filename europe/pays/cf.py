"""République centrafricaine : noms commerciaux publiés par l'OAPI (bulletin officiel), cadastre minier (ITIE), base d'avant."""
import os, re, importlib.util


def _td():   # fonctions communes avec le Tchad
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    v("https://www.finances.gouv.cf/marches-publics/avis-attributions", 2000, 80, r"attrib|sites/default|page=")
    v("https://www.finances.gouv.cf/marches-publics/plans-de-passation-des-marches", 500, 40, r"sites/default|page=")
    v("https://icasees.org/statistiques-des-entreprises", 1500, 60, r"entrepr|repert|pdf|download|xls")
    v("https://icasees.org/stat-economiques", 1000, 60, r"entrepr|repert|pdf|download|xls")

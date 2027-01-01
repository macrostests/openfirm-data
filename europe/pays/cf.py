"""République centrafricaine : noms commerciaux publiés par l'OAPI (bulletin officiel), cadastre minier (ITIE), base d'avant."""
import os, re, importlib.util


def _td():   # fonctions communes avec le Tchad
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    b = v("https://api.eiti.org/sites/default/files/2024-03/Raport%20ITIE%20RCA%202021_Annexes%201.pdf", 3000)
    if b:
        t = R._pdf_texte(b); i = len(t) // 2; print("MILIEU", t[i:i + 3000])
    v("https://eiti.org/terms-use", 1500, 10); v("https://eiti.org/countries/central-african-republic", 300, 60, r"\.pdf|\.xls|open-data"); v("https://eiti.org/countries/chad", 300, 60, r"\.pdf|\.xls|open-data")
    for u in ("https://gufe.cf/", "https://www.gufe.cf/", "https://icasees.cf/", "https://www.icasees.org/", "https://armp.cf/", "https://www.armp-rca.org/", "https://www.itie-rca.org/", "https://itierca.cf/", "https://ccima.cf/", "https://portals.landfolio.com/CAR/", "https://dgid.cf/", "https://dgmp.cf/"):
        v(u, 250, 40)
    v("https://www.finances.gouv.cf/", 200, 80, r"march|liste|entrep|contrib|impot|sites/default"); v("https://finances.gouv.cf/search/node?keys=liste+entreprises", 800, 40, "sites/default|node|liste")

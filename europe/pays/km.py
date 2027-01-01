"""Comores : recherche de listes officielles d'entreprises."""
import importlib.util, os


def voisin(n):
    s = importlib.util.spec_from_file_location("pays_" + n, os.path.join(os.path.dirname(os.path.abspath(__file__)), n + ".py")); o = importlib.util.module_from_spec(s); s.loader.exec_module(o); return o


def sonde(R):
    D = voisin("dj"); P = R.Poli()
    for s in ["https://www.anpi-comores.org/", "https://anpi-comores.km/", "https://investcomoros.com/", "https://www.inseed.km/", "https://inseed.km/", "https://uccia.km/", "https://www.uccia.km/", "https://www.uccia.com.km/", "https://banque-comores.km/", "https://finances.gouv.km/", "https://douane.gov.km/", "https://ftp.douane.gov.km/", "https://impots.gov.km/", "https://agid.gov.km/", "https://armp.km/", "https://economie.gouv.km/", "https://justice.gouv.km/", "https://anrtic.km/", "https://modec.km/", "https://opendata.km/"]:
        D.explore(R, P, s, D.MOTS)

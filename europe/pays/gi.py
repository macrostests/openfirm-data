"""Gibraltar : listes officielles mondiales (voir ky.py). GFSC et gibraltarlaws.gov.gi : robots.txt les interdit ; Companies House Gibraltar : compte."""
import importlib.util, os, re
_s = importlib.util.spec_from_file_location("pays_ky_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ky.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)


def sonde(R):
    d = K.communs(R); d = d[d["pays"] == "gi"]; print(d["source"].value_counts().to_dict(), d.notna().sum().to_dict())


def recolte(R):
    K.reunir(R, "gi", [], "Pas de registre ouvert (compte et paiement). Institutions financières (liste FATCA), déposants SEC, sociétés connues de Companies House.",
             "Listes officielles réunies : IRS (FATCA), SEC (EDGAR), Companies House, identifiants LEI")

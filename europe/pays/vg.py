"""Îles Vierges britanniques : listes officielles mondiales (voir ky.py). BVI FSC : robots.txt l'interdit. Gazette : archives de la partie 2 payantes, non lues."""
import importlib.util, os, re
_s = importlib.util.spec_from_file_location("pays_ky_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "ky.py")); K = importlib.util.module_from_spec(_s); _s.loader.exec_module(K)


def sonde(R):
    d = K.communs(R); d = d[d["pays"] == "vg"]; print(d["source"].value_counts().to_dict(), d.notna().sum().to_dict())


def recolte(R):
    K.reunir(R, "vg", [], "Pas de registre ouvert (recherche payante). Institutions financières et fonds (liste FATCA), déposants SEC, sociétés connues de Companies House.",
             "Listes officielles réunies : IRS (FATCA), SEC (EDGAR), Companies House, identifiants LEI")

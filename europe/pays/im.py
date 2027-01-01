"""Île de Man : registre fermé à la lecture automatique (contrôle anti-robot de gov.im). Base partielle réunie par le même programme que Jersey (je.py)."""
import importlib.util, os


def commun():
    s = importlib.util.spec_from_file_location("pays_je_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "je.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def sonde(R):
    d = commun().assembler(R, "im"); print(d["ville"].value_counts().head(30).to_dict())


def recolte(R):
    commun().ecrire(R, "im")

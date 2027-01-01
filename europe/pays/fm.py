# Micronésie : listes fédérales américaines du domaine public ; registre (roc.doj.gov.fm) hors d'atteinte
import importlib.util, os
_s = importlib.util.spec_from_file_location("pays_gu_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gu.py")); gu = importlib.util.module_from_spec(_s); _s.loader.exec_module(gu)


def recolte(R):
    f = gu.federal(R); gu.ecrire(R, "fm", [f[f["etat"] == "FM"]], "listes fédérales américaines (IRS, CMS, USAspending) et contrats de la Banque mondiale", "listes publiques fédérales américaines, pas le registre : partiel ; situation connue seulement pour les organisations exonérées")

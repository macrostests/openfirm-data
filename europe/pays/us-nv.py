"""Nevada : recherche de listes ouvertes d'entreprises (le registre de l'État a un contrôle anti-robot)."""
import importlib.util, os
_s = importlib.util.spec_from_file_location("pays_ut_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "us-ut.py")); U = importlib.util.module_from_spec(_s); _s.loader.exec_module(U)


def sonde(R):
    U.chercher(R, ['"business licenses" nevada', '"business licenses" "las vegas"', '"business license" henderson', '"business license" reno OR sparks OR washoe', "businesses clark county nevada", "businesses carson city OR elko OR mesquite", "employers nevada"],
               ["data.nv.gov", "opendata.lasvegasnevada.gov", "data.reno.gov"], ["nevada business entities", "nevada corporations", "nevada secretary of state", "nevada business license"])

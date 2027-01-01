"""Érythrée : annuaire minier de l'USGS (structure de l'industrie minière), réuni à la base d'avant. Aucun registre en ligne."""
import importlib.util, os, re

U = ["https://pubs.usgs.gov/myb/vol3/2019/myb3-2019-eritrea.pdf", "https://pubs.usgs.gov/myb/vol3/2016/myb3-2016-eritrea.pdf"]


def pdf(b):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/er.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/er.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


# nom, minerai, lieu (ville), année du rapport : chaque nom est vérifié dans le rapport avant d'être gardé
N = [("Gedem Cement Works", "Ciment", "Gedem", "2019"), ("Eritrea Cement Works", "Ciment", "Massawa", "2019"), ("Bisha Mining Share Co.", "Cuivre, zinc, or, argent", None, "2019"), ("Zara Mining Share Co.", "Or", None, "2019"),
     ("Eritrean National Mining Corp.", "Participations minières", None, "2019"), ("Badme Construction Co.", "Chaux", None, "2019"), ("Assab Salt Works", "Sel", "Assab", "2019"), ("Salina Salt Works", "Sel", "Massawa", "2019"),
     ("Margran plc", "Granite, marbre", None, "2019"), ("Dahlak Brick and Block Factory", "Briques", "Massawa", "2016")]


def recolte(R):
    P = R.Poli(); T = {}
    for a, u in zip(("2019", "2016"), U):
        c, e, b = P.lire(u); T[a] = re.sub(r"\s+", " ", pdf(b)).lower()
    d = R.pd.DataFrame([dict(numero="USGS-" + re.sub(r"[^A-Z]", "", n.upper())[:24], nom=n, activite_brute="Industrie minière : " + m, ville=v, x_annee_source=a) for n, m, v, a in N if n.lower() in T[a]])
    print(f"[er] {len(d)} exploitants retrouvés sur {len(N)}", flush=True)
    if len(d) < 8:
        raise RuntimeError("rapport changé")
    d["id"] = "er:" + d["numero"]; d["pays"] = "er"; d["statut"] = "autre"; d["individuelle"] = False; d["source"] = "USGS, Minerals Yearbook (Eritrea)"; d["licence"] = "domaine public (États-Unis)"
    R.ecrire("er", R.avec_ancienne("er", d), {"source": "USGS Minerals Yearbook ; Banque mondiale", "licence": "domaine public (États-Unis) ; CC BY 4.0", "lu_le": "2027-01-01", "partiel": True, "note": "ce n'est pas le registre ; exploitants miniers de 2016 et 2019"})


def sonde(R):
    P = R.Poli()
    for u in U:
        try:
            c, e, b = P.lire(u); t = pdf(b); i = t.upper().rfind("STRUCTURE OF THE MINERAL"); print("==", u, c, len(t), i); print(t[max(0, i - 200):i + 6000])
        except Exception as x:
            print(type(x).__name__, str(x)[:150])

"""République centrafricaine : noms commerciaux publiés par l'OAPI (bulletin officiel), cadastre minier (ITIE), base d'avant."""
import os, re, importlib.util


def _td():   # fonctions communes avec le Tchad
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def corps(b, motif=None, n=3000):   # texte utile d'une page, après le menu
    x = re.sub(r"(?s)<(script|style|nav|header|footer)\b.*?</\1>", " ", b.decode("utf-8", "replace"))
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x)); t = re.sub(r"[| ]*\|[| ]*", " | ", t); i = t.rfind(motif) if motif else 0
    return len(t), t[max(i, 0):max(i, 0) + n]


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    import subprocess
    for u in ("https://www.finances.gouv.cf/sites/default/files/2021-03/RAPPORT%20D%27ACTIVITES%202018.pdf", "https://www.finances.gouv.cf/sites/default/files/2021-03/RAPPORT%20D%27ACTIVITES%202017DGMP.pdf", "https://finances.gouv.cf/sites/default/files/2022-05/Audit-MP-2019-%2821-08-19%29%20%282%29.pdf", "https://api.eiti.org/sites/default/files/2024-01/Rapport%20ITIE%20RCA%202021.pdf", "https://eiti.org/sites/default/files/2023-02/CAR%202020%20EITI%20Report.pdf"):
        b = v(u, 50)
        if b[:4] == b"%PDF":
            t = R._pdf_texte(b); print("SARL", len(re.findall(r"SARL|S\.A\.R\.L", t)), "attributaire", len(re.findall("(?i)attributaire", t)), "coop", len(re.findall("(?i)coop[ée]rative", t)), "NIF", len(re.findall("NIF", t)))
            for m in list(re.finditer(r"(?i)attributaire|bureaux? d.achat", t))[3:9:2]:
                print(">>", t[m.start():m.start() + 900])
    print(subprocess.run("which tesseract; tesseract --list-langs", shell=True, capture_output=True, text=True))

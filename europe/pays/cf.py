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
    print("ROBOTS", P.lire("https://finances.gouv.cf/robots.txt")[2][:1500])
    import urllib.parse, io
    c, e, b = P.lire("https://www.finances.gouv.cf/marches-publics/avis-attributions"); L = list(dict.fromkeys(re.findall(r'href="([^"]*sites/default/files/[^"]+)"', b.decode("utf8", "replace")))); print(len(L)); k = 0
    for u in L:
        u = urllib.parse.urljoin("https://www.finances.gouv.cf/", u)
        if re.search(r"(?i)dao|code|manuel", u):
            continue
        try:
            c, e, b = P.lire(u, timeout=180); t = R._pdf_texte(b) if b[:4] == b"%PDF" else ""
        except Exception as x:
            print("ERR", u[-60:], str(x)[:100]); continue
        print("==", c, u[-90:], len(b), "car", len(t), "pages", t.count("\f"))
        if len(t) > 500 and k < 3:
            k += 1; print(t[1000:3500])

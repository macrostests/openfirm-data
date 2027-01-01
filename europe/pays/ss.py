"""Soudan du Sud : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def corps(b, motif=None, n=3000):   # texte utile d'une page, après le menu
    x = re.sub(r"(?s)<(script|style|nav|header|footer)\b.*?</\1>", " ", b.decode("utf-8", "replace"))
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x)); t = re.sub(r"[| ]*\|[| ]*", " | ", t); i = t.rfind(motif) if motif else 0
    return len(t), t[max(i, 0):max(i, 0) + n]


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    U = "https://tenderportal.ppdaa.gov.ss/"
    b = v(U + "active-providers", 50, 200, r"provider|page="); x = b.decode("utf8", "replace"); i = x.find("<table"); print(corps(b, "Active Providers", 2500)); print(x[i:i + 3000])
    b = v(U + "suspended-providers", 50, 60, r"provider|page="); print(corps(b, "Suspended Providers", 800))
    b = v(U + "awarded-contracts", 50, 200, r"award|page="); print(corps(b, "Awarded Contracts", 2500))
    b = v(U + "490/contract_award/construction-gogrial-west-county-prison-warrap-state", 50, 5); print(corps(b, "Main Website", 2500))
    b = v(U + "ngos", 50, 5); print(corps(b, None, 1500))
    b = v("https://boss.gov.ss/list-of-forex-bureaus/", 50, 5); x = b.decode("utf8", "replace"); print(x.count("<tr")); i = x.find("<table"); print(x[i:i + 2500]); print(corps(b, None, 6000)[1][-3500:])
    b = v("https://boss.gov.ss/list-of-banks/", 50, 5); x = b.decode("utf8", "replace"); print(x.count("<tr")); i = x.find("<table"); print(x[i:i + 2000])

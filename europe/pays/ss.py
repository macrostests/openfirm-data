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
    U = "https://tenderportal.ppdaa.gov.ss/"; L = []
    for p in range(0, 6):
        b = v(U + f"awarded-contracts?page={p}", 20, 3, "page="); x = b.decode("utf8", "replace"); q = [h for h in dict.fromkeys(re.findall(r'href="(/\d+/contract_award/[^"]+)"', x)) if h not in L]; L += q; print(p, len(q))
        if not q:
            break
    for h in L[1:4]:
        b = v(U[:-1] + h, 20, 3, "page="); print(corps(b, None, 2500))
    b = v(U + "active-providers?page=1", 20, 3, "page="); print(corps(b, "Active Providers", 1500))
    for u in ("csos", "closed-bids", "sites/default/files/Registration_of_Suppliers_Final_10Jan2025.pdf"):
        b = v(U + u, 1500, 20, "page="); print(corps(b, None, 1200) if b[:4] != b"%PDF" else "")

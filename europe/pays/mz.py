"""Mozambique : Boletim da República, série III (publications de sociétés)."""
import re, json, os, subprocess, urllib.parse


def sonde(R):
    P = R.Poli()
    def voir(u, motif=None, n=40, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("==", u, c, e.get("Content-Type"), len(b), "|", (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            L = list(dict.fromkeys(re.findall(r'(?:href|action|src)="([^"]+)"', t)))
            if motif is not None:
                print("   ", [x for x in L if re.search(motif, x)][:n])
            return t
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:150], flush=True)
    txt = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<(style|script).*?</\1>|<[^>]+>", " ", t or ""))
    B = "https://www.ufsa.gov.mz/query/"
    for h in ("https://inm.gov.mz/", "http://www.inm.gov.mz/", "https://portal.inm.gov.mz/", "https://www.justica.gov.mz/", "https://mozambiqueminingcadastre.revenuedev.org/"): voir(h, r"(?i)produt|shop|bolet", 30)
    for u in ("Busca_adjudicacao.php?dado=", "Busca_ajustes_directos.php?dado=", "Busca_ajustes_directos.php?dado=2024", "Busca_adjudicacao.php?dado=LDA"):
        t = voir(B + u) or ""; L = [l for l in R._lignes_html(t) if len(l) > 3]; print(len(L), R.pd.Series([len(l) for l in L]).value_counts().to_dict()); print(L[:3]); print(L[-2:])
    T = {}
    def lit(p, q):
        try:
            c, e, b = P.lire(B + "Busca_inscritoscef.php?" + urllib.parse.urlencode({"provincia": p, "dado": q}), timeout=180)
        except Exception as x:
            print(p, q, type(x).__name__, str(x)[:80]); return 0
        L = [l for l in R._lignes_html(b.decode("latin-1")) if len(l) >= 5 and re.fullmatch(r"20\d\d[A-Z]\d+", l[0])]; av = len(T); T.update({l[0]: l[1:5] for l in L}); print(p, repr(q), c, len(b), len(L), "+", len(T) - av, flush=True); return len(L)
    for p in ("CABO DELGADO", "CIDADE DE MAPUTO", "GAZA", "INHAMBANE", "MANICA", "MAPUTO", "NAMPULA", "NIASSA", "SOFALA", "TETE", "ZAMBÉZIA", ""):
        if lit(p, "") >= 9990:
            for y in range(2012, 2027):
                if lit(p, str(y)) >= 9990:
                    for a in "AB":
                        lit(p, f"{y}{a}")
    d = R.pd.DataFrame([(k, *v) for k, v in T.items()], columns=["cert", "nom", "nuit", "prov", "date"]); print(len(d), d["nuit"].nunique(), d["nuit"].str[0].value_counts().to_dict(), d["nuit"].str.len().value_counts().to_dict(), d["cert"].str[:5].value_counts().sort_index().to_dict())
    R.r2().download_file("openfirm-site", "_state/europe/mz/entreprises.parquet", "/tmp/anc.parquet"); a = R.pd.read_parquet("/tmp/anc.parquet"); print("base", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict())
    n = set(d.loc[d["nuit"].str.match(r"4\d{8}$"), "nuit"]); k = set(a["numero"].astype(str)); print("NUIT 4 lus", len(n), "déjà connus", len(n & k), "nouveaux", len(n - k))
    for u in ("https://api.github.com/repos/ANCIR/mozambique", "https://api.github.com/repos/ANCIR/mozambique/git/trees/HEAD?recursive=1"):
        j = json.loads(voir(u) or "{}"); print(j.get("license"), j.get("description"), j.get("pushed_at"), [(x["path"], x.get("size")) for x in j.get("tree", []) if re.search(r"(?i)csv|json|xls|read|licen|sql", x["path"])][:60])
    for q in ("contribuintes", "empresas", "lista", "devedor"):
        t = voir("https://www.inss.gov.mz/wp-json/wp/v2/media?per_page=60&_fields=source_url&search=" + q) or ""; print(re.findall(r'uploads[^"]+\.(?:pdf|xlsx?|csv)', t)[:60])

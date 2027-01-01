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
    G = "https://raw.githubusercontent.com/ANCIR/mozambique/HEAD/"
    for u in ("README.md", "src/hermes_cleanup.sql", "src/flexicadastre_cleanup.sql", "src/corpwatch_cleanup.sql", "src/dedupe.sql", "src/setup.sql", "src/finalize.sql"):
        c, e, b = P.lire(G + u); t = b.decode("utf-8", "replace"); print("=====", u, c, len(b)); [print(l[:700]) for l in t.splitlines()[:170]]
    import io
    for u in ("data/dedupe/companies.csv", "data/company_aliases.csv", "data/refine_out.csv", "data/dedupe/persons.csv"):
        c, e, b = P.lire(G + u, timeout=200); d = R.pd.read_csv(io.BytesIO(b), dtype=str, on_bad_lines="skip"); print("=====", u, len(d)); print([(k, round(d[k].notna().mean(), 2), d[k].nunique()) for k in d.columns])
        if "persons" not in u:
            print([(k, d[k].value_counts().head(8).to_dict()) for k in d.columns if d[k].nunique() < 300]); print(d.head(4).to_dict("records") if "compan" in u else "")
    t = P.lire("https://www.ufsa.gov.mz/query/Busca_adjudicacao.php?dado=", timeout=200)[2].decode("latin-1"); print(repr(t[:2500])); print(len(set(re.findall(r"\b4\d{8}\b", t))))

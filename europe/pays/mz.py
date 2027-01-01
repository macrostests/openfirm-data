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
    B = "https://www.ufsa.gov.mz/"; import hashlib
    for u in ("historico-cef.php", "adjudicacoes.php", "ajustes_directos.php"):
        t = voir(B + u) or ""
        for m in list(re.finditer(r"""\.php\?|\.load\(|\$\.(?:get|post|ajax)|XMLHttp|\.open\(""", t))[:12]: print("..", repr(t[max(0, m.start() - 200):m.start() + 160]))
        print("JS", re.findall(r'src="([^"]+\.js)"', t)); print([x for x in re.findall(r"<(?:input|select|option|iframe)[^>]*>", t)][:30])
    for u in ("query/Busca_adjudicacoes.php?dado=", "query/Busca_ajustes.php?dado="): voir(B + u)
    t = voir(B + "query/inscritoscef_detalhes.php?referencia=2024B000022837") or ""; print(txt(t)[:600])
    L = R._lignes_html(voir(B + "query/Busca_inscritoscef.php?provincia=NIASSA&dado=") or ""); print(len(L), L[:1], sorted({l[0][:4] for l in L if l}), len([1 for l in L if len(l) > 2 and l[2].startswith("4")]))
    voir("https://portaldogoverno.gov.mz/por/content/download/15136/123753/version/1/file/BR_240_III_SERIE_2020.pdf")
    for h in ("https://www.bvm.co.mz/", "https://portals.landfolio.com/mozambique/en/", "https://www.portalcomercioexterno.gov.mz/", "https://portalcomercioexterno.gov.mz/", "https://registo.incm.gov.mz/", "https://portal.at.gov.mz/", "https://www.inss.gov.mz/", "https://www.mireme.gov.mz/", "https://www.mic.gov.mz/", "https://www.mitess.gov.mz/", "https://www.mta.gov.mz/", "https://www.mtl.gov.mz/", "https://www.mef.gov.mz/", "https://www.igepe.org.mz/", "https://acismoz.com/", "https://www.ccmusa.co.mz/", "https://www.empresa.gov.mz/", "https://portal.bau.gov.mz/", "https://bau.gov.mz/", "https://ebau.mic.gov.mz/"):
        voir(h, r"(?i)empres|licen|lista|consult|pesquis|regist|membr|associ|cadastr", 25)
    for u in ("https://huggingface.co/api/datasets?search=mozambique&limit=100", "https://huggingface.co/api/datasets?search=mocambique&limit=100"):
        t = voir(u); print([(d["id"]) for d in json.loads(t or "[]")][:100])
    for q in ("mozambique+companies", "mozambique+empresas", "mocambique+empresas", "boletim+republica+mocambique", "mozambique+business+registry", "NUIT+mocambique"):
        t = voir("https://api.github.com/search/repositories?per_page=20&q=" + q); print([(d["full_name"], (d["description"] or "")[:80]) for d in json.loads(t or '{"items":[]}').get("items", [])])
    for q in ("mozambique+companies", "mozambique+firms", "%22boletim+da+republica%22+mozambique"):
        t = voir("https://zenodo.org/api/records?size=20&type=dataset&q=" + q); print([(d["title"][:90]) for d in json.loads(t or "{}").get("hits", {}).get("hits", [])])
    t = voir("https://data.humdata.org/api/3/action/package_search?rows=60&fq=groups:moz&q=business+OR+company+OR+enterprise+OR+market"); print([d["title"] for d in json.loads(t or "{}").get("result", {}).get("results", [])])
    t = voir("https://africaopendata.org/api/3/action/package_search?rows=60&q=mozambique"); print((t or "")[:300])

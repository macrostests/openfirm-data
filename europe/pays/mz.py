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
    M = r"(?i)bolet|legisl|download|pesquis|consult|entidad|regist|serie|gazet|busca"
    import urllib.request
    for h in ("www.imprensanacional.gov.mz", "www.inm.gov.mz", "archive.gazettes.africa", "www.crel.gov.mz", "www.dnrn.gov.mz", "www.portaldocidadao.gov.mz", "www.ebau.gov.mz", "www.ine.gov.mz", "www.anarme.gov.mz", "www.inatur.org.mz", "www.apiex.gov.mz", "www.bvm.co.mz", "registos.gov.mz", "www.registos.gov.mz", "www.mjcr.gov.mz", "www.mic.gov.mz", "www.mjacr.gov.mz", "www.bancomoc.mz", "www.anamoz.mz", "www.inp.gov.mz", "www.inami.gov.mz", "www.arene.org.mz", "www.incm.gov.mz", "www.issm.gov.mz", "www.itie.gov.mz", "www.eiti.gov.mz", "cta.org.mz", "www.ipi.gov.mz", "www.ipeme.gov.mz", "www.mcnet.co.mz", "egp.ufsa.gov.mz", "www.mopht.gov.mz", "dadosabertos.gov.mz", "www.misau.gov.mz"):
        try:
            with urllib.request.urlopen(urllib.request.Request("https://" + h + "/robots.txt", headers=R.UA), timeout=25) as r:
                b = r.read(3000).decode("utf-8", "replace"); print("robots", h, r.status, repr(b[:160] if "<" not in b[:50] else "(html)"), flush=True)
        except Exception as x:
            print("robots", h, type(x).__name__, str(x)[:110], flush=True)
    t = voir("https://gazettes.africa/") or ""; print(re.sub(r"\s+", " ", re.sub(r"(?s)<style.*?</style>|<[^>]+>", " ", t))[:2500])
    print(re.findall(r'href="([^"]+)"', t))
    for u in ("https://africanlii.org/gazettes/", "https://africanlii.org/en/gazettes/", "https://africanlii.org/en/gazettes/mz/", "https://africanlii.org/en/gazettes/mz/2023/"):
        t = voir(u, r"(?i)gazet|/mz"); print(re.sub(r"\s+", " ", re.sub(r"(?s)<(style|script).*?</\1>|<[^>]+>", " ", t or ""))[:500])
    for u in ("https://www.portaldogoverno.gov.mz/?s=boletim+da+republica", "https://www.portaldogoverno.gov.mz/"):
        t = voir(u); print(sorted(set(re.findall(r"href=['\"](https?://[^'\"]+)", t or "")))[:120])
    for u in ("https://www.portaldogoverno.gov.mz/wp-json/wp/v2/media?per_page=100&mime_type=application/pdf&_fields=source_url,date",  "https://www.portaldogoverno.gov.mz/wp-json/wp/v2/media?per_page=100&search=SERIE&_fields=source_url,date"):
        t = voir(u); print((t or "")[:1500])
    t = voir("https://www.at.gov.mz/"); print((t or "")[:1900])
    t = voir("https://www.ufsa.gov.mz/"); print(sorted(set(re.findall(r"href=['\"]([^'\"]+)", t or ""))))

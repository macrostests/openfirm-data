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
    B = "https://www.ufsa.gov.mz/"
    for u in ("adjudicacoes.php", "ajustes_directos.php", "cadastro_unico.php", "cbs.php", "consultar_item_cbs.php", "cancelamentos.php", "AE", "App", "alertasAE.php", "query/Busca_inscritoscef.php?provincia=NIASSA&dado=2024"):
        t = voir(B + u) or ""; print("LIENS", sorted(set(re.findall(r"""(?:href|action|src|url:|load\(|open\()\s*=?\s*["']([^"']+)""", t)))[-70:]); print("FORM", re.findall(r"<(?:input|select|option)[^>]*>", t)[:25]); x = txt(t); k = x.find("Adjudica"); print("TXT", len(x), x[1500:2600])
    for u in ("Docs/BE Janeiro a Dezembro 2025.pdf", "Docs/BE Janeiro a Setembro 2026.pdf", "Docs/BenefiarioEfectivo2024.pdf", "Docs/Impedidas24.pdf"):
        try:
            c, e, b = P.lire(B + urllib.parse.quote(u), timeout=300); open("/tmp/a.pdf", "wb").write(b); subprocess.run("which pdftotext || sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)
            t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True).stdout; print("PDF", u, c, len(b), t.count("\f"), "pages", len(t), len(set(re.findall(r"\b4\d{8}\b", t))), "NUIT"); print(t[:1200])
        except Exception as x:
            print("PDF", u, type(x).__name__, str(x)[:200])
    t = voir("https://www.at.gov.mz/assets/index-DuYMCs1q.js") or ""; print(sorted(set(re.findall(r"""["'`](https?://[^"'`\s]{5,120})["'`]""", t)))[:60]); print(sorted(set(re.findall(r"""["'`](/[a-z][\w/.-]{3,80})["'`]""", t)))[:200])
    for m in list(re.finditer(r"(?i)nuit", t))[:12]: print("..", t[max(0, m.start() - 80):m.start() + 120])
    for u in ("https://www.inami.gov.mz/", "https://www.incm.gov.mz/", "https://arene.org.mz/", "https://www.inp.gov.mz/", "https://cta.org.mz/", "https://www.ipi.gov.mz/", "https://www.bancomoc.mz/"):
        t = voir(u) or ""; print("LIENS", sorted({x for x in re.findall(r'href="([^"]+)"', t) if re.search(r"(?i)licen|operador|empres|regist|cadast|list|membro|associad|supervis|institui|directori", x)})[:40])
        if "bancomoc" not in u:
            for q in ("lista", "licenciad", "empresas", "operadores"):
                t = voir(u + "wp-json/wp/v2/media?per_page=60&_fields=source_url&search=" + q) or ""; print(re.findall(r'uploads[^"]+\.(?:pdf|xlsx?|csv)', t)[:60])

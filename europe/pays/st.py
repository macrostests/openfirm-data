"""Sao Tomé-et-Principe : listes officielles (INE, agence du pétrole, banque centrale)."""
import re, html, subprocess, urllib.parse


def txt(b):
    b = re.sub(r"(?is)<(script|style).*?</\1>", " ", b); return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", b))).strip()


def voir(P, u, motif=None, n=60, lignes=40):
    """Essai : type, taille, début du texte, liens utiles ; rend le contenu."""
    try:
        c, e, b = P.lire(u, timeout=90)
    except Exception as x:
        print("\n==", u[:160], type(x).__name__, str(x)[:160]); return b""
    print("\n==", u[:160], c, e.get("Content-Type"), len(b))
    if b[:4] == b"%PDF":
        open("/tmp/a.pdf", "wb").write(b); subprocess.run("pip install -q pdfplumber", shell=True, capture_output=True); import pdfplumber
        with pdfplumber.open("/tmp/a.pdf") as d:
            t = [p.extract_text() or "" for p in d.pages[:400]]
        print(len(t), "pages"); l = "\n".join(t).split("\n"); print(len(l), "lignes")
        print("\n".join(l[:lignes]))
    else:
        x = b.decode("utf-8", "replace"); print(txt(x)[:600]); L = []
        for h, a in re.findall(r'(?s)<a\b[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', x):
            z = (urllib.parse.urljoin(u, html.unescape(h)), txt(a)[:60])
            if z not in L and (not motif or re.search(motif, z[0] + " " + z[1], re.I)):
                L.append(z)
        print(len(L), L[:n])
    return b


def sonde(R):
    P = R.Poli()
    voir(P, "https://www.ine.st/phocadownload/userupload/Documentos/Informacoes_Estatisticas/Economia/" + urllib.parse.quote("Estatísticas de Empresa/Estatisticas das Empresas_2007.pdf"), lignes=60)
    voir(P, "https://www.ine.st/phocadownload/userupload/Documentos/Noticias/Relatorio%20%20RE2020_final_v06_Final_decinel_25-10-2021_revisadoFinal.pdf", lignes=60)
    voir(P, "https://www.ine.st/", "empres|econom|document|public")
    voir(P, "https://www.anp-stp.gov.st/", "contrat|bloc|operad|empres|regist|licen|public")
    for u in ("https://www.bcstp.st/", "https://www.cciastp.st/", "https://ccias.st/", "https://rstp.st/", "https://financas.gov.st/", "https://www.apci.gov.st/", "https://apci.st/", "https://eiti.st/", "https://www.ager-stp.org/", "https://ager.st/", "https://justica.gov.st/", "https://www.governo.st/"):
        voir(P, u, "empres|regist|list|supervis|contrat|adjudic|instituic|operador|licen|associad", 40)

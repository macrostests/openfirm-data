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
    P = R.Poli(); B = "https://www.bcstp.st/"
    for u in ("Instituicoes-Financeiras-Detalhes?cod=BAN", "Instituicoes-Financeiras-Detalhes?cod=SEG", "Banco-Central?x=SwLgBoNpb/7IcYkZfC6Zcg==&&z=e7pHX56moyeeYqrLxTGFBQ==", "Banco-Central?x=SwLgBoNpb/7IcYkZfC6Zcg==&&z=Ft6aHkJxxl7VxDTedDmr2Q=="):
        b = voir(P, B + u, "Detalhes|pdf|Instituic", 40).decode("utf-8", "replace"); t = txt(b); print("CORPS", len(t), t[1500:5500])
    for u in ("https://www.anp-stp.gov.st/publicacoes/", "https://www.ine.st/index.php/informacoes-estatisticas/economia", "https://www.ine.st/index.php/publicacao/documentos", "https://ager.st/"):
        voir(P, u, "empres|contrat|list|pdf|category|registo|operador", 60)

"""Cap-Vert : listes officielles (banque centrale et autres sites lisibles)."""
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
        open("/tmp/a.pdf", "wb").write(b); import pdfplumber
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
    voir(P, "https://www.bcv.cv/", "supervis|institui|lista|segur|autoriz|registo|mediador", 80)
    voir(P, "https://www.bcv.cv/pt/Supervisao/Paginas/Supervisao.aspx", "institui|lista|segur|autoriz|registo|mediador", 80)
    for u in ("https://pe.efatura.cv/", "https://www.arme.cv/", "https://arme.cv/", "https://www.aac.cv/", "https://www.eris.cv/", "https://www.ccb.cv/", "https://ccb.org.cv/", "https://www.ccs.org.cv/", "https://www.cciss.cv/", "https://www.camaraturismo.cv/", "https://www.turismo.cv/", "https://www.bvc.cv/", "https://proempresa.cv/", "https://www.dgci.gov.cv/", "https://www.igae.cv/", "https://www.portaldogoverno.cv/", "https://datahub.io/@AlvaroLima/cabo-verde-datahub"):
        voir(P, u, "empres|lista|registo|associad|membro|operador|licen|directorio|diretorio|farmac|compan", 40)

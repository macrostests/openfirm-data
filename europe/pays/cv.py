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
    P = R.Poli(); S = "https://www.bcv.cv/pt/Supervisao/"; q = lambda u: urllib.parse.quote(u, safe=":/?=&%")
    for u in ("MicroPrudencial/Bancos 2/Paginas/Bancos2.aspx", "MicroPrudencial/Seguros 2/Paginas/Seguros2.aspx", "Instituições Financeiras Supervisionadas/Enderecos dos Bancos/Paginas/EnderecosFAQs.aspx", "Instituições Financeiras Supervisionadas/ifarc/Paginas/instituicoesrevogadas.aspx"):
        b = voir(P, q(S + u), "pdf|xls|lista|mediador|autoriz|registad|institui", 60).decode("utf-8", "replace"); t = txt(b); i = t.find("Supervisionadas"); print("CORPS", t[i:i + 200], "...", t[-5000:-800])
    A = "https://www.arme.cv/index.php/"
    for u in ("postal-2/operadores-empresas-reguladas", "combustiveis-2/operadores-empresas-reguladas", "agua/operadores-empresas-reguladas", "urbanos-de-passageiros/operadores-empresas-reguladas"):
        b = voir(P, A + u, "operador|lista|pdf|download", 40).decode("utf-8", "replace"); print("CORPS", txt(b)[1500:3500])
    for u in ("https://www.eris.cv/index.php/setor-farmaceutico/licenciamento-farmaceutico", "https://www.eris.cv/index.php/setor-alimentar/licenciamento-sanitario", "https://www.ccs.org.cv/index.php/pt/empresas-2/services-2", "https://www.ccs.org.cv/index.php/pt/component/sppagebuilder/page/369", "https://www.ccs.org.cv/index.php/pt/licenciamento-comercial", "https://www.aac.cv/operador-aereo"):
        b = voir(P, u, "list|farmac|estabelec|associad|licen|pdf|download|termos|operador", 50).decode("utf-8", "replace"); print("CORPS", txt(b)[1000:4000])

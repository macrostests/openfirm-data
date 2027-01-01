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
    P = R.Poli(); S = "https://www.bcv.cv/pt/Supervisao/Instituições Financeiras Supervisionadas/"; q = lambda u: urllib.parse.quote(u, safe=":/?=&%")
    b = P.lire(q(S + "Enderecos dos Bancos/Paginas/EnderecosFAQs.aspx"))[2].decode("utf-8", "replace")
    print("DATES", len(re.findall("Data de Constitui", b)), "SEDE", len(re.findall("Sede", b)))
    for m in list(re.finditer("Data de Constitui", b))[:3] + list(re.finditer("Data de Constitui", b))[-2:]:
        print("BRUT", re.sub(r"\s+", " ", b[max(0, m.start() - 900):m.start() + 500]), "\n")
    print("TITRES", [(a, txt(c)[:110]) for a, c in re.findall(r"(?is)<(h[1-6]|button|summary)\b[^>]*>(.*?)</\1>", b)][:150])
    b = P.lire(q(S + "ifarc/Paginas/instituicoesrevogadas.aspx"))[2].decode("utf-8", "replace"); i = b.find("Promotora"); print("\nREVOG", re.sub(r"\s+", " ", b[i - 800:i + 2500])); t = txt(b); i = t.find("A Promotora"); print("TEXTE", t[i:i + 7000])
    b = P.lire(q(S + "Agentes prestadores de serviço de pagamento/Paginas/Agentes-Prestadores-de-Serviços-de-Pagamento-.aspx"))[2].decode("utf-8", "replace"); t = txt(b); i = t.rfind("Agentes Prestadores de Serviço de Pagamento"); print("\nAGENTS", len(t), t[i:i + 3000]); print(re.findall(r'(?i)href="([^"]+\.(?:pdf|xlsx?|docx?)[^"]*)"', b)[:20])
    for u in ("https://www.eris.cv/index.php/setor-saude/estabelecimentos-prestadores-de-cuidados-de-saude", "https://www.eris.cv/index.php/setor-farmaceutico/regulacao-economica"):
        b = voir(P, u, "farmac|estabelec|list|download", 60).decode("utf-8", "replace"); t = txt(b); i = t.find("Linkedin Share"); print("CORPS", t[i:i + 2500])

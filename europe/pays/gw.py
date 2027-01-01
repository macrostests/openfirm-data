"""Guinée-Bissau : listes officielles des établissements agréés (BCEAO, Commission bancaire)."""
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
    P = R.Poli(); I = "https://www.bceao.int/sites/default/files/inline-files/"
    voir(P, I + "4%20-%20Liste%20Guin%C3%A9e-Bissau_2026.pdf", lignes=90)
    voir(P, "https://www.cb-umoa.org/sites/default/files/Liste%20des%20EME%20GB_2025.pdf")
    voir(P, "https://www.bceao.int/sites/default/files/2026-04/LISTE%20DES%20%C3%89TABLISSEMENTS%20DE%20CR%C3%89DIT%20AGR%C3%89%C3%89S%20DANS%20L%27UMOA%20au%2031%20d%C3%A9cembre%202025.pdf", lignes=15)
    voir(P, "https://www.bceao.int/fr/content/paysage-bancaire", "list|pdf|agr")
    voir(P, "https://www.cb-umoa.org/", "list|agr")
    voir(P, "https://kontaktu.mef.gw/downloads", "public_files|list|contribuinte")
    voir(P, "https://kontaktu.mef.gw/institutional", "public_files|list|contribuinte")
    voir(P, "https://alfandegas.mef.gw/", "list|empresa|despachante|operador|export")
    voir(P, "https://www.mef.gw/", "list|empresa|fornecedor|contrat")

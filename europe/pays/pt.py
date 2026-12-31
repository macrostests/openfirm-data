"""Portugal : listes officielles ouvertes d'entreprises, réunies par NIF/NIPC."""
import io, json, os, re, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, n=3000000, h=None):
    try:
        if not R.permis(u):
            return "robots", b"", {}
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(h or {})}), timeout=60) as r:
            return r.status, r.read(n), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, b"", {}
    except Exception as e:
        return type(e).__name__ + " " + str(e)[:80], b"", {}


def page(R, u, n=900, motif=None, limite=60):
    s, d, k = lire(R, u, 8000000); t = d.decode("utf8", "replace"); ty = k.get("Content-Type", "")
    L = sorted(set(re.findall(r'(?i)(?:href|src)="([^"#]+)"', t))); m = motif or r"(?i)[.](xlsx?|csv|zip|pdf|json|ods)|lista|benef|download|export|dados|api"
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", t))).strip()
    print("[page]", u, s, ty, len(d), "|", x[:n]); print("[liens]", len(L), [y[:170] for y in L if re.search(m, y)][:limite]); time.sleep(1); return t


def tableau(R, u):
    """Ouvre un classeur et n'imprime que sa forme."""
    pd = R.pd
    try:
        if not R.permis(u):
            print("[xl] robots", u); return
        f = "/tmp/x" + str(abs(hash(u))); n = R.telecharger(u, f); print("[xl]", u, n)
        for nom, d in pd.read_excel(f, sheet_name=None, header=None, dtype=str, nrows=None if n < 4e7 else 3000).items():
            k = next((i for i in range(min(25, len(d))) if d.iloc[i].notna().sum() >= 3 and d.iloc[i].astype(str).str.contains("(?i)nif|nipc|benefici|nome|design|entidade").any()), 0)
            print("[xl]   feuille", nom, d.shape, "entête", k, [str(x)[:40] for x in d.iloc[k].tolist()][:40], "9 chiffres", {int(c): int(d[c].astype(str).str.fullmatch(r"\d{9}([.]0)?").sum()) for c in d.columns if d[c].astype(str).str.fullmatch(r"\d{9}([.]0)?").any()})
    except Exception as e:
        print("[xl]", u, type(e).__name__, str(e)[:150])
    time.sleep(1)


def sonde(R):
    B = "https://portugal2020.pt/wp-content/uploads/"
    for f in ("PT2020-Lista-Operacoes-a-publicar_Relat-Finais.xlsx", "REACT-EU-Lista-Operacoes-a-publicar_Relat-Finais.xlsx"):
        tableau(R, B + f)
    A = "https://info.portaldasfinancas.gov.pt/pt/dgci/divulgacao/Area_Beneficios_Fiscais/Listas_de_contribuintes_com_beneficios_fiscais/Paginas/"
    for u in ("https://info.portaldasfinancas.gov.pt/pt/U-Tax/despesa_fiscal/listas_contribuintes_com_beneficios_fiscais-art-15-a-ebf/Paginas/default.aspx", A + "contribuintes_com_beneficios_fiscais_2024.aspx", A + "contribuintes_com_beneficios_fiscais_2018.aspx", "https://info.portaldasfinancas.gov.pt/pt/U-Tax/despesa_fiscal/lista-beneficios-fiscais/Paginas/default.aspx"):
        page(R, u, 500, r"(?i)[.](xlsx?|pdf|zip|csv|ods)|benef.*aspx")
    D = "https://static.portaldasfinancas.gov.pt/app/devedores_static/"
    for x in ("C1.html", "C6.html"):
        t = page(R, D + x, 0); print("[dev]", x, "NIPC", len(re.findall(r"(?<!\d)[4-9]\d{8}(?!\d)", t)), "lignes", t.lower().count("<tr"), re.sub(r"\w", "a", re.sub(r"\s+", " ", t[3000:3600])))
    t = page(R, "https://dadosabertos.turismodeportugal.pt/sitemap.xml", 0); print("[tur]", re.findall(r"<loc>([^<]+)", t))
    page(R, "https://www.iapmei.pt/pt/sobre-o-iapmei/instrumentos-de-gestao/beneficios-concedidos-pelo-iapmei/", 200, r"(?i)[.](xlsx?|pdf|zip|csv|ods)")
    page(R, "https://www.iapmei.pt/PRODUTOS-E-SERVICOS/Qualificacao-Certificacao/PME-Lider.aspx", 0, r"(?i)[.](xlsx?|pdf|zip|csv|ods)|lista|pesquis")
    page(R, "https://www.impic.pt/impic/", 0, r"(?i)consult|empres|pesq")
    for h in ("compete2030.gov.pt", "norte2030.pt", "www.compete2020.gov.pt", "www.iefp.pt", "www.infarmed.pt", "www.dgav.pt", "www.dgeg.gov.pt", "apambiente.pt", "pessoas2030.gov.pt", "www.fundoambiental.pt", "www.igf.gov.pt", "www.anacom.pt", "www.erse.pt", "services.arcgis.com", "eportugal.gov.pt", "www.gov.pt"):
        s, d, k = lire(R, f"https://{h}/robots.txt", 1500); print("[robots]", h, s, re.sub(r"\s*\n\s*", " / ", d.decode("utf8", "replace"))[:300])


def recolte(R):
    raise RuntimeError("pt : pas prêt")

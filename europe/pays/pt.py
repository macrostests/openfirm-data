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


def sonde(R):
    for h in ("dados.gov.pt", "www.sicae.pt", "www.seg-social.pt", "www.citius.mj.pt", "dadosabertos.imt-ip.pt", "dadosabertos.cm-lisboa.pt", "dados.cm-lisboa.pt", "www.asf.com.pt", "info.portaldasfinancas.gov.pt"):
        try:
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=40) as r:
                print("[robots]", h, r.status, r.read(700))
        except Exception as e:
            print("[robots]", h, type(e).__name__, str(e)[:150])
    import gzip, collections
    for u in ("https://transparencia.gov.pt/sitemap/sitemap.xml", "https://transparencia.gov.pt/sitemap/pt.xml"):
        s, d, k = lire(R, u, 60000000); d = gzip.decompress(d) if d[:2] == b"\x1f\x8b" else d; L = re.findall(r"<loc>\s*([^<]+)", d.decode("utf8", "replace")); print("[plan]", u, s, len(d), len(L), collections.Counter(re.sub(r"\d+", "9", re.sub(r"^https?://[^/]+", "", x))[:90] for x in L).most_common(40)); time.sleep(1)
    t = page(R, "https://transparencia.gov.pt/pt/fundos-europeus/pt2030/beneficiarios-projetos/", 1500, ".")
    print("[scripts]", [x[:300] for x in re.findall(r"(?i)(?:fetch|ajax|url)[^\n]{0,250}", t)][:20])
    page(R, "https://transparencia.gov.pt/pt/fundos-europeus/prr/beneficiarios-projetos/", 800)
    page(R, "https://transparencia.gov.pt/pt/fundos-europeus/pt2020/beneficiarios-projetos/", 800)
    page(R, "https://transparencia.gov.pt/pt/dados-abertos/", 800)
    t = page(R, "https://www.impic.pt/impic/", 300, "."); page(R, "https://portugal2020.pt/", 500, "(?i)opera|xls|lista|dados")
    page(R, "https://portugal2020.pt/portugal-2020/lista-de-operacoes-aprovadas/", 700); page(R, "https://www.base.gov.pt/Base4/pt/", 300, ".")
    page(R, "https://static.portaldasfinancas.gov.pt/app/devedores_static/de-devedores.html", 700, "."); page(R, "https://recuperarportugal.gov.pt/", 300, "(?i)benef|lista|xls|dados")
    page(R, "https://www.ifap.pt/portal/beneficiarios", 500); page(R, "https://www.iapmei.pt/PRODUTOS-E-SERVICOS/Qualificacao-Certificacao/PME-Lider.aspx", 500)
    page(R, "https://dadosabertos.turismodeportugal.pt/sitemap.xml", 200)


def recolte(R):
    raise RuntimeError("pt : pas prêt")

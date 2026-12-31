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


AT = "https://info.portaldasfinancas.gov.pt/pt/dgci/divulgacao/"
LST = AT + "Area_Beneficios_Fiscais/Listas_de_contribuintes_com_beneficios_fiscais/Paginas/"


def fichiers_at(R):
    """Listes annuelles des contribuables ayant des avantages fiscaux (art. 15-A EBF) : adresses des classeurs."""
    F = {}; P = []
    for a in range(2010, 2027):
        P += [LST + f"contribuintes_com_beneficios_fiscais_{a}.aspx", LST + f"contribuintes-com-beneficios-fiscais-{a}.aspx"] + ([AT + f"estatisticas/Pages/contribuintes-com-beneficios-fiscais-{a}.aspx"] if a < 2015 else [])
    for u in P:
        a = int(re.search(r"(20\d\d)[.]aspx", u).group(1))
        if F.get(a):
            continue
        s, d, k = lire(R, u); time.sleep(1); t = d.decode("utf8", "replace")
        L = sorted({urllib.parse.urljoin(u, x) for x in re.findall(r'(?i)href="([^"]+[.](?:xlsx?|csv|zip|pdf|ods))"', t) if re.search("(?i)benef|BF", x) and not re.search(r"(?i)listagem|manual|relatorio", x)}); print("[at]", a, s, [x.rsplit("/", 1)[1] for x in L])
        if L:
            F[a] = L
    return F


def sonde(R):
    I = "https://www.impic.pt/impic/pt-pt/consultar/"
    t = page(R, "https://www.impic.pt/impic//pt-pt/consultar/empresas-titulares-de-alvara-de-empreiteiro-de-obras-publicas", 0, "/consultar/|[.]js")
    M = lambda x: re.sub(r"[A-Za-zÀ-ÿ]", "a", re.sub(r"\d", "9", x))
    b = re.findall(r"(?is)<script(?![^>]*src)[^>]*>(.*?)</script>", t); print("[js]", [re.sub(r"\s+", " ", x)[:1500] for x in b if re.search("ajax|url|page", x)][:5])
    k = t.find('id="denominacao"'); c = t[k:]; print("[suite]", re.sub(r"(?is)<option.*?</option>", "", c)[1500:6000].replace("\n", " ")[:200])
    for m in re.finditer(r"(?is)<table.*?</table>", t):
        x = m.group(0); print("[table]", len(x), re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)[:12], x.lower().count("<tr"), M(re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", x)))[:300])
    print("[total]", [y for y in re.findall(r"(?i)[^<>]{0,60}(?:registos|resultados|p[aá]ginas?)[^<>]{0,60}", t)][:10], [y[:200] for y in re.findall(r'(?i)<a[^>]+(?:page|pagina|excel|export|detalhe)[^>]*>', t)][:12])
    for n, l in (("AL", 6), ("AVT", 9), ("AAT", 8)):
        u = f"https://geo.turismodeportugal.pt/server/rest/services/TDP/OpenData_{n}/MapServer/{l}"; s, d, k = lire(R, u + "?f=json"); q = json.loads(d) if s == 200 and d[:1] == b"{" else {}; print("[tur]", n, s, q.get("name"), [f["name"] for f in q.get("fields") or []], q.get("maxRecordCount")); time.sleep(1)
        s, d, k = lire(R, u + "/query?where=1%3D1&returnCountOnly=true&f=json"); print("[tur]", s, d[:100]); time.sleep(1)
    for u in ("https://compete2030.gov.pt/", "https://www.compete2020.gov.pt/", "https://www.igf.gov.pt/", "https://www.adcoesao.pt/", "https://recuperarportugal.gov.pt/transparencia/", "https://www.centro2030.pt/", "https://alentejo.portugal2030.pt/", "https://www.ers.pt/pt/prestadores/", "https://www.compete2020.gov.pt/projetos-aprovados", "https://compete2030.gov.pt/projetos-aprovados/", "https://lisboa.portugal2030.pt/", "https://algarve.portugal2030.pt/"):
        page(R, u, 100, r"(?i)[.](xlsx?|csv)|lista|aprovad|subven|transpar", 25)


def recolte(R):
    raise RuntimeError("pt : pas prêt")

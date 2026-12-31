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


IM = "https://www.impic.pt/impic/"
MASQUE = lambda x: re.sub(r"[A-Za-zÀ-ÿ]", "a", re.sub(r"\d", "9", x))


def impic_page(R, u, o, y, p, n):
    q = f"id_type={y}&id_object={o}&pesquisar=true&loadTable=1&pageSearch={p}"
    with urllib.request.urlopen(urllib.request.Request(IM + "ajax/call/impic_api/consultar/ajax/" + n, data=q.encode(), headers={**R.UA, "Content-Type": "application/x-www-form-urlencoded", "X-Requested-With": "XMLHttpRequest", "Referer": u}), timeout=90) as r:
        return r.read().decode("utf8", "replace")


def ods(f, maxi=None):
    """Lignes d'un classeur ODS, lues au fil de l'eau : (feuille, [cellules])."""
    import zipfile, xml.etree.ElementTree as E
    T = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"; n = 0; feuille = ""; L = None
    with zipfile.ZipFile(f) as z, z.open("content.xml") as x:
        for ev, e in E.iterparse(x, events=("start", "end")):
            if ev == "start":
                if e.tag == T + "table":
                    feuille = e.get(T + "name")
                elif e.tag == T + "table-row":
                    L = []
                continue
            if e.tag in (T + "table-cell", T + "covered-table-cell") and L is not None:
                k = min(int(e.get(T + "number-columns-repeated") or 1), 40); L += [" ".join("".join(e.itertext()).split())] * k; e.clear()
            elif e.tag == T + "table-row":
                if L and any(L):
                    n += 1; yield feuille, L[:60]
                L = None; e.clear()
                if maxi and n >= maxi:
                    return


def sonde(R):
    t = page(R, "https://www.igf.gov.pt/subvencoes-publicas", 0, r"(?i)subven|xls|csv|ods|lista|reporta")
    x = t[t.find("subven"):]; print("[igf]", re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", t[t.lower().find("listagem das"):][:3000]))[:1500])
    for u in sorted(set(re.findall(r'href="(/listagem[^"]+)"', t))):
        u = "https://www.igf.gov.pt" + u
        try:
            f = "/tmp/igf.bin"; n = R.telecharger(u, f); tete = open(f, "rb").read(300); print("[igf]", u[23:], n, tete[:4], tete[:200] if tete[:2] != b"PK" else "")
            if tete[:2] == b"PK":
                c = {}; 
                for fe, L in ods(f):
                    c.setdefault(fe, [0, []]); c[fe][0] += 1
                    if len(c[fe][1]) < 9:
                        c[fe][1].append([MASQUE(v)[:30] if re.search(r"\d", v) else v[:30] for v in L if v][:14] if c[fe][0] < 7 else [])
                for k, v in c.items():
                    print("[igf]   ", k, v[0], v[1])
        except Exception as e:
            print("[igf]", u, type(e).__name__, str(e)[:150])
        time.sleep(1)
    for a in range(2014, 2025):
        for m in ("listagem-das-subvencoes-e-beneficios-publicos-de-%d-ods", "listagem-das-subvencoes-e-beneficios-publicos-de-%d"):
            s, d, k = lire(R, "https://www.igf.gov.pt/" + m % a, 200); print("[igf]", a, s, k.get("Content-Type"), k.get("Content-Length")); time.sleep(1)
            if s == 200:
                break
    page(R, "https://compete2030.gov.pt/operacoes/", 700, ".", 100)
    tableau(R, "https://alentejo.portugal2030.pt/wp-content/uploads/sites/13/2026/12/lista_operacoes_31_outubro2026.xlsx")
    page(R, "https://difusaocentroportugal2030.ccdrc.pt/ProjetosAprovados.aspx", 400, ".")
    page(R, "https://www.iapmei.pt/media/f1855c7f/20260812-003318_Beneficios_2017_site.xlsx", 0); tableau(R, "https://www.iapmei.pt/media/f1855c7f/20260812-003318_Beneficios_2017_site.xlsx")
    t = page(R, "https://www.ers.pt/pt/prestadores/servicos/pesquisa-de-prestadores/", 0, "(?i)pesquisa|api"); print("[ers]", re.findall(r"(?is)<(?:form|iframe)[^>]*>", t)[:5])


def recolte(R):
    raise RuntimeError("pt : pas prêt")

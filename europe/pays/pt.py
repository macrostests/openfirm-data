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


def sonde(R):
    t = page(R, IM + "pt-pt/consultar/empresas-titulares-de-alvara-de-empreiteiro-de-obras-publicas", 0, "zzz")
    L = list(dict.fromkeys(re.findall(r'href="(https://www[.]impic[.]pt/impic/pt-pt/consultar/[^"]+)"', t))); print("[impic]", len(L), "autorisé", R.permis(IM + "ajax/call/impic_api/consultar/ajax/43"))
    for u in L:
        try:
            s, d, k = lire(R, u); t = d.decode("utf8", "replace"); time.sleep(1); o = re.search(r"id_object\s*=\s*(\d+)", t); y = re.search(r"id_type\s*=\s*(\d+)", t); n = re.search(r"consultar/ajax/(\d+)", t)
            if not (o and y and n):
                print("[impic]", u[45:], s, "pas de liste", len(t)); continue
            x = impic_page(R, u, o.group(1), y.group(1), 1, n.group(1)); time.sleep(1)
            print("[impic]", u[45:], o.group(1), y.group(1), n.group(1), len(x), "th", [re.sub("<[^>]+>|\\s+", " ", h).strip() for h in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)][:14], "lignes", x.lower().count("<tr"), "pages", re.findall(r"(?is)class=.pages.*?</", x)[:2], [MASQUE(z) for z in re.findall(r"(?i)[^<>]{0,40}(?:registos|resultado|total)[^<>]{0,40}", x)][:3], "forme", MASQUE(re.sub(r"\s+", " ", re.sub("<[^>]+>", "|", re.sub(r"(?is)<script.*?</script>", "", x))))[300:700])
        except Exception as e:
            print("[impic]", u[45:], type(e).__name__, str(e)[:100])
            if "403" in str(e) or "429" in str(e):
                break
    page(R, "https://www.igf.gov.pt/subvencoes-publicas", 1500, r"(?i)subven|xls|csv|lista|pesq")
    for u in ("https://centro2030.pt/resultados/projetos-aprovados/", "https://alentejo.portugal2030.pt/lista-de-operacoes-aprovadas/", "https://algarve.portugal2030.pt/projetos-aprovados/", "https://compete2030.gov.pt/transparencia-administrativa/", "https://compete2030.gov.pt/", "https://www.ers.pt/pt/prestadores/"):
        page(R, u, 300, r"(?i)[.](xlsx?|csv|pdf)|projet|opera|pesq|resultad", 40)


def recolte(R):
    raise RuntimeError("pt : pas prêt")

"""Cap-Vert : Banco de Cabo Verde : institutions autorisées, institutions dont l'autorisation a pris fin, agents de paiement inscrits. Liste PARTIELLE.
Les avis de société du Boletim Oficial (boe.incv.cv) et portondinosilhas.gov.cv ne répondent pas depuis nos machines (01.01).
Aucun numéro officiel sur ces pages : la clé est tirée du nom. Dirigeants, téléphones et adresses électroniques ne sont jamais gardés."""
import re, html, hashlib, unicodedata, urllib.parse

B = "https://www.bcv.cv/pt/Supervisao/Instituições Financeiras Supervisionadas/"
S = "Banco de Cabo Verde, instituições autorizadas, revogadas e agentes de pagamento"
MOIS = {m: i for i, m in enumerate("janeiro fevereiro março abril maio junho julho agosto setembro outubro novembro dezembro".split(), 1)}
VILLES = ["Assomada", "Mindelo", "Espargos", "Santa Maria", "Sal Rei", "São Filipe", "Mosteiros", "Cova Figueira", "Nova Sintra", "Vila do Maio", "Tarrafal", "Pedra Badejo", "Calheta", "Cidade Velha", "São Domingos", "Ribeira Grande", "Porto Novo", "Ponta do Sol", "Ribeira Brava", "Picos", "Praia"]
ILES = r"Santo Antão|São Vicente|São Nicolau|Sal|Boa ?[Vv]ista|Maio|Santiago|Fogo|Brava"
FORME = r"(?i)\b(?:lda|limitada|s\.? ?a\.?r\.?l|s\. ?a|sa)\b\.?"


def net(x):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x)).replace("\u200b", "").replace("\xa0", " ")).strip(" -–")


def lignes(b):
    b = re.sub(r"(?is)<(script|style).*?</\1>", " ", b); b = re.sub(r"\s+", " ", b); b = re.sub(r"(?i)<(?:/p|/div|/li|br|/h\d|/tr|/td|p|div|li)\b[^>]*>", "\n", b)
    return [y for y in (net(x) for x in b.split("\n")) if y]


def page(P, u):
    c, e, b = P.lire(urllib.parse.quote(B + u, safe=":/"), timeout=180)
    if c != 200 or len(b) < 150000:
        raise RuntimeError(f"cv : page inattendue, HTTP {c}, {len(b)} octets")
    return b.decode("utf-8", "replace")


def date(x):
    m = re.search(r"(\d{1,2}) de (\w+) de (\d{4})", x)
    return f"{m.group(3)}-{MOIS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}" if m and m.group(2).lower() in MOIS else None


def forme(n):
    if re.search(r"(?i)sucursal", n): return "Sucursal"
    if re.search(r"(?i)unipessoal", n): return "Sociedade unipessoal"
    if re.search(r"(?i)cooperativa|\bCRL\b", n): return "Cooperativa"
    if re.search(r"(?i)mutualidade", n): return "Mutualidade"
    if re.search(r"(?i)\b(?:lda|limitada)\b", n): return "Sociedade por quotas (Lda)"
    if re.search(r"(?i)\bs\.? ?a(?:\.? ?r\.? ?l)?\b\.?", n): return "Sociedade anónima"
    return None


def assembler(R):
    P = R.Poli(); o = []
    b = page(P, "Enderecos dos Bancos/Paginas/EnderecosFAQs.aspx")   # un panneau par institution : titre, puis siège, puis dirigeants (jamais gardés)
    for t, c in re.findall(r'(?is)<h4 class="panel-title">(.*?)</h4>(.*?)(?=<h4 class="panel-title">|$)', b):
        n = net(t); a = re.search(r"(?i)\(?\s*anterior(?:mente denominado)?\s+(.+?)\)(?:\s*-|\s*$)", n); liq = bool(re.search(r"(?i)liquida", n))
        l = lignes(c); s = next((re.sub(r"(?i)^sede\s*:\s*", "", x) for x in l if re.match(r"(?i)sede\s*:", x)), None); d = next((date(x) for x in l if re.match(r"(?i)data de constitui", x)), None)
        n = net(re.split(r"(?i)\s*-?\s*\(anterior|\s*-\s*em liquida", n)[0])
        if n:
            o.append([n, "autre" if liq else "actif", d, s[:150] if s else None, "em liquidação" if liq else "autorizada", net(a.group(1)) if a else None, None])
    k1 = len(o)
    b = page(P, "ifarc/Paginas/instituicoesrevogadas.aspx"); l = lignes(b); i = next(i for i, x in enumerate(l) if x.startswith("Nesta lista")); j = next((j for j, x in enumerate(l) if j > i and x.startswith("Partilhar")), len(l)); n = None
    for x in l[i + 1:j]:   # nom, puis l'acte d'autorisation, puis l'état
        if re.match(r"(?i)(?:autoriza|encerrad|data de estab|b\.? ?o\.)", x):
            if n and re.match(r"(?i)autoriza[çc][ãa]o|encerrad", x):
                o[-1][4] = x[:120].lower()
            continue
        n = net(re.split(r"\s*[-–]?\s*\(Sociedade em liquida", x)[0])
        if len(n) > 3:
            o.append([n, "autre", None, None, "autorização terminada", None, None])
    k2 = len(o)
    b = page(P, "Agentes prestadores de serviço de pagamento/Paginas/Agentes-Prestadores-de-Serviços-de-Pagamento-.aspx"); l = lignes(b)
    i = next(i for i, x in enumerate(l) if "inscritos no Banco de Cabo Verde" in x); j = next((j for j, x in enumerate(l) if j > i and x.startswith("Partilhar")), len(l)); inst = None; reste = []
    for x in l[i + 1:j]:
        if not re.search(r"\s[-–]\s", x):
            inst = x; reste.append(x); continue
        m = list(re.finditer(FORME + r"\s*[-–]\s", x + " "))
        if m:
            k = m[0].end(); n, a = net(x[:k]), net(x[k:])
        else:
            q = re.split(r"\s[-–]\s", x); u = 2 if len(q) > 2 else 1; n, a = net(" - ".join(q[:-u])), net(" - ".join(q[-u:]))
        o.append([n, "autre", None, a, "agente de serviços de pagamento", None, inst])
    print(f"[cv] {k1} institutions autorisées, {k2 - k1} autorisations terminées, {len(o) - k2} agents de paiement ; {len(reste)} lignes sans adresse (titres)", flush=True)
    if k1 < 15 or k2 - k1 < 20 or len(o) - k2 < 25:
        raise RuntimeError("cv : lecture incomplète")
    d = R.pd.DataFrame(o, columns=["nom", "statut", "date_debut", "x_adresse", "x_situation", "x_ancien_nom", "x_mandant"])
    d["nom"] = d["nom"].str.replace(r"\s+,", ",", regex=True).str.strip(" ,"); cle = d["nom"].map(lambda n: re.sub(r"[^A-Z0-9]", "", unicodedata.normalize("NFKD", n.upper()).encode("ascii", "ignore").decode()))
    d["numero"] = cle.map(lambda k: "BCV-" + hashlib.sha1(k.encode()).hexdigest()[:10]); d = d.drop_duplicates("numero").reset_index(drop=True)
    d["forme_brute"] = d["nom"].map(forme); d["individuelle"] = [False if f or s != "agente de serviços de pagamento" else None for f, s in zip(d["forme_brute"], d["x_situation"])]; d["forme_brute"] = d["forme_brute"].fillna("(entreprise, forme non précisée)")
    a = d["x_adresse"].fillna(""); d["ville"] = a.map(lambda x: next((v for v in VILLES if re.search(rf"\b{v}\b", x)), None)); d["x_region"] = a.str.extract(rf"[-–,]\s*({ILES})\W*$", expand=False).replace({"Boavista": "Boa Vista"})
    d["activite_brute"] = None; d["pays"] = "cv"; d["id"] = "cv:" + d["numero"]; d["source"] = S; d["licence"] = "publication officielle, licence non précisée"
    d = R.avec_ancienne("cv", d)
    print(f"[cv] total {len(d)} ; noms vides {int(d['nom'].isna().sum())} ; numéros en double {int(d['id'].duplicated().sum())} ; statuts {d['statut'].value_counts().to_dict()} ; formes {d['forme_brute'].value_counts().head(8).to_dict()} ; remplissage " + ", ".join(f"{c} {100 * d[c].notna().mean():.0f}%" for c in d.columns), flush=True)
    return d, reste, b


def sonde(R):
    d, r, b = assembler(R); R.pd.set_option("display.width", 400); R.pd.set_option("display.max_colwidth", 75)
    print("TITRES", r); print(d[d["source"] == S][["nom", "statut", "forme_brute", "ville", "x_region", "date_debut", "x_adresse", "x_situation", "x_ancien_nom", "x_mandant"]].to_csv(sep="|", index=False))
    print([(u, net(t)) for u, t in re.findall(r'(?s)<a\b[^>]*href="([^"]+)"[^>]*>(.*?)</a>', b) if re.search(r"(?i)termos|aviso legal|condi|disclaimer|privacidade|direitos", u + t)][:12]); print(re.findall(r"(?i)[^<>]{0,120}direitos reservados[^<>]{0,120}", b)[:3])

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


# Accord de Louis, 31.12.2026 à 18 h 02 (carte « Oui, ces cinq listes ») : lecture privée des listes PDF de transporteurs de l'IMT malgré son robots.txt.
# L'accord vaut pour ce seul site et pour ces listes (marchandises et voyageurs). Arrêt au premier refus ou captcha.
IMT_HOTE = "www.imt-ip.pt"
IMT = [("Transporte de mercadorias", "https://www.imt-ip.pt/wp-content/uploads/2026/10/Empresas_Mercadorias_30-09-2026OrdEmp-1.pdf"),
       ("Transporte público de passageiros", "https://www.imt-ip.pt/wp-content/uploads/2026/12/Empresas_PESPAS_Publico_OrdEmp.pdf"),
       ("Transporte particular de passageiros", "https://www.imt-ip.pt/wp-content/uploads/2026/11/Empresas_PESPAS_Particular_30-09-2026_OrdEmp.pdf")]


def imt_textes(R):
    """Texte de chaque liste, mise en page gardée."""
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    P = R.Poli(pause=2, accord=(IMT_HOTE,))
    for a, u in IMT:
        try:
            c, e, b = P.lire(u, timeout=300)
        except R.Refus as x:
            print("[pt] IMT arrêté :", x, flush=True); return
        if c != 200 or b[:4] != b"%PDF":
            print("[pt] IMT", a, "HTTP", c, len(b), "octets, pas un PDF, arrêt", flush=True); return
        open("/tmp/imt.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/imt.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace"); print("[pt] IMT", a, len(b), "octets,", t.count("\f"), "pages", flush=True)
        yield a, t


def sonde(R):
    for a, t in imt_textes(R):
        L = [l for l in t.replace("\f", "\n").split("\n") if l.strip()]; nb = re.findall(r"(?<!\d)\d{9}(?!\d)", t)
        print("lignes", len(L), "nombres de 9 chiffres", len(nb), "personnes morales", sum(map(nif_ok, nb)))
        for l in L[:6]:
            print("T|" + l[:220])
        for l in L[6:30] + L[4000:4015]:
            print("M|" + re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", l))[:220])


PM = re.compile(r"(?:[56]\d|7[12789]|9[0189])\d{7}")   # personnes morales et entités assimilées ; 1, 2, 3, 45, 70, 74, 75 et 8 : personnes physiques, successions, anciens indépendants


def nif_ok(n):
    if not PM.fullmatch(n):
        return False
    r = 11 - sum(int(c) * (9 - k) for k, c in enumerate(n[:8])) % 11
    return int(n[8]) == (0 if r >= 10 else r)


def net(x):
    x = re.sub(r"\s+", " ", str(x or "")).strip(" -,;"); return "" if x.lower() in ("nan", "none", "null") else x


class Cumul:
    def __init__(self):
        self.d = {}; self.exclus = 0

    def ajouter(self, nif, nom, src, rang, **k):
        nif = re.sub(r"\D", "", str(nif or "").split(".0")[0]) if not re.match(r"[A-Z]{2}\d", str(nif or "").strip()) or str(nif).strip()[:2] == "PT" else ""; nom = net(nom)
        if not nif_ok(nif):
            self.exclus += 1; return
        if len(nom) < 2 or not re.search(r"[^\W\d_]", nom):
            return
        v = self.d.setdefault(nif, {"nom": nom, "rang": -1, "src": set()}); v["src"].add(src)
        if rang > v["rang"]:
            v["nom"] = nom; v["rang"] = rang
        for a, b in k.items():
            if net(b) and (a not in v or rang >= v.get("_" + a, -1)):
                v[a] = net(b); v["_" + a] = rang


def grille(C, L, src, rang):
    """Tableau brut (listes de cellules) : trouve la ligne d'en-tête, puis le numéro et le nom de chaque bénéficiaire."""
    P = None; n = 0
    for l in L:
        l = ["" if x is None else str(x) for x in l]
        if P is None:
            m = [i for i, x in enumerate(l) if re.match(r"(?i)\s*(NIF|NIPC)\b", x)]; q = [i for i, x in enumerate(l) if re.search(r"(?i)nome do benef|designa[cç][aã]o|benefici[aá]rio|entidade p[uú]blica|denomina", x)]
            if m and q:
                P = [(i, min((j for j in q if j != i), key=lambda j: (abs(j - i), j < i))) for i in m]; continue
            k = [i for i, x in enumerate(l[:4]) if re.fullmatch(r"\d{9}(\.0)?", x.strip())]
            if k and len(l) > k[0] + 1 and re.search(r"[^\W\d_]{2}", l[k[0] + 1]):
                P = [(k[0], k[0] + 1)]
            else:
                continue
        for i, j in P:
            if len(l) > max(i, j):
                C.ajouter(l[i], l[j], src, rang); n += 1
    return n


def classeur(R, C, u, src, rang, prof=0):
    u = urllib.parse.quote(urllib.parse.unquote(u), safe=":/?=&+%")
    try:
        if not R.permis(u):
            print("[pt] interdit par robots.txt", u); return
        f = "/tmp/pt-classeur"; t = R.telecharger(u, f); av = len(C.d); n = 0; tete = open(f, "rb").read(60000)
        if tete[:5].lower().lstrip() in (b"<!doc", b"<html"):   # page intermédiaire : lien du fichier
            z = open(f, "rb").read().decode("utf8", "replace"); L = [x for x in re.findall(r'href="([^"]+)"', z) if re.search(r"(?i)[.](xlsx?|ods|pdf|zip)(\?|$)", x) and not re.search(r"(?i)formul", x)]; print("[pt] page", u[-60:], len(L), [x.rsplit("/", 1)[1][:50] for x in L][:5], flush=True)
            if not prof:
                for x in list(dict.fromkeys(L))[:3]:
                    classeur(R, C, urllib.parse.urljoin(u, x), src, rang, 1)
            return
        if tete[:4] == b"%PDF":
            import subprocess
            subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
            for m in re.finditer(r"(?<![\d.,])(\d{9})[ \t]+([^\W\d_][^\n]*?)(?=[ \t]{2,}|\n|[ \t]\d|$)", subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True).stdout.decode("utf8", "replace")):
                n += 1; C.ajouter(m.group(1), m.group(2), src, 0)
        elif tete[:2] == b"PK" and b"opendocument" in tete[:200]:
            import itertools
            for k, g in itertools.groupby(ods(f), key=lambda x: x[0]):
                n += grille(C, (l for _, l in g), src, rang)
        else:
            for d in R.pd.read_excel(f, sheet_name=None, header=None, dtype=str).values():
                n += grille(C, d.astype(object).where(d.notna(), "").values.tolist(), src, rang)
        print(f"[pt] {u.rsplit('/', 1)[1][:70]} : {t} o, {n} lignes, +{len(C.d) - av} entités, cumul {len(C.d)}", flush=True)
    except Exception as e:
        print("[pt] non lu", u[:140], type(e).__name__, str(e)[:120], flush=True)
    time.sleep(1)


def igf(R, C, connues=0):
    """IGF : toutes les subventions publiques reçues par des entités privées, une liste par an (loi 64/2013)."""
    U = "https://www.igf.gov.pt/subvencoes-publicas"; s, d, _ = lire(R, U, 5000000); t = d.decode("utf8", "replace"); L = []
    for h, x in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t):
        x = re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", x)).strip()
        if re.match(r"(?i)listagem (?:adicional )?das subven|subven[cç][oõ]es - \d", x):
            L.append(urllib.parse.urljoin(U, __import__("html").unescape(h)))
    L = list(dict.fromkeys(L)); print("[pt] IGF", s, len(L), "listes", flush=True)
    if connues > 150000:   # les listes des années closes sont déjà dans la base : seules les plus récentes sont relues
        L = L[:3]
    for i, u in enumerate(L):
        time.sleep(3); classeur(R, C, u, "IGF, subventions publiques", max(1, 12 - i // 2))


def devedores(R, C):
    import subprocess
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -y -qq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    for i in range(1, 7):
        u = f"https://static.portaldasfinancas.gov.pt/app/devedores_static/listaFC{i}.pdf"
        if not R.permis(u):
            return
        R.telecharger(u, "/tmp/dev.pdf"); t = subprocess.run(["pdftotext", "-layout", "/tmp/dev.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace"); av = len(C.d); n = 0
        for m in re.finditer(r"(?m)^\s*(\d{9})\s+(\S.*)$", t):
            n += 1; C.ajouter(m.group(1), m.group(2), "Autoridade Tributária, listes publiées", 5)
        print(f"[pt] liste AT {i} : {n} lignes, +{len(C.d) - av}", flush=True); time.sleep(1)


def marches(R, C):
    """Portal BASE (IMPIC), publication OCDS 38 du Data Registry (CC BY 4.0) : entités à NIPC valide."""
    import gzip
    u = "https://data.open-contracting.org/en/publication/38/download?name=full.jsonl.gz"
    if not R.permis(u):
        return
    R.telecharger(u, "/tmp/base.gz"); n = 0; av = len(C.d)
    with gzip.open("/tmp/base.gz", "rt", encoding="utf8", errors="replace") as f:
        for l in f:
            try:
                r = json.loads(l)
            except Exception:
                continue
            r = r.get("compiledRelease") or r; an = str(r.get("date") or "")[:4]; rg = min(9, max(0, int(an) - 2018)) if an.isdigit() else 0
            for p in (r.get("parties") or []) + [x for a in r.get("awards") or [] for x in a.get("suppliers") or []] + [x for x in (r.get("tender") or {}).get("tenderers") or []]:
                i = p.get("identifier") or {}; g = re.search(r"(?<!\d)(\d{9})(?!\d)", str(i.get("id") or p.get("id") or "")); a = p.get("address") or {}
                if g and (not i.get("scheme") or str(i["scheme"]).startswith("PT")):
                    n += 1; C.ajouter(g.group(1), p.get("name"), "Portal BASE (IMPIC), OCDS", rg, ville=a.get("locality"), cp=a.get("postalCode") if re.fullmatch(r"\d{4}-\d{3}", str(a.get("postalCode") or "")) else None)
    print(f"[pt] Portal BASE : {n} mentions, +{len(C.d) - av}, cumul {len(C.d)}", flush=True)


BUDGET = 4.2 * 3600
IMPIC = [(17, 1, "Alvará de empreiteiro de obras públicas"), (18, 1, "Alvará de empreiteiro de obras particulares"), (19, 1, "Certificado de empreiteiro de obras públicas"), (20, 1, "Certificado de empreiteiro de obras particulares"), (25, 1, "Licença de mediação imobiliária"), (23, 0, "Alvará ou certificado cancelado"), (27, 0, "Licença de mediação suspensa ou cancelada")]


def impic(R):
    """Entreprises licenciées par l'IMPIC : listes publiques, 20 par page."""
    U = IM + "ajax/call/impic_api/consultar/ajax/43"
    if not R.permis(U):
        return None
    P = R.Lente("pt-impic", [[o, 1] for o, _, _ in IMPIC], 1.05, BUDGET); N = {o: (a, n) for o, a, n in IMPIC}; vide = 0; E = P.e["vus"]
    while P.tour():
        o, p = P.e["file"].pop(0); P.attendre()
        for k in range(4):
            try:
                x = impic_page(R, IM + "pt-pt/consultar/empresas-titulares-de-alvara-de-empreiteiro-de-obras-publicas", o, 8, p, "43"); break
            except urllib.error.HTTPError as e:
                if e.code in (401, 403, 429) or k == 3:
                    P.e["file"].insert(0, [o, p]); P.stop(f"HTTP {e.code}")
            except Exception as e:
                if k == 3:
                    P.e["file"].insert(0, [o, p]); P.stop(type(e).__name__)
            time.sleep(15 * (k + 1))
        n = 0; T = re.search(r"(?i)(\d+)\s*registos|encontrad\w+\s+(\d+)|(\d+)\s*resultad", re.sub(r"<[^>]+>", " ", x))
        for l in re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x):
            c = re.findall(r"(?is)<td[^>]*>(.*?)(?=<td|$)", l); c = [[net(__import__("html").unescape(y)) for y in re.split(r"<[^>]+>", z)] for z in c]; c = [[y for y in z if y] for z in c]
            if len(c) < 4:
                continue
            n += 1; nif = "".join(c[1]); nom = " ".join(c[2]); m = c[3]
            if not nif_ok(nif):
                continue
            j = next((k for k, y in enumerate(m) if re.match(r"\d{4}-\d{3}", y)), None); v = E.setdefault(nif, {"nom": nom, "act": [], "cp": "", "ville": "", "rue": "", "lieu": "", "ok": 0}); a, lib = N[o]
            if lib not in v["act"]:
                v["act"].append(lib)
            v["ok"] = max(v["ok"], a)
            if j is not None:
                v["cp"] = m[j][:8]; v["ville"] = m[j][8:].strip(); v["rue"] = ", ".join(m[:j])[:200]
            if m and " - " in m[-1]:
                v["lieu"] = m[-1]
        if p == 1:
            q = re.sub(r"\s+", " ", MASQUE(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<table.*?</table>|<script.*?</script>", " ", x)))); print(f"[pt] IMPIC {o} : {n} lignes, total annoncé {[g for g in T.groups() if g] if T else None}, hors tableau {q[:160]}", flush=True)
        if n and p < 5000:
            P.e["file"].insert(0, [o, p + 1])
        else:
            print(f"[pt] IMPIC {o} fini à la page {p}, {len(E)} entreprises", flush=True)
    P.garder()


def licences(R):
    """Avancement de la lecture IMPIC ; ce qui est déjà lu sert même si le passage n'a pas suffi."""
    try:
        impic(R); fini = True
    except RuntimeError as e:
        print("[pt]", e, flush=True); fini = False
    e = R.r2_json("pt-impic-avance/etat.json") or {}
    return e.get("vus") or {}, fini


def tourisme(R):
    """Turismo de Portugal, données ouvertes (CC BY 4.0) : agences de voyages et agents d'animation touristique."""
    r = []
    for n, l, k, typ in (("AVT", 9, "NrRNAVT", "Agência de viagens e turismo"), ("AAT", 8, "NrRNAAT", "Agente de animação turística")):
        o = 0
        while True:
            u = f"https://geo.turismodeportugal.pt/server/rest/services/TDP/OpenData_{n}/MapServer/{l}/query?where=1%3D1&outFields={k},Denominacao,Endereco,CodigoPostal,LocalidadeCP,Concelho,Distrito&returnGeometry=false&orderByFields=OBJECTID&resultOffset={o}&resultRecordCount=2000&f=json"
            s, d, _ = lire(R, u, 50000000); L = [x["attributes"] for x in json.loads(d).get("features", [])] if s == 200 else []; time.sleep(1); o += len(L); r += [{**x, "k": f"RN{n}-{x[k]}", "typ": typ} for x in L if x.get(k)]
            if not L:
                print(f"[pt] tourisme {n} : {o} fiches ({s})", flush=True); break
    return r


SOC = re.compile(r"(?i)\b(lda|limitada|unipessoal|s\.?\s?a|s\.?g\.?p\.?s|crl|c\.r\.l|sociedade|cooperativa|e\.?m|associa[cç][aã]o|funda[cç][aã]o)\b\.?")


def recolte(R):
    pd = R.pd; import functools
    R.r2().download_file("openfirm-site", "_state/europe/pt/entreprises.parquet", "/tmp/av.parquet"); av = pd.read_parquet("/tmp/av.parquet"); C = Cumul(); LAT = "Autoridade Tributária, listes publiées"
    marches(R, C)
    for a, L in sorted(fichiers_at(R).items()):
        for u in L:
            if not re.search(r"(?i)agregad", u) and (a < 2015 or not re.search(r"(?i)e_beneficio|imposto_beneficio", u)):
                classeur(R, C, u, LAT, a - 2010 + 5)
    devedores(R, C)
    B = "https://portugal2020.pt/wp-content/uploads/"; F = "Portugal 2020 et 2030, opérations financées"
    for f in ("PT2020-Lista-Operacoes-a-publicar_Relat-Finais.xlsx", "REACT-EU-Lista-Operacoes-a-publicar_Relat-Finais.xlsx"):
        classeur(R, C, B + f, F, 10)
    for u in ("https://alentejo.portugal2030.pt/lista-de-operacoes-aprovadas/", "https://compete2030.gov.pt/operacoes/", "https://lisboa.portugal2030.pt/resultados/projetos-aprovados/", "https://sustentavel2030.gov.pt/operacoes-aprovadas/", "https://www.iapmei.pt/pt/sobre-o-iapmei/instrumentos-de-gestao/beneficios-concedidos-pelo-iapmei/"):
        s, d, _ = lire(R, u, 5000000); time.sleep(1); t = d.decode("utf8", "replace"); L = list(dict.fromkeys(urllib.parse.urljoin(u, __import__("html").unescape(x)) for x in re.findall(r'href="([^"]+)"', t)))
        L = [x for x in L if (re.search(r"(?i)[.](xlsx|xls|ods)(\?|$)", x)) and not re.search(r"(?i)formul|doac|azores|mapa|\.pdf", x)]; print("[pt]", u, s, len(L), "classeurs", [x.rsplit("/", 1)[1][:60] for x in L][:30], flush=True)
        for x in L:
            classeur(R, C, x, F if "2030" in u else "IAPMEI, aides accordées", 12)
        if "iapmei" in u:
            for x in re.findall(r'href="(/media/[^"]+(?:enefic|subvpub)[^"]*[.]pdf)"', t):
                classeur(R, C, "https://www.iapmei.pt" + x, "IAPMEI, aides accordées", 9)
    igf(R, C, int(av["source"].fillna("").str.contains("IGF, ").sum()))
    # ---- réunion avec la base connue : une ligne par NIPC
    TT = tourisme(R); d = av[~av["source"].fillna("").eq("Turismo de Portugal, données ouvertes")] if len(TT) > 12000 else av; d = d.copy(); g = d["numero_registre"].fillna("").str.extract(r"(?<!\d)(\d{9})(?!\d)")[0].fillna(""); lettre = d["numero_registre"].fillna("").str.contains(r"(?i)(?:^|[ -])(?!PT)[A-Z]{2}-(?!NIPC|NIF)", regex=True)
    print("[pt] préfixes", d["numero_registre"].fillna("").str.extract(r"^([A-Z]+-[A-Z]+)")[0].value_counts().head(8).to_dict(), "personnes physiques", int(g.str.match(r"[123]").sum()), flush=True)
    ok = g.map(nif_ok) & ~lettre; d["_nif"] = g.where(ok, ""); d.loc[g.str.match(r"(?:[1238]|45)") & ~ok, "numero_registre"] = None
    S = {}; [S.setdefault(n, set()).update(re.split(r" \+ ", s)) for n, s in zip(d["_nif"], d["source"].fillna("")) if n]
    v = d[d["_nif"].ne("")].copy(); reste = d[d["_nif"].eq("")].drop(columns="_nif"); v["_l"] = v["lei"].isna(); v = v.sort_values("_l", kind="stable").groupby("_nif", sort=False).first(); base = v.to_dict("index"); print(f"[pt] base d'avant {len(av)} : {int(ok.sum())} avec NIPC valide, {len(base)} NIPC différents, {len(reste)} sans", flush=True)
    LI, fini = licences(R); O = []; act = av.set_index("id")
    for n in dict.fromkeys(list(base) + list(C.d) + list(LI)):
        b = base.get(n) or {}; c = C.d.get(n) or {}; l = LI.get(n) or {}; t = lambda x: None if x is None or x != x or x == "" else x
        src = {x for x in S.get(n, set()) if x and not x.startswith("IMPIC, ")} | set(c.get("src") or ()) | ({"IMPIC, entreprises licenciées"} if l else set())
        fb = t(b.get("forme_brute")); fb = None if fb and fb.startswith("(") else fb
        O.append({"numero": n, "nom": c.get("nom") or l.get("nom") or b.get("nom"), "forme_brute": fb, "statut": "actif" if l.get("ok") else "autre" if not t(b.get("statut")) or b["statut"] == "actif" and fini and not any("GLEIF" in x for x in S.get(n, ())) else b["statut"], "date_debut": t(b.get("date_debut")), "date_fin": t(b.get("date_fin")),
                  "code_postal": l.get("cp") or t(b.get("code_postal")) or c.get("cp"), "ville": l.get("ville") or t(b.get("ville")) or c.get("ville"), "activite_brute": " ; ".join(l["act"]) if l else t(b.get("activite_brute")), "source": " + ".join(sorted(src)), "licence": "sources réunies : CC BY 4.0 (BASE/OCDS, Turismo de Portugal), CC0 (LEI), TED (réutilisation autorisée) ; listes officielles sans licence précisée", "lei": t(b.get("lei")), "numero_registre": n,
                  "x_adresse": l.get("rue") or None, "x_region": l.get("lieu") or None, "x_activites": " ; ".join(l["act"]) if l else None})
    o = pd.DataFrame(O); T = TT; norme = lambda s: re.sub(r"\W+", "", re.sub(r"(?i)\b(unipessoal|lda|limitada|sa|s\.a\.?)\b", "", str(s))).upper(); idx = {}
    for i, x in enumerate(o["nom"]):
        idx.setdefault(norme(x), []).append(i)
    anciens = {norme(x) for x in reste["nom"].fillna("") if len(norme(x)) > 3}; plus = {}; lies = 0; cl = {c: o.columns.get_loc(c) for c in o.columns}
    for x in T:
        nom = net(x.get("Denominacao")); k = norme(nom); h = idx.get(k) or []
        if len(k) < 4 or not SOC.search(nom):
            continue
        cp = net(x.get("CodigoPostal"))[:8]; rue = net(x.get("Endereco")); vi = net(x.get("LocalidadeCP")); lieu = " - ".join(y for y in (net(x.get("Concelho")), net(x.get("Distrito"))) if y)
        if len(h) == 1:
            lies += 1; i = h[0]
            for c, y in (("code_postal", cp), ("ville", vi), ("x_adresse", rue), ("x_region", lieu), ("activite_brute", x["typ"]), ("x_activites", x["typ"])):
                if y and pd.isna(o.iat[i, cl[c]]):
                    o.iat[i, cl[c]] = y
        elif not h and k not in anciens:
            plus.setdefault(k, {"numero": x["k"], "nom": nom, "statut": "autre", "code_postal": cp or None, "ville": vi or None, "activite_brute": x["typ"], "source": "Turismo de Portugal, données ouvertes", "licence": "CC BY 4.0", "numero_registre": None, "x_adresse": rue or None, "x_region": lieu or None, "x_activites": x["typ"]})
    print(f"[pt] tourisme : {lies} fiches rattachées par le nom, {len(plus)} sociétés ajoutées", flush=True)
    o = pd.concat([o, pd.DataFrame(list(plus.values()))], ignore_index=True); o["pays"] = "pt"; o["id"] = "pt:" + o["numero"]; o["individuelle"] = False
    connus = set(o["nom"].map(norme)); r = reste[~(reste["numero_registre"].isna() & reste["nom"].map(norme).isin(connus) & reste["lei"].isna())]; r = r[~r["id"].isin(set(o["id"]))]
    o = pd.concat([o, r], ignore_index=True).drop_duplicates("id"); print(f"[pt] {len(o)} lignes ; {len(reste) - len(r)} lignes sans numéro retrouvées par le nom ; numéros écartés {C.exclus} ; code postal {int(o['code_postal'].notna().sum())}, ville {int(o['ville'].notna().sum())}, noms vides {int(o['nom'].isna().sum())}, premiers chiffres {o['numero'].str[0].value_counts().head(8).to_dict()}", flush=True)
    print("[pt] sources", {k: int(o["source"].fillna("").str.contains(k, regex=False).sum()) for k in ("BASE", "OCDS", "TED", "GLEIF", "Autoridade", "2020", "IGF", "IAPMEI", "IMPIC, ", "Turismo")}, flush=True)
    R.ecrire("pt", o, {"source": "Listes officielles réunies par NIPC : Portal BASE, Autoridade Tributária, fonds européens, IGF, IMPIC, Turismo de Portugal, TED, LEI", "licence": "CC BY 4.0, CC0, TED ; listes officielles sans licence précisée", "lu_le": time.strftime("%Y-%m-%d"), "partiel": True, "note": "le registre national n'est pas public en masse ; situation connue seulement pour les titulaires d'une licence IMPIC en vigueur"})
    if fini:
        R.r2().delete_object(Bucket="openfirm-site", Key="_state/europe/pt-impic-avance/etat.json")

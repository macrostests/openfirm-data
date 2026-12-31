"""Guatemala : listes officielles d'entreprises."""
import collections, html as H, json, re, urllib.parse


def liens(t, u):
    return sorted({(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(b))).strip()[:50], urllib.parse.urljoin(u, H.unescape(a))[:170]) for a, b in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', t)})


def essai(P, u, f, **k):
    try:
        c, e, b = P.lire(u, timeout=60, **k); print(f"[gt] {u[:170]} HTTP {c} {e.get('Content-Type')} {len(b)}", flush=True)
        if c == 200:
            f(b)
        return b if c == 200 else None
    except Exception as x:
        print(f"[gt] {u[:170]} {type(x).__name__} {str(x)[:140]}", flush=True)


def page(u, motif=None, n=70):
    def f(b):
        t = b.decode("utf-8", "replace"); L = liens(t, u); print("   titre", re.findall(r"(?s)<title[^>]*>(.*?)</title>", t)[:1], len(L), "liens", [x for x in L if not motif or re.search(motif, " ".join(x), re.I)][:n], "scripts", re.findall(r'<script[^>]+src=["\']([^"\']+)', t)[-6:], flush=True)
    return f


def ckan(b):
    j = json.loads(b); r = j["result"]; print("   total", r["count"], flush=True)
    for d in r["results"]:
        print("   -", d.get("name", "")[:90], "|", (d.get("organization") or {}).get("name"), "|", d.get("license_id"), "|", [(x.get("format"), x.get("size"), (x.get("name") or "")[:40], (x.get("url") or "")[-90:]) for x in d.get("resources", [])][:3], flush=True)


def noms(u, m=None, n=200):   # adresses seules, compactes
    def f(b):
        t = b.decode("utf-8", "replace"); L = sorted({(x[0][:45], x[1].replace("https://", "")) for x in liens(t, u) if not m or re.search(m, " ".join(x), re.I)})
        for i in range(0, min(len(L), n), 6):
            print("   ", " | ".join(f"{a} > {c}" for a, c in L[i:i + 6]), flush=True)
    return f


def wp(b):
    for d in json.loads(b):
        print("   ", (d.get("date") or "")[:10], d.get("mime_type") or d.get("subtype") or d.get("type"), H.unescape((d.get("title") or {}).get("rendered", "") if isinstance(d.get("title"), dict) else str(d.get("title")))[:80], (d.get("source_url") or d.get("url") or d.get("link") or "").replace("https://", "")[:150], flush=True)


def tableur(b, R):   # feuilles, dimensions et en-têtes ; les valeurs sont masquées
    import io
    import subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl", "xlrd"], check=False)
    try:
        S = R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str)
    except Exception as e:
        print("   illisible", type(e).__name__, str(e)[:100], b[:4], flush=True); return
    for k, d in list(S.items())[:12]:
        print("   feuille", R.masque(k), d.shape, "remplissage", [int(d[c].notna().sum()) for c in d.columns[:14]], "distincts", [int(d[c].nunique()) for c in d.columns[:14]], flush=True)
        for i in range(min(4, len(d))):
            print("      ligne", i, [R.masque(x)[:28] for x in d.iloc[i].tolist()[:14]], flush=True)


def pdf(b, R, pages=2):   # nombre de pages, forme des premières lignes, comptes
    import subprocess
    if not b[:5].startswith(b"%PDF"):
        print("   pas un PDF", b[:4], flush=True); return ""
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/gt.pdf", "wb").write(b); i = subprocess.run(["pdfinfo", "/tmp/gt.pdf"], capture_output=True, text=True).stdout
    t = subprocess.run(["pdftotext", "-layout", "/tmp/gt.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); L = [l for l in t.splitlines() if l.strip()]
    print("  ", re.findall(r"(?:Pages|CreationDate|ModDate):\s*(.*)", i), "lignes", len(L), "avec NIT", sum(bool(re.search(r"\b\d{4,9}-?[\dK]\b", l)) for l in L), "S.A.", len(re.findall(r"SOCIEDAD\s+AN[OÓ]NIMA|S\.\s?A\.", t, re.I)), flush=True)
    for p in t.split("\f")[:pages]:
        for l in [l for l in p.splitlines() if l.strip()][:12]:
            print("     ", re.sub(r"[^\W\d_]", "a", re.sub(r"\d", "9", l))[:200], flush=True)
    return t


def entete(b, R):   # ligne de titres (textes généraux) : la première ligne qui a au moins trois cellules courtes, sans chiffre
    import io, subprocess, sys
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "openpyxl", "xlrd"], check=False)
    for k, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
        for i in range(min(12, len(d))):
            L = [str(x) for x in d.iloc[i].dropna()]
            if len(L) >= 3 and re.search(r"(?i)nombre|direcci|empresa|registro|licencia|titular|establecim", " ".join(L)):
                print("   titres, ligne", i, [re.sub(r"\s+", " ", x)[:40] for x in L], "suite", [[R.masque(x)[:45] for x in d.iloc[j]] for j in (i + 1, i + 50) if j < len(d)], flush=True); break


def forme(u, n=60):   # structure d'une page : champs, scripts, liens ; texte général seulement
    def f(b):
        t = b.decode("utf-8", "replace"); x = re.sub(r"(?s)<(script|style|table)[ >].*?</\1>", "", t); L = liens(t, u)
        print("   titre", re.findall(r"(?s)<title[^>]*>(.*?)</title>", t)[:1], "lignes", len(re.findall("<tr", t)), "champs", [q[:160] for q in re.findall(r"<(?:form|input|select|iframe|button)[^>]*>", x) if "VIEWSTATE" not in q][:20], "captcha", bool(re.search("captcha|turnstile", t, re.I)), "scripts", re.findall(r'<script[^>]+src=["\']([^"\']+)', t)[-12:], "texte", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()[:900], flush=True)
        for i in range(0, min(len(L), n), 8):
            print("   ", " | ".join(f"{a} > {c}" for a, c in L[i:i + 8]), flush=True)
    return f


E = "https://edictos.registromercantil.gob.gt/"


def poste(P, chemin, q, timeout=300):   # recherche publique du site des edictos ; rend la liste ou None
    c, e, b = P.lire(E + "api/v1/" + chemin, data=json.dumps(q).encode(), entetes={"Content-Type": "application/json", "Accept": "application/json"}, timeout=timeout)
    if c != 200:
        print("   HTTP", c, len(b), flush=True); return None
    j = json.loads(b); L = j.get("edictos_diarios") if isinstance(j, dict) else None
    print("  ", {k: v for k, v in q.items() if v is not None}, "octets", len(b), "clés", list(j)[:6] if isinstance(j, dict) else type(j).__name__, "lignes", None if L is None else len(L), flush=True)
    return L


def gabarit(T, seuil=0.6):   # texte type : seuls les mots présents dans la plupart des avis du même genre sont montrés
    import collections
    C = collections.Counter(w for t in T for w in set(re.findall(r"[^\W\d_]+", t))); out = []
    for t in T[:3]:
        t = re.split(r"(?i)(?:registrador|licenciad|lic\.|notari)", t)[0]
        out.append(re.sub(r"(?:~ ?)+", "~ ", re.sub(r"[^\W\d_]+", lambda m: m.group(0) if C[m.group(0)] >= seuil * len(T) and len(T) > 7 else "~", re.sub(r"\d", "9", re.sub(r"\s+", " ", t))))[:1500])
    return out


def sonde(R):
    import collections
    P = R.Poli(); T = collections.defaultdict(list); A = {}
    for d in ("15/02/2018", "13/02/2019", "12/02/2020", "10/02/2021", "09/02/2022", "15/02/2023", "14/02/2024", "12/02/2025", "11/02/2026", "10/11/2026"):
        try:
            L = poste(P, "busca_edictos", {"cod_edicto": None, "status": None, "fecha_inicio": d, "fecha_fin": d, "texto_busqueda": None})
        except R.Refus as r:
            print("  ", r, flush=True); break
        except Exception as r:
            print("  ", type(r).__name__, str(r)[:200], flush=True); continue
        C = collections.Counter(re.sub(r"\s+", " ", str(x["titulo_edicto"])) for x in L or []); print("   ", d[-4:], [(k[:60], v) for k, v in C.most_common(14) if v > 1], "titres rares", sum(v == 1 for v in C.values()), flush=True)
        for x in L or []:
            T[re.sub(r"\s+", " ", str(x["titulo_edicto"]))].append(str(x["edicto"]))
    try:
        L = poste(P, "busca_edictos", {"cod_edicto": None, "status": None, "fecha_inicio": "02/11/2026", "fecha_fin": "08/11/2026", "texto_busqueda": None}); print("   semaine", len(L or []), "distincts", len({x["id_edicto_firma"] for x in L or []}), collections.Counter(x["fecha_publicacion"][:5] for x in L or []), flush=True)
    except Exception as r:
        print("  ", type(r).__name__, str(r)[:200], flush=True)
    for k, v in sorted(T.items(), key=lambda q: -len(q[1]))[:12]:
        if len(v) > 7:
            print("  ##", k[:70], len(v), "longueur", sorted(map(len, v))[len(v) // 2], flush=True)
            for g in gabarit(v):
                print("     ", g, flush=True)


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

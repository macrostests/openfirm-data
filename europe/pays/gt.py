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


def sonde(R):
    P = R.Poli(); B = "https://principal.registromercantil.gob.gt/"
    for f in ("datosestadisticos/ESTADISTICAS_DE_SOCIEDADES_Tabla.xlsx", "datosestadisticos/ESTADISTICAS_DE_EMPRESAS_Tabla.xlsx", "datosestadisticos/ESTADISTICAS_DE_OPERACIONES_REGISTRALES_Tabla.xlsx", "wp-content/uploads/datosestadisticos/datos_estadisticos_anteriores.xls"):
        essai(P, B + f, lambda b: tableur(b, R))
    for h in (B + "guias/", B + "tramites/", "https://sedevirtual.registromercantil.gob.gt/"):
        essai(P, h, noms(h, n=60))
    for h in ("https://medicamentos.mspas.gob.gt/", "https://medicamentos.mspas.gob.gt/index.php/consultas/listados", "https://www.ingecop.gob.gt/", "https://ingecop.gob.gt/", "https://inacop.gob.gt/"):
        essai(P, h, noms(h, r"list|direct|empres|registr|establecim|licenc|autoriz|consult|farmac|descarg|cooperat", 90))
    S = "https://portal.sat.gob.gt/portal/"
    for q in ("agentes-de-retencion-iva-2", "terceros-autorizados", "auxiliares-de-la-funcion-publica-aduanera", "operador-economico-autorizado-2", "operador-economico-autorizado", "union-aduanera"):
        essai(P, S + "project/" + q + "/", noms(S, r"\.(pdf|xlsx?|csv|zip|ods)|list|consulta-de|agente|importador", 60))


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

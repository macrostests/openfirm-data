"""Trinité-et-Tobago : Gazette officielle, avis de la loi sur les sociétés (radiation, dissolution)."""
import re, html, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[tt] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[tt] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[tt] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def journal(R):   # cause exacte d'un robots.txt illisible : code ou erreur, sans autre demande
    import urllib.request
    o = urllib.request.urlopen

    def f(q, *a, **k):
        u = q if isinstance(q, str) else q.full_url
        try:
            r = o(q, *a, **k)
            if u.endswith("/robots.txt"):
                print("   robots", u, r.status, r.headers.get("Content-Type"))
            return r
        except Exception as e:
            if u.endswith("/robots.txt"):
                print("   robots", u, type(e).__name__, str(e)[:200])
            raise
    urllib.request.urlopen = f


S_MTI = "Trinité-et-Tobago, concessionnaires de véhicules enregistrés (Ministry of Trade, Investment and Tourism)"


def recolte(R):
    P = R.Poli(); c, e, b = P.lire("https://mtti.gov.tt/registered-dealers-tnt/"); x = b.decode("utf8", "replace"); net = lambda q: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", q))).strip(" ,;")
    l = [[net(q) for q in re.findall(r"(?s)<td[^>]*>(.*?)</td>", z)] for z in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]; l = [q for q in l if len(q) == 4 and q[0] and q[3].isdigit()]
    if c != 200 or len(l) < 200:
        raise RuntimeError(f"tt : HTTP {c}, {len(l)} lignes, page jugée incomplète")
    d = R.pd.DataFrame(l, columns=["nom", "a", "ville", "n"]).drop_duplicates("n"); so = d["nom"].str.contains(r"(?i)\b(?:ltd|limited|llc|inc)\b"); d["numero"] = "MTI-" + d["n"]; d["pays"] = "tt"; d["id"] = "tt:" + d["numero"]
    d["ville"] = d["ville"].where(d["ville"].ne("")); d["statut"] = "actif"; d["individuelle"] = [False if q else None for q in so]; d["x_adresse"] = d["a"].where(so); d["activite_brute"] = "Foreign used vehicle dealer"; d["source"] = S_MTI; d["licence"] = "publication officielle, licence non précisée"
    d = R.avec_ancienne("tt", d.drop(columns=["a", "n"]))
    R.ecrire("tt", d, {"source": S_MTI, "licence": "publication officielle, licence non précisée", "lu_le": R.time.strftime("%Y-%m-%d"), "partiel": True, "note": "petite liste officielle ; le registre des sociétés et la Gazette ne sont pas lus"})


def sonde(R):   # relecture de la base écrite, sans demande au site
    R.r2().download_file("openfirm-site", "_state/europe/tt/entreprises.parquet", "/tmp/a.parquet"); d = R.pd.read_parquet("/tmp/a.parquet"); print(len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict(), d["individuelle"].value_counts(dropna=False).to_dict()); print({c: round(float(d[c].notna().mean()), 2) for c in d.columns}, "doublons id", int(d["id"].duplicated().sum()), "nom", int(d["nom"].duplicated().sum()))
    e = d[d["individuelle"].ne(True)]; print("villes", d["ville"].value_counts().head(12).to_dict()); print(e.sample(min(70, len(e)), random_state=3)["nom"].tolist())
    for s, g in e.groupby("source"):
        print(s[:40], g.sample(min(40, len(g)), random_state=5)["nom"].tolist())

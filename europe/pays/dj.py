"""Djibouti : recherche de listes officielles d'entreprises."""
import json, re, urllib.parse

MOTS = ["liste entreprises", "annuaire", "immatricul", "attributaire", "agrement", "fournisseurs", "societes", "repertoire"]


def explore(R, P, base, mots):
    try:
        c, e, b = P.lire(base, timeout=40)
    except R.Refus as x:
        print("REFUS", x); return
    except Exception as x:
        print("ECHEC", base, type(x).__name__, str(x)[:120]); return
    t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    L = sorted({urllib.parse.urljoin(base, x) for x in re.findall(r"""href=["']([^"'#]+)""", t)})
    L = [x for x in L if not re.search(r"\.(css|js|png|jpe?g|svg|ico|woff2?)(\?|$)|wp-json|xmlrpc|feed|^mailto|^tel|^java", x)]
    print("==", base, c, len(b), (ti.group(1).strip()[:90] if ti else ""), len(L), "liens"); print("  ", " | ".join(x.replace(base, "/") for x in L[:110])[:4500])
    if "wp-content" not in t:
        return
    vu = set()
    for genre in ("media", "posts", "pages"):
        for m in mots:
            try:
                c, e, b = P.lire(f"{base}wp-json/wp/v2/{genre}?per_page=60&_fields=date,link,source_url,title&search=" + urllib.parse.quote(m), timeout=60)
                j = json.loads(b)
            except R.Refus as x:
                print("REFUS", x); return
            except Exception as x:
                print("  wp", genre, m, type(x).__name__); return
            if not isinstance(j, list):
                print("  wp", genre, c, str(j)[:120]); return
            for q in j:
                u = q.get("source_url") or q.get("link")
                if u in vu or re.search(r"\.(png|jpe?g|webp|svg|mp4)$", u):
                    continue
                vu.add(u); print("  ", genre, e.get("X-WP-Total"), q["date"][:10], u.replace(base, "/")[:170])


def page(R, P, u, n=3500, tous=False):
    try:
        c, e, b = P.lire(u, timeout=90)
    except R.Refus as x:
        print("REFUS", x); return ""
    except Exception as x:
        print("ECHEC", u, type(x).__name__, str(x)[:120]); return ""
    t = b.decode("utf-8", "replace"); L = sorted({urllib.parse.urljoin(u, x) for x in re.findall(r"""(?:href|src|action)=["']([^"'#]+)""", t)})
    x = re.sub(r"(?is)<(script|style|svg|header|footer|nav)[^>]*>.*?</\1>", " ", t); x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))
    print("==", u, c, e.get("Content-Type"), len(b), "tables", t.count("<table"), "tr", t.count("<tr"), "ajax", sorted(set(re.findall(r"[\w/.:-]*(?:ajax|api/|directory|listing|airtable|forms)[\w/.?=-]*", t)))[:15])
    L = [y for y in L if re.search(r"(?i)\.(pdf|xlsx?|csv|docx?)|annu|entrepr|list|electo|repert|membre|annonce|soci|directory|iframe|embed|google|ressort|btp", y) and not re.search(r"fonts\.g|\.css|\.js", y)] if not tous else L
    print("  LIENS", " | ".join(L)[:3500]); print("  TEXTE", x[:n]); return t


def pdf(b, f="/tmp/dj.pdf"):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(f, "wb").write(b); return subprocess.run(["pdftotext", "-layout", f, "-"], capture_output=True).stdout.decode("utf-8", "replace")


def etat(R, cc):
    import io
    try:
        o = R.r2().get_object(Bucket="openfirm-site", Key=f"_state/europe/{cc}/entreprises.parquet")["Body"].read(); d = R.pd.read_parquet(io.BytesIO(o)); print("BASE", cc, len(d), d["statut"].value_counts().to_dict(), d["source"].value_counts().head(15).to_dict(), d["licence"].value_counts().head(8).to_dict()); return d
    except Exception as x:
        print("BASE", cc, type(x).__name__, str(x)[:120])


def sonde(R):
    P = R.Poli()
    for u, a, z in [("https://banque-centrale.dj/les-etablissements-agrees/", "", 14000), ("https://banque-comores.km/page/show/etablissements-de-credit", "", 9000), ("https://banque-comores.km/page/show/intermediaires-financiers", "", 9000)]:
        try:
            c, e, b = P.lire(u); t = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style)[^>]*>.*?</\1>", " ", t); x = re.sub(r"<[^>]+>", "|", x); x = re.sub(r"[\s|]*\|[\s|]*", " | ", x)
            print("==", u, c, len(x), [y for y in re.findall(r"""href=["']([^"'#]+)""", t) if re.search(r"(?i)\.(pdf|xlsx?|docx?)", y)][:20]); h = x.rfind("agréés") if "dj/" in u else 2000
            for j in range(1500, min(len(x), z), 1000):
                print(x[j:j + 1000])
        except Exception as y:
            print(type(y).__name__, str(y)[:200])

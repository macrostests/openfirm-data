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


def sonde(R):
    P = R.Poli(); t = page(R, P, "https://www.journalofficiel.dj/mentions-legales", 100)
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style|svg)[^>]*>.*?</\1>", " ", t)))
    for m in re.finditer(r"(?i)r[ée]utilis|extraction|automatis|robot|aspir", x):
        print("  CGU ...", x[max(0, m.start() - 150):m.start() + 350])
    for u in ["https://www.journalofficiel.dj/wp-content/uploads/2025/04/Rapport_Annuel_CNMP_2024_FINAL.pdf", "https://ccd.dj/wp-content/uploads/2022/06/Annuaire_Statistique_2021.pdf", "https://ccd.dj/wp-content/uploads/2022/06/prestataires-de-services.pdf", "https://ccd.dj/wp-content/uploads/2022/06/Panorama_du_secteur_prive_2021.pdf"]:
        try:
            c, e, b = P.lire(u); print("==", u, c, e.get("Content-Type"), len(b))
            if b[:4] == b"%PDF":
                y = pdf(b); L = y.splitlines(); print("  lignes", len(L)); print("\n".join(L[:12]))
                k = [n for n, l in enumerate(L) if re.search(r"(?i)attributaire|titulaire|entreprises? retenue|raison sociale|nombre d.entreprises|immatricul", l)]; print("  occurrences", len(k))
                for n in k[:12]:
                    print("   --", n, " / ".join(re.sub(r"\s{2,}", "  ", l) for l in L[n:n + 5])[:420])
        except Exception as z:
            print(type(z).__name__, str(z)[:200])
    for u in ["https://e-guichet.net/", "https://www.instad.dj/"]:
        try:
            c, e, b = P.lire(u); t = b.decode("utf-8", "replace")
            for j in re.findall(r"""<script[^>]*src=["']([^"']+)""", t)[:6]:
                c, e, b = P.lire(urllib.parse.urljoin(u, j)); z = b.decode("utf-8", "replace"); print("JS", j, len(z)); print("  ", sorted(set(re.findall(r"""["'`](/?(?:api|public|search|recherche|annuaire|entrepr|verif|societ|data|publication|recensement)[\w/${}.?=&-]*)["'`]""", z)))[:80], sorted(set(re.findall(r"https?://[\w.:/-]+", z)))[:40], sorted(set(re.findall(r"""path:\s*["']([^"']+)""", z)))[:80])
        except Exception as z:
            print(type(z).__name__, str(z)[:200])

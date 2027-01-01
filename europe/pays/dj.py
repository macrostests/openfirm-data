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


def sonde(R):
    P = R.Poli()
    for s in ["https://guichet-unique-djib.com/", "https://www.guichet-unique.dj/", "https://www.odpic.dj/", "https://odpic.dj/", "https://ccd.dj/", "https://www.journalofficiel.dj/", "https://www.instad.dj/", "https://instad.dj/", "https://www.djiboutinvest.com/", "https://anpi.dj/", "https://dpfza.gov.dj/", "https://www.dpfza.gov.dj/", "https://banque-centrale.dj/", "https://www.budget.gouv.dj/", "https://budget.gouv.dj/", "https://cnmp.dj/", "https://economie.gouv.dj/", "https://www.commerce.gouv.dj/", "https://www.impots.dj/", "https://douanes.dj/"]:
        explore(R, P, s, MOTS)

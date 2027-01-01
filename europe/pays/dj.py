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


def sonde(R):
    P = R.Poli()
    for u, n in [("https://ccd.dj/annuaire-des-entreprises/", 4000), ("https://ccd.dj/gestion-et-developpement-dentreprises/developper-votre-activite-commerciale/acceder-a-nos-fichiers-dentreprises/", 3000), ("https://ccd.dj/formulaire-annuaire-des-entreprises/", 1500),
                 ("https://ccd.dj/elections-ccd-2024-1er-affichage-des-listes-electorales/", 3000), ("https://ccd.dj/elections-ccd-2024-cloture-des-inscriptions-sur-les-listes-electorales/", 3000), ("https://ccd.dj/recensement-des-entreprises-du-btp/", 2500),
                 ("https://ccd.dj/annonce-importante-professionnels-du-btp-a-djibouti-rejoignez-le-repertoire-national-numerique/", 2500), ("https://ccd.dj/la-sgtd-et-la-ccd-presentent-la-plateforme-fournisseurs-aux-operateurs-economiques-plateforme-fournisseurs-la-sgtd-et-la-ccd-reunissent-une-centaine-doperateurs-au/", 2500),
                 ("https://www.journalofficiel.dj/annonces", 3500), ("https://www.journalofficiel.dj/mentions-legales", 4000), ("https://www.journalofficiel.dj/parutions", 1500), ("https://e-guichet.net/", 1500), ("https://cnss.dj/", 1500), ("https://odpic.dj/presentation-du-registre-de-commerce-et-des-societes-rcs/", 2500), ("https://dpfza.gov.dj/services/fz-company-registration/", 1000)]:
        page(R, P, u, n)
    page(R, P, "https://www.instad.dj/", 500, True)
    try:
        for m in ("elector", "electorales", "annuaire", "btp", "entreprise", "liste"):
            for g in ("media", "pages"):
                c, e, b = P.lire(f"https://ccd.dj/wp-json/wp/v2/{g}?per_page=100&_fields=date,link,source_url&search={m}"); print(m, g, c, e.get("X-WP-Total"), [q.get("source_url") or q["link"] for q in json.loads(b) if not re.search(r"(?i)\.(png|jpe?g|webp)$", q.get("source_url") or "")][:40])
        c, e, b = P.lire("https://ccd.dj/wp-json/"); j = json.loads(b); print(j["namespaces"]); print([x for x in j["routes"] if re.search(r"(?i)direct|listing|annu|entrep|business|table", x)][:40])
        c, e, b = P.lire("https://ccd.dj/wp-json/wp/v2/types"); print({k: v.get("rest_base") for k, v in json.loads(b).items()})
    except Exception as x:
        print(type(x).__name__, x)

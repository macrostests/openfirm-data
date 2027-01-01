"""Comores : recherche de listes officielles d'entreprises."""
import importlib.util, os


def voisin(n):
    s = importlib.util.spec_from_file_location("pays_" + n, os.path.join(os.path.dirname(os.path.abspath(__file__)), n + ".py")); o = importlib.util.module_from_spec(s); s.loader.exec_module(o); return o


def sonde(R):
    import json, re
    D = voisin("dj"); P = R.Poli()
    D.page(R, P, "https://uccia.km/fr/services-aux-entreprises/services-annuaire-des-entreprises", 3000, True); D.page(R, P, "https://uccia.km/fr/services-aux-entreprises/observatoire-economique", 1500); D.page(R, P, "https://uccia.km/fr/services-aux-entreprises/exporter-des-comores-capex", 1500)
    try:
        for m in ("marches", "liste", "attribu", "entreprises", "contribuables", "exoneration", "contrat"):
            c, e, b = P.lire(f"https://finances.gouv.km/wp-json/wp/v2/media?per_page=100&_fields=date,source_url&search={m}"); print(m, c, e.get("X-WP-Total"), [q["source_url"].split("uploads/")[-1] for q in json.loads(b) if not re.search(r"(?i)\.(png|jpe?g|webp)$", q["source_url"])][:60])
    except Exception as x:
        print(type(x).__name__, str(x)[:150])
    for u in ["https://finances.gouv.km/wp-content/uploads/2026/12/Liste-des-marches-et-beneficiaires-effectifs-2025-2026.pdf", "https://finances.gouv.km/wp-content/uploads/2026/02/Rapport-sur-les-Depenses-Fiscales-2024-1-1-5.pdf"]:
        try:
            c, e, b = P.lire(u); y = D.pdf(b); L = y.splitlines(); print("==", u, c, len(b), "lignes", len(L)); print("\n".join(l[:230] for l in L[:45]))
        except Exception as x:
            print(type(x).__name__, str(x)[:150])

# Mariannes du Nord : annuaire public du registre des sociétés (efs.registrar.cnmi.gov, robots.txt : tout permis), complété par les listes fédérales américaines
import importlib.util, os
_s = importlib.util.spec_from_file_location("pays_gu_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "gu.py")); gu = importlib.util.module_from_spec(_s); _s.loader.exec_module(gu)


def annuaire(R):   # ce que lit la page publique « Business Directory », 25 par page, 3 secondes entre deux pages ; ni agent, ni propriétaire
    import json
    P = R.Poli(pause=3); U = "https://efs.registrar.cnmi.gov/api/apps/6ab5a00b8c3d57b3eb4c2f1a/functions/knackPortalRead"; L, p, n = [], 1, 1; total = None
    while p <= n:
        c, e, b = P.lire(U, data=json.dumps({"op": "publicDirectory", "page": p, "rowsPerPage": 25, "sortField": "businessName", "sortDir": "asc"}).encode(), entetes={"Content-Type": "application/json"}); j = json.loads(b)
        if c != 200 or j.get("error") or not j.get("records"):
            raise RuntimeError(f"annuaire : page {p} sur {n}, HTTP {c}, lecture arrêtée")
        L += j["records"]; n, total = j["total_pages"], j["total_records"]; p += 1
    d = R.pd.DataFrame(L).drop_duplicates("id"); print(f"[mp] annuaire : {n} pages, {len(d)} sociétés pour {total} annoncées ; {d['field_299'].value_counts().to_dict()} ; {d['field_114'].value_counts().to_dict()}", flush=True)
    if len(d) < 0.97 * total:
        raise RuntimeError("annuaire incomplet, rien n'est écrit")
    s = d["field_299"].fillna("").str.lower()
    return R.pd.DataFrame({"numero": d["id"], "nom": d["field_249"], "forme_brute": d["field_114"], "statut": s.map(lambda x: "actif" if x == "active" else "radie" if "dissol" in x or "revok" in x or "withdr" in x or "cancel" in x else "autre"), "individuelle": d["field_114"].fillna("").str.contains("sole", case=False), "source": "CNMI Registrar of Corporations, Business Directory", "licence": "licence non précisée (source officielle)"})


def recolte(R):
    a = annuaire(R); f = gu.federal(R)
    gu.ecrire(R, "mp", [a, f[f["etat"] == "MP"]], "CNMI Registrar of Corporations (annuaire public) ; listes fédérales américaines", "annuaire public du registre lu en entier (sociétés en vigueur, radiées non montrées), complété par les listes fédérales : partiel", licence="licence non précisée (registre officiel) ; domaine public (listes fédérales)")

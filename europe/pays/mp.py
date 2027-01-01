# Mariannes du Nord : annuaire public du registre des sociétés (portail de dépôt du registraire)


def sonde(R):
    import json, collections
    P = R.Poli(pause=3); U = "https://efs.registrar.cnmi.gov/api/apps/6ab5a00b8c3d57b3eb4c2f1a/functions/knackPortalRead"
    def op(**q):
        c, e, b = P.lire(U, data=json.dumps(q).encode(), entetes={"Content-Type": "application/json"}, timeout=90); print("##", q, c, len(b))
        try:
            return json.loads(b)
        except ValueError:
            print(b[:400]); return {}
    for p in (1, 60, 125, 126):
        j = op(op="publicDirectory", page=p, rowsPerPage=25, sortField="businessName", sortDir="asc"); r = j.get("records") or []; print(len(r), collections.Counter((x.get("field_114"), x.get("field_299")) for x in r), set(k for x in r for k in x))
        for x in r[3:5]:
            d = op(op="publicBusiness", businessId=x["id"]); d = d.get("record", d)
            for k, v in d.items():   # jamais une valeur de personne : formes seulement, sauf type, état et dates
                print("   ", k, type(v).__name__, R.masque(v) if k not in ("field_114", "field_299", "field_51", "field_46", "field_399") else v, len(str(v)))

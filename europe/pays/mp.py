# Mariannes du Nord : annuaire public du registre des sociétés (portail de dépôt du registraire)


def sonde(R):
    import re, json
    P = R.Poli(pause=3); U = "https://efs.registrar.cnmi.gov/api/apps/6ab5a00b8c3d57b3eb4c2f1a/functions/knackPortalRead"
    def op(**q):
        c, e, b = P.lire(U, data=json.dumps(q).encode(), entetes={"Content-Type": "application/json"}, timeout=90); print("##", q, c, len(b))
        try:
            return json.loads(b)
        except ValueError:
            print(b[:400]); return {}
    for p in (1, 2):
        j = op(op="publicDirectory", page=p, rowsPerPage=25, sortField="businessName", sortDir="asc"); print({k: (v if k != "records" else len(v)) for k, v in j.items()})
        r = j.get("records") or []
        for x in r[:3]: print(json.dumps(x)[:900])
    if r:
        j = op(op="publicBusiness", recordId=r[0]["id"]); print(json.dumps(j)[:1500])
    for x in ("BusinessDetail-2N4_JI6b.js", "BusinessDetails-xxSrdG__.js"):
        s = P.lire("https://efs.registrar.cnmi.gov/assets/" + x)[2].decode("utf8", "replace")
        print(x, [s[max(0, m.start() - 300):m.end() + 1500] for m in re.finditer("publicBusiness", s)][:1])
    s = P.lire("https://efs.registrar.cnmi.gov/assets/core-CCb-fEHC.js")[2].decode("utf8", "replace")
    print([s[max(0, m.start() - 100):m.end() + 900] for m in re.finditer(r"business:\{", s)][:3])

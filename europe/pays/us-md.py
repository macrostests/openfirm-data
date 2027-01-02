# Maryland : listes ouvertes de l'État, des comtés et de Baltimore (pas le registre du commerce)
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def J(u):
        try:
            c, _, b = P.lire(u); return json.loads(b) if c == 200 else print("HTTP", c, u[:120])
        except Exception as e:
            print(type(e).__name__, str(e)[:120], u[:120])
    for b in ("opendata.maryland.gov", "data.montgomerycountymd.gov", "data.princegeorgescountymd.gov"):
        vus = {}
        for q in ("business", "license", "vendor", "payments", "contractors", "corporation", "establishment", "company name", "permits", "charter entity", "taxpayer"):
            j = J(f"https://{b}/api/catalog/v1?search_context={b}&domains={b}&only=datasets&limit=60&q={urllib.parse.quote(q)}")
            if not j: break
            for r in j["results"]:
                o = r["resource"]
                col = [c for c in (o.get("columns_field_name") or []) if re.search(r"(?i)business|compan|vendor|payee|licensee|facility_name|entity|contractor|trade|dba|owner|establish|provider|firm|^name$|organi|applicant", c)]
                if col: vus[o["id"]] = (o["name"][:70], str(o.get("data_updated_at"))[:10], col[:6])
        print("==", b, len(vus))
        for i, v in vus.items():
            n = J(f"https://{b}/resource/{i}.json?$select=count(*)"); n = int(list(n[0].values())[0]) if n else -1
            if n > 800: print(i, n, *v)

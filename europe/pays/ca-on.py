"""Ontario : portails ouverts de la province, des villes et listes fédérales par province."""
import io, json, re, urllib.parse


def _ckan(P, R, base, qs, api="/api/3/action/package_search", n=12):
    vus = set()
    for q in qs:
        try:
            c, e, b = P.lire(f"{base}{api}?rows={n}&q={urllib.parse.quote(q)}")
            j = json.loads(b)["result"]
        except R.Refus as x:
            print("REFUS", x, flush=True); return
        except Exception as x:
            print(base, q, type(x).__name__, str(x)[:80], flush=True); continue
        for d in j["results"]:
            if d["id"] in vus:
                continue
            vus.add(d["id"]); t = d.get("title"); t = t if isinstance(t, str) else str(t)
            r = [(x.get("format"), x.get("size") or "", x.get("url", "")[-110:] if k < 2 else "") for k, x in enumerate(d.get("resources", [])) if str(x.get("format")).upper() in ("CSV", "XLSX", "XLS", "ZIP", "JSON", "TXT")]
            print("-", d.get("name", "")[:60], "|", t[:70], "|", str(d.get("license_id"))[:20], "|", d.get("metadata_modified", "")[:10], "|", len(r), r[:2], flush=True)


def sonde(R):
    P = R.Poli()
    print("== Ontario"); _ckan(P, R, "https://data.ontario.ca", ["licence registration business", "prospect list businesses", "supplier vendor payments", "contracts awarded", "registered companies list", "dealers registrants", "grants recipients"], n=10)
    print("== Toronto"); _ckan(P, R, "https://ckan0.cf.opendata.inter.prod-toronto.ca", ["business licences", "contracts awarded", "businesses", "lobbyist registry", "dinesafe"], n=6)
    print("== Canada"); _ckan(P, R, "https://open.canada.ca/data", ["employers positive LMIA", "list of charities", "grants and contributions proactive disclosure", "contracts over 10,000", "federal corporations"], api="/api/action/package_search", n=5)
    print("== Hub")
    for q in ("business licence Ontario", "business directory Ontario", "employment survey business Ontario", "business points Ottawa", "businesses Mississauga", "businesses Brampton", "business directory Hamilton", "business directory York Region", "business licences London Ontario"):
        try:
            c, e, b = P.lire("https://www.arcgis.com/sharing/rest/search?f=json&num=12&q=" + urllib.parse.quote(q + ' type:"Feature Service" access:public'))
            for x in json.loads(b).get("results", []):
                print("-", x["title"][:60], "|", x.get("owner"), "|", str(x.get("modified"))[:10], "|", (x.get("url") or "")[:150], flush=True)
        except R.Refus as x:
            print("REFUS", x); break
        except Exception as x:
            print(q, type(x).__name__, str(x)[:90])

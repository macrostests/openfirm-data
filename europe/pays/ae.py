"""Émirats arabes unis : sources officielles publiées (portails de données ouvertes, registres de zones franches)."""
import json, re, urllib.parse

Q = urllib.parse.quote


def lire(R, P, u, **k):
    try:
        c, h, b = P.lire(u, timeout=60, **k)
        print(f"[ae] {u[:150]} : {c} {h.get('Content-Type')} {len(b)} o", flush=True); return b if c == 200 else None
    except R.Refus as e:
        print(f"[ae] REFUS {e}", flush=True)
    except Exception as e:
        print(f"[ae] {u[:110]} : {type(e).__name__} {str(e)[:120]}", flush=True)


def liens(b, m):
    x = b.decode("utf-8", "replace")
    return list(dict.fromkeys(h[:170] for h in re.findall(r'(?:href|src|action)="([^"]+)"', x) if re.search(m, h)))


def sonde(R):
    P = R.Poli()
    # portail CKAN historique des Émirats
    vus = set()
    for q in ("company", "companies", "license", "establishments", "directory", "register", "شركات", "رخص", "منشآت"):
        b = lire(R, P, f"https://data.bayanat.ae/api/3/action/package_search?rows=200&q={Q(q)}")
        if b is None:
            break
        try:
            r = json.loads(b)["result"]
        except Exception as e:
            print("[ae] pas du JSON", type(e).__name__); break
        print(f"[ae] '{q}' : {r['count']}")
        for p in r["results"]:
            if p["name"] in vus:
                continue
            vus.add(p["name"]); print("  ", p["name"][:80], "|", (p.get("organization") or {}).get("name"), "|", p.get("license_title"), "|", [(x.get("format"), x.get("url", "")[-60:]) for x in p["resources"]][:2])
    b = lire(R, P, "https://opendata.fcsc.gov.ae/dataset?res_format=CSV")
    if b: print(liens(b, "(?i)dataset|/@|api|csv|xls|js$")[:60])
    b = lire(R, P, "https://opendata.fcsc.gov.ae/api/dataset/dubai-silicon-oasis-authority-activity-master")
    if b: print("[ae] ", b[:700].decode("utf-8", "replace"))
    for u in ("https://www.adgm.com/public-registers", "https://www.moet.gov.ae/en/moec-opendata?delta=60", "https://data.dubai/", "https://www.dmcc.ae/business-search",
              "https://data.sharjah.ae/", "https://www.sharjah.gov.ae/", "https://scc.ajman.ae/en/datasets", "https://opendata.rak.ae/", "https://data.abudhabi/", "https://www.centralbank.ae/en/our-operations/licensing/", "https://www.sca.gov.ae/en/open-data.aspx", "https://www.mohre.gov.ae/en/open-data.aspx", "https://www.saif-zone.com/", "https://rakez.com/"):
        b = lire(R, P, u)
        if b: print("   ", liens(b, r"(?i)regist|director|dataset|\.csv|\.xls|open-?data|compan|licen|/api")[:40])


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")

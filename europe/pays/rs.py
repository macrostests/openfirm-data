"""Serbie : recherche d'une liste officielle ou libre d'entreprises (hors APR, qui refuse nos demandes)."""
import json, re, time, urllib.error, urllib.parse, urllib.request

ARRET = set()


def lire(R, u, m=3000000, entetes=None):
    """robots.txt d'abord, une demande par seconde au plus, arrêt du site au premier 403 ou 429."""
    h = urllib.parse.urlsplit(u).netloc
    if h in ARRET:
        return None, "site arrêté"
    if not R.permis(u):
        return None, "robots.txt : non"
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(entetes or {})}), timeout=90) as r:
            return r.read(m), f"{r.status} {r.headers.get('Content-Type')} {r.headers.get('Content-Length')}"
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            ARRET.add(h)
        return None, f"HTTP {e.code}"
    except Exception as e:
        return None, f"{type(e).__name__} {str(e)[:100]}"


MOTS = re.compile(r"прив?ред|privred|preduze|предузе|друштв|drustv|društv|компаниј|kompanij|регист|regist|рачун|racun|račun|дужни|dužni|duzni|обвезни|obvezni|ПДВ|PDV|набавк|nabavk|корисни|korisni|подстица|podstic|субвенц|subvenc|лиценц|licenc|дозвол|dozvol|оператор|operator|увозни|uvozni|извозни|izvozni|послодав|poslodav|апотек|apotek|објек|objek|удруже|udruž|понуђа|добављ|dobavlj", re.I)


def sonde(R):
    t, tout = None, []
    for p in range(1, 80):
        b, s = lire(R, f"https://data.gov.rs/api/1/datasets/?page_size=100&page={p}", 60000000)
        if not b:
            print("[rs] catalogue page", p, s); break
        j = json.loads(b); t = j.get("total"); tout += j["data"]
        if not j.get("next_page"):
            break
    print("[rs] catalogue", t, "lus", len(tout), flush=True)
    L = []
    for d in tout:
        o = ((d.get("organization") or {}).get("name") or "-")[:40]
        if MOTS.search(d.get("title") or "") or MOTS.search(" ".join(x.get("title") or "" for x in d["resources"])):
            z = max([x.get("filesize") or 0 for x in d["resources"]] or [0])
            L.append((-z, f"{o} | {d['title'][:75]} | {d.get('license')} | {len(d['resources'])} {'/'.join(sorted({str(x.get('format')) for x in d['resources']}))[:20]} {z // 1000}k | {d.get('slug')[:50]}"))
    L.sort(); print("[rs] retenus", len(L))
    for i in range(0, min(len(L), 360), 4):
        print("[rsj] " + " ## ".join(x[1] for x in L[i:i + 4]), flush=True)
    for u in ("https://jnportal.ujn.gov.rs/", "https://jnportal.ujn.gov.rs/open-data", "https://www.ujn.gov.rs/", "https://nbs.rs/", "https://webappcenter.nbs.rs/PnWebApp/", "https://www.purs.gov.rs/", "https://registar.ratel.rs/", "https://www.ratel.rs/",
              "https://www.trezor.gov.rs/", "https://pks.rs/", "https://publikacije.stat.gov.rs/", "https://www.belex.rs/", "https://www.rfzo.rs/", "https://uap.gov.rs/",
              "https://api.github.com/search/repositories?q=apr+serbia+companies", "https://api.github.com/search/repositories?q=maticni+broj+pib+firme", "https://huggingface.co/api/datasets?search=serbia&limit=100",
              "https://huggingface.co/api/datasets?search=serbian+companies", "https://zenodo.org/api/records?q=serbia+companies+register&size=20", "https://data.opensanctions.org/datasets/latest/index.json"):
        b, s = lire(R, u, 20000000); c = (b or b"").decode("utf-8", "replace")
        if u.startswith("https://api.git"):
            x = [(i["full_name"], (i["license"] or {}).get("spdx_id"), i["size"], (i["description"] or "")[:80]) for i in json.loads(c or "{}").get("items", [])][:15]
        elif "huggingface" in u:
            x = [i["id"] for i in json.loads(c or "[]")]
        elif "zenodo" in u:
            x = [i["metadata"]["title"][:70] for i in json.loads(c or "{}").get("hits", {}).get("hits", [])]
        elif "opensanctions" in u:
            x = [(i["name"], i.get("thing_count")) for i in json.loads(c or "{}").get("datasets", []) if re.search(r"^rs_|serbia|_rs_", i["name"] + i.get("title", ""), re.I)]
        else:
            x = [l[:110] for l in dict.fromkeys(re.findall(r'href="([^"]+)"', c)) if re.search(r"csv|xls|zip|json|open|otvoren|registar|registr|evidenc|spisak|duzni|baza|clanic", l, re.I)][:14]
        print("[rs]", u, s, x, flush=True)


def recolte(R):
    raise RuntimeError("rs : aucune source retenue")

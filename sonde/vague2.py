"""Sonde : registre mondial des données de marchés publics (OCDS), licences et numéros des fournisseurs."""
import re, json, gzip, urllib.request, collections, concurrent.futures as cf
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
B = "https://data.open-contracting.org"
def o(u): return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=60)
P = json.loads(o(B + "/en/publications.json").read()); print("##", sorted(P[0]))
t = o(B + "/en/publication/145").read().decode(); print("##", re.findall(r'href="([^"]*(?:download|jsonl|csv)[^"]*)"', t)[:8])
def un(p):
    r = [p["id"], p["country"][:16], p["source_id"][:30], p["date_to"], p.get("license") or p.get("data_license")]
    if "digiwhist" in p["source_id"] or not p["date_to"] or p["date_to"] < "2025-06" : return None
    for an in (2026, 2025):
        try:
            x = o(f"{B}/en/publication/{p['id']}/download?name={an}.jsonl.gz"); r.append(int(x.headers.get("Content-Length") or 0) // 1_000_000)
            z = gzip.GzipFile(fileobj=x); n = m = 0; S = collections.Counter(); ex = None; suppl = 0
            for l in z:
                d = json.loads(l); n += 1
                for q in d.get("parties") or []:
                    if "supplier" in (q.get("roles") or []):
                        suppl += 1; i = q.get("identifier") or {}; S[f"{i.get('scheme')}|{re.sub('[0-9]', '9', re.sub('[A-Za-z]', 'A', str(i.get('id') or '')))[:22]}"] += 1
                if suppl > 400 or n > 15000: break
            r += [n, suppl, S.most_common(4)]; break
        except Exception as e: r.append(f"{type(e).__name__} {getattr(e, 'code', '')}")
    return r
with cf.ThreadPoolExecutor(6) as ex:
    for r in ex.map(un, sorted(P, key=lambda p: p["country"])):
        if r: print("##", r, flush=True)

"""Kosovo : essais de sources ouvertes."""
import json, re, urllib.parse


def txt(b):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", b.decode("utf8", "replace")); return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def sonde(R):
    P = R.Poli()

    def lit(u, n=700, liens=None, **k):
        try:
            c, e, b = P.lire(u, **k)
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:160]); return None
        print("##", u, c, e.get("Content-Type"), len(b))
        if n:
            print("   ", txt(b)[:n])
        if liens:
            print("   liens", sorted({h for h in re.findall(r"(?:href|src)=[\"']([^\"']+)", b.decode("utf8", "replace")) if re.search(liens, h, re.I)})[:70])
        return b if c == 200 else None
    import collections, gzip
    u = "https://data.open-contracting.org/en/publication/115/download?name=full.jsonl.gz"
    print("permis", R.permis(u)); R.telecharger(u, "/tmp/k.gz"); C = collections.Counter(); n = 0; F = collections.defaultdict(collections.Counter); ids = {}; noms = collections.defaultdict(set); pers = []
    with gzip.open("/tmp/k.gz", "rt", encoding="utf8") as f:
        for l in f:
            r = json.loads(l); r = r.get("compiledRelease") or r; n += 1
            if n in (1, 20000):
                print(json.dumps(r, ensure_ascii=False)[:2500] if n == 1 else list(r))
            for p in r.get("parties") or []:
                C[tuple(sorted(p.get("roles") or []))] += 1
                if set(p.get("roles") or []) & {"supplier", "tenderer", "payee"}:
                    i = p.get("identifier") or {}; k = str(i.get("id") or ""); F["cles"][tuple(sorted(p))] += 1; F["idcles"][tuple(sorted(i))] += 1; F["scheme"][i.get("scheme")] += 1; F["id"][R.masque(k)] += 1; F["pid"][R.masque(str(p.get("id")))[:30]] += 1
                    F["pays"][(p.get("address") or {}).get("countryName")] += 1; F["adr"][tuple(sorted(p.get("address") or {}))] += 1; F["det"][tuple(sorted(p.get("details") or {}))] += 1
                    noms[k].add(re.sub(r"\W+", " ", str(p.get("name")).upper()).strip()); F["forme"][(re.findall(r"(?i)(?:sh\.? ?p\.? ?k|sh\.? ?a|n\.? ?t\.? ?p|n\.? ?p\.? ?t|n\.? ?sh|d\.? ?o\.? ?o|l\.? ?l\.? ?c|b\.? ?i)\b\.?", str(p.get("name"))) or ["-"])[-1].upper().replace(".", "").replace(" ", "")] += 1
            for a in r.get("awards") or []:
                F["award"][tuple(sorted(a))] += 1
                for q in a.get("suppliers") or []:
                    F["sup"][tuple(sorted(q))] += 1
            for t in (r.get("bids") or {}).get("details") or []:
                F["bid"][tuple(sorted(t))] += 1
    print(n, C.most_common(12))
    for k, v in F.items():
        print(k, v.most_common(10))
    print("ids", len(noms), "noms", len({x for v in noms.values() for x in v}), "ids à plusieurs noms", sum(len(v) > 1 for v in noms.values()))
    T = [sorted(v)[0] for k, v in noms.items()]; print([x for x in T[::1500] if re.search(r"SH P K|SHPK|LLC|N T|NT", x)][:12], "sans mot", sum(not R.SOCIETE.search(x) and not re.search(r"SH ?P ?K|SH ?A|N ?T ?[PSH]*|D ?O ?O|N ?P ?T|N ?SH", x) for x in T))
    for u in ("https://bqk-kos.org/wp-content/uploads/2026/07/Lista-e-institucioneve-financiare-09.07.2026-ALB.pdf",):
        try:
            c, e, b = P.lire(u); t = R._pdf_texte(b); print(c, len(b), t[:1800])
        except Exception as x:
            print(type(x).__name__, str(x)[:150])

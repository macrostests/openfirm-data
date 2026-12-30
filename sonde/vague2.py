"""Sonde : numéros des fournisseurs dans les marchés publics britanniques et australiens. Formats et totaux seulement."""
import json, re, urllib.request, collections as C
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def j(u): return json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=50).read())
def voir(k, u):
    try:
        d = j(u); r = d["releases"]; s = C.Counter(); a = C.Counter(); v = C.Counter()
        for x in r:
            for p in x.get("parties", []):
                if "supplier" in p.get("roles", []): s[(str((p.get("identifier") or {}).get("scheme")), re.sub(r"[A-Za-z]", "A", re.sub(r"\d", "9", str((p.get("identifier") or {}).get("id"))))[:16], str([y.get("scheme") for y in p.get("additionalIdentifiers", [])]))] += 1
            for w in x.get("awards", []) + x.get("contracts", []): v[tuple(sorted(w))] += 1
        print("##", k, len(r), "avis ; fournisseurs", s.most_common(6), "; champs", v.most_common(3), "; liens", {a: str(b)[:200] for a, b in d.get("links", {}).items()}, flush=True)
    except Exception as e: print("##", k, "erreur", type(e).__name__, str(e)[:100], flush=True)
voir("contractsfinder", "https://www.contractsfinder.service.gov.uk/Published/Notices/OCDS/Search?limit=100&stages=award&publishedFrom=2026-11-02T00:00:00Z&publishedTo=2026-11-09T00:00:00Z")
voir("findtender", "https://www.find-tender.service.gov.uk/api/1.0/ocdsReleasePackages?limit=100&stages=award&updatedFrom=2026-11-02T00:00:00&updatedTo=2026-11-09T00:00:00")
voir("austender", "https://api.tenders.gov.au/ocds/findByDates/contractPublished/2026-11-02T00:00:00Z/2026-11-03T00:00:00Z")

"""Thaïlande : listes officielles ouvertes (usines du DIW, catalogues des provinces)."""
import json, re, time, urllib.parse


def _voir(R, u, n=0, maxi=3_000_000):
    import urllib.request
    try:
        if not R.permis(u):
            print(f"[th] robots interdit ou illisible : {u}", flush=True); return b""
        time.sleep(1.2)
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
            b = r.read(maxi); print(f"[th] {r.status} {len(b)} o {r.headers.get('Content-Type')} modifié {r.headers.get('Last-Modified')} {r.geturl()[:140]}", flush=True)
        if n:
            print("[th]   ", re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace"), flags=re.S))[:n], flush=True)
        return b
    except Exception as x:
        print(f"[th] {u[:140]} : {type(x).__name__} {str(x)[:140]}", flush=True); return b""


def _liens(b, u, motif):
    t = b.decode("utf-8", "replace")
    return sorted({urllib.parse.urljoin(u, h) for h in re.findall(r"""href=["']([^"']+)""", t) if re.search(motif, h)})


def sonde(R):
    for u in ("https://www.diw.go.th/webdiw/s-data-fac/", "https://www.diw.go.th/hawk/content.php?mode=dataservice&tabid=1"):
        b = _voir(R, u, 600); L = _liens(b, u, r"(?i)xls|csv|zip|userdb|dataset"); print(f"[th] {len(L)} liens {L[:12]} {L[-3:]}", flush=True)
    for u in ("https://userdb.diw.go.th/factory/P40.xls", "https://userdb.diw.go.th/factory/P10.xls"):
        b = _voir(R, u, 0, 60_000_000); print("[th] début", b[:8], b.count(b"<tr"), flush=True)
    b = _voir(R, "https://diw-dataset.diw.go.th/api/3/action/package_search?rows=200")
    try:
        for p in json.loads(b)["result"]["results"]:
            print("[th]", p["name"], p.get("title", "")[:70], p.get("license_id"), [(r.get("format"), r["url"][-90:]) for r in p["resources"][:3]], len(p["resources"]), flush=True)
    except Exception as x:
        print("[th]", type(x).__name__, flush=True)
    q = urllib.parse.quote("นิติบุคคล")
    for v in ("samutsakhon", "lopburi", "sakaeo", "chiangmai", "phuket", "chonburi", "nonthaburi", "rayong"):
        b = _voir(R, f"https://{v}.gdcatalog.go.th/api/3/action/package_search?rows=50&q={q}")
        try:
            for p in json.loads(b)["result"]["results"]:
                print("[th]", v, p["name"], p.get("title", "")[:60], p.get("license_id"), [(r.get("format"), r["url"][-70:]) for r in p["resources"][:2]], flush=True)
        except Exception as x:
            print("[th]", type(x).__name__, flush=True)
    for m in ("thai company", "thailand company", "thailand companies", "dbd", "thai business", "juristic", "thai procurement", "egp thailand", "thailand factory"):
        b = _voir(R, "https://huggingface.co/api/datasets?limit=40&search=" + urllib.parse.quote(m))
        print("[hf]", m, [x["id"] for x in json.loads(b or b"[]")], flush=True)

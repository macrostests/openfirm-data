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
    print("[th] robots", (_voir(R, "https://userdb.diw.go.th/robots.txt") or b"").decode("utf-8", "replace")[:300], flush=True)
    for u in ("https://userdb.diw.go.th/factory/", "https://userdb.diw.go.th/"):
        b = _voir(R, u, 200); print("[th]", _liens(b, u, "."), flush=True)
    import io, urllib.request
    tot = 0
    for k in range(10, 97):
        u = f"https://userdb.diw.go.th/factory/P{k}.xls"
        if not R.permis(u):
            print("[th] robots", flush=True); break
        time.sleep(1.2)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
                m = r.headers.get("Last-Modified"); b = r.read()
        except Exception as x:
            if getattr(x, "code", 0) in (403, 429):
                print("[th] refus", x, flush=True); break
            print(f"[th] P{k} {type(x).__name__} {str(x)[:60]}", flush=True); continue
        try:
            F = R.pd.read_excel(io.BytesIO(b), dtype=str, header=None, sheet_name=None)
            n = sum(len(f) for f in F.values()); tot += n
            print(f"[th] P{k} {len(b)} o, {m}, {[(s if len(F) < 4 else '', f.shape) for s, f in F.items()][:4]}", flush=True)
            if k in (10, 11, 40):
                f = next(iter(F.values())); print("[th] têtes", f.iloc[:4].notna().sum(axis=1).tolist(), [[str(c)[:40] for c in f.iloc[i] if str(c) != "nan"] if f.iloc[i].astype(str).str.contains("ชื่อ|ทะเบียน|จังหวัด|FNAME|FAC|NAME").any() else "-" for i in range(2)], f.head(8).astype(str).apply(lambda s: [re.sub(r"[A-Za-zก-๙]", "x", re.sub(r"\d", "9", v))[:18] for v in s][2:5]).T.values.tolist(), flush=True)
        except Exception as x:
            print(f"[th] P{k} {type(x).__name__} {str(x)[:120]}", flush=True)
    print("[th] lignes", tot, flush=True)
    for v in ("https://diw-dataset.diw.go.th", "https://samutsakhon.gdcatalog.go.th", "https://gdcatalog.go.th"):
        print("[th]", v, repr((_voir(R, v + "/robots.txt") or b"").decode("utf-8", "replace")[:500]), flush=True)
    for u in ("https://diw-dataset.diw.go.th/dataset/", "https://diw-dataset.diw.go.th/dataset/fac-10scurve", "https://samutsakhon.gdcatalog.go.th/dataset/skn_moc3", "https://lopburi.gdcatalog.go.th/dataset/12_307", "https://gdcatalog.go.th/dataset/gdpublish-dataset-11-0320", "https://gdcatalog.go.th/dataset/gdpublish-dataset-11-0139", "https://gdcatalog.go.th/dataset/gdpublish-ops_13_01"):
        b = _voir(R, u, 300); L = _liens(b, u, r"(?i)download|/resource/|[.](csv|xlsx?|zip)|/dataset/[\w-]+$|page="); print(f"[th] {len(L)} liens", L[:45], flush=True); time.sleep(9)
    for d in ("crjg/thailand-companies", "spicydog/open-public-company-info", "pythainlp/thai-open-data-go-th"):
        _voir(R, f"https://huggingface.co/datasets/{d}/raw/main/README.md", 1800); b = _voir(R, f"https://huggingface.co/api/datasets/{d}/tree/main?recursive=true"); print("[hf]", d, [(x["path"], x.get("size")) for x in json.loads(b or b"[]")][:15], flush=True)

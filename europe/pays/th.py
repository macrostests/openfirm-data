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
    import io
    pd = R.pd
    t = _voir(R, "https://huggingface.co/datasets/crjg/thailand-companies/raw/main/README.md").decode("utf-8", "replace")
    for i in range(0, len(t), 800):
        print("[lic]", t[i:i + 800].replace("\n", " // "), flush=True)
    t = _voir(R, "https://huggingface.co/datasets/spicydog/open-public-company-info/raw/main/data/th/README.md").decode("utf-8", "replace")
    for i in range(0, len(t), 800):
        print("[spi]", t[i:i + 800].replace("\n", " // "), flush=True)
    b = _voir(R, "https://huggingface.co/datasets/spicydog/open-public-company-info/resolve/main/data/th/dbd_public_companies.parquet")
    d = pd.read_parquet(io.BytesIO(b)); print("[spi]", d.shape, list(d.columns), {c: d[c].astype(str).value_counts().head(5).to_dict() for c in d.columns if d[c].astype(str).nunique() < 15}, flush=True)
    masque = lambda v: re.sub(r"[A-Za-zก-๙]", "x", re.sub(r"\d", "9", str(v)))[:26]
    b = _voir(R, "https://userdb.diw.go.th/factory/P40.xls", 0, 60_000_000); d = pd.read_excel(io.BytesIO(b), dtype=str)
    for c in d.columns:
        s = d[c].dropna(); print("[diw]", c, len(s), s.nunique(), [masque(v) for v in s.head(3)], flush=True)
    for u in ("https://samutsakhon.gdcatalog.go.th/dataset/fdc0d1da-651f-492b-8de5-d275673fcfc6/resource/3c2025ff-7b5d-4f23-b5a0-6757fe6ea947/download/list_entrepreneur_registered.csv", "https://lopburi.gdcatalog.go.th/dataset/8321a256-80f7-4377-bcd8-5c8228185178/resource/cfbd4af6-d92e-4e9e-ba0f-f3bf95c27ae9/download/newniti.csv", "https://diw-dataset.diw.go.th/dataset/22b45c1b-052b-44bb-afcc-030b4bd10ade/resource/b0cd1509-7831-4ba8-8af4-794a4ab64957/download/fac-10scurve.csv"):
        b = _voir(R, u, 0, 60_000_000)
        for e in ("utf-8-sig", "cp874"):
            try:
                d = pd.read_csv(io.StringIO(b.decode(e)), dtype=str, on_bad_lines="skip"); print("[prov]", d.shape, list(d.columns)[:20], [masque(v) for v in d.iloc[0]][:15], flush=True); break
            except Exception as x:
                print("[prov]", type(x).__name__, flush=True)
    for u in ("https://opendata.sme.go.th/dataset/", "https://opendata.sme.go.th/dataset/msme-financial-statements"):
        b = _voir(R, u, 0); print("[sme]", _liens(b, u, r"(?i)download/|/dataset/[\w-]+$")[:40], flush=True); time.sleep(10)
    if R.permis("https://thaismegp.sme.go.th/smes"):
        p, n, g = R._chrome(); V = []
        g.on("response", lambda r: V.append((r.status, r.request.method, r.url[:180], r.headers.get("content-type"))) if r.request.resource_type in ("xhr", "fetch", "document") else None)
        try:
            g.goto("https://thaismegp.sme.go.th/smes", wait_until="domcontentloaded", timeout=60000); g.wait_for_timeout(12000)
            print("[smegp]", V[:30], flush=True)
            x = g.locator("body").inner_text(); print("[smegp]", len(x), g.locator("tbody tr").count(), g.locator("th").all_inner_texts()[:20], [masque(l) if re.search(r"จำกัด|บริษัท|\d{6}", l) else l[:90] for l in x.split("\n") if l.strip()][:60], [(i.get_attribute("placeholder"), i.get_attribute("type")) for i in g.locator("input").all()][:15], "captcha" in g.content().lower(), flush=True)
        except Exception as x:
            print("[smegp]", V[:10], type(x).__name__, str(x)[:200], flush=True)
        n.close(); p.stop()
    else:
        print("[smegp] robots interdit ou illisible", flush=True)

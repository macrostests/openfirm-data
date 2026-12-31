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
    import io, os, zipfile
    pd = R.pd
    masque = lambda v: re.sub(r"[A-Za-zก-๙]", "x", re.sub(r"\d", "9", str(v)))[:26]
    print("[rd]", (_voir(R, "https://data.rd.go.th/robots.txt")).decode("utf-8", "replace")[:300], flush=True)
    u = "https://data.rd.go.th/dataset/vat_taxpayeraddress_10_01"
    b = _voir(R, u, 6000); L = _liens(b, u, r"(?i)download|/resource/|[.](csv|xlsx?|zip)"); print("[rd]", L, flush=True)
    for v in [x for x in L if "/dataset/" in x and "/resource/" in x and "download" not in x][:2]:
        time.sleep(10); c = _voir(R, v, 2500); L += _liens(c, v, r"(?i)[.](csv|xlsx?|zip)|/download")
    F = sorted({x for x in L if re.search(r"(?i)[.](csv|xlsx?|zip)($|[?])|/download/", x)}); print("[rd] fichiers", F, flush=True)
    for f in F[:3]:
        try:
            if not R.permis(f):
                print("[rd] robots interdit", f, flush=True); continue
            time.sleep(10); n = R.telecharger(f, "/tmp/v.bin"); t = open("/tmp/v.bin", "rb").read(400000); print("[rd]", n, t[:4], f[-60:], flush=True)
            if t[:2] == b"PK":
                z = zipfile.ZipFile("/tmp/v.bin"); I = [(i.filename, i.file_size) for i in z.infolist()]; print("[rd] zip", I[:10], len(I), flush=True); t = z.open(I[0][0]).read(400000)
            for e in ("utf-8-sig", "cp874"):
                try:
                    s = t[:t.rfind(b"\n")].decode(e); break
                except Exception:
                    s = ""
            l = s.split("\n"); print("[rd]", e, len(l), l[0][:500], [masque(x) for x in l[1].split(",")][:25] if len(l) > 1 else "", flush=True)
        except Exception as x:
            print("[rd]", type(x).__name__, str(x)[:200], flush=True)
    for k in ("factype2", "factype3", "fac-eec-class3", "factype101-105-106", "dataset_chem", "dataset_o16"):
        time.sleep(10); u = "https://diw-dataset.diw.go.th/dataset/" + k; b = _voir(R, u, 0); t = b.decode("utf-8", "replace")
        L = _liens(b, u, r"(?i)/download/"); print("[diw]", k, L, re.findall(r"(?i)Open Data Common|Creative Commons[^<]*|License not specified", t)[:2], flush=True)
        for f in L[:2]:
            time.sleep(10); c = _voir(R, f, 0, 90_000_000)
            for e in ("utf-8-sig", "cp874"):
                try:
                    d = pd.read_csv(io.StringIO(c.decode(e)), dtype=str, on_bad_lines="skip"); print("[diw]", d.shape, list(d.columns)[:30], flush=True); break
                except Exception as x:
                    print("[diw]", type(x).__name__, flush=True)
    u = "https://data.moc.go.th/OpenData/Juristic"; b = _voir(R, u, 2500); print("[moc]", _liens(b, u, r"(?i)download|csv|api|juristic|xls")[:30], flush=True)

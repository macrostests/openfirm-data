"""Afrique du Sud : listes publiées par le CIPC (registre des sociétés)."""
import re, json, time, urllib.request, urllib.error, html as H
B = "https://www.cipc.co.za"


def _lire(R, u, t=120):
    if not R.permis(u):
        raise RuntimeError("interdit par robots.txt : " + u)
    time.sleep(1.2)
    with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
        return r.read().decode("utf-8", "replace")


FICHIERS = ["A-D", "D-K", "K-M", "M-S", "A-U_chunk_001", "U-Z_chunk_002"]


def sonde(R):
    import zipfile, os
    vus = set()
    def j(q):
        try:
            return json.loads(_lire(R, B + q))
        except urllib.error.HTTPError as e:
            print(f"[api] {q[:110]} : HTTP {e.code}", flush=True)
            if e.code in (403, 429):
                raise
        except Exception as e:
            print(f"[api] {q[:110]} : {type(e).__name__} {str(e)[:100]}", flush=True)
        return []
    for t in ("application/vnd.openxmlformats-officedocument.spreadsheetml.sheet", "application/vnd.ms-excel", "text/csv", "application/zip", "application/vnd.ms-excel.sheet.binary.macroenabled.12"):
        for p in range(1, 8):
            r = j(f"/index.php?rest_route=/wp/v2/media&per_page=100&page={p}&mime_type={t}&_fields=source_url,date,media_details")
            if not isinstance(r, list):
                break
            for m in r:
                u = m["source_url"]; k = (m.get("media_details") or {}); k = k.get("filesize") if isinstance(k, dict) else None
                if u not in vus and "XBRL" not in u:
                    vus.add(u); print("   media", m["date"][:10], k, u.split("uploads/")[-1], flush=True)
            if len(r) < 100:
                break
    for q in ("deregistration", "non-compliant", "list of companies", "close corporations", "cooperatives"):
        for m in j(f"/index.php?rest_route=/wp/v2/media&per_page=100&search={q.replace(' ', '%20')}&_fields=source_url,date"):
            u = m["source_url"]
            if u not in vus and not re.search("[.](png|jpe?g)$", u):
                vus.add(u); print("   media", q, m["date"][:10], u.split("uploads/")[-1], flush=True)
    x = _lire(R, B + "/?page_id=4745"); i = x.find("Non-Compliance entities List"); print("[ancre]", x[i:i + 2500].replace("\n", " "), flush=True)
    liens = [H.unescape(q) for q in re.findall(r'href="([^"]+2026/09/[A-Z]-[A-Z][^"]*xlsx)"', x)]
    for f in liens:
        u = f; time.sleep(2)
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=120) as r:
                print("[http]", r.status, r.headers.get("Content-Length"), r.headers.get("Last-Modified"), u[-30:], flush=True)
        except urllib.error.HTTPError as e:
            b = e.read(3000).decode("utf-8", "replace"); print("[http]", e.code, e.headers.get("Server"), re.sub("<[^>]+>|\\s+", " ", b)[:200], u[-30:], flush=True)
            if e.code in (403, 429):
                break
            continue
        R.telecharger(u, "/tmp/z.xlsx"); z = zipfile.ZipFile("/tmp/z.xlsx")
        print(f"[fichier] {f} : {os.path.getsize('/tmp/z.xlsx') / 1e6:.1f} Mo ; feuilles {[(i.filename, i.file_size) for i in z.infolist() if 'worksheets/sheet' in i.filename]}", flush=True)
        import openpyxl
        w = openpyxl.load_workbook("/tmp/z.xlsx", read_only=True)
        for s in w.worksheets:
            n = 0
            for l in s.iter_rows(values_only=True):
                n += 1
                if n == 1:
                    print("   entête", s.title[:40], [str(c)[:30] for c in l][:15], flush=True)
                elif n < 4:
                    print("   forme", [re.sub("[A-Za-z]", "a", re.sub("[0-9]", "9", str(c)))[:30] for c in l][:15], flush=True)
                else:
                    break
            print("   dimension", s.max_row, flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

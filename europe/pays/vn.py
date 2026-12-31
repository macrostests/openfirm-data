"""Viêt Nam : listes officielles de contribuables (fisc) et portails de données ouvertes des provinces."""
import re, json, time, html as H, urllib.parse, urllib.request, urllib.error

REFUS = set()


def lire(R, u, n=6000000, tete=False):
    h = urllib.parse.urlsplit(u).netloc
    if h in REFUS:
        return None
    if not R.permis(u):
        print("[vn] robots interdit", u[:160], flush=True); return None
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA, method="HEAD" if tete else "GET"), timeout=90) as r:
            return dict(r.headers) if tete else r.read(n)
    except urllib.error.HTTPError as e:
        if e.code in (403, 429):
            REFUS.add(h)
        print(f"[vn] HTTP {e.code}", u[:160], flush=True)
    except Exception as e:
        print("[vn] raté", type(e).__name__, str(e)[:100], u[:160], flush=True)


txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
FICH = r"(?i)\.(xlsx?|csv|pdf|zip|rar|json)(\?|$)|drive\.google|docs\.google|/download"


def liens(u, c):
    return list(dict.fromkeys(l for l in (urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r'href=["\']([^"\']+)', c)) if re.search(FICH, l)))


TN = "https://data.tayninh.gov.vn"


def ressources(R, d):
    x = lire(R, f"{TN}/dataset/{d}")
    if not x:
        return []
    c = x.decode("utf-8", "replace"); out = []
    for r in dict.fromkeys(re.findall(r'href="(?:/[a-z]{2}(?:_[A-Z]+)?)?/dataset/[\w-]+/resource/([0-9a-f-]{36})"', c)):
        y = lire(R, f"{TN}/dataset/{d}/resource/{r}"); p = (y or b"").decode("utf-8", "replace"); t = re.search(r"<h1[^>]*>(.*?)</h1>", p, re.S)
        f = [l for l in liens(TN + "/", p) if "/download" in l or re.search(r"(?i)[.](xlsx?|csv)", l)]
        out.append((r, txt(t.group(1)) if t else "", f[:1], txt(p)[-900:]))
    return out


def sonde(R):
    import io
    for d in ("danh-sach-dang-ky-doanh-nghiep", "danh-sach-ho-kinh-doanh-long-an", "danh-sach-co-s-t-ch-c", "g2g3g4"):
        x = lire(R, f"{TN}/dataset/{d}"); print("[tn]", d, txt((x or b"").decode("utf-8", "replace"))[600:2200], flush=True)
        for r, t, f, fin in ressources(R, d):
            n = cols = None; det = ""
            if f:
                b = lire(R, f[0], 80000000)
                try:
                    if re.search(r"(?i)[.]csv", f[0]):
                        T = {"csv": R.pd.read_csv(io.BytesIO(b), header=None, dtype=str, on_bad_lines="skip")}
                    else:
                        T = R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str)
                    for s, g in T.items():
                        h = next((k for k in range(min(15, len(g))) if g.iloc[k].astype(str).str.contains("(?i)t[eê]n|mã|MST|MSDN").sum() >= 2), None)
                        det += f" ; {g.shape} entête {h} {[] if h is None else [str(v)[:40] for v in g.iloc[h]]}"
                except Exception as e:
                    det = f"{type(e).__name__} {str(e)[:80]}"
            print("[tn]", d[:30], r[:8], t[:70], (f or [""])[0][-60:], det, flush=True)
    for d in ("anhntl131/DKKD", "truongn29/ho-so-doanh-nghiep-2016-2025"):
        t = lire(R, f"https://huggingface.co/api/datasets/{d}/tree/main?recursive=true"); print("[hf]", d, [(k["path"][:60], k.get("size", 0) // 1000000) for k in json.loads(t or b"[]")][:15], flush=True)
        t = lire(R, f"https://huggingface.co/datasets/{d}/raw/main/README.md"); print("[hf]", d, re.sub(r"\s+", " ", (t or b"").decode("utf-8", "replace"))[:800], flush=True)
    for u in ("https://muasamcong.mpi.gov.vn/web/guest/approved-contractors-list", "https://bocongan.gov.vn/", "https://www.hnx.vn/vi-vn/cophieu-etfs/chung-khoan-ny.html", "https://www.hsx.vn/", "https://dichvucong.dav.gov.vn/congbothuoc/index", "https://data.gso.gov.vn/", "https://www.nso.gov.vn/", "https://drive.google.com/drive/folders/1eQyjG_fmEjCAH4B2chVMCrjOqTAqDl0u", "https://baohiemxahoi.gov.vn/congkhai/Pages/thong-tin-cong-khai.aspx"):
        x = lire(R, u); c = (x or b"").decode("utf-8", "replace"); print("[site]", u, len(c), "captcha" in c.lower(), txt(c)[:300], liens(u, c)[:12], flush=True)


def recolte(R):
    raise RuntimeError("pas encore écrit")

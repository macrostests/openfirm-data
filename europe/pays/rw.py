"""Rwanda : listes officielles d'entreprises (essais)."""
import re, json, html, urllib.parse


def liens(u, b):
    x = b.decode("utf-8", "replace")
    return [(urllib.parse.urljoin(u, html.unescape(h).strip()), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for h, t in re.findall(r'(?is)<a\b[^>]*?href\s*=\s*["\']([^"\']+)["\'][^>]*>(.*?)</a>', x)]


def sonde(R):
    P = R.Poli()
    def voir(u, **k):
        try:
            c, e, b = P.lire(u, timeout=60, **k); print(f"== {c} {e.get('Content-Type')} {len(b)} {u}"); return c, b
        except Exception as x:
            print(f"== ECHEC {u} {type(x).__name__} {str(x)[:160]}"); return 0, b""
    def montre(b, n=1500):
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style|nav|header|footer)\b.*?</\1>", " ", x); print("   TXT", re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))[:n])
    mots = re.compile(r"(?i)list|licen|regist|compan|cooper|operator|exporter|dealer|supplier|directory|publicat|member|entrepr|urutonde|accredit|certif|holder")
    for d in ("https://www.naeb.gov.rw/", "https://rmb.gov.rw/", "https://www.rab.gov.rw/", "https://www.rema.gov.rw/", "https://www.mifotra.gov.rw/", "https://www.rtda.gov.rw/", "https://www.minicom.gov.rw/publications", "https://www.rura.rw/publications", "https://www.rsb.gov.rw/", "https://www.rica.gov.rw/", "https://www.kigalicity.gov.rw/", "https://www.rgb.rw/", "https://www.minagri.gov.rw/", "https://rwandafda.gov.rw/publications", "https://www.rba.rw/", "https://www.rse.rw/", "https://www.mininfra.gov.rw/", "https://www.rha.gov.rw/", "https://www.nida.gov.rw/", "https://www.ncst.gov.rw/", "https://www.rssb.rw/", "https://www.hec.gov.rw/", "https://www.moh.gov.rw/", "https://www.police.gov.rw/", "https://www.rca.gov.rw/publications?tx_filelist_filelist%5Bcontroller%5D=File&tx_filelist_filelist%5BcurrentPage%5D=2&tx_filelist_filelist%5Bpath%5D=&cHash=d2566014e0d59465812fc4e95aa729ee"):
        dom = urllib.parse.urlsplit(d).netloc.replace("www.", ""); file = [d]; vus = set(); F = set(); err = ""
        while file and len(vus) < 14:
            u = file.pop(0)
            if u in vus:
                continue
            vus.add(u)
            try:
                c, e, b = P.lire(u, timeout=40)
            except Exception as x:
                err = f"{type(x).__name__} {str(x)[:90]}"; break
            for h, t in liens(u, b):
                h = h.split("#")[0]
                if dom not in h:
                    continue
                if re.search(r"(?i)\.(pdf|xlsx?|csv)$", h):
                    F.add(h)
                elif mots.search(urllib.parse.unquote(h)[len(d):] + " " + t) and h not in vus and not re.search(r"(?i)news|linkedin|board|staff|leader|sort|/rw/|/fr/", h):
                    file.append(h) if not re.search("(?i)list|licen|compan|filelist|publicat", h) else file.insert(0, h)
        G = [f for f in sorted(F) if re.search(r"(?i)list|licen[sc]ed|regist|compan|exporter|dealer|operator|cooper", urllib.parse.unquote(f).rsplit("/", 1)[-1])]
        print(f"## {d} pages {len(vus)} fichiers {len(F)} {err}"); [print("   ", g[-200:]) for g in G[:25]]
    if R.permis("https://monitoring.rwandafda.gov.rw/register/pil_premise/"):
        p, n, g = R._chrome(); rep = []
        def note(r):
            if r.request.resource_type in ("xhr", "fetch") and "rwandafda" in r.url:
                try:
                    rep.append((r.status, r.request.method, r.url, str(r.request.post_data)[:200], r.text()[:1500]))
                except Exception:
                    rep.append((r.status, r.url))
        g.on("response", note)
        for u in ("https://monitoring.rwandafda.gov.rw/register/pil_premise/", "https://monitoring.rwandafda.gov.rw/register/fsmil"):
            try:
                g.goto(u, timeout=60000); g.wait_for_timeout(12000); print("FDA", g.url, re.sub(r"\s+", " ", g.inner_text("body"))[:900])
            except Exception as x:
                print("FDA", str(x)[:200])
            if any(r[0] in (401, 403, 429) for r in rep):
                print("refus, arrêt"); break
        [print("   ", r) for r in rep[:12]]; n.close(); p.stop()

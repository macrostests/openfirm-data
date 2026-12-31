"""Sri Lanka : sondes des sources officielles (Gazette, exportateurs, pharmacies, tourisme, fournisseurs publics, données ouvertes)."""
import re, json, subprocess, html as H, urllib.parse, collections


def liens(b, u):
    t = b.decode("utf-8", "replace"); return [urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r"""(?i)href\s*=\s*["']([^"'#]+)["']""", t)]


def sonde(R):
    P = R.Poli()
    def v(u, maxi=3000000):
        try:
            c, e, b = P.lire(u, maxi=maxi, timeout=60)
            t = b.decode("utf-8", "replace") if "html" in (e.get("Content-Type") or "") else ""
            ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
            print("##", c, len(b), e.get("Content-Type"), u[:150], "|", (ti.group(1).strip()[:80] if ti else ""), flush=True); return b
        except R.Refus as x:
            print("## REFUS", x, flush=True)
        except Exception as x:
            print("##", type(x).__name__, str(x)[:100], u[:120], flush=True)
        return b""
    def chemins(b, u, k=40):
        c = collections.Counter(re.sub(r"[0-9]+", "9", urllib.parse.urlsplit(x).path)[:90] for x in liens(b, u)); print("    formes de liens", c.most_common(k), flush=True)
    import urllib.request, urllib.error
    for u in ("https://documents.gov.lk/robots.txt", "https://eroc.drc.gov.lk/robots.txt"):
        try:
            with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
                x = r.read(3000); print("robots", u, r.status, r.headers.get("Content-Type"), x[:400] if b"<" not in x[:50] else "page HTML")
        except urllib.error.HTTPError as x:
            print("robots", u, "HTTP", x.code)
        except Exception as x:
            print("robots", u, type(x).__name__, str(x)[:150])
    for n in ("nuuuwan/lk_eroc", "lanka-data-layer/archive-gazettes", "LDFLK/gztarchiver-storage"):
        b = v(f"https://api.github.com/repos/{n}"); j = json.loads(b or b"{}"); print("   ", {k: j.get(k) for k in ("description", "default_branch", "created_at", "pushed_at", "size", "homepage")}, (j.get("license") or {}).get("spdx_id"))
        b = v(f"https://api.github.com/repos/{n}/contents"); print("   ", [(x["name"], x["size"]) for x in json.loads(b or b"[]")][:60])
        b = v(f"https://api.github.com/repos/{n}/readme"); j = json.loads(b or b"{}")
        if j.get("download_url"):
            x = v(j["download_url"], 60000).decode("utf-8", "replace"); print("   README", len(x), "\n".join("        " + l[:200] for l in x.split("\n")[:70] if not re.search(r"(?i)\bpvt\b|limited|\bltd\b|\bP[VB] ?\d", l)))

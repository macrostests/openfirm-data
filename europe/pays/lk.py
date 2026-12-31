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
    for n, br in (("nuuuwan/lk_eroc", ("main", "master")), ("nuuuwan/lk_eroc", ("data",))):
        for k in br:
            x = v(f"https://raw.githubusercontent.com/{n}/{k}/README.md", 80000).decode("utf-8", "replace")
            if x and not x.startswith("404"):
                print("   README", n, k, len(x)); print("\n".join("        " + re.sub(r"(?i)[^|]*(\bpvt\b|private|limited|\bltd\b|\bP[VB] ?\d)[^|]*", "(nom)", l)[:220] for l in x.split("\n")[:90]))
    for n in ("nuuuwan/lk_eroc", "nuuuwan/lk_datasets"):
        b = v(f"https://api.github.com/repos/{n}"); j = json.loads(b or b"{}"); print("   ", {k: j.get(k) for k in ("description", "default_branch", "created_at", "pushed_at", "size", "homepage")}, (j.get("license") or {}).get("spdx_id"))
        for q in (f"https://api.github.com/repos/{n}/contents", f"https://api.github.com/repos/{n}/branches"):
            b = v(q); print("   ", [(x["name"], x.get("size")) for x in json.loads(b or b"[]")][:60])
    # registre : page publique seulement, forme et présence d'un contrôle
    b = v("https://eroc.drc.gov.lk/"); t = b.decode("utf-8", "replace"); print("   ", len(t), re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:300], "captcha", re.findall(r"(?i)[\w.-]*(?:captcha|turnstile)[\w.-]*", t)[:5], re.findall(r'(?i)(?:src|href)="([^"]+\.js)"', t)[:10])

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
    D = "https://documents.gov.lk"
    b = v(D + "/"); t = b.decode("utf-8", "replace"); J = sorted(set(re.findall(r"/_next/static/[\w./~-]+\.js", t)))
    print("   html", re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<svg.*?</svg>|class=\"[^\"]*\"", " ", t))[-1500:])
    for j in J:
        x = v(D + j).decode("utf-8", "replace")
        for m in list(re.finditer(r"""(?:push|replace|href|fetch|get|post|assign)\s*[(:=]\s*[`"']/[^`"'\s]{1,120}[`"']|createServerReference\)?\([^)]{10,140}\)""", x))[:40]:
            print("      ", m.group(0)[:170])
    for u in ("https://www.documents.gov.lk/", "https://www.documents.gov.lk/view/gazettes/2026/1/2026-01-02(I-I)E.pdf", "https://documents.gov.lk/view/gz/2026/7/2026-07-03(I-I)E.pdf", D + "/en", D + "/home", D + "/en/home", D + "/gazettes", D + "/en/gazettes"):
        b = v(u, 400000)
        if b[:4] != b"%PDF" and b:
            t = b.decode("utf-8", "replace"); print("   ", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:500]); print("   ", [x for x in liens(b, u) if "_next" not in x and "file-proxy" not in x][:40])
    for u in ("https://api.github.com/orgs/LDFLK/repos?per_page=100", "https://api.github.com/users/nuuuwan/repos?per_page=100&sort=pushed", "https://api.github.com/search/repositories?q=gazette+sri+lanka&per_page=60", "https://api.github.com/search/repositories?q=lk+gazette&per_page=60"):
        try:
            j = json.loads(v(u)); j = j.get("items", []) if isinstance(j, dict) else j; print("   ", [(x["full_name"], x["size"], (x["license"] or {}).get("spdx_id")) for x in j if "nuuuwan" not in u or re.search("(?i)gaz|compan|busi|lk_|data", x["name"])])
        except Exception as x:
            print("   ", type(x).__name__)

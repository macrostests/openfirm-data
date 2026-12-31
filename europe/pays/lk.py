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
    b = v("https://documents.gov.lk/"); t = b.decode("utf-8", "replace")
    print("   liens", [x for x in liens(b, "https://documents.gov.lk/")][:60])
    print("   texte", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:900])
    J = sorted(set(re.findall(r"/_next/static/[\w./~-]+\.js", t))); A = set(); W = set()
    for j in J:
        x = v("https://documents.gov.lk" + j).decode("utf-8", "replace")
        A |= set(re.findall(r"""["'`]((?:https?://[\w.:-]+)?/(?:api|view|gz|egz|gazette|document|search|file)[^"'`\s]{0,140})["'`]""", x)); W |= set(re.findall(r"""["'`](https?://[^"'`\s]{4,120})["'`]""", x))
    print("   api", sorted(A)[:120]); print("   adresses", sorted(W)[:80])
    v("https://documents.gov.lk/robots.txt"); v("https://documents.gov.lk/sitemap.xml")
    u = "https://www.nmra.gov.lk/announcements/list-of-licensed-retail-pharmacies-in-sri-lanka"; print("   nmra", [x for x in liens(v(u), u) if "pdf" in x.lower() or "xls" in x.lower()])
    u = "https://www.slbfe.lk/licensed-recruitment-agencies-in-sri-lanka/"; b = v(u); print("   slbfe", [x for x in liens(b, u) if re.search(r"(?i)feo|agenc|pdf|xls", x)][:20])
    u = "https://www.srilankabusiness.com/exporters-directory/"; b = v(u); L = set(x for x in liens(b, u) if "company-profiles" in x); print("   edb", len(L)); print("   autres", sorted(set(re.sub(r"company-profiles/.*", "", x) for x in liens(b, u) if "exporters-directory" in x))[:60]); t = b.decode("utf-8", "replace"); print("   scripts", re.findall(r"""(?i)url\s*:\s*([^,\n]{5,140})""", t)[:15], re.findall(r"(?i)\b\d[\d,]* (?:companies|exporters)", t)[:5])
    if L:
        b = v(sorted(L)[3]); t = re.sub(r"(?s)<(script|style).*?</\1>", " ", b.decode("utf-8", "replace")); print("   étiquettes", re.findall(r"<(?:th|dt|label|strong|b|h[2-5])[^>]*>\s*([^<]{3,30}?)\s*:?\s*</", t)[:3] and collections.Counter(re.findall(r"<(th|dt|label|strong|b|h[2-5])\b", t)).most_common())
    for u in ("https://srilanka.travel/travel-agents",):
        b = v(u); 
        for j in liens(b, u) + re.findall(r'src="([^"]+index[^"]+\.js)"', b.decode("utf-8", "replace")):
            j = urllib.parse.urljoin(u, j)
            if j.endswith(".js") and "srilanka.travel" in j:
                x = v(j).decode("utf-8", "replace"); print("   ", sorted(set(re.findall(r"""["'`]((?:https?://[\w.:-]+)?/?api/[^"'`\s]{0,100})["'`]""", x)))[:40], sorted(set(re.findall(r"""["'`](https?://[^"'`\s]{4,80})["'`]""", x)))[:20])
    for n in ("Srilanka_cmp_list", "eelk_cmp_list", "lk_cmp_list"):
        b = v(f"https://api.github.com/repos/backgroundcheck/{n}"); j = json.loads(b or b"{}"); print("   ", n, j.get("size"), j.get("license"), j.get("pushed_at"), str(j.get("description"))[:200])
        b = v(f"https://api.github.com/repos/backgroundcheck/{n}/contents"); print("   ", [(x["name"], x["size"]) for x in json.loads(b or b"[]")][:30])

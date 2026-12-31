"""Émirats arabes unis : sources officielles publiées (portails de données ouvertes, registres de zones franches)."""
import json, re, urllib.parse

Q = urllib.parse.quote


def lire(R, P, u, **k):
    try:
        c, h, b = P.lire(u, timeout=60, **k)
        print(f"[ae] {u[:150]} : {c} {h.get('Content-Type')} {len(b)} o", flush=True); return b if c == 200 else None
    except R.Refus as e:
        print(f"[ae] REFUS {e}", flush=True)
    except Exception as e:
        print(f"[ae] {u[:110]} : {type(e).__name__} {str(e)[:120]}", flush=True)


def liens(b, m):
    x = b.decode("utf-8", "replace")
    return list(dict.fromkeys(h[:170] for h in re.findall(r'(?:href|src|action)="([^"]+)"', x) if re.search(m, h)))


def forme(b, n=1500):   # balises de formulaire, noms de champs, adresses de scripts : aucune donnée
    x = b.decode("utf-8", "replace")
    t = [re.sub(r"\s+", " ", re.sub(r'value="[^"]{40,}"', 'value="…"', q))[:200] for q in re.findall(r"(?s)<(?:form|input|select|iframe|script|table|th)\b[^>]*>", x)]
    print("    balises", t[:45]); print("    appels", list(dict.fromkeys(re.findall(r"""["'](?:https?:)?[/\w.:-]*(?:api|search|director|regist|remot)[\w./?=&-]*["']""", x, re.I)))[:30], "lignes", len(re.findall("<tr", x)), "options", len(re.findall("<option", x)), flush=True)


def sonde(R):
    P = R.Poli(); p, nav, g = R._chrome(); vu = []

    def note(r):
        if r.request.resource_type in ("xhr", "fetch", "document") and not re.search("google|linkedin|facebook|clarity|hotjar|intellimize", r.url):
            try:
                x = r.text(); cles = sorted(set(re.findall(r'"([A-Za-z_]\w{2,40})"\s*:', x)))[:45]
            except Exception:
                x, cles = "", []
            vu.append((r.status, r.request.method, r.url[:230], R.masque((r.request.post_data or "")[:60]), re.findall(r'"(?:descriptor|classname|method)"%?3?A?:?"([^"]{3,120})"', urllib.parse.unquote(r.request.post_data or ""))[:6], len(x), cles if r.request.resource_type != "document" else ""))
    g.on("response", note)
    for u in ("https://newreg.adgm.com/s/search-results", "https://www.dubaisouth.ae/en/company-directory", "https://scc.ajman.ae/en/datasets", "https://dic.ae/the-community/community-directory"):
        if not R.permis(u):
            print("[ae] robots interdit", u); continue
        del vu[:]
        try:
            r = g.goto(u, timeout=90000, wait_until="domcontentloaded"); g.wait_for_timeout(15000); h = g.content()
            print(f"[ae] {u} : {r.status} {len(h)} o ; captcha {len(re.findall('(?i)captcha', h))} ; cloudflare {len(re.findall('cf-chl', h))}", flush=True)
            for f in vu[:40]: print("    ", str(f)[:800])
            print("    champs", [re.sub(r'value="[^"]*"', "", q)[:200] for q in re.findall(r"<(?:input|select|button|iframe)\b[^>]*>", h)][:30], "lignes", len(re.findall("<tr", h)), flush=True)
        except Exception as e:
            print(f"[ae] {u} : {type(e).__name__} {str(e)[:150]}", flush=True)
    b = lire(R, P, "https://www.dhcc.ae/js/communitycrm.js")
    if b: print(re.sub(r"\s+", " ", b.decode("utf-8", "replace"))[:3000])
    b = lire(R, P, "https://www.moet.gov.ae/en/moec-opendata?delta=60")
    if b: print(len(liens(b, "documents/")))


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")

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
    P = R.Poli(); pd = R.pd; import io, html as H
    b = lire(R, P, "https://www.dubaisouth.ae/api/sales-force/company-directory")
    if b:
        d = json.loads(b); l = d["data"]; l = l if isinstance(l, list) else l.get("CompanyDirectory") or list(l.values())[0]
        t = pd.DataFrame(l); print("[ae] Dubai South", len(t), list(t.columns))
        for c in t.columns:
            v = t[c].astype(str); print("   ", c, "distincts", v.nunique(), "vides", int(t[c].isna().sum() + v.eq("").sum()), v.map(R.masque).value_counts().head(4).to_dict())
        print("    formes", t["legalFrame"].astype(str).value_counts().head(15).to_dict() if "legalFrame" in t else "")
    b = lire(R, P, "https://www.dhcc.ae/community_all_pagination?page=1&search=&alpha=&activity=")
    if b:
        x = b.decode("utf-8", "replace"); print("    pages", max([int(q) for q in re.findall(r"page=(\d+)", x)] or [0]), "classes", pd.Series(re.findall(r'<(\w+ class="[^"]{1,60})"', x)).value_counts().head(25).to_dict()); print("    squelette", re.sub(r">[^<]+<", lambda m: ">" + R.masque(m.group(0)[1:-1].strip())[:20] + "<", re.sub(r"\s+", " ", re.sub(r'(href|src|alt|title)="[^"]*"', "", x)))[:1800])
    b = lire(R, P, "https://www.moet.gov.ae/en/moec-opendata?delta=60")
    if b:
        L = [h for h in dict.fromkeys(H.unescape(q) for q in re.findall(r'href="([^"]*documents/[^"]+)"', b.decode("utf-8", "replace")))]
        for u in L:
            u = urllib.parse.urljoin("https://www.moet.gov.ae/", u); nom = urllib.parse.unquote(u).split("/")[-2 if re.search("[0-9a-f-]{36}", u.split("/")[-1]) else -1][:90]
            if not re.search(r"(?i)\.(xlsx?|csv)", u):
                print("    autre fichier", nom); continue
            try:
                c, h, f = P.lire(urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=%"), timeout=90)
                o = pd.read_excel(io.BytesIO(f), sheet_name=None, header=None) if "csv" not in nom.lower() else {}
                big = {k[:20]: v.shape for k, v in o.items()}; print("   ", nom, c, len(f), big if len(big) < 5 else list(big.items())[:4], flush=True)
            except R.Refus as e:
                print("    REFUS", e); break
            except Exception as e:
                print("   ", nom, type(e).__name__, str(e)[:80])
    p, nav, g = R._chrome()
    g.goto("https://newreg.adgm.com/s/search-results", timeout=90000, wait_until="domcontentloaded"); g.wait_for_timeout(15000); h = g.content()
    print("[ae] ADGM captcha :", list(dict.fromkeys(re.sub(r"\s+", " ", q)[:160] for q in re.findall(r"(?i).{60}captcha.{60}", h)))[:14], "cadres", [f.url[:80] for f in g.frames])
    print("    boutons", [re.sub(r"\s+", " ", q.inner_text())[:40] for q in g.query_selector_all("button, label, lightning-tab, h1, h2")][:60])


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")

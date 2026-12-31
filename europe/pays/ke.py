import re, json, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, m=6000000, t=90, **h):
    if not R.permis(u):
        print(f"[ke] {u} : robots.txt interdit", flush=True); return None, ""
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **h}), timeout=t) as r:
            b = r.read(m); print(f"[ke] {u} : {r.status} {r.headers.get('Content-Type')} {len(b)} o ; {r.geturl() if r.geturl() != u else ''}", flush=True)
            return b, r.headers.get("Content-Type") or ""
    except urllib.error.HTTPError as e:
        print(f"[ke] {u} : HTTP {e.code} {e.headers.get('server')} {e.headers.get('cf-mitigated')}", flush=True)
    except Exception as e:
        print(f"[ke] {u} : {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, ""


def masque(t):
    return re.sub(r"[a-z]", "x", re.sub(r"[A-Z]", "X", re.sub(r"\d", "9", t)))


def pdf(b, nom):
    import subprocess
    open("/tmp/g.pdf", "wb").write(b); subprocess.run("which pdftotext >/dev/null || (sudo apt-get -qq update && sudo apt-get -qq install -y poppler-utils) >/dev/null 2>&1; pdftotext -layout /tmp/g.pdf /tmp/g.txt; pdftotext /tmp/g.pdf /tmp/h.txt", shell=True)
    t = open("/tmp/g.txt", encoding="utf8", errors="replace").read(); h = open("/tmp/h.txt", encoding="utf8", errors="replace").read()
    print(f"   {nom} : texte {len(t)} ; Companies Act {len(re.findall('COMPANIES ACT', t))} ; dissol {len(re.findall('(?i)dissol', t))} ; struck {len(re.findall('(?i)struck off', t))}", flush=True)
    return t, h


def avec_chaine(R, u, m=20000000):
    if not R.permis_chaine(u):
        return ""
    time.sleep(1.5)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=90, context=R.contexte_chaine(urllib.parse.urlsplit(u).hostname)) as r:
            b = r.read(m); print(f"[ke] {u} : {r.status} {len(b)} o", flush=True); return b.decode("utf-8", "replace")
    except Exception as e:
        print(f"[ke] {u} : {type(e).__name__} {str(e)[:120]}", flush=True); return ""


def page(c, k=40):
    l = re.findall(r'(?:href|src|action)="([^"#]+)"', c)
    print("   titre", re.findall(r"<title>([^<]*)", c)[:1], "lignes", c.count("<tr"), "th", re.findall(r"<th[^>]*>\s*([^<]{1,40})", c)[:12], [x[-110:] for x in dict.fromkeys(l) if re.search(r"(?i)regist|licen|contract|list|page=|xls|csv|pdf|api|firm|enter", x) and not re.search("[.]css|googleapis", x)][:k], "captcha" if "captcha" in c.lower() else "", flush=True)


def sonde(R):
    import io
    try:
        time.sleep(1); print("parlement", urllib.request.urlopen(urllib.request.Request("https://libraryir.parliament.go.ke/robots.txt", headers=R.UA), timeout=100).read(1500))
    except Exception as e:
        print("parlement", type(e).__name__, str(e)[:100])
    for q in ("registered government suppliers", "borehole drilling contractors", "licensed tourism enterprises", "qualified water resource professionals", "agpo", "registered firms", "licensed", "procurement kenya"):
        b, _ = lire(R, "https://open.africa/api/3/action/package_search?rows=25&q=" + urllib.parse.quote(q))
        if not b:
            break
        for x in json.loads(b)["result"]["results"]:
            if re.search("(?i)contractor|supplier|enterpris|busines|regist|licen[sc]ed|qualified|firm|agpo|tender", x["title"]):
                print("   -", x["title"][:70], x.get("license_id"), (x.get("organization") or {}).get("title"), re.sub(r"\s+", " ", x.get("notes") or "")[:200] if "Kenya" in x["title"] else "", flush=True)
                for r in x["resources"][:5]:
                    if (r.get("format") or "").upper() == "CSV" and re.search("(?i)kenya|bore|water|tourism", x["title"]) and "opendata.go.ke" not in r["url"] and r["url"] not in vus_:
                        vus_.add(r["url"]); c, _ = lire(R, r["url"], 200000000)
                        if c:
                            try:
                                d = R.pd.read_csv(io.BytesIO(c), dtype=str, encoding_errors="replace", on_bad_lines="skip"); print("     ", d.shape, {k: (int(d[k].nunique()), masque(str(d[k].dropna().iloc[0]))[:40] if d[k].notna().any() else None) for k in d.columns[:25]}, flush=True)
                            except Exception as e:
                                print("     ", type(e).__name__, str(e)[:100])
    for u in ("https://www.ca.go.ke/sites/default/files/2026-11/REGISTER%20FOR%20TELECOMMUNICATIONS%20LICENSEES.pdf", "https://www.ca.go.ke/sites/default/files/2026-10/Licensed%20Postal%20and%20Courier%20Operators%20October%202026.pdf",
              "https://www.treasury.go.ke/wp-content/uploads/2020/11/Supplier-Registration-List-2019-2020-2020-2021FY.pdf", "https://www.kra.go.ke/images/publications/Licensed-Transit-Go-Downs-2026.pdf"):
        b, ct = lire(R, u, 120000000)
        if b and b[:4] == b"%PDF":
            t, h = pdf(b, u[-40:]); L = [l for l in t.splitlines() if l.strip()]; print("   pages", t.count("\f"), "lignes", len(L), "LTD", len(re.findall(r"(?i)\b(?:ltd|limited)\b", t)))
            print("\n".join("      " + masque(l)[:190] for l in L[:8] + L[len(L) // 2:len(L) // 2 + 8]), flush=True)
    for u in ("https://kmpdc.go.ke/", "https://kmpdc.go.ke/Registers/", "https://www.sasra.go.ke/", "https://www.centralbank.go.ke/", "https://www.kisumu.go.ke/", "https://pbora.go.ke/", "https://tra.go.ke/", "https://www.kra.go.ke/publications", "https://newsite.icta.go.ke/prequalification", "https://dataportal.odpc.go.ke/", "https://nema.go.ke/general-downloads"):
        b, _ = lire(R, u); b and page(b.decode("utf-8", "replace"), 25)


vus_ = set()


def recolte(R):
    raise RuntimeError("pas encore prêt")

"""Jersey : essais et récolte (sources officielles ouvertes)."""
import collections, csv, io, json, re, urllib.parse, zipfile


def texte(b):
    x = re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", b.decode("utf-8", "replace"))
    return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x)).strip()


def sonde(R):
    P = R.Poli(); C = collections.Counter
    def voir(n, u, m=500, liens=None, **k):
        try:
            c, e, b = P.lire(u, **k); x = b.decode("utf-8", "replace")
            print(f"[{n}] {c} {len(b)} o {e.get('Content-Type')} {u}\n    {texte(b)[:m]}")
            if liens:
                print("    liens", sorted(set(h for h in re.findall(r'(?:href|src|action)=["\']([^"\']+)', x) if re.search(liens, h)))[:40])
                print("    form", R.masque_html(x)[:3000])
            return b
        except Exception as x:
            print(f"[{n}] {type(x).__name__} {str(x)[:200]} {u}")
    voir("oic-robots", "https://portal.jerseyoic.org/robots.txt", 500)
    voir("oic", "https://portal.jerseyoic.org/Registrations/RegistrySearch/Index", 1500, r".")
    voir("oic-cond", "https://jerseyoic.org/terms-and-conditions/", 3000, r"(?i)term|privacy|disclaim|copyright")
    voir("char-robots", "https://register.charitycommissioner.je/robots.txt", 500)
    voir("char", "https://register.charitycommissioner.je/", 1500, r".")
    voir("fsa", "https://www.iomfsa.im/register-search/", 9000, r"(?i)search|regist|term|legal|copyright|disclaim")
    try:
        c, e, b = P.lire("https://apps.irs.gov/app/fatcaFfiList/data/FFIListFullCsv.zip", timeout=600); z = zipfile.ZipFile(io.BytesIO(b))
        r = list(csv.DictReader(io.TextIOWrapper(z.open(z.namelist()[0]), "utf-8-sig", errors="replace"))); k = list(r[0]); print("[giin]", len(r), k)
        pays = k[-1]
        print("   ", {p: n for p, n in C(q[pays] for q in r).items() if re.search(r"(?i)jersey|man\b", p or "")}); print("   ", [q for q in r if "JERSEY" in (q[pays] or "").upper()][:3])
    except Exception as x:
        print("[giin]", type(x).__name__, str(x)[:200])
    try:
        b = P.lire("https://download.companieshouse.gov.uk/en_pscdata.html")[2].decode(); f = re.search(r'psc-snapshot-[\d-]+_15of\d+\.zip', b).group(0)
        b = P.lire("https://download.companieshouse.gov.uk/" + f, timeout=900)[2]; z = zipfile.ZipFile(io.BytesIO(b)); kinds = C(); pays = C(); lieux = C(); ex = []; formes = {"je": C(), "im": C()}
        for l in z.open(z.namelist()[0]):
            d = json.loads(l)["data"]; kinds[d.get("kind")] += 1; i = d.get("identification")
            if not i or "individual" in d.get("kind", ""):
                continue
            t = " | ".join(str(i.get(c) or "") for c in ("country_registered", "place_registered", "legal_authority")); a = (d.get("address") or {}).get("country") or ""
            cc = "je" if re.search(r"(?i)\bjersey\b", t + a) and not re.search(r"(?i)new jersey", t) else "im" if re.search(r"(?i)isle of man|\bIOM\b", t + a) else None
            if cc:
                pays[(cc, str(i.get("country_registered")))] += 1; lieux[(cc, str(i.get("place_registered")))] += 1; formes[cc][R.masque(i.get("registration_number"))] += 1; ex.append({**{c: d.get(c) for c in ("name", "ceased", "address")}, **i})
        print("[psc]", f, dict(kinds)); print("   pays", pays.most_common(50)); print("   lieux", lieux.most_common(60)); print("   formes", {c: v.most_common(25) for c, v in formes.items()}); print("   ex", json.dumps(ex[:6]))
    except Exception as x:
        print("[psc]", type(x).__name__, str(x)[:200])
    try:
        R.telecharger("https://www.sec.gov/Archives/edgar/daily-index/bulkdata/submissions.zip", "/tmp/sec.zip"); z = zipfile.ZipFile("/tmp/sec.zip"); n = z.namelist(); print("[sec]", len(n)); inc = C(); bur = C(); ex = []; t = C()
        for q in n:
            if "-submissions-" in q or not q.startswith("CIK"):
                continue
            s = z.open(q).read(6000).decode("utf-8", "replace"); m = re.search(r'"stateOfIncorporation":\s*"(Y8|Y9)"', s)
            o = re.search(r'"business":\s*\{[^}]*"stateOrCountry":\s*"(Y8|Y9)"', s)
            if m:
                inc[m.group(1)] += 1; t[re.search(r'"entityType":\s*"([^"]*)', s).group(1)] += 1; ex.append(s[:900])
            elif o:
                bur[o.group(1)] += 1
        print("   immatriculées", dict(inc), "bureau seulement", dict(bur), dict(t)); print("   ", ex[:2])
    except Exception as x:
        print("[sec]", type(x).__name__, str(x)[:200])

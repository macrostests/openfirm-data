"""Zimbabwe : listes officielles publiées (Banque de réserve, gazette, PRAZ)."""
import re, subprocess, urllib.parse


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


GAZETTE = "https://zilslib.co.zw/wp-content/uploads/2026/09/Government-Gazette-Vol.-66-Extraordinary-PRAZ-Approved-List-4.9.26.pdf"


def _gazette(b):
    """Une ligne par inscription : nom, ville, catégorie. Ni adresse électronique ni téléphone ne sont gardés."""
    L = _pdf(b).split("\n"); S = []; cat = ""; lib = ""; r = None; col = 0; tab = False; tampon = ""
    for l in L:
        s = l.strip()
        if not s or "Government Gazette Extraordinary" in s:
            continue
        if re.match(r"(?i)NOTICE is hereby", s) or re.match(r"General Notice", s):
            tab = False; tampon = ""; r = None
        if re.match(r"(?i)no\.?\s+organi[sz]ation", s):
            tab = True; m = re.search(r"(?i)categor(?:y|ies)\s*:?\s*([A-Z]{1,2}\s*/\s*[A-Z]{1,3}\s*/\s*\d+)", tampon)
            if tampon:
                cat = re.sub(r"\s", "", m.group(1)) if m else ""; k = re.search(r"(?i)registered\s+suppliers?\s+of\s+(.{3,160}?)\s*[—–-]*\s*\(", tampon); lib = k.group(1).strip(" —–-") if k else ""
            tampon = ""; r = None; continue
        if not tab:
            tampon += " " + s; continue
        n = re.match(r"\s*(\d{1,4})\s*\.?(?=\s|$)", l); x = l[n.end():] if n else l; dec = len(l) - len(x)
        m = re.search(r"\S*@\S*", x)
        if m:
            r = {"no": n.group(1) if n else "", "nom": x[:m.start()].strip(), "cat": cat, "lib": lib, "ville": ""}; S.append(r); col = dec + m.start()
            v = re.search(r"\d\s{2,}([A-Za-z][A-Za-z .'-]{2,30})$", x[m.end():].rstrip()); r["ville"] = v.group(1) if v else ""
        else:
            y = re.split(r"\s{3,}|(?<!\S)\+?\d{9,}", l[dec if n else 0:max(col - 1, 30)].strip())[0].strip() if r else ""
            if n and r and not r["no"]:
                r["no"] = n.group(1); r["nom"] += " " + y
            elif n and y:
                r = {"no": n.group(1), "nom": y, "cat": cat, "lib": lib, "ville": ""}; S.append(r)
            elif r and y and re.search(r"[A-Za-z]{2}", y) and len(l) - len(l.lstrip()) < 30:
                r["nom"] += " " + y
    return S


def _table(R, h):
    import html as H
    f = lambda k: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()
    return [[f(k) for k in re.findall(r"(?s)<t[dh].*?</t[dh]>", y)] for x in re.findall(r"(?s)<table.*?</table>", h) for y in re.findall(r"(?s)<tr.*?</tr>", x)]


def sonde(R):
    P = R.Poli(); cle = lambda s: re.sub(r"(PRIVATE|PVT|LIMITED|LTD|PL$|COMPANY)", "", re.sub(r"[^\w]", "", s.upper().split("TRADING AS")[0].split(" T/A ")[0]))
    R.r2().download_file("openfirm-site", "_state/europe/zw/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); K = set(a["nom"].fillna("").map(cle))
    c, e, b = P.lire(GAZETTE); D = R.pd.DataFrame(_gazette(b)); D["k"] = D["nom"].map(cle)
    print(len(D), "inscriptions", D["k"].nunique(), "noms ; nouveaux", len(set(D["k"]) - K), "villes vides", (D["ville"] == "").mean(), "sans no", (D["no"] == "").sum(), D["nom"].str.len().describe().to_dict())
    print(D.groupby(["cat", "lib"]).size().sort_values(ascending=False).to_dict()); print(D["ville"].value_counts().head(40).to_dict(), D["ville"].nunique())
    g = D.groupby("cat")["no"].apply(lambda s: (len(s), max([int(v) for v in s if v] or [0]))); print("lus/dernier no", g[g.map(lambda v: abs(v[0] - v[1]) > 3)].to_dict())
    N = D[~D["k"].isin(K)].drop_duplicates("k"); print(N["nom"].sample(50, random_state=1).tolist()); print("LONGS", D[D["nom"].str.len() > 75]["nom"].head(12).tolist(), "COURTS", D[D["nom"].str.len() < 5]["nom"].head(20).tolist(), flush=True)
    for u in ("https://www.zera.co.zw/liquid-fuels-licensees/", "https://www.zera.co.zw/lpg-licensees/"):
        T = _table(R, P.lire(u)[2].decode("utf-8", "replace")); s = {cle(t[0]) for t in T if len(t) > 4}; print(u, len(T), len(s), len(s - K), R.pd.Series([t[2] for t in T if len(t) > 4]).value_counts().to_dict(), R.pd.Series([t[4] for t in T if len(t) > 4]).value_counts().head(25).to_dict(), R.pd.Series([t[5] for t in T if len(t) > 5]).value_counts().head(8).to_dict(), flush=True)
    c, e, b = P.lire("https://www.zera.co.zw/wp-content/uploads/simple-file-list/Renewable-Energy-Service-Providers/REGISTERED-RE-SERVICE-PROVIDERS-AS-OF-25-November-2026.pdf"); t = _pdf(b, "re"); L = [l for l in t.split("\n") if l.strip()]; print("RE", len(b), len(L)); print("\n".join(re.sub(r"\S+@\S+", "@", l)[:170] for l in L[:16]))
    c, e, b = P.lire("https://www.zimra.co.zw/downloads?download=4519:lcensed-agents-for-2026"); L = [l for l in _pdf(b, "ag").split("\n") if l.strip()]; print("AG", len([l for l in L if re.match(r"\s*2026\s+\d{9}", l)])); print("\n".join(re.sub(r"\S+@\S+", "@", l)[:150] for l in L[200:212]))
    T = _table(R, P.lire("https://www.zimra.co.zw/domestic-taxes/vat/consolidated-list-of-value-added-withholding-tax-agents")[2].decode("utf-8", "replace")); print("VAT", len(T), T[:3])
    for u in ("https://hpa.co.zw/registered-facilities/", "https://portal.mcaz.co.zw/licensing-establishment-li/", "https://ama.co.zw/", "https://www.zida.co.zw/"):
        try:
            c, e, b = P.lire(u); h = b.decode("utf-8", "replace"); T = _table(R, h); x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", h)))
            print("==", u, c, len(b), len(T), T[:4], [k for k in re.findall(r'href="([^"]+)"', h) if re.search(r"(?i)\.(pdf|xlsx?|csv)|list|regist", k)][:20], re.findall(r'(?:ajax|api|admin-ajax|wdt|table_id)[^\s"<>]{0,80}', h)[:10]); print(len(x), x[2500:4500], flush=True)
        except Exception as q:
            print("==", u, type(q).__name__, str(q)[:100])

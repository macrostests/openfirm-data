"""Grenade : avis de la Gazette officielle (sociétés radiées) et marchés publics attribués. Le registre lui-même n'est pas lu."""
import re, html, json, io, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        u = urllib.parse.quote(u, safe=":/%?&=,+;~#!()"); c, e, b = P.lire(u, **k); print(f"{c} {len(b)} {e.get('Content-Type')} {u[:200]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"{type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def texte(b):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))).strip()


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def base(R, cc):
    try:
        s = R.r2_json(f"{cc}/stats.json"); print(cc, "stats", str(s)[:500])
    except Exception as x:
        print(cc, "stats", type(x).__name__, str(x)[:80])
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/b.parquet"); d = R.pd.read_parquet("/tmp/b.parquet"); print(cc, len(d), d["source"].value_counts().to_dict(), d["statut"].value_counts().to_dict())
    except Exception as x:
        print(cc, "base", type(x).__name__, str(x)[:80])


def accueil(R, P, us, n=90, t=300):
    for u in us:
        c, b = lire(R, P, u)
        if c == 200 and b[:4] != b"%PDF":
            L = list(dict.fromkeys((a.replace("https://", ""), x[:60]) for a, x in liens(u, b))); print("  texte", texte(b)[:t]); print("  liens", len(L), L[:n])


def wp(R, P, site, mots):
    for q in mots:
        c, b = lire(R, P, f"{site}/wp-json/wp/v2/media?search={q}&per_page=100&_fields=source_url,date")
        if c != 200:
            return
        try:
            print("  ", q, [(x["date"][:10], x["source_url"].split("/uploads/")[-1]) for x in json.loads(b) if not re.search(r"(?i)\.(png|jpe?g|webp|gif)$", x["source_url"])][:60])
        except Exception as x:
            print("  ", type(x).__name__)

def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def voir(R, P, u, pages=(0, 1, 2), n=900):
    c, b = lire(R, P, u)
    if b[:4] != b"%PDF":
        print("  pas un PDF", texte(b)[:200]); return
    D = pdf(b); T = [p.get_text("text", sort=True) for p in D]; print("  pages", len(D), "caractères", sum(map(len, T)), "LIMITED", sum(len(re.findall(r"(?i)\b(?:ltd|limited|inc|corp|llc|s\.?a)\b", t)) for t in T), "images", sum(len(p.get_images()) for p in D))
    for i in pages:
        if i < len(T):
            print(f"  --- p{i}", re.sub(r"[ \t]{3,}", "  |  ", T[i])[:n].replace("\n", " // "))
    return T


SUF = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|corp|corporation)\b")
G = "https://gazettes.gov.gd/index.php/publications"


def numeros(R, P):
    V = {}
    for a in range(2015, 2028):
        s = 0
        while True:
            c, b = lire(R, P, f"{G}/{a}" + (f"?start={s}" if s else "")); n = len(V); V.update({x[0]: a for x in liens(G, b) if "viewdocument" in x[0]})
            if c != 200 or len(V) == n or s > 200:
                break
            s += len(V) - n
    return V


OFF = "publication officielle, aucune licence écrite"
GAZ = "Grenade, avis de la Gazette officielle (registre des sociétés, GARFIN)"
MAR = "Grenade, marchés publics attribués (Public Procurement Board)"
NUM = re.compile(r"(?i)\(?Company (?:Number|Nos?)\.?:? ?(\d{1,4}) of (\d{4})(?: ?[-–—] ?(\d{2,6}))?\)?")
ORG = re.compile(r"(?i)\b(?:ltd|limited|inc|incorporated|llc|corp|corporation|co|company|plc|construction|services?|enterprises?|consult\w*|engineering|group|associates|supplies|equipment|international|trucking|solutions|agency|agencies|motors|hardware|contractors?|printers?|printing|trading|systems|architects?|builders|industries|electrical|security|university|institute)\b|&")
MOIS = {m: i for i, m in enumerate("january february march april may june july august september october november december".split(), 1)}


def cle(v):
    return re.sub(r"LIMITED$", "LTD", re.sub(r"[^\w]", "", str(v or "").upper().replace("&", "AND")))


def date_fr(v):
    m = re.search(r"(?i)([a-z]+) (\d{1,2})(?:st|nd|rd|th)?,? (\d{4})", v) or re.search(r"(?i)(\d{1,2}) ?(?:st|nd|rd|th)? ?(?:day of )?([a-z]+),? (\d{4})", v)
    if not m:
        return None
    a, b = (m[1], m[2]) if m[1].isalpha() else (m[2], m[1]); return f"{m[3]}-{MOIS[a.lower()]:02d}-{int(b):02d}" if a.lower() in MOIS else None


def gazette(R, P):
    O = []; n = 0; r = 0
    for u, a in numeros(R, P).items():
        try:
            c, e, b = P.lire(u)
            if b[:4] != b"%PDF":
                continue
            t = re.sub(r"\s+", " ", " ".join(p.get_text() for p in pdf(b))); n += 1
        except R.Refus as x:
            print("[gd] REFUS", x); break
        except Exception as x:
            print("[gd]", type(x).__name__, flush=True); continue
        m = re.search(r"-([a-z]+)-(\d{1,2})(?:st|nd|rd|th)?-(20\d\d)|-(\d{1,2})(?:st|nd|rd|th)?-([a-z]+)-(20\d\d)", u); jour = date_fr(f"{m[1]} {m[2]}, {m[3]}" if m[1] else f"{m[5]} {m[4]}, {m[6]}") if m else None; jour = jour or f"{a}-12-31"
        for m in NUM.finditer(t):
            av = t[max(0, m.start() - 130):m.start()]; av = re.split(r"(?:of the(?: said)? Act\.?|of Companies\.?|\b(?:19|20)\d\d\.?(?: ?[-–—] ?\d{2,6})?|Effective Date[^:]*:|\b\d{1,2}\.|[•●:]|COMPANY NAME| the Companies Act\.?)\s+(?=\S)", av)[-1].strip(" -–,."); ctx = t[max(0, m.start() - 1500):m.start()]; k = max((ctx.lower().rfind(x), v) for x, v in (("struck off", "radiée"), ("strike-off", "radiée"), ("dissol", "dissoute"), ("winding", "liquidation"), ("been restored", "rétablie"), ("been revived", "rétablie"), ("restored to", "rétablie"), ("change of name", "changement de nom"), ("amalgamat", "fusion")))
            av = re.sub(r"^.*?(?:GAZETTE,.*?— \(No\. \d+\) ?\d*|NOTICE|— \(No\. \d+\)|pursuant to [Ss]ection [\d()a-z]+\.) ", "", av)
            if not (4 < len(av) < 90) or k[0] < 0 or not re.search(r"[A-Z]{2}", av) or av == "OF DISSOLUTION":
                r += 1; continue
            ef = date_fr((re.match(r".{0,12}Effective Date[^:]{0,20}: ?(.{6,25})", t[m.end():m.end() + 70]) or [0, ""])[1]) or next((date_fr(x) for x in re.findall(r"(?i)(?:effective|effect from)(?: the)? (.{6,35})", ctx)[-1:]), None)
            O.append({"numero": f"{m[2]}-{int(m[1])}", "nom": av, "avis": k[1], "jour": jour, "fin": ef, "x_numero_interne": m[3]})
        for m in re.finditer(r"(?i)register of international companies", t):
            z = re.split(r"(?i)section \d+ also|dated this|denis felix|executive director", t[m.end():m.end() + 6000])[0]
            for q in re.finditer(r"(?:^|\s)\d{1,3}\.? ([^\d].{3,70}?(?:Ltd|Limited|Inc|Corp|Corporation|LLC|S\.A)\.?) (\d{3,5})(?= )", z):
                O.append({"numero": "INT-" + q[2], "nom": q[1], "avis": "radiée", "jour": jour, "fin": None})
    print(f"[gd] {n} numéros lus, {len(O)} mentions, {r} mentions écartées", flush=True); return O


def marches(R, P, maxi=None):
    N = collections.OrderedDict(); U = []; p = 1
    while True:
        c, b = lire(R, P, f"https://procurement.gov.gd/wp-json/wp/v2/contract-award?per_page=100&page={p}")
        if c != 200:
            break
        J = json.loads(b); U += [(x["link"], x["date"][:10]) for x in J]; p += 1
        if maxi and p == 2:
            print({k: str(v)[:150] for k, v in J[0].items()})
        if len(J) < 100:
            break
    print(f"[gd] {len(U)} marchés", flush=True)
    for u, d in U[:maxi]:
        try:
            c, _, b = P.lire(u)
        except R.Refus as x:
            print("[gd] REFUS", x); break
        except Exception:
            continue
        t = texte(b); m = re.search(r"Contractor/Supplier Awarded (.{3,90}?) Amount", t) or re.search(r"Award(?:ed|) ?[Tt]o:? (.{3,90}?) (?:Amount|XCD|In the year)", t) or re.search(r"Awd to: (.{3,90}?) XCD", t)
        if m and ORG.search(m[1]) and not re.match(r"(?i)(?:dr|mr|mrs|ms|various|n/a|see)\b", m[1]):
            N[cle(m[1])] = (m[1].strip(), d)
        elif maxi:
            print("  sans nom", t[900:1500])
    print(f"[gd] {len(N)} titulaires (organismes)", flush=True); return N


def base_gd(R, P, maxi=None):
    import hashlib
    D = R.pd.DataFrame(gazette(R, P)).sort_values("jour", kind="stable"); O = []
    for k, g in D.groupby("numero"):
        x = g.iloc[-1]; st = {"radiée": "radie", "dissoute": "radie", "fusion": "autre", "rétablie": "actif", "changement de nom": "actif"}.get(x["avis"], "autre"); h = re.match(r"(\d{4})-", k)
        O.append({"numero": k, "numero_registre": k, "nom": x["nom"], "statut": st, "date_fin": (x["fin"] if isinstance(x["fin"], str) else x["jour"]) if st == "radie" else None, "x_annee_immatriculation": h and h[1], "x_numero_interne": x["x_numero_interne"] if isinstance(x["x_numero_interne"], str) else None, "x_avis": x["avis"], "x_date_avis": x["jour"], "source": GAZ})
    vus = {cle(o["nom"]) for o in O}
    for k, (n, d) in marches(R, P, maxi).items():
        if k not in vus:
            O.append({"numero": "M" + hashlib.sha1(k.encode()).hexdigest()[:10], "nom": n, "statut": "autre", "x_date_avis": d, "source": MAR})
    o = R.pd.DataFrame(O); o["pays"] = "gd"; o["id"] = "gd:" + o["numero"]; o["licence"] = OFF; o["individuelle"] = False; return o.drop_duplicates("id")


def sonde(R):
    P = R.Poli(); o = base_gd(R, P, 8); print(len(o), o["source"].value_counts().to_dict(), o["x_avis"].value_counts().to_dict(), {c: int(o[c].notna().sum()) for c in o.columns}); print(o[["numero", "nom", "statut", "date_fin", "x_avis"]].to_string())


def recolte(R):
    P = R.Poli(); o = base_gd(R, P)
    if len(o) < 150:
        raise RuntimeError("lecture incomplète")
    R.ecrire("gd", R.avec_ancienne("gd", o), {"source": GAZ + " ; " + MAR + " ; GLEIF", "licence": OFF, "lu_le": "2027-01-01", "partiel": True, "note": "sociétés citées dans les avis de 2015 à 2026 et titulaires de marchés publics ; le registre n'est pas lu"})

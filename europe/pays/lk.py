"""Sri Lanka : réunion de listes officielles. Gazette hebdomadaire depuis 2006 (avis de constitution, de changement de nom et de radiation, avec le numéro
du registre), annuaire des exportateurs (Export Development Board), fournisseurs inscrits de la Road Development Authority (2025 et 2026), sociétés inscrites
au SVAT au 01.01.2024 (base d'avant). PARTIEL. Secrétaires, dirigeants, contacts, téléphones et courriels ne sont jamais gardés."""
import re, json, subprocess, html as H, urllib.parse, collections, datetime, threading, time

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
D = "https://documents.gov.lk"
NUM = re.compile(r"(?<![A-Za-z])(P\s?\.?\s?[VB]|P\.?Q|G\.?\s?[AL]|F\.?\s?C|N\.?F|O\.?C|PCC)(?:\s*\(?S\)?)?[\s.:/\-–‑]*([0-9O]{1,8})(?![\d/])")
SOC = re.compile(r"(?i)\b(?:ltd|limited|plc|pvt|private|guarantee)\b")
MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
ETQ = [("ancien", r"(?:the\s+)?(?:former|previous|old|existing|earlier)\s+(?:company\s+)?name(?:\s+of)?(?:\s+the)?(?:\s+company)?"),
       ("nouveau", r"(?:the\s+)?(?:new|present|changed|current|amended)\s+(?:company\s+)?name(?:\s+of)?(?:\s+the)?(?:\s+company)?"),
       ("num", r"(?:the\s+|your\s+)?(?:(?:company\s+)?(?:(?:registration|registered|incorporation|reg\.?|company|inc\.?)\s*)*(?:number|no\b\.?)(?:\s*of\s*(?:the\s*)?(?:incorporation|company|registration))?)(?:\s*and\s*date)?"),
       ("nom", r"(?:the\s+)?(?:name\s+of\s+(?:the\s+)?(?:\w+\s+)?compan(?:y|ies)|company(?:'s|’s)?\s+name|name)"),
       ("date", r"(?:the\s+|and\s+)?(?:date(?:\s+of(?:\s+the)?\s+(?:incorporation|registration))?|incorporat(?:ed|ion)\s+(?:on|date)|date\s+incorporated)"),
       ("adr", r"(?:the\s+)?(?:address(?:\s+of)?(?:\s+the)?(?:\s+registered)?(?:\s+office)?(?:\s+of)?(?:\s+the)?(?:\s+company)?|registered(?:\s+office)?(?:\s+address)?(?:\s+of(?:\s+the)?\s+company)?|(?:regd\.?|reg\.?)\s+office)")]
ETQ = [(k, re.compile(r"(?i)^" + r + r"\s*(?:is\s*)?[:;]\s*(.*)$")) for k, r in ETQ]
FIN = re.compile(r"(?i)^(?:\(?\s*(?:pvt|private|pte)\.?\s*\)?\.?\s*)?(?:ltd|limited|plc)\.?$|^\(?(?:pvt|private)\.?\)?$|^lanka\s*(?:\(\w+\))?\s*(?:limited|ltd)\.?$")
REF = re.compile(r"^\d\d\s*[-–‑]\s*\d{1,4}(?:\s*/\s*\d+)?$"); TIRET = re.compile(r"^[\s—–_‑-]{5,}$")
VILLES = """Colombo Kandy Galle Negombo Jaffna Kurunegala Anuradhapura Polonnaruwa Trincomalee Batticaloa Matara Ratnapura Badulla Gampaha Kalutara Panadura Moratuwa Dehiwala Kotte Nugegoda Maharagama Homagama
Kaduwela Malabe Battaramulla Rajagiriya Boralesgamuwa Piliyandala Kesbewa Kottawa Wattala Ragama Kelaniya Kadawatha Kiribathgoda Katunayake Seeduwa Minuwangoda Divulapitiya Nittambuwa Veyangoda Avissawella
Hanwella Horana Beruwala Aluthgama Ambalangoda Hikkaduwa Weligama Tangalle Hambantota Embilipitiya Balangoda Kegalle Mawanella Warakapola Gampola Nawalapitiya Hatton Bandarawela Welimada Monaragala Wellawaya
Ampara Kalmunai Akkaraipattu Vavuniya Mannar Kilinochchi Mullaitivu Puttalam Chilaw Wennappuwa Marawila Kuliyapitiya Narammala Matale Dambulla Peradeniya Katugastota Kundasale Biyagama Delgoda Pannipitiya
Kolonnawa Wellampitiya Welisara Mabole Hendala Bandaragama Wadduwa Kirulapone Thalawathugoda Athurugiriya Padukka Mirigama Giriulla Pannala Wariyapola Nikaweratiya Kekirawa Medawachchiya Tissamaharama Deniyaya Akuressa""".split()
RV = re.compile(r"\b(" + "|".join(VILLES) + r"|Ja[- ]?Ela|Mount Lavinia|Nuwara Eliya|Sri Jayawardenepura(?: Kotte)?)\b", re.I)


def ville(a):
    m = RV.findall(a or ""); return (m[-1].title().replace("Ja Ela", "Ja-Ela").replace("Ja-ela", "Ja-Ela")) if m else None


def numero(s):
    m = NUM.search(s or "")
    if not m:
        return None
    p = re.sub(r"[\s.]", "", m.group(1)).upper(); n = int(m.group(2).replace("O", "0")); return None if not n else f"{p} {n:08d}" if n >= 200000 else f"{p} {n}"


def date(s):
    s = re.sub(r"(?i)(\d)\s*(?:st|nd|rd|th)\b", r"\1", s or ""); j = None
    m = re.search(r"(?i)\b(\d{1,2})\s*(?:day)?\s*(?:of)?[\s,.]*([a-z]{3})[a-z]*[\s,.]*((?:19|20)\d\d)", s)
    if m and m.group(2).lower() in MOIS:
        j = (m.group(3), MOIS[m.group(2).lower()], m.group(1))
    m = re.search(r"(?i)\b([a-z]{3})[a-z]*\s+(\d{1,2})\s*,?\s*((?:19|20)\d\d)", s)
    if not j and m and m.group(1).lower() in MOIS:
        j = (m.group(3), MOIS[m.group(1).lower()], m.group(2))
    m = re.search(r"\b(\d{1,2})\s*[./-]\s*(\d{1,2})\s*[./-]\s*((?:19|20)\d\d)\b", s)
    if not j and m:
        j = (m.group(3), m.group(2), m.group(1))
    m = re.search(r"\b((?:19|20)\d\d)\s*[./-]\s*(\d{1,2})\s*[./-]\s*(\d{1,2})\b", s)
    if not j and m:
        j = m.groups()
    try:
        return datetime.date(*map(int, j)).isoformat() if j else None
    except ValueError:
        return None


def propre(n):
    n = re.sub(r"\s+", " ", (n or "").replace("ﬃ", "ffi").replace("ﬁ", "fi").replace("ﬂ", "fl")).strip(" -–—,;:.\"“”'‘’")
    n = re.sub(r"(?i)^(?:M\s*/\s*s\.?|Messrs\.?)\s+", "", n); n = re.sub(r"(?i)\(\s*(pvt|private)\s*\.?\s*\)", lambda m: "(" + m.group(1) + ")", n); return re.sub(r"(?i)(\b(?:ltd|limited|plc)\b)\.?\s*(?:\(.{0,40}|was\b.*|has\b.*|and\b.*|bearing.*)?$", r"\1", n).strip()


def cle(n):
    n = re.sub(r"(?i)\b(?:private|pvt|pte|ltd|limited|plc|the)\b", " ", (n or "").replace("&", " and ")); return re.sub(r"[^A-Z0-9]", "", re.sub(r"(?i)\bcompany\b", "CO", n).upper())


def forme(n, no=""):
    p = (no or "").split(" ")[0]; u = (n or "").upper()
    return {"PV": "Private limited company (Pvt Ltd)", "PB": "Public limited company", "PQ": "Public limited company (PLC)", "GA": "Company limited by guarantee", "GL": "Company limited by guarantee", "FC": "Overseas company", "OC": "Offshore company", "NF": "Overseas company", "PCC": "Port City company"}.get(p) or (
        "Public limited company (PLC)" if re.search(r"\bPLC\b", u) else "Private limited company (Pvt Ltd)" if re.search(r"\b(?:PVT|PRIVATE|PTE)\b", u) else "Limited company" if re.search(r"\b(?:LTD|LIMITED)\b", u) else None)


def pages(pdf):   # mots et positions, page par page
    x = subprocess.run(["pdftotext", "-bbox", pdf, "-"], capture_output=True, text=True, errors="replace").stdout
    for p in x.split("<page ")[1:]:
        w = float(re.search(r'width="([\d.]+)"', p).group(1)); M = [(float(a), float(b), float(c), float(d), H.unescape(t)) for a, b, c, d, t in re.findall(r'<word xMin="([-\d.]+)" yMin="([-\d.]+)" xMax="([-\d.]+)" yMax="([-\d.]+)">(.*?)</word>', p)]; yield w, M


def rangs(M):   # mots groupés en lignes d'après leur milieu vertical
    out = []
    for m in sorted(M, key=lambda m: ((m[1] + m[3]) / 2, m[0])):
        y = (m[1] + m[3]) / 2
        if out and abs(y - out[-1][0]) < 3.5:
            out[-1][1].append(m)
        else:
            out.append([y, [m]])
    return [(y, sorted(l)) for y, l in out]


def colonnes(w, M):   # lignes dans l'ordre de lecture : colonne de gauche, puis colonne de droite
    if not M:
        return [], []
    a, b = sorted(m[0] for m in M)[len(M) // 50], sorted(m[2] for m in M)[-1 - len(M) // 50]; mid = (a + b) / 2
    tr = [m for m in M if m[0] < mid - 4 and m[2] > mid + 4]; L = rangs(M); double = len(tr) < 0.35 * len(L)
    if not double:
        return L, L
    T = {id(m) for m in tr}; G, Dr, S = [], [], []
    for y, l in L:
        if any(id(m) in T for m in l):
            S += G + Dr + [(y, l)]; G, Dr = [], []
        else:
            g = [m for m in l if (m[0] + m[2]) / 2 < mid]; d = [m for m in l if (m[0] + m[2]) / 2 >= mid]
            if g: G.append((y, g))
            if d: Dr.append((y, d))
    return S + G + Dr, L


def joint(l):
    return " ".join(m[4] for m in l)


def etiquettes(S):   # blocs « étiquette : valeur »
    R, cur, k, vx, n, yp = [], {}, None, 0, 0, 0
    def ferme():
        nonlocal cur, k
        if cur: R.append(cur)
        cur, k = {}, None
    prose = []
    for y, l in S:
        t = joint(l).strip()
        if TIRET.match(t) or REF.match(t) or re.match(r"(?i)^(?:public |legal )?notices?$", t):
            if not (k and len(cur) < 2 and REF.match(t)):
                if cur and prose and "date" not in cur:
                    m = re.search(r"(?i)incorporat\w*[^.]{0,60}?\bon\b(.{4,45})", " ".join(prose)); cur["date"] = m.group(1) if m else ""
                ferme(); prose = []
            continue
        h = next(((e, m) for e, r in ETQ for m in [r.match(t)] if m), None)
        if h:
            e, m = h; e0 = "nom" if e == "nouveau" else e
            if e0 in cur: 
                d0 = cur.get("date"); ferme()
            i = next((i for i, x in enumerate(l) if re.search(r"[:;]", x[4])), 0); s = [x for x in l[i + 1:]]; vx = s[0][0] if s else l[i][2] + 2; k = e0; cur[k] = m.group(1); n = 0; yp = y
            if e == "nouveau": cur["chg"] = 1
            continue
        if k == "adr" and (0 > y - yp or y - yp > 17 or re.search(r"(?i)(?:[a-z]{3}|\d)\.$", cur[k]) and len(cur[k]) > 14):
            k = None
        if k and n < 4:
            yp = y; s = [x for x in l if x[0] >= vx - 9]; n += 1
            if k in ("nom", "ancien") and FIN.match(t) and not re.search(r"(?i)\b(?:ltd|limited|plc)\.?$", cur[k]):
                cur[k] += " " + t; continue
            if s and len(s) < len(l) and re.match(r"(?i)^(?:and\s+date|date)\s*:", joint(l)) is None and re.match(r"(?i)^(?:company|office|registered|of|the|address|incorporation|number|name)\b", t) or s and len(s) == len(l) and vx > min(x[0] for _, q in S[:1] for x in q) + 20:
                if not (k in ("nom", "ancien") and re.search(r"(?i)\b(?:ltd|limited|plc)\.?\)?$", cur[k])) and k != "num":
                    cur[k] += " " + joint(s)
                continue
        k = None; prose.append(t)
    ferme(); return R


def tableaux(L):   # lignes « rang, nom, numéro, date, adresse »
    R = []
    for i, (y, l) in enumerate(L):
        for j, m in enumerate(l):
            q = m[4] + (" " + l[j + 1][4] if j + 1 < len(l) else "")
            if not re.match(r"^(?:P\.?[VB]|PQ|G[AL]|FC)\b|^(?:PV|PB|PQ|GA|GL)[\d-]", m[4]) or not NUM.match(q):
                continue
            g = l[:j]
            while g and re.match(r"^\(?\d{1,4}[.)]*$", g[0][4]):
                g = g[1:]
            if not g or any(":" in x[4] for x in g) or re.search(r"(?i)\b(?:no|number|name|company\s+no)\.?$", joint(g)) or g[0][0] > m[0] - 30 or (len(g) > 1 and max(b[0] - a[2] for a, b in zip(g, g[1:])) > 40):
                break
            nom = joint(g); x0, x1 = g[0][0] - 3, m[0] - 2
            for y2, l2 in L[i + 1:i + 3]:
                z = [x for x in l2 if x[0] >= x0 and x[2] <= x1 + 6]
                if y2 - y > 30 or not z or NUM.search(joint(l2)) or (l2[0][0] < x0 - 6 and re.match(r"^\d", l2[0][4])) or SOC.search(nom[-9:]):
                    break
                nom += " " + joint(z)
            R.append({"nom": nom, "num": q, "date": joint(l[j + 1:]) if date(joint(l[j + 1:])) else "", "tab": 1}); break
    return R


def radiations(S):
    t = re.sub(r"\s+", " ", " ".join(joint(l) for _, l in S)); R = []
    for x in re.split(r"(?i)(?=\bstrike\s+off\s+the\s+name)", t)[1:]:
        m = re.search(r"(?i)strike\s+off\s+the\s+name(?:\s+of)?\s*[“\"'‘’”]*\s*(.{3,120}?)\s*[”\"’'‘“]*\s*(?:whereas|there\b)", x); d = re.search(r"(?i)incorporated\s+on\s*[“\"'‘]*(.{6,30})", x)
        av = t[max(0, t.find(x) - 260):t.find(x)]; n = list(NUM.finditer(av))
        if m and n:
            R.append({"nom": m.group(1), "num": n[-1].group(0), "date": d.group(1) if d else "", "rad": 1})
    return R


BRUIT = re.compile(r"(?i)^(?:(?:public|notice|in|the|matter|of|amalgamation|amalgamated|company|companies|whereas|and|that|between|by|voluntary|winding|up|under|members|creditors|liquidation|name|act|no|former|formerly|known|as|to|from|with|for|re|resolution|special|meeting|general|final|appointment|liquidator|pursuant|section|date|board|order|behalf|secretaries|extraordinary)\b[\s,.:;–-]*)+")


def prose(S):   # « NOM (Private) Limited (PV 123) » dans un titre ou une phrase
    t = re.sub(r"\s+", " ", " ".join(joint(l) for _, l in S)); R = []
    for m in re.finditer(r"((?:[(“\"]?[A-Z0-9&][\w.’'&()/-]*,?\s+|(?:and|of|for|de)\s+){1,10}?(?:\(?(?:Private|PRIVATE|Pvt|PVT)\.?\)?\.?\s*)?(?:Limited|LIMITED|Ltd|LTD|PLC))\.?[”\"]?[\s,(–:-]*(?:\(?\s*(?:Company|COMPANY|Co|Reg|Registration|REGISTRATION|Registered|Incorporation|bearing|No|NO|Number|NUMBER|number|of|the)\b\.?[\s:.,()–-]*)*(?=P\s?\.?\s?[VB]|PQ|G\.?[AL])", t):
        n = BRUIT.sub("", m.group(1).strip(" (“\"")); q = t[m.end():m.end() + 16]
        if NUM.match(q) and len(cle(n)) > 2:
            R.append({"nom": n, "num": q})
    return R


def avis(pdf, stat=None):
    out = {}
    def met(r, src):
        no, n = numero(r.get("num")), propre(r.get("nom"))
        if not no or len(re.sub(r"[^A-Za-z]", "", n)) < 2 or len(n) > 130 or re.search(r"(?i)\b(?:section|hereby|whereas|registrar|notice is|resolutions?|a\.m|p\.m|in which|ompany n)\b|^\(", n):
            if stat is not None: stat["rejet " + src + (" sans numéro" if not no else " nom")] += 1
            return
        o = out.setdefault(no, {"n": n}); d = date(r.get("date")) or (date(r.get("num")) if src == "étiquettes" else None)
        if r.get("rad"): o["r"] = 1
        if d and "d" not in o: o["d"] = d
        a = re.sub(r"(?i)[\s,.(]*(?:\bby order\b|\b(?:company )?secretar|\bdirector|\bon behalf|\bassignments|\bregistered company\b|\btel).*$", "", propre(r.get("adr"))); a = re.sub(r"[\s:]+\d\d?\.\d\d?\.(?:19|20)\d\d.*$", "", re.sub(r"\s+(?:(?:Mr|Mrs|Ms|Miss)\b.*|(?:[A-Z]\.\s*)+[A-Z]? ?[A-Z]{4,}[A-Z ,]*)$", "", a)).strip(" ,.")
        if 8 < len(a) < 200 and "a" not in o: o["a"] = a
        if r.get("ancien") and "p" not in o: o["p"] = propre(r["ancien"])[:130]; o["n"] = n
        if stat is not None: stat["lu " + src] += 1
    tous = set()
    for w, M in pages(pdf):
        S, L = colonnes(w, M); tous |= {numero(m.group(0)) for m in NUM.finditer("\n".join(joint(l) for _, l in S)) if len(m.group(2)) > 1}
        for r in etiquettes(S): met(r, "étiquettes")
        for r in radiations(S): met(r, "radiations")
        for r in tableaux(L): met(r, "tableaux") if numero(r["num"]) not in out else None
        for r in prose(S): met(r, "prose") if numero(r["num"]) not in out else None
        if stat is not None:
            x = re.sub(r"\s+", " ", " ".join(joint(l) for _, l in S))
            for m in NUM.finditer(x):
                q = numero(m.group(0))
                if len(m.group(2)) > 2 and q not in out: stat["ctx"].append("MANQUE " + x[max(0, m.start() - 130):m.end() + 40])
                elif q in out and not SOC.search(out[q]["n"]) and q[:2] in ("PV", "PB"): stat["ctx"].append("COURT " + out[q]["n"] + " <<< " + x[max(0, m.start() - 110):m.end() + 130])
    if stat is not None: stat["numéros vus"] += len(tous - {None}); stat["numéros lus"] += len(out); stat.setdefault("manque", []).extend(list(tous - {None} - set(out))[:3])
    return out


def fichiers(t):   # parties I-I et I-IIB en anglais
    F = list(dict.fromkeys(re.findall(r'"uploadedFile":"([^"]+\.pdf)"', t))); E = [f for f in F if re.search(r"\(E\)|\)\s*E[_ .-]|[- (]E[)_ -]", f)]; n = lambda f: re.sub(r"[\s().-]", "", f.split("/")[-1].upper())
    return [f for f in E if re.search(r"I-I\)?\s*-?\s*\(?\(?E|\(I-I\)", f) and "IIB" not in n(f) and "IIA" not in n(f)][:2] + [f for f in E if "IIIB" in n(f)][:2]


def outils():
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)


def numero_gazette(P, d, stat=None):
    c, _, b = P.lire(D + "/web/Gazette?date=" + d, timeout=120)
    if c != 200:
        raise RuntimeError(f"page du {d} : HTTP {c}")
    t = b.decode("utf-8", "replace").replace('\\"', '"'); F = fichiers(t); out = {}; lus = 0
    for f in F:
        c, _, p = P.lire(D + "/api/content-file-proxy?file=/" + urllib.parse.quote(f, safe="/()"), timeout=300)
        if c == 200 and p[:4] == b"%PDF":
            lus += 1; open("/tmp/g.pdf", "wb").write(p)
            for k, v in avis("/tmp/g.pdf", stat).items():
                out.setdefault(k, {}).update({a: z for a, z in v.items() if a not in out.get(k, {})})
    return t.count('"uploadedFile"'), lus, out


def sonde(R):
    outils(); P = R.Poli()
    for d in ("2008-02-08", "2009-03-06", "2012-01-27", "2013-05-10", "2016-05-13", "2018-06-15", "2020-01-17", "2024-10-25", "2026-12-18"):
        st = collections.defaultdict(int); st["ctx"] = []
        try:
            n, l, o = numero_gazette(P, d, st)
        except R.Refus as e:
            print("refus", e); break
        V = list(o.items()); print("##", d, n, "fichiers", l, "lus", {k: v for k, v in st.items() if k != "ctx"}, "| dates", sum("d" in v for v in o.values()), "adresses", sum("a" in v for v in o.values()), "anciens noms", sum("p" in v for v in o.values()), "radiations", sum("r" in v for v in o.values()), "sans Ltd", sum(not SOC.search(v["n"]) for v in o.values()), flush=True)
        for x in st["ctx"][::max(1, len(st["ctx"]) // 9)][:9]: print("     ", x[:330])
        for k, v in V[6::max(1, len(V) // 4)]: print("     ok", k, json.dumps(v, ensure_ascii=False)[:300])

"""Sri Lanka : réunion de listes officielles. Gazette hebdomadaire depuis 2006 (avis de constitution, de changement de nom et de radiation, avec le numéro
du registre), annuaire des exportateurs (Export Development Board), fournisseurs inscrits de la Road Development Authority (2025 et 2026), sociétés inscrites
au SVAT au 01.01.2024 (base d'avant). PARTIEL. Secrétaires, dirigeants, contacts, téléphones et courriels ne sont jamais gardés."""
import re, json, subprocess, html as H, urllib.parse, collections, datetime, threading, time

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
D = "https://documents.gov.lk"
NUM = re.compile(r"(?<![A-Za-z])(N\s?\(\s?P\s?[VB]\s?S\s?\)|P\s?\.?\s?[VB]|P\.?Q|G\.?\s?[AL]|F\.?\s?C|N\.?F|O\.?C|PCC)[\s.:/\-–‑]*([0-9O]{1,8})(?![\d/])")
SOC = re.compile(r"(?i)\b(?:ltd|limited|plc|pvt|private|guarantee)\b")
MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
ETQ = [("ancien", r"(?:the\s+)?(?:former|previous|old|existing|earlier)\s+(?:company\s+)?name(?:\s+of)?(?:\s+the)?(?:\s+company)?"),
       ("nouveau", r"(?:the\s+)?(?:new|present|changed|current|amended)\s+(?:company\s+)?name(?:\s+of)?(?:\s+the)?(?:\s+company)?"),
       ("num", r"(?:the\s+|your\s+)?(?:(?:company\s+)?(?:(?:registration|registered|incorporation|reg\.?|company|inc\.?)\s*)*(?:number|no\b\.?)(?:\s*of(?:\s*the)?(?:\s*(?:incorporation|company|registration))?)?)(?:\s*and(?:\s*date)?)?"),
       ("nom", r"(?:the\s+)?(?:name\s+of\s+(?:the\s+)?(?:\w+\s+)?compan(?:y|ies)(?:['’]s)?|company(?:'s|’s)?\s+name|name(?:\s+company)?|name\s+of(?:\s+the)?)"),
       ("date", r"(?:the\s+|and\s+)?(?:date(?:\s+of(?:\s+the)?\s+(?:incorporation|registration))?|incorporat(?:ed|ion)\s+(?:on|date)|date\s+incorporated)"),
       ("adr", r"(?:the\s+)?(?:address(?:\s+of)?(?:\s+the)?(?:\s+registered)?(?:\s+office)?(?:\s+of)?(?:\s+the)?(?:\s+company)?|registered(?:\s+office)?(?:\s+address)?(?:\s+of(?:\s+the)?\s+company)?|(?:regd\.?|reg\.?)\s+office)")]
ETQ = [(k, re.compile(r"(?i)^(?:\(?(?:\d{1,3}|[a-z]|[ivx]{1,4})\s*[.)]+\s*)?(?:and\s+)?" + r + r"\s*(?:is\s*)?(?:at\s*)?[:;]\s*(.*)$")) for k, r in ETQ]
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
    n = re.sub(r"^(?:\d\d?[./]\d\d?[./]\d{4}|\d+ of (?:19|20)\d\d)\s+", "", n); n = re.sub(r"(?i)^(?:M\s*/\s*s\.?|Messrs\.?)\s+", "", n); n = re.sub(r"(?i)\(\s*(pvt|private)\s*\.?\s*\)", lambda m: "(" + m.group(1) + ")", n); return re.sub(r"(?i)(\b(?:ltd|limited|plc)\b)\.?\s*(?:\(.{0,40}|was\b.*|has\b.*|and\b.*|bearing.*)?$", r"\1", n).strip()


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
    R, cur, k, vx, n, yp, lx = [], {}, None, 0, 0, 0, 0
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
        if k in ("nom", "ancien") and not re.search(r"(?i)\b(?:ltd|limited|plc)\b", cur[k]) and re.search(r"(?i)\b(?:ltd|limited|plc)\.?\)?$", t) and ":" not in t and len(t) < 70 and 0 < y - yp < 20:
            cur[k] += " " + t; yp = y; continue
        h = next(((e, m) for e, r in ETQ for m in [r.match(t)] if m), None)
        if h:
            e, m = h; e0 = "nom" if e == "nouveau" else e
            if e0 in cur: 
                d0 = cur.get("date"); ferme()
            i = next((i for i, x in enumerate(l) if re.search(r"[:;]", x[4])), 0); s = [x for x in l[i + 1:]]; vx = s[0][0] if s else l[i][2] + 2; k = e0; cur[k] = m.group(1); n = 0; yp = y; lx = l[0][0]
            if e == "nouveau": cur["chg"] = 1
            continue
        if k == "adr" and (0 > y - yp or y - yp > 17 or re.search(r"(?i)(?:[a-z]{3}|\d)\.$", cur[k]) and len(cur[k]) > 14):
            k = None
        if k and n < 4:
            s = [x for x in l if x[0] >= vx - 9]; n += 1
            if k in ("nom", "ancien") and FIN.match(t) and not re.search(r"(?i)\b(?:ltd|limited|plc)\.?$", cur[k]):
                cur[k] += " " + t; yp = y; continue
            if s and len(s) < len(l) and re.match(r"(?i)^(?:and\s+date|date)\s*:", joint(l)) is None and re.match(r"(?i)^(?:company|office|registered|of|the|address|incorporation|number|name)\b", t) or s and len(s) == len(l) and vx > lx + 20 and not (y < yp or y - yp > 20):
                if not (k in ("nom", "ancien") and re.search(r"(?i)\b(?:ltd|limited|plc)\.?\)?$", cur[k])) and k != "num":
                    cur[k] += " " + joint(s)
                yp = y; continue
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
        m = re.match(r"(?i)strike\s+off\s+the\s+name(?:\s+of)?\s*[“\"]\s*([^”\"]{3,120}?)\s*[”\"]", x) or re.search(r"(?i)strike\s+off\s+the\s+name(?:\s+of)?\s*[“\"'‘’”]*\s*(.{3,120}?)\s*[”\"’'‘“]*\s*(?:whereas|there\b)", x); d = re.search(r"(?i)incorporated\s+on\s*[“\"'‘]*(.{6,30})", x)
        av = t[max(0, t.find(x) - 260):t.find(x)]; n = list(NUM.finditer(av))
        if m and n:
            R.append({"nom": m.group(1), "num": n[-1].group(0), "date": d.group(1) if d else "", "rad": 1})
    return R


def phrases(S):   # « X (Private) Limited was incorporated on … under the Company No. PV … and its registered office is at … »
    t = re.sub(r"\s+", " ", " ".join(joint(l) for _, l in S)); R = []
    for m in re.finditer(r"(?i)\b(?:was|were|has been|is)\s+(?:duly\s+)?incorporated\s+on\s+(?:the\s+)?(.{6,45}?)\s*,?\s*(?:under|with|bearing|having)\b.{0,45}?(?=\bP\s?\.?\s?[VB]|\bPQ|\bG\.?\s?[AL]\b)", t):
        q = t[m.end():m.end() + 18]; av = t[max(0, m.start() - 130):m.start()]; g = re.search(r"((?:[(“\"]?[A-Z0-9&][\w.’'&()/-]*,?\s+|(?:and|of|for|de)\s+|[a-z]{6,}\s+(?=[A-Z(])){1,12})[”\"]?\s*$", av.replace("”", " ").rstrip(" ,”\"") + " ")
        a = re.search(r"(?i)^.{0,40}?(?:registered\s+(?:office|address))(?:\s+is)?(?:\s+(?:at|in))?\s*[:,]?\s*(.{8,110}?)(?:\.\s|\s*“|$)", t[m.end():m.end() + 190])
        if g and NUM.match(q):
            R.append({"nom": BRUIT.sub("", re.split(r"(?:Limited|Ltd)\.?[.”,]?\s+(?=\S.*(?:Limited|Ltd))|(?<=[a-z\d]{3})\.\s|\d\.\s|\swith\s", g.group(1))[-1]), "num": q, "date": m.group(1), "adr": a.group(1) if a else ""})
    return R


BRUIT = re.compile(r"(?i)^(?:(?:public|notice|in|the|matter|of|amalgamation|amalgamated|company|companies|whereas|and|that|between|by|voluntary|winding|up|under|members|creditors|liquidation|name|act|no|former|formerly|known|as|to|from|with|for|re|resolution|special|meeting|general|final|appointment|liquidator|pursuant|section|date|board|order|behalf|secretaries|extraordinary)\b[\s,.:;–-]*)+")


def prose(S):   # « NOM (Private) Limited (PV 123) » dans un titre ou une phrase
    t = re.sub(r"\s+", " ", " ".join(joint(l) for _, l in S)); R = []
    for m in re.finditer(r"((?:[(“\"]?[A-Z0-9&][\w.’'&()/-]*,?\s+|(?:and|of|for|de)\s+){1,10}?(?:\(?(?:Private|PRIVATE|Pvt|PVT)\.?\)?\.?\s*)?(?:Limited|LIMITED|Ltd|LTD|PLC))\.?[”\"]?[\s,(–:-]*(?:\(?\s*(?:Company|COMPANY|Co|Reg|Registration|REGISTRATION|Registered|Incorporation|bearing|No|NO|Number|NUMBER|number|of|the)\b\.?[\s:.,()–-]*)*(?=P\s?\.?\s?[VB]|PQ|G\.?[AL])", t):
        n = BRUIT.sub("", re.split(r"\b\d\d\s?-\s?\d{2,4}(?:/\d+)?\s+|(?i:registered offices?)\s+|\swith\s+|(?:Limited|LIMITED|Ltd|LTD)\.?\s+(?=\S.*(?:Limited|LIMITED|Ltd|LTD))", m.group(1))[-1].strip(" (“\"")); q = t[m.end():m.end() + 16]
        if NUM.match(q) and len(cle(n)) > 2:
            R.append({"nom": n, "num": q})
    return R


def avis(pdf, stat=None):
    out = {}
    def met(r, src):
        no, n = numero(r.get("num")), propre(r.get("nom"))
        if not no or len(re.sub(r"[^A-Za-z]", "", n)) < 2 or len(n) > 130 or re.search(r"(?i)\b(?:section|hereby|whereas|registrar|notice is|resolutions?|a\.m|p\.m|in which|ompany n|appointment of|companies act|plan no|deed|scrutineer|attorney|nic no|mr|mrs|messrs|notary|incorrectly)\b|^\(|\s:|:\s", n):
            if stat is not None: stat["rejet " + src + (" sans numéro" if not no else " nom")] += 1
            return
        o = out.setdefault(no, {"n": n}); d = date(r.get("date")) or (date(r.get("num")) if src == "étiquettes" else None)
        if r.get("rad"): o["r"] = 1
        if d and "d" not in o: o["d"] = d
        a = re.sub(r"(?i)[\s,.(]*(?:\bby order\b|\b(?:company )?secretar|\bdirector|\bon behalf|\bassignments|\bregistered company\b|\btel).*$", "", propre(r.get("adr"))); a = re.sub(r"[\s:]+\d\d?\.\d\d?\.(?:19|20)\d\d.*$", "", re.sub(r"\s+(?:(?:Mr|Mrs|Ms|Miss)\b.*|(?:[A-Z]\.\s*)+[A-Z]? ?[A-Z]{4,}[A-Z ,]*)$", "", a)).strip(" ,.")
        if 8 < len(a) < 200 and "a" not in o: o["a"] = a
        if r.get("ancien") and "p" not in o: o["p"] = propre(r["ancien"])[:130]; o["n"] = n
        if stat is not None: stat["lu " + src] += 1
    tous = set(); PG = [colonnes(w, M) for w, M in pages(pdf)]; TS = [(y, l) for S, _ in PG for y, l in S if not re.search(r"(?i)gazette of the democratic|^[^a-z]*\bfldgi", joint(l))]
    for r in radiations(TS): met(r, "radiations")
    for r in etiquettes(TS): met(r, "étiquettes")
    for r in phrases(TS): met(r, "phrases") if numero(r["num"]) not in out else None
    for S, L in PG:
        tous |= {numero(m.group(0)) for m in NUM.finditer("\n".join(joint(l) for _, l in S)) if len(m.group(2)) > 1}
        for r in tableaux(S) + (tableaux(L) if L is not S else []): met(r, "tableaux") if numero(r["num"]) not in out else None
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
    if c != 200 or len(b) < 50000:
        raise RuntimeError(f"page du {d} : HTTP {c}, {len(b)} o")
    t = b.decode("utf-8", "replace").replace('\\"', '"'); F = fichiers(t); out = {}; lus = 0
    for f in F:
        c, _, p = P.lire(D + "/api/content-file-proxy?file=/" + urllib.parse.quote(f, safe="/()"), timeout=300)
        if c == 200 and p[:4] == b"%PDF":
            lus += 1; open("/tmp/g.pdf", "wb").write(p)
            for k, v in avis("/tmp/g.pdf", stat).items():
                out.setdefault(k, {}).update({a: z for a, z in v.items() if a not in out.get(k, {})})
    return t.count('"uploadedFile"'), lus, out


def rda(P, u, journal=print):   # fournisseurs : nom, adresse, numéro d'entreprise, numéro d'inscription, rubrique
    c, _, b = P.lire(u, timeout=300)
    if c != 200 or b[:4] != b"%PDF":
        journal(f"   rda HTTP {c}", u.split("/")[-1]); return []
    open("/tmp/r.pdf", "wb").write(b); R = []; rub = None; ancien = "2025" in u or "2024" in u; tel = re.compile(r"(?<!\d)(?:\+?94|0)[\s-]?\d{2}[\d\s/-]{5,}|@|^-$|www\.|\bCIDA\b")
    for w, M in pages("/tmp/r.pdf"):
        L = rangs(M); T = [joint(l) for _, l in L]
        m = next((re.match(r"^([A-F]\s*-\s*[A-Z].{4,70}|\d{1,2}\.\d{1,2}\s+[A-Za-z].{2,80}?)(?:\s+\d+\.\d+\s+\S+)?$", t) for t in T[:4] if re.match(r"^(?:[A-F]\s*-\s*[A-Z]|\d{1,2}\.\d{1,2}\s+[A-Za-z])", t)), None); rub = m.group(1).strip() if m else rub
        if not ancien:
            cur = None
            for (y, l), t in zip(L, T):
                if re.match(r"^\d{1,4}$", l[0][4]) and len(l) > 1 and l[0][0] < w * .12 and l[1][0] - l[0][2] > 4:
                    cur = {"l": [(y, [x for x in l[1:] if x[0] < w * .55])], "rub": rub}; R.append(cur)
                elif cur is not None and re.search(r"\bBR\s*No", t):
                    m = re.search(r"BR\s*No\.?\s*(.*?)\s*RDASR\.?\s*(\d+)", t); cur.update({"br": m.group(1), "rdasr": m.group(2)} if m else {}); cur = None
                elif cur is not None and not tel.search(t) and not re.match(r"(?i)^nos\s|^page", t):
                    cur["l"].append((y, [x for x in l if x[0] < w * .55]))
        else:
            A = [(y, next(x[0] for x in l if x[4].startswith("Speci"))) for y, l in L if any(x[4].startswith("Speci") for x in l) and "category" in joint(l).lower()]
            for i, (y, x0) in enumerate(A):
                fin = A[i + 1][0] - 12 if i + 1 < len(A) else 1e9; B = [(q, [x for x in l if x[2] < x0 + 2]) for q, l in L if y - 12 <= q < fin]; B = [(q, [x for x in l if not (abs(q - y) < 12 and re.match(r"^\d{1,3}$", x[4]) and x[0] < w * .12)]) for q, l in B]; ax = sorted([l[0][0] for q, l in B if q > y + 12 and l and not re.match(r"^\d{1,3}$", l[0][4])] or [0])[0]; B = [(q, [x for x in l if not (re.match(r"^\d{1,3}$", x[4]) and x[2] < ax + 2) and not re.match(r"^[A-F]\d{1,2}$", x[4])]) for q, l in B]; B = [(q, l) for q, l in B if l]
                dr = " ".join(joint(l) for q, l in L if y - 14 <= q < fin); z = re.search(r"RDASR\s*(\d+)", dr); d = " ".join(x[4] for q, l in L if abs(q - y) < 15 for x in l if x[0] > x0 + 60); n = re.sub(r"(?i)\bbusiness\b|\breg\b\.?|\bbrands\b|#n/a|\b[A-F]\d{1,2}\b|(?<=\s)[.-](?=\s|$)|^\.", " ", d); n = re.sub(r"(?i)^.*?category\s*/\s*brands\s*|business\s*reg\w*|\bno\b\.?|\bspeci\w+|\bcategory\b|/\s*brands", " ", n)
                e = {"l": [], "rub": rub, "br": re.sub(r"\s+", " ", n).strip(), "rdasr": z.group(1) if z else None}
                for q, l in B:
                    if tel.search(joint(l)): break
                    e["l"].append((q, l))
                e["y"] = y; R.append(e)
    out = []
    for e in R:
        if not e.get("rdasr") or not e["l"]:
            continue
        nom, adr = [], []
        for i, (q, l) in enumerate(e["l"]):
            t = joint(l)
            if "y" in e:
                (nom if q <= e["y"] + 12 and not adr and not re.match(r"(?i)^no\b|^\d+[/,]", t) else adr).append(t)
            else:
                suite = i and nom and not adr and (nom[-1].count("(") > nom[-1].count(")") or re.match(r"(?i)^[A-Z]?\)|^\(?(?:pvt|private|ltd|limited|plc)\b|^T\) ", t) or re.search(r"(?i)(?:&|\band|\bof|\(pvt\)|\(private\)|\bprivate|\bpvt)$", nom[-1]))
                (nom if i == 0 or suite else adr).append(t)
        n = re.sub(r"\((P\s?V)\s+T\)", "(PVT)", re.sub(r"\(PV\s?T\s?\)", "(PVT)", propre(" ".join(nom)))); out.append({"nom": n, "adr": re.sub(r",(?=\S)", ", ", propre(" ".join(adr)))[:200], "br": e.get("br"), "rdasr": e["rdasr"], "rub": e["rub"]})
    return out


PROV = ["Central_Province", "Western_Province", "Eastern_Province", "Southern_Province", "North_Central_Province", "Sabaragamuwa_Province", "Northern_Province", "Eastern_Akkareipattu_Province", "Uva_Province", "North_Western_Province"]
RDA = ["https://rda.gov.lk/images/publications/registered_suppliers_2026/Goods_Services/2026_05_13_Goods_and_Services.pdf"] + [f"https://rda.gov.lk/images/publications/registered_suppliers_2025/Province_Vise/{p}.pdf" for p in PROV]
EDB = "https://www.srilankabusiness.com/exporters-directory/"


def edb_liste(P, journal=print, essai=False):
    c, _, b = P.lire(EDB); t = b.decode("utf-8", "replace"); C = sorted(set(re.findall(r"/exporters-directory/([\w-]+)/", t)) - {"company-profiles", "keyword"}); V = {}; journal("   edb : rubriques", len(C))
    for k in C[:3] if essai else C:
        q, nb = 1, 1
        while q <= nb and q < 80:
            c, _, b = P.lire(EDB + k + "/" + (f"page{q}.html" if q > 1 else ""))
            if c != 200: break
            t = b.decode("utf-8", "replace"); nb = max([nb] + [int(x) for x in re.findall(re.escape(k) + r"/page(\d+)\.html", t)]); n = 0
            for h, p, u in re.findall(r'(?s)<h4[^>]*>([^<]+)</h4>\s*(?:<p>(.*?)</p>)?\s*<div class="cat-links-wrapper">.{0,80}?/company-profiles/([^/"]+)/', t):
                v = V.setdefault(u, {"nom": propre(H.unescape(h)), "prod": txt(p)[:300], "rub": []}); n += 1
                if k not in v["rub"]: v["rub"].append(k)
            if not n: break
            q += 1
        journal(f"   edb {k} : {nb} pages, cumul {len(V)}", flush=True)
    return V


def edb_adresse(P, u):   # l'adresse seule : ni contact, ni téléphone
    c, _, b = P.lire(EDB + "company-profiles/" + u + "/"); t = txt(b.decode("utf-8", "replace")) if c == 200 else ""
    m = re.search(r"General Contact Info\s*Address\s*(.{5,200}?)\s*(?:Telephone|Fax|Email|Website|Contact Information|Show me)", t); return propre(m.group(1)) if m else None


def cache(R, nom, v=None):   # avancement privé dans R2
    if v is None:
        return R.r2_json(f"lk-avance/{nom}.json") or {}
    R.r2().put_object(Bucket="openfirm-site", Key=f"_state/europe/lk-avance/{nom}.json", Body=json.dumps(v, ensure_ascii=False).encode())


BUDGET = 15000   # secondes de lecture par passage (environ 4 h 10)


def lire_gazette(R, P, t0):
    G = cache(R, "gazette"); J, x, fin = [], datetime.date(2006, 4, 7), datetime.date.today(); sauve = time.time(); suite = 0; n0 = len(G)
    while x <= fin:
        J.append(x); x += datetime.timedelta(7)
    faire = [x for x in J if x.isoformat() not in G or (fin - x).days < 36 or G[x.isoformat()].get("erreur")]; print(f"[lk] Gazette : {len(J)} semaines, {len(G)} déjà lues, {len(faire)} à lire", flush=True)
    for x in faire[::-1]:
        if time.time() - t0 > BUDGET:
            break
        try:
            for e in (0, 1, 2):   # vendredi ; la veille ou l'avant-veille quand il est férié
                d = (x - datetime.timedelta(e)).isoformat(); n, l, o = numero_gazette(P, d)
                if n: break
            suite = 0
            if n or (fin - x).days > 60: G[x.isoformat()] = {"jour": d, "fichiers": n, "lus": l, "s": o}
        except R.Refus as e:
            print("[lk] Gazette, arrêt :", e, flush=True); break
        except Exception as e:
            suite += 1; G.setdefault(x.isoformat(), {"erreur": 1, "s": {}, "fichiers": 0, "lus": 0}); print("[lk] Gazette", x, type(e).__name__, str(e)[:90], flush=True)
            if suite >= 5: break
        if time.time() - sauve > 400:
            cache(R, "gazette", G); sauve = time.time(); print(f"[lk] Gazette : {len(G)} semaines, {len(set().union(*(v['s'] for v in G.values())))} numéros, {int(time.time() - t0)} s", flush=True)
    cache(R, "gazette", G); print(f"[lk] Gazette : {len(G)} semaines sur {len(J)}, dont {len(G) - n0} nouvelles ; sans fichier {sum(not v['fichiers'] for v in G.values())}, erreurs {sum('erreur' in v for v in G.values())}", flush=True); return G, len(J)


def lire_edb(R, t0, sortie):
    try:
        P = R.Poli(); E = cache(R, "edb"); neuf = edb_liste(P)
        for u, v in neuf.items():
            E[u] = {**E.get(u, {}), **v}
        for u, v in E.items():
            if time.time() - t0 > BUDGET: break
            if "adr" not in v: v["adr"] = edb_adresse(P, u) or ""
        cache(R, "edb", E); sortie["E"] = E
    except Exception as e:
        print("[lk] EDB, arrêt :", type(e).__name__, str(e)[:120], flush=True); sortie["E"] = cache(R, "edb")
    print(f"[lk] EDB : {len(sortie['E'])} exportateurs, {sum(bool(v.get('adr')) for v in sortie['E'].values())} adresses", flush=True)


LP = "licence non précisée (publication officielle)"
SG, SE, SR = "Sri Lanka, Gazette (Department of Government Printing), avis de sociétés", "Sri Lanka Export Development Board, annuaire des exportateurs", "Sri Lanka, Road Development Authority, fournisseurs inscrits"


def assemble(G, E, F):
    V, L = {}, []
    for jour in sorted(G):
        g = G[jour]
        for no, o in g["s"].items():
            v = V.setdefault(no, {"noms": [], "d": None, "a": None, "r": None}); n = o["n"]
            if not v["noms"] or cle(v["noms"][-1]) != cle(n): v["noms"].append(n)
            elif SOC.search(n) and not SOC.search(v["noms"][-1]): v["noms"][-1] = n
            if o.get("p") and cle(o["p"]) not in {cle(x) for x in v["noms"]}: v["noms"].insert(0, o["p"])
            v["d"] = o.get("d") or v["d"] if not v["d"] or o.get("r") else v["d"]; v["a"] = o.get("a") or v["a"]; v["r"] = g.get("jour") if o.get("r") else v["r"]; v["j"] = g.get("jour")
    for no, v in V.items():
        n = v["noms"][-1]; d = v["d"]; d = d if d and "1850" < d[:4] and d <= v["j"] else None
        L.append({"numero": no, "numero_registre": no, "nom": n, "date_debut": d, "ville": ville(v["a"]), "x_adresse": v["a"], "x_anciens_noms": " ; ".join(dict.fromkeys(x for x in v["noms"][:-1] if cle(x) != cle(n)))[:400] or None, "x_avis_radiation": v["r"], "x_dernier_avis": v["j"], "source": SG, "licence": LP, "individuelle": False, "forme_brute": forme(n, no)})
    for f in F:
        no = numero(f["br"]) if re.search(r"(?i)P\s*\.?\s*[VBQ]|G[AL]", f["br"] or "") else None
        if no and not re.match(r"^(?:PV|PB|PQ|GA|GL) ", no): no = None
        L.append({"numero": no or f"RDASR-{f['an']}-{int(f['rdasr'])}", "numero_registre": no, "nom": f["nom"], "ville": ville(f["adr"]), "x_adresse": f["adr"] or None, "x_activites": f["rub"], "source": SR, "licence": LP, "individuelle": False if no or SOC.search(f["nom"]) else None, "forme_brute": forme(f["nom"], no or "")})
    for u, v in E.items():
        L.append({"numero": "EDB-" + u, "numero_registre": None, "nom": v["nom"], "ville": ville(v.get("adr")), "x_adresse": v.get("adr") or None, "activite_brute": "; ".join(k.replace("-exporters-in-sri-lanka", "").replace("-", " ") for k in v["rub"])[:200], "x_activites": v["prod"] or None, "source": SE, "licence": LP, "individuelle": False if SOC.search(v["nom"]) else None, "forme_brute": forme(v["nom"])})
    return L


def recolte(R):
    outils(); t0 = time.time(); pd = R.pd; S = {}; th = threading.Thread(target=lire_edb, args=(R, t0, S)); th.start(); P = R.Poli(); F = []
    for u in RDA:
        try:
            V = rda(P, u); an = "2026" if "2026" in u else "2025"; F += [{**v, "an": an} for v in V]; print(f"[lk] RDA {u.split('/')[-1]} : {len(V)} lignes", flush=True)
        except R.Refus as e:
            print("[lk] RDA, arrêt :", e, flush=True); break
        except Exception as e:
            print("[lk] RDA", u.split("/")[-1], type(e).__name__, str(e)[:100], flush=True)
    G, sem = lire_gazette(R, P, t0); th.join()
    d = pd.DataFrame(assemble(G, S.get("E") or {}, F)); d = d[d["nom"].fillna("").map(lambda n: len(cle(n)) > 1)]; d["_k"] = d["nom"].map(cle); print("[lk] lignes par source", d["source"].value_counts().to_dict(), flush=True)
    # même numéro, puis même nom (le nom d'une société est unique au registre) : une seule ligne, rubriques réunies
    num = d[d["numero_registre"].notna()].drop_duplicates("_k", keep="last").set_index("_k")["numero"]; m = d["numero_registre"].isna() & d["_k"].isin(num.index); d.loc[m, "numero"] = d.loc[m, "_k"].map(num); r0 = d[~m & d["numero_registre"].isna()].drop_duplicates("_k").set_index("_k")["numero"]; m = ~m & d["numero_registre"].isna(); d.loc[m, "numero"] = d.loc[m, "_k"].map(r0)
    src = d.groupby("numero")["source"].agg(lambda x: " + ".join(dict.fromkeys(x))); act = d.groupby("numero")["x_activites"].agg(lambda x: " ; ".join(dict.fromkeys(v for v in x if isinstance(v, str)))[:600] or None); d = d.groupby("numero", sort=False, as_index=False).first(); d["source"] = d["numero"].map(src); d["x_activites"] = d["numero"].map(act)
    R.r2().download_file("openfirm-site", "_state/europe/lk/entreprises.parquet", "/tmp/a.parquet"); a = pd.read_parquet("/tmp/a.parquet"); a["_k"] = a["nom"].fillna("").map(cle); a["_n"] = a["numero_registre"].map(lambda v: numero(str(v)) if re.match(r"^\s*(?:P|G|F|N|O)", str(v or "")) else None)
    print(f"[lk] base d'avant : {len(a)} ; sources {a['source'].fillna('').str[:60].value_counts().head(6).to_dict()} ; numéros de registre reconnus {int(a['_n'].notna().sum())}", flush=True)
    miennes = a["source"].fillna("").str.startswith((SG, SE, SR)); v = a[~miennes]; u = v[v["_k"].str.len() > 2].drop_duplicates("_k").set_index("_k"); w = v[v["_n"].notna()].drop_duplicates("_n").set_index("_n"); d["_a"] = d["_k"].where(d["_k"].isin(u.index) & ~d["_k"].duplicated()).map(u["id"]); d["_a"] = d["numero"].map(w["id"]).fillna(d["_a"]); d.loc[d["_a"].duplicated(), "_a"] = None; i = v.drop_duplicates("id").set_index("id"); com = d["_a"].notna()
    for c in ("lei", "date_debut", "date_fin", "ville", "code_postal", "forme_brute", "activite_brute"):
        if c not in d: d[c] = None
        z = d["_a"].map(i[c]) if c in i else None
        if z is not None: d[c] = d[c].astype(object).where(d[c].notna(), z)
    z = d["_a"].map(i["statut"]); d["statut"] = z.where(z.notna(), "autre"); d["x_identifiant_fiscal"] = d["_a"].map(i["numero_registre"]).map(lambda x: x if isinstance(x, str) and x.startswith("TIN") else None); s = d["_a"].map(i["source"]); d["source"] = d["source"].where(s.isna(), d["source"] + " + " + s.fillna(""))
    d["pays"] = "lk"; d["id"] = "lk:" + d["numero"]; d = d.drop_duplicates("id"); pris = set(d["_a"].dropna()) | set(d["id"]); vu = set(d["_k"]); reste = a[~a["id"].isin(pris) & ~a["_k"].isin(vu)]; print(f"[lk] {int(com.sum())} entreprises déjà connues, {len(reste)} lignes d'avant gardées telles quelles", flush=True)
    d = pd.concat([d.drop(columns=["_k", "_a"]), reste.reindex(columns=[c for c in a.columns if c in R.COLS])], ignore_index=True); d["individuelle"] = d["individuelle"].astype(object).where(d["individuelle"].notna(), None)
    print(f"[lk] total {len(d)} ; noms vides {int(d['nom'].isna().sum())} ; numéros {d['numero'].str.extract(r'^([A-Z()]+)')[0].value_counts().head(12).to_dict()} ; longueur des noms {d['nom'].str.len().describe().round(1).to_dict()} ; sans forme {int(d['forme_brute'].isna().sum())} ; remplis {d.notna().mean().round(2).to_dict()} ; par an {d['date_debut'].dropna().str[:4].value_counts().sort_index().tail(25).to_dict()}", flush=True)
    R.ecrire("lk", d, {"source": "Gazette du Sri Lanka, Export Development Board, Road Development Authority, Inland Revenue Department (SVAT), GLEIF", "licence": LP, "lu_le": time.strftime("%Y-%m-%d"), "registre": False, "partiel": True, "note": f"avis de sociétés de la Gazette ({len(G)} semaines lues sur {sem} depuis avril 2006), exportateurs et fournisseurs publics ; registre (eROC) non lu ; situation au registre non connue"})


def sonde(R):
    outils(); P = R.Poli()
    for u in RDA[2:3]:
        V = rda(P, u); print("## rda", u.split("/")[-1], len(V), "PV/PB", sum(bool(numero(v["br"])) for v in V), "commence par un chiffre", sum(v["nom"][:1].isdigit() for v in V))
        for v in V[::max(1, len(V) // 8)]: print("     ", json.dumps(v, ensure_ascii=False)[:330])
    for d in ("2009-03-06", "2011-07-01", "2012-01-27", "2014-09-19", "2016-05-13", "2018-06-15", "2022-03-04", "2024-10-25", "2026-12-18"):
        st = collections.defaultdict(int); st["ctx"] = []; n, l, o = numero_gazette(P, d, st)
        V = list(o.items()); print("##", d, n, "fichiers", l, "lus", {k: v for k, v in st.items() if k != "ctx"}, "| dates", sum("d" in v for v in o.values()), "adresses", sum("a" in v for v in o.values()), "anciens noms", sum("p" in v for v in o.values()), "radiations", sum("r" in v for v in o.values()), "sans Ltd", sum(not SOC.search(v["n"]) for v in o.values()), flush=True)
        for x in st["ctx"][::max(1, len(st["ctx"]) // 4)][:4]: print("     ", x[:300])
        for k, v in V[4::max(1, len(V) // 6)]: print("     ok", k, json.dumps(v, ensure_ascii=False)[:300])
    t = re.sub(r"\s+", " ", " ".join(joint(l) for w, M in pages("/tmp/g.pdf") for _, l in colonnes(w, M)[0]))
    b = P.lire(D + "/web/Gazette?date=2024-10-25")[2].decode("utf-8", "replace").replace('\\"', '"')
    f = fichiers(b)[0]; open("/tmp/h.pdf", "wb").write(P.lire(D + "/api/content-file-proxy?file=/" + urllib.parse.quote(f, safe="/()"))[2])
    t = re.sub(r"\s+", " ", " ".join(joint(l) for w, M in pages("/tmp/h.pdf") for _, l in colonnes(w, M)[0])); i = t.find("PV 95952"); print("   2024 :", t[i:i + 700])

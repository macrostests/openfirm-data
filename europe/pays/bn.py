"""Brunei, listes officielles ouvertes à la lecture : entreprises inscrites au ministère du Développement (constructeurs, entrepreneurs, fournisseurs, afficheurs ; aucune condition écrite sur le site)
et titulaires d'agréments de la banque centrale (BDCB, réutilisation permise avec mention de la source). Le registre (ROCBN) demande un compte.
Les avis de radiation du ministère des Finances (mof.gov.bn) ne sont PAS lus : ses conditions interdisent la copie sans accord écrit."""
import re, json, subprocess, urllib.parse, hashlib, html as H

MOD = "https://www.mod.gov.bn"
LISTES = {"Pembina (PDF)": "constructeur", "Kontraktor (PDF)": "entrepreneur", "Pembekal (PDF)": "fournisseur", "Pengiklan (PDF)": "afficheur"}   # libellés de la page « Syarikat & Profesional Berdaftar »
S_MOD = "Ministère du Développement (Brunei), listes des entreprises inscrites"
S_BDCB = "Brunei Darussalam Central Bank, List of BDCB Licensees"
VILLES = ["Bandar Seri Begawan", "Kuala Belait", "Seria", "Lumut", "Labi", "Tutong", "Bangar", "Gadong", "Jerudong", "Muara", "Berakas", "Kilanas", "Sengkurong", "Kiulap"]
REGION = {"B": "Brunei-Muara", "K": "Belait", "T": "Tutong", "P": "Temburong"}
MOIS = {m: i + 1 for i, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}
SOC = re.compile(r"(?i)\b(?:sdn|sendirian|berhad|bhd|ltd|limited|plc|inc|pte)\b")


def liens(x, base):
    r = []
    for h, t in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x):
        r.append((urllib.parse.urljoin(base, H.unescape(h)), re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:90]))
    return list(dict.fromkeys(r))


def cle(n):
    n = re.sub(r"(?i)\bsendirian\b", "sdn", re.sub(r"(?i)\bberhad\b", "bhd", n)); return re.sub(r"[^A-Z0-9]", "", n.upper())


def dat(s):
    m = re.fullmatch(r"(\d{1,2}) ([A-Za-z]{3})[a-z]* (\d{4})", s.strip()); k = m and MOIS.get(m.group(2).lower())
    return f"{m.group(3)}-{k:02d}-{int(m.group(1)):02d}" if k else None


def texte(b):
    open("/tmp/bn.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-layout", "/tmp/bn.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def fiches(t, genre):
    """Une fiche par ligne d'en-tête (numéro KPN, deux dates, ou numéro d'ordre et date pour les afficheurs) ; ni téléphone ni adresse électronique."""
    F, n, cur, sans = [], 0, None, []
    D = r"\d{1,2} [A-Z][a-z]{2} \d{4}"
    for l in t.replace("\f", "\n").split("\n"):
        m = re.match(r"\s{0,14}(\d{1,4})\.?\s{1,14}(\S.*)$", l); num = bool(m and n < int(m.group(1)) <= n + 4)
        if re.search(r"KPN-\d", l) if genre in ("constructeur", "entrepreneur") else len(re.findall(D, l)) >= 2 if genre == "fournisseur" else num and re.search(D, l):
            n = int(m.group(1)) if num else n + 1
            if not num:
                sans.append(l)
            cur = {"l": [m.group(2) if num else re.sub(r"^\d{1,4}\.?\s{2,}", "", l.strip())], "suite": [], "av": not num and cur["suite"][-1:] if cur else []}; F.append(cur); continue
        if cur is not None and l.strip() and not re.search(r"(?i)muka surat|senarai (?:pendaftaran|syarikat)|di kementerian|nama ?syarikat|^\s*Tarikh", l):
            cur["suite"].append(l)
    fiches.sans = [(x, f["av"]) for x, f in zip(sans, [f for f in F if f["av"]])]; print(f"[bn] {genre} : dernier numéro d'ordre {n}, {len(sans)} en-têtes sans numéro lisible", flush=True)
    R = []
    for f in F:
        t1 = f["l"][0]; c = re.split(r"\s{2,}", t1)
        kpn = re.search(r"KPN-\d+", t1); nom = re.sub(r"\s*KPN-\d+.*", "", c[0]).strip(); S = list(f["suite"])
        for l in S[:3]:   # suite du nom : en capitales, avant l'adresse
            p = re.split(r"\s{2,}", l.strip())[0]
            if len(l) - len(l.lstrip()) > 14 or re.search(r"[a-z@:]", p) or re.match(r"(?:NO\b|P\.? ?O|LOT|UNIT|SPG|[\d,. ]+$)", p) or len(p) < 2:
                break
            nom += " " + p
        d = re.findall(r"\d{1,2} [A-Z][a-z]{2} \d{4}", t1); tout = " ".join([t1] + S); cat = re.search(r"\b((?:[A-Z]{1,3}\d{2}(?:, *)?)+)", re.sub(r"KPN-\d+", "", t1[len(c[0]):]))
        ad = []
        for l in S:
            if re.search(r"(?i)no ?siri", l):
                break
            p = [x for x in re.split(r"\s{2,}", l.strip()) if not re.search(r"@|^com$|^[A-Z]{1,3}\d\d\b|(?i:email|tel no|fax)|^[\d ,/-]{5,}$|\.(?:com|bn)$", x)]
            ad.append(p)
        col = [p[1] if len(p) > 1 else p[0] for p in ad if p]
        R.append({"nom": re.sub(r"\s+", " ", nom).strip(" ."), "kpn": kpn and kpn.group(0), "genre": genre, "du": dat(d[0]) if len(d) > 1 else None, "au": dat(d[-1]) if d else None, "cat": cat and cat.group(1).strip(", "),
                  "adr": ", ".join(x for x in col if x and not re.search(r"(?i)negara brunei", x) and x not in nom), "tout": " ".join(" ".join(p) for p in ad)})
    return R


def ministere(P):
    T = []; c, e, b = P.lire(MOD + "/syarikat-profesional-berdaftar/"); L = {t: u for u, t in liens(b.decode("utf-8", "replace"), MOD)}
    for f, g in LISTES.items():
        if f not in L:
            raise RuntimeError(f"bn : lien {f} absent de la page du ministère")
        c, e, b = P.lire(L[f], timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            raise RuntimeError(f"bn : liste {f} absente (HTTP {c})")
        t = texte(b); r = fiches(t, g); s = len(re.findall(r"(?i)no ?siri", t))
        print(f"[bn] {g} : {len(r)} fiches, {s} numéros de série ; sans date {sum(not x['au'] for x in r)} ; nom illisible {sum(not re.search('[A-Za-z]{2}', x['nom']) for x in r)}", flush=True)
        if s and abs(len(r) - s) > 0.02 * s:
            raise RuntimeError(f"bn : liste {f} mal lue")
        T += [x for x in r if re.search("[A-Za-z]{2}", x["nom"])]
    return T


BANQUE = re.compile(r"(?i)bank|finance compan|^cmsl$|^ceased cmsl$|payment system|money changer|remit|pawnbroker|insurance compan|takaful operator|corporate agent|broker|withdrawn|ceased operator|supervised")


def banque(P, maxi=200):
    """Seulement les entreprises : agents et représentants (personnes) écartés d'après leur catégorie ou leur fiche, sans rien en garder."""
    T, pers, k, der, cats = [], 0, 1, 1, {}
    while k <= min(der, maxi):
        c, e, b = P.lire(f"https://www.bdcb.gov.bn/regulatory/list-of-bdcb-licensees?page={k}"); x = b.decode("utf-8", "replace")
        if c != 200 or len(x) < 100000:
            raise RuntimeError(f"bn : BDCB page {k}, HTTP {c}, {len(x)} signes")
        der = max([der] + [int(v) for v in re.findall(r"licensees[?]page=(\d+)", x)])
        t = [v for v in (re.sub(r"\s+", " ", H.unescape(v)).strip() for v in re.split(r"<[^>]+>", re.sub(r"(?s)<!--.*?-->|<(svg|script|style).*?</\1>", "", x))) if v]
        I = [i for i, v in enumerate(t) if v == "SHOW DETAILS"]
        for a, i in enumerate(I):
            if i < 4 or t[i - 2] != "|":
                cats["(forme inconnue)"] = cats.get("(forme inconnue)", 0) + 1; continue
            nom, cat, det = t[i - 4], t[i - 3], t[i + 1:(I[a + 1] - 4) if a + 1 < len(I) else i + 30]; cats[cat] = cats.get(cat, 0) + 1
            if "Individual Name" in det or not BANQUE.search(cat):
                pers += 1; continue
            adr = det[det.index("Address") + 1] if "Address" in det[:-1] else None
            T.append({"nom": nom, "cat": cat, "groupe": t[i - 1], "adr": adr})
        k += 1
    print(f"[bn] BDCB : {k - 1} pages sur {der}, {len(T)} fiches d'entreprises, {pers} autres écartées ; catégories {cats}", flush=True)
    return T


def base(R, P):
    import time
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    jour = time.strftime("%Y-%m-%d"); E = {}
    for x in ministere(P):
        r = E.setdefault(cle(x["nom"]), {"nom": x["nom"], "kpn": None, "au": None, "listes": [], "cats": set(), "adr": None, "tout": "", "src": S_MOD, "lic": "publication officielle, licence non précisée"})
        r["kpn"] = r["kpn"] or x["kpn"]; r["au"] = max(r["au"] or "", x["au"] or "") or None; r["listes"].append(x["genre"]); r["adr"] = r["adr"] or x["adr"]; r["tout"] += " " + x["tout"]
        r["cats"] |= set(re.findall(r"[A-Z]{1,3}\d\d", x["cat"] or ""))
    for x in banque(P):
        if len(x["nom"]) < 3:
            continue
        r = E.setdefault(cle(x["nom"]), {"nom": x["nom"], "kpn": None, "au": None, "listes": [], "cats": set(), "adr": None, "tout": "", "src": S_BDCB, "lic": "BDCB Terms of Use : réutilisation permise avec mention de la source"})
        r["listes"].append(x["cat"]); r["adr"] = r["adr"] or x["adr"]; r["tout"] += " " + (x["adr"] or "")
        if not re.search(r"(?i)ceased|withdrawn", x["cat"]):
            r["au"] = max(r["au"] or "", "9999")
    L = []
    for k, r in E.items():
        n = r["kpn"] or "N-" + hashlib.sha1(k.encode()).hexdigest()[:10]; soc = bool(SOC.search(r["nom"]) or re.search(r"(?i)\bbank\b|insurance company|perbadanan", r["nom"])); cp = re.search(r"\b([BKTP]) ?([A-Z]) ?(\d{4})\b", r["tout"])
        L.append({"id": "bn:" + n, "pays": "bn", "numero": n, "nom": r["nom"], "forme_brute": "Sendirian Berhad" if re.search(r"(?i)\b(?:sdn|sendirian)\b", r["nom"]) else None, "statut": "actif" if (r["au"] or "") >= jour else "autre", "date_debut": None, "date_fin": None,
                  "code_postal": "".join(cp.groups()) if cp else None, "ville": next((v for v in VILLES if re.search(rf"(?i)\b{v}\b", r["tout"])), None), "activite_brute": ", ".join(dict.fromkeys(r["listes"])), "source": r["src"], "licence": r["lic"], "individuelle": False if soc else None,
                  "x_region": REGION[cp.group(1)] if cp else None, "x_adresse": r["adr"] if soc else None, "x_categories": ", ".join(sorted(r["cats"])) or None, "x_inscription_valable_jusqu_au": r["au"] if r["au"] and r["au"] < "9999" else None})
    d = R.pd.DataFrame(L).drop_duplicates("id"); print(f"[bn] {len(L)} entreprises différentes, {len(d)} numéros ; sociétés {int(d['individuelle'].eq(False).sum())} ; ville {d['ville'].notna().mean():.0%}, code postal {d['code_postal'].notna().mean():.0%} ; {d['statut'].value_counts().to_dict()}", flush=True)
    return d


def sonde(R):
    d = base(R, R.Poli()); print(d.sample(12, random_state=5)[["numero", "nom", "statut", "code_postal", "ville", "x_adresse", "x_categories"]].to_string(max_colwidth=50)); print(list(d.loc[d["nom"].str.len().le(5) | d["nom"].str.contains(r"^\d+ |[a-z]{3}@"), "nom"])[:20])
    a = R.avec_ancienne("bn", d); print("réuni", len(a), a["source"].value_counts().to_dict())


def recolte(R):
    d = R.avec_ancienne("bn", base(R, R.Poli()))
    R.ecrire("bn", d, {"source": S_MOD + " ; " + S_BDCB, "licence": "licence non précisée (ministère) ; réutilisation avec mention de la source (BDCB)", "lu_le": "2027-01-01", "partiel": True,
                       "note": "listes d'entreprises inscrites ou agréées, pas le registre ; « actif » = inscription ou agrément en cours à la lecture ; registre ROCBN avec compte"})

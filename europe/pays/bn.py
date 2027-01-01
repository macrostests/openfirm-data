"""Brunei, listes officielles ouvertes à la lecture : entreprises inscrites au ministère du Développement (constructeurs, entrepreneurs, fournisseurs, afficheurs ; aucune condition écrite sur le site)
et titulaires d'agréments de la banque centrale (BDCB, réutilisation permise avec mention de la source). Le registre (ROCBN) demande un compte.
Les avis de radiation du ministère des Finances (mof.gov.bn) ne sont PAS lus : ses conditions interdisent la copie sans accord écrit."""
import re, json, subprocess, urllib.parse, hashlib, html as H

MOD = "https://www.mod.gov.bn"
LISTES = {"PEMBINA": "constructeur", "KONTRAKTOR-1": "entrepreneur", "PEMBEKAL-1": "fournisseur", "PENGIKLAN": "afficheur"}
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
    """Une fiche par numéro d'ordre attendu (1, 2, 3...) ; ni téléphone ni adresse électronique."""
    F, n, cur = [], 1, None
    for l in t.replace("\f", "\n").split("\n"):
        m = re.match(r"\s{0,14}(\d{1,4})\.?\s{1,14}(\S.*)$", l)
        if m and int(m.group(1)) == n and (re.search(r"KPN-\d|\d{1,2} [A-Z][a-z]{2} \d{4}", l)):
            cur = {"l": [m.group(2)], "suite": []}; F.append(cur); n += 1; continue
        if cur is not None and l.strip() and not re.search(r"(?i)muka surat|senarai (?:pendaftaran|syarikat)|di kementerian|nama ?syarikat|^\s*Tarikh", l):
            cur["suite"].append(l)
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
            p = [x for x in re.split(r"\s{2,}", l.strip()) if not re.search(r"@|(?i:email|tel no|fax)|^[\d ,/-]{5,}$|\.(?:com|bn)$", x)]
            ad.append(p)
        col = [p[1] if len(p) > 1 else p[0] for p in ad if p]
        R.append({"nom": re.sub(r"\s+", " ", nom).strip(" ."), "kpn": kpn and kpn.group(0), "genre": genre, "du": dat(d[0]) if len(d) > 1 else None, "au": dat(d[-1]) if d else None, "cat": cat and cat.group(1).strip(", "),
                  "adr": ", ".join(x for x in col if x and not re.search(r"(?i)negara brunei", x) and x not in nom), "tout": " ".join(" ".join(p) for p in ad)})
    return R


def ministere(P):
    T = []
    for f, g in LISTES.items():
        c, e, b = P.lire(f"{MOD}/wp-content/uploads/2026/03/SENARAI-SYARIKAT-{f}.pdf", timeout=300)
        if c != 200 or b[:4] != b"%PDF":
            raise RuntimeError(f"bn : liste {f} absente (HTTP {c})")
        t = texte(b); r = fiches(t, g); print(f"[bn] {g} : {len(r)} fiches, {t.count(chr(12))} pages, {len(set(x['kpn'] for x in r if x['kpn']))} numéros KPN ; numéros de série dans le texte {len(re.findall(r'(?i)no ?siri', t))} ; sans date {sum(not x['au'] for x in r)}", flush=True); T += r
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


def sonde(R):
    P = R.Poli()
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    T = ministere(P); d = R.pd.DataFrame(T); print(d.groupby("genre").agg(["count", "nunique"])[["nom", "kpn"]].to_string())
    print(d.groupby("genre").tail(3)[["nom", "kpn", "du", "au", "cat", "adr"]].to_string(max_colwidth=70)); print(list(d.loc[d["nom"].str.len().ge(50) | d["nom"].str.len().le(5), "nom"])[:25], "sans adresse", int(d["adr"].eq("").sum()))
    for f in LISTES:
        t = texte(P.lire(f"{MOD}/wp-content/uploads/2026/03/SENARAI-SYARIKAT-{f}.pdf", timeout=300)[2]); g = [x for x in T if x["genre"] == LISTES[f]]; k = len(g) + 1
        print(f, "suivant attendu", k, [l[:170] for l in t.replace("\f", "\n").split("\n") if re.match(rf"\s*{k}\.?\s", l)][:6])
    x = P.lire(MOD + "/syarikat-profesional-berdaftar/")[2].decode("utf-8", "replace")
    for u, t in liens(x, MOD):
        if re.search(r"Khidmat|Makmal|Pemaju|Pengimport", t) and u.endswith(".pdf"):
            try:
                z = texte(P.lire(u, timeout=300)[2]); l = [q for q in z.split("\n") if q.strip()]; print("##", t, u.split("uploads/")[-1], z.count("\f"), "pages", len(l), "lignes"); print("\n".join(q[:190] for q in l[:22]))
            except Exception as e:
                print("##", t, type(e).__name__, str(e)[:100])
    b = R.pd.DataFrame(banque(P)); print(b.groupby("cat").head(2).to_string(max_colwidth=60)); print(len(b), b["nom"].nunique(), "déjà au ministère", len(set(map(cle, b["nom"])) & set(map(cle, d["nom"]))))

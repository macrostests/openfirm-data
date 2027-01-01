"""Kosovo. Le registre (ARBK) est sous captcha et ne répond pas à nos serveurs. Base partielle : soumissionnaires et titulaires des marchés publics
(commission KRPP/PPRC, données OCDS) et établissements financiers de la banque centrale (BQK)."""
import collections, gzip, hashlib, json, re, urllib.parse

U = "https://data.open-contracting.org/en/publication/115/download?name=full.jsonl.gz"
# forme juridique écrite en fin ou au milieu du nom ; True : entreprise d'une personne (biznes individual), False : société ou organisme, None : ancienne mention commerciale, statut non connu
_p = lambda *l: r"(?<![^\W_])(?:" + "|".join(r"[\s./,]{0,2}".join(x) for x in l) + r")(?![^\W_])"
FORMES = [
    ("SH.P.K. (Shoqëri me përgjegjësi të kufizuar)", False, _p("shpk", "llc", "doo", "ltd") + r"|p[ëe]rgjegj[ëe]si t[ëe] kufizuar|\blimited\b"),
    ("SH.A. (Shoqëri aksionare)", False, _p("sha", "jsc") + r"|shoq[ëe]ri aksionare"),
    ("SH.K.M. (Shoqëri komandite)", False, _p("shkm")),
    ("O.P. (Ortakëri e përgjithshme)", False, _p("op") + r"|ortak[ëe]ri"),
    ("B.I. (Biznes individual)", True, _p("bi") + r"|biznes individual|individual business"),
    ("O.J.Q. (Organizatë joqeveritare)", False, _p("ojq", "ngo") + r"|\bshoqata\b"),
    ("Kooperativë", False, r"\bkooperativ|\bcooperativ"),
    ("Dega (succursale)", False, r"\bdega\b|\bbranch\b"),
    ("N.T.P. / N.SH. / N.P.T. (mention commerciale)", None, _p("ntp", "nsh", "npt", "ntsh", "nnt", "np", "nt", "npsh", "ntsh", "dpt", "dptsh", "dpz", "nn", "npn", "nntp", "nph", "pt", "ptp", "kng", "dtp", "nti"))]
FORMES = [(a, b, re.compile("(?i)" + c)) for a, b, c in FORMES]
HORS = re.compile("(?i)" + _p("gmbh", "srl", "spa", "ead", "eood", "ood", "dooel", "aş", "bv", "sas", "kft", "sro", "plc", "inc", "oy", "ab", "nv") + r"|\bA\.?Ş\.?(?=\W|$)|gmbh|anonim [şs]irketi")
MOTS = re.compile(r"(?i)\b(?:kompani|nd[ëe]rt|nd[ëe]rmarrj|inxhin|inxhenier|projekt|sh[ëe]rbim|tregt|prodh|transport|farmac|barnator|hotel|restor|petrol|auto|elektro|termo|hidro|mobil|design|dizajn|print|graf|shtyp|media|radio|tv\b|studio|klinik|spital|poliklinik|laborator|qend[ër]|institut|universit|kolegj|shkoll|agro|ferm|bujq|kopsht|market|center|commerc|komerc|kons|group|grup|construct|invest|tech|tek|net\b|soft|sistem|system|security|sigur|euro|kos|impex|import|eksport|export|biro|arkitekt|ark\b|ing\b|bau\b|beton|asfalt|metal|alu|glass|dru|wood|plast|color|ngjyr|clean|past|eko\b|eco|med|dent|optik|book|libr|botu|press|travel|tour|agjenci|agenc|bank|energy|energ|solar|gas\b|oil\b|water|uj[ëe]|lab\b|servis|service|shop|dyqan|salon|foto|video|event|catering|food|ushqim|buk|furr|mish|bar\b|pro\b|com\b|plus|world|global|inter|trade|trading|company|corpor)\w*|\d|&|[\"“”„]")


def cle(n):
    return re.sub(r"[^\w]", "", n.upper().replace("Ë", "E").replace("Ç", "C"))


def forme(n):
    for a, b, c in FORMES:
        if c.search(n):
            return a, b
    return None, None


def lire_marches(R):
    """Une ligne par numéro de soumissionnaire de la plateforme d'achats : noms vus, offres, contrats, dernière date."""
    if not R.permis(U):
        raise RuntimeError("xk : interdit par robots.txt")
    R.telecharger(U, "/tmp/xk.gz"); E = {}; n = 0
    with gzip.open("/tmp/xk.gz", "rt", encoding="utf8", errors="replace") as f:
        for l in f:
            r = json.loads(l); r = r.get("compiledRelease") or r; n += 1; j = str(r.get("date") or "")[:10]
            for p in r.get("parties") or []:
                o = set(p.get("roles") or [])
                if not o & {"supplier", "tenderer"}:
                    continue
                v = E.setdefault(str(p.get("id")), [collections.Counter(), 0, 0, ""]); nom = re.sub(r"\s+", " ", str(p.get("name") or "")).strip(" ,;-")
                if nom:
                    v[0][nom] += 1
                v[1] += 1; v[2] += "supplier" in o; v[3] = max(v[3], j)
    print(f"[xk] {n} marchés, {len(E)} numéros de soumissionnaires", flush=True)
    return E


def sonde(R):
    E = lire_marches(R); print("sans nom", sum(not v[0] for v in E.values()), "plusieurs noms", sum(len(v[0]) > 1 for v in E.values()), "clés", len({cle(x) for v in E.values() for x in list(v[0])[:1]}), "dates", min(v[3] for v in E.values()), max(v[3] for v in E.values()))
    N = [v[0].most_common(1)[0][0] for v in E.values() if v[0]]; F = collections.Counter(forme(n)[0] for n in N); print(F)
    S = [n for n in N if not forme(n)[0]]; G = [n for n in S if R.SOCIETE.search(n) or MOTS.search(n)]; Z = [n for n in S if n not in set(G)]
    print("étrangères", sum(bool(HORS.search(n)) for n in N), collections.Counter(m.group(0).lower() for n in N for m in [HORS.search(n)] if m).most_common(25))
    print("sans forme", len(S), "avec mot", len(G), "reste", len(Z), "mots du reste", collections.Counter(len(n.split()) for n in Z).most_common(8))
    print("fins fréquentes", collections.Counter(re.split(r"\s+", n)[-1].upper() for n in S).most_common(60)); print("débuts", collections.Counter(re.split(r"\s+", n)[0].upper() for n in S).most_common(60))
    print("plusieurs formes", sum(len(FORMES[0][2].findall(n)) > 1 for n in N), "longs", sum(len(n) > 90 for n in N)); print("avec mot, exemples", [n for n in G if R.SOCIETE.search(n)][:25])
    print("ntp", collections.Counter(m.group(0).upper() for n in N if forme(n)[1] is None and forme(n)[0] for m in [FORMES[-1][2].search(n)]).most_common(40))
    P = R.Poli()
    try:
        c, e, b = P.lire("https://bqk-kos.org/wp-content/uploads/2026/07/Lista-e-institucioneve-financiare-09.07.2026-ALB.pdf"); t = R._pdf_texte(b); L = t.split("\n")
        print("BQK", len(L), "titres", [l[:90] for l in L if re.match(r"^\S", l) and not re.match(r"(?i)rr|tel|fax|web|e-?mail|\d|adres|mob|www", l)][:60]); print("numérotées", sum(bool(re.match(r"\s*\d+\.\s", l)) for l in L)); print("\n".join(L[150:190]))
    except Exception as x:
        print(type(x).__name__, str(x)[:150])
    for u in ("https://www.ero-ks.org/", "https://www.arkep-rks.org/", "https://kosovo-mining.org/", "https://www.oek-kcc.org/", "https://www.pak-ks.org/", "https://ask.rks-gov.net/"):
        try:
            c, e, b = P.lire(u); t = b.decode("utf8", "replace"); print("##", u, c, len(b), [(h[-110:], re.sub(r"\s+", " ", x)[:50]) for h, x in re.findall(r"(?s)<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>([^<]{3,80})", t) if re.search(r"(?i)licen|regjist|lista|operator|an[ëe]tar|member|regist", h + x)][:25])
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:120])

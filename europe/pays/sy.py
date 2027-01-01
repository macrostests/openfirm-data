"""Syrie : banques et sociétés de change agréées, pages publiques de la Banque centrale. Sociétés seulement ; ni dirigeant, ni téléphone."""
import hashlib, html, json, re, urllib.parse

# Société certaine : le mot « société » ou une forme juridique dans le nom. Le reste (commerçants, ateliers, noms de personnes) est écarté.
SOCIETE = re.compile(r"(?i)(?<!\w)(?:ال|لل)?شرك(?:ة|ه|ات)(?!\w)|(?<!\w)(?:ال)?مساهم[ةه](?!\w)|(?<!\w)(?:ال)?محدود[ةه](?!\w)|\b(?:company|co|ltd|limited|llc|plc|corp|corporation|inc)\b")
propre = lambda x: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", str(x or "")))).strip(" -،,.")
cle = lambda n: re.sub(r"[\W_]|ـ", "", re.sub("[أإآ]", "ا", n.replace("ة", "ه").replace("ى", "ي"))).upper()
court = lambda n: hashlib.sha1(cle(n).encode()).hexdigest()[:12]
lignes = lambda t: [[propre(x) for x in re.findall(r"(?is)<td[^>]*>(.*?)</td>", r)] for r in re.split(r"(?i)<tr\b", t)[1:]]


def texte(P, u, data=None):
    c, e, b = P.lire(u, data=data, timeout=120)
    if c != 200:
        raise RuntimeError(f"HTTP {c}")
    return b.decode("utf-8", "replace")


def finir(R, cc, L, extra):
    d = R.pd.DataFrame(L); n = len(d); d = d[d["nom"].str.len() > 3]; d = d[~d["nom"].map(cle).duplicated() & ~d["numero"].duplicated()]
    d["pays"] = cc; d["id"] = cc + ":" + d["numero"]; d["individuelle"] = False; d["licence"] = "non précisée"
    print(f"[{cc}] {n} lignes de sociétés, {len(d)} sans doublon ; {d['source'].value_counts().to_dict()} ; statuts {d['statut'].value_counts().to_dict()}", flush=True)
    d = R.avec_ancienne(cc, d)
    R.ecrire(cc, d, {"licence": "non précisée", "lu_le": R.time.strftime("%Y-%m-%d"), "registre": False, "partiel": True, **extra})


def sonde(R):
    t = texte(R.Poli(), "https://cb.gov.sy/pages/1373"); t = t[t.find("<h1"):]; n = 0
    for k, x in re.findall(r"(?is)<(table|h[1-4]|caption|b|p|div|td)\b[^>]*>((?:(?!<(?:table|h[1-4]|p|div|td)\b).)*?)</\1>", t):
        x = propre(x)
        if re.match(r"شركة\s.*(?:صرافة|تحويل)", x) and len(x) < 90:
            n += 1
            if n % 6 == 1:
                print("  ", n, x)
        elif re.search("شركات|مكاتب|ملغ|إلغاء|الغاء|شطب|سحب|مرخص|متوقف|إيقاف|تصفية|فروع|أولا|ثاني|ثالث", x) and len(x) < 260:
            print("##", n, k, x)


def recolte(R):
    P = R.Poli(); L = []; A = "https://cb.gov.sy/pages/"
    for n in re.findall(r"class='SubDoc'[^>]*>(.*?)</a>", (t := texte(P, A + "1372"))[t.find("<h1"):]):
        if re.match("(?:ال)?(?:بنك|مصرف)|شهبا", propre(n)):
            L.append({"nom": propre(n), "activite_brute": "Banque agréée", "source": "Banque centrale de Syrie (banques agréées)"})
    print("banques", len(L), flush=True); b = len(L)
    t = texte(P, A + "1373")
    for n in re.findall(r"(?is)<td[^>]*>(.*?)</td>", t[t.find("<h1"):]):
        n = propre(re.sub(r"\(\s*مكتب\s*\)|\*\s*\d*|المساهمة|المغفلة|الخاصة|المحدودة المسؤولية", " ", propre(n)))
        if re.match(r"شركة\s.*(?:صرافة|تحويل)", n) and len(n) < 70:
            L.append({"nom": n, "activite_brute": "Société de change agréée", "source": "Banque centrale de Syrie (sociétés de change agréées)"})
    print("change", len(L) - b, flush=True)
    if b < 15 or len(L) - b < 10:
        raise RuntimeError("liste trop courte, rien n'est écrit")
    for x in L:
        x.update(numero="CBS-" + court(x["nom"]), statut="actif")
    finir(R, "sy", L, {"source": "Banque centrale de Syrie", "note": "banques et sociétés de change agréées"})

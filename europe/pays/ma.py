"""Maroc : Bulletin officiel, édition des annonces légales, judiciaires et administratives (Secrétariat général du gouvernement)."""
import re, json, os, subprocess, collections, unicodedata, datetime

S = "https://www.sgg.gov.ma"
REF = re.compile(r"^\d{1,4}\s*(?:bis)?\s*[A-Z]{1,3}$")
BIDI = re.compile(r"[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\u00ad\u0640]")


def liste(R, P):
    """Numéros de l'édition des annonces : la page du site charge cette liste (module 3116)."""
    c, e, b = P.lire(S + "/arabe/imprimerieofficielle.aspx"); t = b.decode("utf-8", "replace"); ck = "; ".join(x.split(";")[0] for x in e.get_all("Set-Cookie") or [])
    jet = re.search(r'name="__RequestVerificationToken"[^>]*value="([^"]+)"', t); r = []
    for j in [x for x in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t) if "TableListBO" in x and re.search(r"ModuleId = 3116\b", x)][:1]:
        c, _, b = P.lire(S + "/DesktopModules/MVC/TableListBO/BO/AjaxMethod", entetes={"ModuleId": "3116", "TabId": re.search(r"TabId = (\d+)", j).group(1), "RequestVerificationToken": jet.group(1) if jet else "", "Cookie": ck, "X-Requested-With": "XMLHttpRequest"})
        r = json.loads(b); r = json.loads(r) if isinstance(r, str) else r
    L = []
    for x in r:
        d = datetime.datetime(1970, 1, 1) + datetime.timedelta(milliseconds=int(re.search(r"-?\d+", x["BoDate"]).group(0)) + 12 * 3600000)
        L.append((str(x["BoNum"]).strip(), d.strftime("%Y-%m-%d"), x["BoUrl"] if x["BoUrl"].startswith("http") else S + x["BoUrl"]))
    return sorted(set(L), key=lambda x: (x[1], x[0]))


def texte(P, u):
    c, e, b = P.lire(u.replace(" ", "%20"), timeout=900)
    if c != 200 or b[:4] != b"%PDF":
        return None
    f = "/tmp/bo.pdf"; open(f, "wb").write(b)
    t = subprocess.run(["pdftotext", f, "-"], capture_output=True).stdout.decode("utf8", "replace"); os.remove(f)
    return [re.sub(r"\s+", " ", BIDI.sub("", unicodedata.normalize("NFKC", l))).strip() for l in t.splitlines()]


def outils():
    subprocess.run("which pdftotext || sudo apt-get install -y -q poppler-utils", shell=True, capture_output=True)


def cle(l):   # lettres que la police du journal inverse ou perd (lam-alif, lam-mim) : retirées avant comparaison
    return re.sub(r"[اأإآٱلمىي\ufffd\W\d_]", "", l)


def annonces(t):
    A = []; c = []
    for l in t:
        if REF.match(l):
            A.append((l, c)); c = []
        elif l:
            c.append(l)
    return A


def sonde(R):
    P = R.Poli(); outils(); L = liste(R, P); D = {x[0]: x for x in L}
    for n in ("5592", "5803", "5954"):
        t = texte(P, D[n][2]); V = collections.Counter(w for l in t for w in re.findall(r"[\u0600-\u06ff\ufffd]+", l)); ok = {w for w, k in V.items() if k >= 150}
        LAT = {"SARL", "AU", "S.A.R.L", "A.U", "MAROC", "FIDUCIAIRE", "SOCIETE", "SA", "STE", "sarl", "Sarl"}
        m = lambda l: re.sub(r"[^\W_]+(?:\ufffd[^\W_]*)?", lambda z: z.group(0) if z.group(0) in ok or z.group(0) in LAT else R.masque(z.group(0)), l)[:120]
        A = annonces(t); print("=====", n, len(A), "annonces ; lignes par annonce", sorted(len(a) for _, a in A)[:: max(1, len(A) // 10)], flush=True)
        vus = collections.Counter()
        for r, a in A[60:]:
            x = cle(" ".join(a)); ty = next((k for k, v in (("diss", "حل شركة"), ("clot", "قفل التصفية"), ("creN", "تقرر تأسيس شركة"), ("creV", "تأسيس شركة"), ("siege", "تحويل المقر الاجتماعي"), ("part", "تفويت حصص")) if cle(v) in x), "autre")
            vus[ty] += 1
            if vus[ty] <= {"autre": 3, "creN": 3, "creV": 2, "diss": 2, "clot": 1}.get(ty, 1) and len(a) < 70:
                print("--", ty, re.sub(r"\d+", "9", r)); print("\n".join("|" + m(l) for l in a), flush=True)
        print(vus)


def recolte(R):
    raise RuntimeError("pas encore de source")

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
    for n in ("5592", "5650", "5698", "5803", "5899", "5954"):
        c, e, b = P.lire(D[n][2], timeout=900); open("/tmp/bo.pdf", "wb").write(b)
        for a, z in ((60, 90), (200, 230), (330, 360)):
            x = subprocess.run(["pdftotext", "-bbox", "-f", str(a), "-l", str(z), "/tmp/bo.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")
            for par in (0, 1):
                H = collections.Counter(); Y = collections.Counter(); np = 0; dim = set()
                for k, p in enumerate(re.split(r"<page ", x)[1:]):
                    if k % 2 != par:
                        continue
                    np += 1; dim |= set(re.findall(r'^width="([\d.]+)" height="([\d.]+)"', p))
                    for q in re.findall(r'<word xMin="([\d.]+)" yMin="([\d.]+)" xMax="([\d.]+)" yMax="([\d.]+)">', p):
                        x0, y0, x1, y1 = map(float, q)
                        for u in range(int(x0), int(x1) + 1):
                            H[u] += 1
                        Y[int(y0)] += 1
                mx = max(H.values() or [1]); vide = [u for u in range(0, 596) if H[u] < mx * 0.06]; g = []
                for u in vide:
                    g[-1].__setitem__(1, u) if g and g[-1][1] == u - 1 else g.append([u, u])
                print(n, a, "parité", par, np, "pages", sorted(dim)[:2], "blancs", g, "haut", sorted(Y)[:8], "bas", sorted(Y)[-4:], flush=True)


def recolte(R):
    raise RuntimeError("pas encore de source")

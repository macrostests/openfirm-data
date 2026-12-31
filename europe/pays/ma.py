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


def sonde(R):
    P = R.Poli(); outils(); L = liste(R, P); print("[ma]", len(L), "numéros", L[0][:2], L[-1][:2], collections.Counter(x[1][:4] for x in L), flush=True)
    for i in (0, 110, 220, 320, len(L) - 1):
        t = texte(P, L[i][2]); 
        if t is None:
            print(L[i], "illisible"); continue
        t = [l for l in t if l]; ref = [l for l in t if REF.match(l)]
        print("==", L[i][:2], len(t), "lignes ; renvois", len(ref), collections.Counter(re.sub(r"\d+", "9", x) for x in ref).most_common(8), flush=True)
        g = collections.Counter(re.sub(r"\d+", "9", l) for l in t); print("   ", [(k, n) for k, n in g.most_common(110) if n >= 60 and re.search(r"[\u0600-\u06ff]{3}", k)], flush=True)


def recolte(R):
    raise RuntimeError("pas encore de source")

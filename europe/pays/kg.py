import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 30), **k)
    except R.Refus as x:
        print("[kg] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[kg] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[kg]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif="."):
    L = sorted(set(re.findall(r'(?i)(?:href|src)="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:60], flush=True); return L


SPD, COL = "https://tech.eaeunion.org/spd2", "kbdallread.service-prop-35_1-conformityDocDetailsType"


def _dem(R, P, ch, q, t=170):
    import time
    d = time.time()
    try:
        c, e, b = P.lire(SPD + ch, data=json.dumps(q).encode(), entetes={"Content-Type": "text/plain", "Accept": "application/json"}, timeout=t)
    except Exception as x:
        print("[kg] EAEU", type(x).__name__, str(x)[:120], f"{time.time() - d:.0f} s", flush=True); return None
    print("[kg] EAEU", c, len(b), f"{time.time() - d:.1f} s", b.decode("utf-8", "replace")[:200] if c != 200 else "", flush=True)
    return json.loads(b).get("result") if c == 200 else None


Z = "https://zakupki.gov.kg/popp/view/services/registry/"


class Registre:
    """Registre des fournisseurs (ou des acheteurs) du portail des marchés publics : tableau PrimeFaces, lu page après page dans une même session."""
    def __init__(self, P, page):
        self.P, self.u = P, Z + page; c, e, b = P.lire(self.u, timeout=90); self.x = b.decode("utf-8", "replace")
        self.ck = "; ".join(v.split(";")[0] for v in (e.get_all("Set-Cookie") or [])); self.vs = re.search(r'name="javax\.faces\.ViewState"[^>]*value="([^"]+)"', self.x).group(1)
        self.n = int(re.search(r"rowCount:(\d+)", self.x).group(1)); self.champs = re.findall(r'<input type="text" name="([^"]+)"', self.x)

    def envoyer(self, q, ajax=True):
        h = {"Content-Type": "application/x-www-form-urlencoded; charset=UTF-8", **({"Cookie": self.ck} if self.ck else {}), **({"Faces-Request": "partial/ajax", "X-Requested-With": "XMLHttpRequest"} if ajax else {})}
        c, e, b = self.P.lire(self.u, data=urllib.parse.urlencode({"form": "form", **{k: "" for k in self.champs}, "ownershipType_input": "", "status_input": "", "table_selection": "", **q, "javax.faces.ViewState": self.vs}).encode(), entetes=h, timeout=170)
        x = b.decode("utf-8", "replace"); m = re.search(r'ViewState[^>]*>\s*<!\[CDATA\[(.*?)\]\]>', x); self.vs = m.group(1) if m else self.vs
        return c, x

    def lot(self, debut, n):
        return self.envoyer({"javax.faces.partial.ajax": "true", "javax.faces.source": "table", "javax.faces.partial.execute": "table", "javax.faces.partial.render": "table", "javax.faces.behavior.event": "page", "javax.faces.partial.event": "page", "table": "table",
                             "table_pagination": "true", "table_first": debut, "table_rows": n, "table_skipChildren": "true", "table_encodeFeature": "true", "table_rppDD": n})


def rangs(x):
    import html
    L = []
    for k, t in re.findall(r'(?is)<tr data-ri="\d+" data-rk="(\d+)"(.*?)</tr>', x):
        L.append([k] + [re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"(?is)<td[^>]*>(.*?)</td>", t)])
    return L


def sonde(R):
    P = R.Poli(); B = "https://budget.okmot.kg"
    b = _essai(R, P, B + "/robots.txt", voir=300)
    b = _essai(R, P, B + "/assets/index-ee26b5c7.js"); x = b.decode("utf-8", "replace")
    for m in list(re.finditer(r"/api/(?:income|home)/", x)):
        print("    api :", x[max(0, m.start() - 300):m.end() + 300].replace("\n", " "), flush=True)
    for m in list(re.finditer(r"(?i)tin\b", x))[:25]:
        print("    tin :", x[max(0, m.start() - 120):m.end() + 160].replace("\n", " "), flush=True)
    for u in ("https://trade.kg/registry?tab=ALCOHOL_LICENCE.alcoholLicence", "https://trade.kg/registry?tab=STATE_REGISTRATION.stateRegistration", "https://trade.kg/registry?tab=TO.inspections", "https://mnr.gov.kg/ru/posts/registries-of-licenses-and-permissions/licenses", "https://cci.kg/reestry/reestr-ehksporterov.html"):
        b = _essai(R, P, u); y = b.decode("utf-8", "replace"); y = re.sub(r"(?is)<(script|style|head|header|nav).*?</\1>|<[^>]+>", " ", y); y = re.sub(r"\s+", " ", y); print("    texte :", len(y), y[900:3300], flush=True)
        _liens(b, r"page|xls|pdf|doc|api|licen")

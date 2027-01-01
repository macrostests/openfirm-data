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
    import collections, time
    P = R.Poli()
    for page in ("suppliers.xhtml", "procurementEntities.xhtml"):
        z = Registre(P, page); print("[kg]", page, z.n, "session", bool(z.ck), z.champs, flush=True)
        for d, n in ((10, 10), (0, 100), (1000, 500), (z.n - 30, 500), (2000, 2000)):
            t = time.time(); c, x = z.lot(d, n); L = rangs(x); print("   lot", d, n, "->", c, len(x), len(L), f"{time.time() - t:.1f} s", "" if L else x[:500], flush=True)
            if L:
                print("      colonnes", collections.Counter(len(l) for l in L), "INN", collections.Counter(l[1][:1] + "/" + str(len(l[1])) for l in L).most_common(8), "types", collections.Counter(l[3] for l in L).most_common(12), "statuts", collections.Counter(l[4] for l in L), "dates", L[0][-1], L[-1][-1], flush=True)
        s = next((l for l in L if l[1].startswith("0")), None) if L else None
        if page == "suppliers.xhtml":
            z = Registre(P, page); _, x = z.lot(0, 100); S = [(i, l) for i, l in enumerate(rangs(x)) if l[1].startswith("0")]
            m = re.search(r"'(table:%d:j_idt\d+)'" % S[0][0], x) if S else None
            if m:
                c, y = z.envoyer({m.group(1): m.group(1)}, ajax=False); T = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", y); T = re.sub(r"\s+", " ", T); print("    fiche", c, len(y), [T[max(0, T.find(S[0][1][1]) - 700):][:1200]], re.findall(r'action="([^"]+)"', y)[:4], flush=True)
    for u in ("https://goszakupki.okmot.kg/robots.txt", "https://goszakupki.okmot.kg/public/", "https://mnr.gov.kg/ru/posts/registries-of-licenses-and-permissions", "https://trade.kg/registry", "https://budget.okmot.kg/assets/index-ee26b5c7.js", "https://cci.kg/reestry/reestr-dobrosovestnykh-predprinimatelejj.html", "https://data.gov.kg/robots.txt",
              "https://economist.kg/biznes/2026/11/13/gns-spisok-kompanii-ip.md"):
        b = _essai(R, P, u, voir=2500 if "economist" in u or "trade" in u else 700)
        if b:
            _liens(b, r"reest|реестр|regist|api|suppl|\.xls|\.csv|\.js|\.pdf|drive|salyk|sti")
            if ".js" in u:
                print("    api :", sorted(set(re.findall(rb'["`](/?(?:api|https?:)[^"`\s]{2,90})["`]', b)))[:60], flush=True)

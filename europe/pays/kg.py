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


F = "technicalRegulationObjectDetails.manufacturerDetails"
AD = ("cityName", "settlementName", "postCode", "regionName", "districtName", "streetName", "buildingNumberId")


def _groupe(base, adr):
    return {"nom": f"${base}.businessEntityName", "inn": f"${base}.businessEntityId.value", "pays": f"${base}.unifiedCountryCode.value", "pays_ad": f"${base}.{adr}.unifiedCountryCode.value", **{c: f"${base}.{adr}.{c}" for c in AD}}


def sonde(R):
    import time, collections
    P = R.Poli(); C = f"/aggregate?collection={COL}"
    for base, adr in (("applicantDetails", "subjectAddressDetails"), (F, "addressV4Details")):
        for n in (5000, 20000):
            r = _dem(R, P, C, [{"$match": {"unifiedCountryCode.value": "KG"}}, {"$sort": {"_id": 1}}, {"$limit": n}, {"$group": {"_id": _groupe(base, adr), "docs": {"$sum": 1}, "jour": {"$max": "$docStartDate"}, "fin": {"$max": "$_id"}}}], t=240) or []
            print("   ", base, n, "groupes", len(r), "| pays", collections.Counter(str(x["_id"].get("pays")) for x in r).most_common(5), "| types", {k: collections.Counter(type(x["_id"].get(k)).__name__ for x in r).most_common(3) for k in ("nom", "inn", "cityName", "postCode")}, "| INN", collections.Counter(R.masque(str(x["_id"].get("inn"))) for x in r).most_common(5), flush=True)
    print("    fin :", str(r[0].get("fin"))[:60] if r else None, str(r[0].get("jour")) if r else None, flush=True)
    for n in (40000, 100000):
        f = _dem(R, P, C, [{"$sort": {"_id": 1}}, {"$skip": n - 1}, {"$limit": 1}, {"$project": {"_id": 1}}], t=240)
        if f:
            r = _dem(R, P, C, [{"$match": {"_id": {"$lte": f[0]["_id"]}}}, {"$match": {"unifiedCountryCode.value": {"$ne": "KG"}, "$or": [{"applicantDetails.unifiedCountryCode.value": "KG"}, {F + ".unifiedCountryCode.value": "KG"}]}}, {"$count": "n"}], t=240); print("    autres pays", n, r, flush=True)
    print("    total documents :", _dem(R, P, "/aggregate?collection=" + COL, [{"$group": {"_id": "$unifiedCountryCode.value", "n": {"$sum": 1}}}], t=240), flush=True)
    z = Registre(P, "suppliers.xhtml"); _, x = z.lot(0, 2000); S = [(i, l) for i, l in enumerate(rangs(x)) if l[1].startswith("0")]; v = z.vs; ok = 0; t = time.time(); print("    sociétés", len(S), flush=True)
    for i, l in S[:25] + S[-3:]:
        z.vs = v; m = re.search(r"'(table:%d:j_idt\d+)'" % i, x); c, y = z.envoyer({m.group(1): m.group(1)}, ajax=False); ok += l[1] in y and "Actual address" in y
    print("    fiches", ok, "sur 28 avec le même état,", f"{time.time() - t:.0f} s", flush=True); k = y.find("Name of company"); print("    forme :", R.masque(y[k:k + 200])[:300], re.sub(r"[^<>\w/=\"' -]", "", y[y.find("Locality") - 200:y.find("Locality") + 350]), flush=True)
    b = _essai(R, P, "https://mnr.gov.kg/ru/posts/registries-of-licenses-and-permissions/licenses"); y = b.decode("utf-8", "replace")
    for m in re.finditer(r'(?is)<a[^>]+href="([^"]+)"[^>]*>((?:(?!</a>).)*(?:Недропольз|Промышленная без|Отходы|Чуйская).*?)</a>', y):
        print("    mnr :", m.group(1)[:200], re.sub(r"<[^>]+>|\s+", " ", m.group(2))[:80], flush=True)

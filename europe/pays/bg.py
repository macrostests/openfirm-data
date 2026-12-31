"""Bulgarie : liste publique des assujettis à la TVA (НАП, art. 169 ЗДДС) et autres listes officielles."""
import html, json, os, re, subprocess, time, urllib.parse

NAP = "https://nra.bg/wps/portal/nra/registers-i-spisuci/Spisuci/Spisuk-na-licata-registrirani-po-DDS"


def essai(R, u, n=500):
    try:
        p = R.permis(u)
        print("[bg]", u[:200], "| permis", p, flush=True)
        if not p:
            return ""
        time.sleep(1.2); b = R.get(u, 90); t = b.decode("utf-8", "replace")
        print("[bg]   200", len(b), re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S))[:n], flush=True)
        return t
    except Exception as e:
        print("[bg]   refus", u[:120], type(e).__name__, str(e)[:200], flush=True)
        return ""


def liens(t, motif):
    for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t, re.S):
        x = re.sub(r"<[^>]+>|\s+", " ", x).strip()
        if re.search(motif, h + " " + x, re.I):
            print("[bg]     lien", html.unescape(h)[:300], "|", x[:120], flush=True)


def cles(o, p="", s=None, n=0):
    s = {} if s is None else s
    if n < 9:
        if isinstance(o, dict):
            for k, v in o.items():
                s[p + "." + k] = s.get(p + "." + k, 0) + 1; cles(v, p + "." + k, s, n + 1)
        elif isinstance(o, list):
            for v in o[:300]:
                cles(v, p + "[]", s, n + 1)
    return s


def lisible(b):
    m = re.search(rb"charset=[\"']?([\w-]+)", b[:3000]); 
    for c in ([m.group(1).decode()] if m else []) + ["utf-8", "cp1251"]:
        try:
            return b.decode(c)
        except (UnicodeDecodeError, LookupError):
            pass
    return b.decode("utf-8", "replace")


def rangees(t):
    return [[re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip() for c in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", r, re.S | re.I)] for r in re.findall(r"<tr[^>]*>(.*?)</tr>", t, re.S | re.I)]


masque = lambda c: re.sub(r"\d", "9", re.sub(r"[^\W\d_]", "x", c))[:40]


def sonde(R):
    # ИСУН 2020 (2020.eufunds.bg) et dfz.bg : « Request Rejected » (31.12) : ces deux sites ne sont plus interrogés.
    import urllib.request, http.cookiejar
    from collections import Counter
    for u in ("/upload/18918/mt.htm", "/upload/18919/mp.htm", "/upload/18920/bt.htm", "/upload/18921/bp.htm", "/upload/18913/category-v-permits.html"):
        time.sleep(1.2); b = R.get("https://rta.government.bg" + u, 170); t = lisible(b); L = rangees(t)
        print("[bg] rta", u, len(b), len(L), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", t))), [r for r in L[:3] if not re.search(r"\d{6}", " ".join(r))], [[masque(c) for c in r] for r in L[5:8]], flush=True)
    d = {"Pod": "2", "GroupType": "11", "Podphp": "2", "GroupTypephp": "11", "filter": "Покажи строителите"}
    with urllib.request.urlopen(urllib.request.Request("https://register.ksb.bg/listFirms.php", data=urllib.parse.urlencode(d).encode(), headers=R.UA), timeout=90) as z:
        t = lisible(z.read())
    L = rangees(t); print("[bg] ksb", [[masque(c) for c in r] for r in L[-6:-2]], [r[:6] for r in L if not re.search(r"\d{9}", " ".join(r))][-3:], flush=True)
    m = re.search(r'pub_view\.php\?id_members=(\d+)', t)
    if m:
        time.sleep(1.2); v = lisible(R.get("https://register.ksb.bg/" + m.group(0))); print("[bg] ksb fiche", [[masque(c) if i or not c.endswith(":") else c for i, c in enumerate(r)] for r in rangees(v)][:25], flush=True)
    print("[bg] ksb groupes", re.findall(r'new Array\("(\d+)"', t), re.findall(r'<option value="(\d+)"', t))
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://newregister.bcci.bg"
    ouvre = lambda u, d=None, h={}: (time.sleep(1.2), op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers={**R.UA, **h}), timeout=170).read().decode("utf-8", "replace"))[1]
    t = ouvre(B + "/edipub/"); f = t[t.index("<form"):t.index("</form>")]
    ch = {k: "" for k in re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', f)}; ch.update({"RegistrationAreaId": "VID", "BusinessAddressAreaId": "-1", "CountryForeignParticipationId": "-1", "__RequestVerificationToken": re.search(r'__RequestVerificationToken"[^>]*value="([^"]+)"', f).group(1)})
    try:
        x = ouvre(B + "/edipub/CompanyReports/Generate", ch)
        print("[bg] bcci résultat", len(x), len(re.findall("<tr", x)), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", x))), rangees(x)[:1], flush=True)
        print("[bg] bcci texte", masque(re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<[^>]+>", " ", x, flags=re.S)))[:50], "| scripts", re.sub(r"\s+", " ", " ".join(re.findall(r"<script[^>]*>(.*?)</script>", x, re.S)))[:900], flush=True)
        i = x.find('id="report"'); print("[bg] bcci report", re.sub(r"\s+", " ", re.sub(r"\d{6,}", "N", x[i:i + 500])))
        time.sleep(1.2); j = ouvre(B + "/edipub/bundles/custom?v=SGZyJaBvl-3oT2mPykyjvUNwNQ6f2LMx2m3_kM0i-lA1"); print("[bg] bcci js", [j[max(0, m.start() - 250):m.start() + 350] for m in re.finditer("Generate|formSearchReport", j)][:3])
    except Exception as e:
        print("[bg] bcci", type(e).__name__, str(e)[:300], flush=True)
    for u in ("https://www.bda.bg/", "https://crc.bg/", "https://www.az.government.bg/", "https://www.nhif.bg/", "https://www.dker.bg/", "https://customs.bg/", "https://www.moew.government.bg/", "https://www.bnb.bg/", "https://iara.government.bg/", "https://www.mi.government.bg/", "https://www.me.government.bg/", "https://www.tourism.government.bg/", "https://www.aop.bg/", "https://www.noi.bg/", "https://nkr.government.bg/"):
        t = essai(R, u, 60); liens(t, r"регистър|регистри|публични рег|\.xlsx?|\.csv")


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

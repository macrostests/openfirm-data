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


def sonde(R):
    import urllib.request, http.cookiejar
    from collections import Counter
    U = "https://2020.eufunds.bg/api/v1.0/opendata"; C = {c["id"]: c for c in json.loads(R.get(U + "/criteria", 60))["programmes"]}
    print("[bg] umis programmes", [(c["id"], c["name"][:45], c["programmePeriodId"]) for c in C.values()][13:], flush=True)
    with urllib.request.urlopen(urllib.request.Request(U + "?ProgrammeId=8010559", headers=R.UA), timeout=300) as z:
        t = z.read(3000).decode("utf-8", "replace"); print("[bg] umis réponse", z.status, z.geturl()[:150], z.headers.get("Content-Type"), len(t), re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S))[:700], flush=True)
    for d in ({"Pod": "2", "GroupType": "11", "Podphp": "2", "GroupTypephp": "11", "filter": "Покажи строителите"}, {"Pod": "2", "GroupType": "13", "Podphp": "Бургас", "GroupTypephp": "13", "filter": "Покажи строителите"}):
        time.sleep(1.2); r = urllib.request.Request("https://register.ksb.bg/listFirms.php", data=urllib.parse.urlencode(d).encode(), headers=R.UA)
        with urllib.request.urlopen(r, timeout=90) as z:
            t = z.read().decode("utf-8", "replace")
        print("[bg] ksb POST", len(t), len(re.findall("<tr", t)), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", t))), Counter(re.sub(r"\d+", "N", h)[:60] for h in re.findall(r'(?:href|onclick)="([^"]+)"', t)).most_common(8), flush=True)
    j = R.get("https://register.ksb.bg/listFirms.php").decode("utf-8", "replace"); i = j.find("function changePage"); print("[bg] ksb changePage", re.sub(r"\s+", " ", j[i:i + 900]))
    for k in (670, 672):
        t = essai(R, f"https://rta.government.bg/bg/{k}", 0); print("[bg] rta", [(h[:120], re.sub(r"<[^>]+>|\s+", " ", x).strip()[:90]) for h, x in re.findall(r'<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t[t.find("<h1"):] if "<h1" in t else t[-20000:], re.S)][:30], flush=True)
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://newregister.bcci.bg"
    ouvre = lambda u, d=None, h={}: (time.sleep(1.2), op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers={**R.UA, **h}), timeout=170).read().decode("utf-8", "replace"))[1]
    t = ouvre(B + "/edipub/"); f = t[t.index("<form"):t.index("</form>")]
    ch = {k: "" for k in re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', f)}; ch["__RequestVerificationToken"] = re.search(r'__RequestVerificationToken"[^>]*value="([^"]+)"', f).group(1)
    o = {}
    for n, x in re.findall(r'<select[^>]*name="([^"]+)"[^>]*>(.*?)</select>', f, re.S):
        o[n] = [(v, html.unescape(y).strip()) for v, y in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', x, re.S)]; print("[bg] bcci", n, o[n][:32])
    print("[bg] bcci formulaire", re.findall(r"<(?:form|input|button)[^>]*>", f)[:20])
    for reg in [v for v, x in o.get("RegistrationAreaId", []) if "Видин" in x][:1]:
        try:
            x = ouvre(B + "/edipub/CompanyReports/Generate", {**ch, "RegistrationAreaId": reg}); i = max(0, x.find("</form>"))
            print("[bg] bcci résultat", len(x), len(re.findall("<tr", x)), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", x))), [html.unescape(re.sub(r"<[^>]+>|\s+", " ", h)).strip()[:50] for h in re.findall(r"<th[^>]*>(.*?)</th>", x, re.S)][:20], Counter(re.sub(r"\d+", "N", h)[:110] for h in re.findall(r'(?:href|action)="([^"]+)"', x[i:])).most_common(20), flush=True)
            print("[bg] bcci attributs", Counter(re.findall(r'(?:class|id)="([^"]+)"', x[i:])).most_common(30), re.findall(r"(?:Общо|Намерени|общо|страниц|резултат)[^<]{0,60}", x)[:6], flush=True)
        except Exception as e:
            print("[bg] bcci", type(e).__name__, str(e)[:300], flush=True)


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

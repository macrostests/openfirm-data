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
    t = essai(R, "https://register.ksb.bg/listFirms.php", 0); j = re.sub(r"\s+", " ", " ".join(re.findall(r"<script[^>]*>(.*?)</script>", t, re.S)))
    print("[bg] ksb js", j[j.find("function"):][:3000], flush=True)
    for d in ({"Pod": "2", "GroupType": "10", "Podphp": "2", "GroupTypephp": "10", "filter": "Покажи строителите"},):
        time.sleep(1.2); r = urllib.request.Request("https://register.ksb.bg/listFirms.php", data=urllib.parse.urlencode(d).encode(), headers=R.UA)
        with urllib.request.urlopen(r, timeout=90) as z:
            t = z.read().decode("utf-8", "replace")
        print("[bg] ksb POST", len(t), len(re.findall("<tr", t)), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", t))), flush=True)
    t = essai(R, "https://rta.government.bg/bg/669", 0); i = t.find("<h1"); print("[bg] rta", re.sub(r"<[^>]+>|\s+", " ", t[i:i + 9000])[:2500]); print(set(re.findall(r'href="([^"]+)"', t[i:]))) 
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); B = "https://newregister.bcci.bg"
    ouvre = lambda u, d=None, h={}: (time.sleep(1.2), op.open(urllib.request.Request(u, data=urllib.parse.urlencode(d).encode() if d else None, headers={**R.UA, **h}), timeout=120).read().decode("utf-8", "replace"))[1]
    try:
        t = ouvre(B + "/edipub/"); f = t[t.index("<form"):t.index("</form>")]
        o = re.findall(r'<option[^>]*value="(\d*)"[^>]*>(.*?)</option>', f); print("[bg] bcci options", [(v, html.unescape(x)) for v, x in o][:34], len(o))
        ch = {k: "" for k in re.findall(r'name="([^"]+)"', f)}; ch["__RequestVerificationToken"] = re.search(r'__RequestVerificationToken"[^>]*value="([^"]+)"', f).group(1)
        for reg in [v for v, x in o if "Видин" in html.unescape(x)][:1]:
            x = ouvre(B + "/edipub/CompanyReports/Generate", {**ch, "RegistrationAreaId": reg}); i = x.find("</form>")
            print("[bg] bcci résultat", len(x), len(re.findall("<tr", x)), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", x))), [html.unescape(re.sub(r"<[^>]+>|\s+", " ", h)).strip()[:50] for h in re.findall(r"<th[^>]*>(.*?)</th>", x, re.S)][:20], Counter(re.sub(r"\d+", "N", h)[:110] for h in re.findall(r'(?:href|action)="([^"]+)"', x[i:])).most_common(20), flush=True)
            print("[bg] bcci attributs", Counter(re.findall(r'(?:class|id)="([^"]+)"', x[i:])).most_common(30), re.findall(r"(?:Общо|Намерени|общо|страниц)[^<]{0,60}", x)[:6], flush=True)
        a = ouvre(B + "/edipub/Home/About"); print("[bg] bcci à propos", re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<[^>]+>", " ", a, flags=re.S))[:2500])
    except Exception as e:
        print("[bg] bcci", type(e).__name__, str(e)[:300], flush=True)
    U = "https://2020.eufunds.bg/api/v1.0/opendata"; tous = {}
    for pr in json.loads(R.get(U + "/criteria", 60))["programmes"]:
        try:
            time.sleep(2); o = json.loads(R.get(f"{U}?ProgrammeId={pr['id']}", 600))
        except Exception as e:
            print("[bg] umis", pr["id"], type(e).__name__, str(e)[:100], flush=True); continue
        E = o.get("entities") or []
        for e in E:
            tous[str(e.get("entityUin"))] = e
        print("[bg] umis", pr["id"], o.get("totalProjects"), len(E), len(tous), flush=True)
    E = list(tous.values()); print("[bg] umis champs", Counter(k for e in E for k, v in e.items() if v not in (None, "", [])).most_common(30))
    for k in {k for e in E[:500] for k in e} - {"entityUin", "entityName", "entityId"}:
        v = Counter(str(e.get(k)) for e in E)
        if len(v) < 60:
            print("[bg]    ", k, v.most_common(60))
    print("[bg] uin", Counter(re.sub(r"\d", "9", re.sub(r"[^\W\d]", "x", u))[:20] for u in tous).most_common(12))


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

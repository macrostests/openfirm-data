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
    import urllib.request
    from collections import Counter
    U = "https://2020.eufunds.bg/api/v1.0/opendata"
    c = json.loads(R.get(U + "/criteria", 60)); print("[bg] criteres", {k: len(v) if isinstance(v, list) else v for k, v in c.items()}, {k: v[:4] for k, v in c.items() if isinstance(v, list)}, flush=True)
    for q in ("?ProgrammeId=8010402", "?ProgrammeId=5"):
        try:
            time.sleep(1.2); b = R.get(U + q, 300); t = b.decode("utf-8", "replace"); print("[bg] opendata", q, len(b), t[:1] , flush=True)
            if t[:1] in "[{":
                print(list(cles(json.loads(t)).items())[:80])
            else:
                print("[bg] balises", Counter(re.findall(r"<([\w:]+)", t)).most_common(70), flush=True)
                x = [re.sub(r"\d", "9", v) for v in re.findall(r"<(?:\w+:)?(?:Uin|UIN|Eik|Bulstat|\w*Uin\w*)>([^<]*)<", t)]; print("[bg] formes", Counter(re.sub(r"[^\W\d]", "x", v) for v in x).most_common(8))
        except Exception as e:
            print("[bg] opendata", q, type(e).__name__, str(e)[:200], flush=True)
    t = essai(R, "https://register.ksb.bg/listFirms.php", 0)
    i = t.find("changePage"); print("[bg] ksb js", re.sub(r"\s+", " ", " ".join(re.findall(r"<script[^>]*>(.*?)</script>", t, re.S)))[:1500])
    for d in ({"Pod": "2", "GroupType": "1", "Podphp": "2", "GroupTypephp": "1", "filter": "Покажи строителите"}, {"Pod": "2", "Podphp": "2", "filter": "Покажи строителите"}):
        time.sleep(1.2); r = urllib.request.Request("https://register.ksb.bg/listFirms.php", data=urllib.parse.urlencode(d).encode(), headers=R.UA)
        with urllib.request.urlopen(r, timeout=90) as z:
            t = z.read().decode("utf-8", "replace")
        print("[bg] ksb POST", len(t), len(re.findall("<tr", t)), len(set(re.findall(r"(?<!\d)\d{9}(?!\d)", t))), [re.sub(r"\d", "9", h)[:80] for h in re.findall(r'href="([^"]+)"', t)][:8], [html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip()[:40] for x in re.findall(r"<t[hd][^>]*>(.*?)</t[hd]>", t, re.S)][:12], flush=True)
    t = essai(R, "https://rta.government.bg/bg/669", 0); liens(t, r"/upload|регист|services|xls|csv")
    t = essai(R, "https://rta.government.bg/services/check-inspection/licence/index.html", 300)
    t = essai(R, "https://newregister.bcci.bg/edipub/", 600); print("[bg] bcci", re.findall(r"<form[^>]*>", t), re.findall(r'<(?:select|input)[^>]*name="([^"]*)"', t)[:20], re.findall(r'(?:href|src)="([^"]+)"', t)[:30])
    n = 0
    for m in ("01", "02"):
        for j in range(1, 8):
            t = R.get(f"https://storage.eop.bg/open-data-2020-{m}-{j:02d}/?list-type=2", 60).decode() if n < 99 else ""; time.sleep(1.1); n += len(re.findall("<Key>", t))
    print("[bg] eop début 2020", n)


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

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
    for u in ("https://nra.bg/robots.txt",):
        try:
            print("[bg] robots nra", R.get(u, 30).decode("utf-8", "replace")[:1200], flush=True)
        except Exception as e:
            print("[bg] robots nra", type(e).__name__, str(e)[:200], flush=True)
    essai(R, "https://storage.eop.bg/open-data-2024-01-02/?list-type=2", 1500)
    t = essai(R, "https://storage.eop.bg/open-data-2026-06-03/?list-type=2", 100)
    for k in re.findall(r"<Key>(.*?)</Key>", t)[:12]:
        try:
            time.sleep(1.2); o = json.loads(R.get("https://storage.eop.bg/open-data-2026-06-03/" + urllib.parse.quote(html.unescape(k)), 90)); print("[bg] eop", k, len(o), list(cles(o).items())[:90], flush=True)
        except Exception as e:
            print("[bg] eop", k, type(e).__name__, str(e)[:150], flush=True)
    t = essai(R, "https://2020.eufunds.bg/bg/0/0/OpenData", 1500); liens(t, r"open|xml|xls|csv|swagger|export")
    t = essai(R, "https://2020.eufunds.bg/swagger", 300); print("[bg]", re.findall(r"[^\s\"']*swagger[^\s\"']*", t)[:12])
    for u in ("https://2020.eufunds.bg/swagger/docs/v1", "https://2020.eufunds.bg/swagger/v1/swagger.json"):
        t = essai(R, u, 50)
        try:
            j = json.loads(t)
            for c, v in j["paths"].items():
                print("[bg]    ", c, [(m, (x.get("summary") or "")[:90], [q.get("name") for q in x.get("parameters", [])]) for m, x in v.items()], flush=True)
        except Exception as e:
            print("[bg] swagger", str(e)[:80])
    t = essai(R, "https://nkr.government.bg/concessions/export?format=csv", 300)
    t = essai(R, "https://companybook.bg/", 1200); liens(t, r"term|услов|api|лиценз|данни|open")
    essai(R, "https://api.companybook.bg/", 600)
    t = essai(R, "https://register.ksb.bg/", 100); print("[bg] ksb", re.findall(r'(?:src|href)="([^"]+)"', t)[:12])
    t = essai(R, "https://sigma.midt.bg/", 1200); liens(t, r"compan|api|изтег|данни|метод|csv|фирм|лиценз")


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

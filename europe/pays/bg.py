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
    t = essai(R, "https://2020.eufunds.bg/Content/docs/openData.xsd", 0); print("[bg] xsd", re.findall(r'name="(\w+)" type="xs:(\w+)', t)[:90], flush=True)
    t = essai(R, "https://2020.eufunds.bg/bg/0/0/OpenData", 0)
    print("[bg] form", re.findall(r"<form[^>]*>", t), re.findall(r'<(?:select|input|button)[^>]*name="([^"]*)"', t), [(v, html.unescape(x)[:60]) for v, x in re.findall(r'<option[^>]*value="([^"]*)"[^>]*>(.*?)</option>', t, re.S)][:60], flush=True)
    t = essai(R, "https://2020.eufunds.bg/api/v1.0/opendata/criteria", 0); print("[bg] criteres", t[:1500], flush=True)
    t = essai(R, "https://2020.eufunds.bg/en/0/0/Beneficiary", 0)
    print("[bg] benef", re.findall(r"<form[^>]*>", t), re.findall(r'<(?:select|input|button)[^>]*name="([^"]*)"', t), re.findall(r'href="([^"]*(?:Excel|xls|Export|page|Beneficiary)[^"]*)"', t, re.I)[:20], re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)[:20], flush=True)
    t = essai(R, "https://2020.eufunds.bg/bg/0/0/Beneficiary?showRes=True&page=2", 0)
    print("[bg] benef2", len(re.findall("<tr", t)), re.findall(r'href="([^"]*(?:Excel|xls|Export|page)[^"]*)"', t, re.I)[:20], [html.unescape(re.sub(r"<[^>]+>|\s+", " ", x)).strip() for x in re.findall(r"<th[^>]*>(.*?)</th>", t, re.S)][:20], flush=True)
    t = essai(R, "https://register.ksb.bg/listFirms.php", 300)
    print("[bg] ksb", len(re.findall("<tr", t)), re.findall(r"<form[^>]*>", t), re.findall(r'<(?:select|input|button)[^>]*>', t)[:20], re.findall(r'href="([^"]+)"', t)[:15], re.findall(r'<option[^>]*>', t)[:20])
    t = essai(R, "https://register.ksb.bg/zalicheni.php", 200); print("[bg] ksb", len(re.findall("<tr", t)), re.findall(r'href="([^"]+)"', t)[:15])
    t = essai(R, "https://rta.government.bg/", 0); liens(t, r"лиценз|регист|списъ|превозв")
    t = essai(R, "https://www.bcci.bg/tradereg-general-bg1.html", 700); liens(t, r"търс|регист|член|фирм")
    t = essai(R, "https://www.nsi.bg/statistical-data/403", 600); liens(t, r"бизнес|xls|csv")
    from collections import Counter
    n = Counter(); eik = set()
    for j in ("2020-06-15", "2022-03-15", "2024-10-15", "2026-06-03"):
        t = R.get(f"https://storage.eop.bg/open-data-{j}/?list-type=2", 60).decode(); time.sleep(1.1)
        for k in re.findall(r"<Key>(.*?)</Key>", t):
            k = html.unescape(k)
            o = json.loads(R.get(f"https://storage.eop.bg/open-data-{j}/" + urllib.parse.quote(k), 90)); time.sleep(1.1)
            L = o if isinstance(o, list) else [q for r in o.get("releases", []) for q in r.get("parties", [])]
            print("[bg] eop", j, k[30:75], len(L), Counter(c for d in L for c in d if re.search("supplier|identif|awarded|address|roles", c)).most_common(20), o.get("license") if isinstance(o, dict) else "", flush=True)
            for d in L:
                x = str(d.get("supplierRegisterNumber") or ""); n["chiffres %d" % len(x) if x.isdigit() else "vide" if not x else "autre %s" % re.sub(r"\w", "x", x)[:14]] += "supplierRegisterNumber" in d
    print("[bg] formes des numéros", n.most_common(20))


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

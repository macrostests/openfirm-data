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
    vus = {}
    for q in ("user=borisraduloff", "search=bulgarian+companies", "search=bulgaria+company", "search=companybook"):
        t = essai(R, "https://www.kaggle.com/api/v1/datasets/list?" + q, 0)
        try:
            for d in json.loads(t):
                if q.startswith("user") or re.search("compan|regist|firm|business", str(d.get("ref")) + str(d.get("title")), re.I):
                    vus[d["ref"]] = d; print("[bg] kaggle", {k: str(d.get(k))[:200] for k in ("ref", "title", "subtitle", "totalBytes", "licenseName", "lastUpdated", "downloadCount")}, flush=True)
        except Exception as e:
            print("[bg] kaggle", str(e)[:100])
    for r in [r for r in vus if r.startswith("borisraduloff/")]:
        t = essai(R, "https://www.kaggle.com/api/v1/datasets/view/" + r, 0)
        try:
            d = json.loads(t); print("[bg] vue", r, d.get("licenseName"), d.get("licenses"), d.get("description", "")[:4000], flush=True)
        except Exception as e:
            print("[bg] vue", str(e)[:100])
        t = essai(R, "https://www.kaggle.com/api/v1/datasets/list/" + r, 0)
        try:
            for f in json.loads(t)["datasetFiles"]:
                print("[bg] fichier", f.get("name"), f.get("totalBytes"), f.get("creationDate"), [(c.get("name"), c.get("type")) for c in f.get("columns") or []], flush=True)
        except Exception as e:
            print("[bg] fichiers", str(e)[:100])
    t = essai(R, "https://companybook.bg/terms", 0); x = re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t, flags=re.S))
    for i in range(0, min(len(x), 16000), 800):
        print("[bg] cgu", x[i:i + 800], flush=True)


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

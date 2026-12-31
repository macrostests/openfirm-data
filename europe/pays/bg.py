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
    vus = set()
    for q in ("user=borisraduloff&page=1", "search=borisraduloff", "search=bulgarian+trade+register", "search=bulgarian+commercial+register", "search=bulgaria+financial+statements", "search=bulgarian+business", "search=bulgarian+registry", "search=eik+bulgaria", "search=bulgaria+registry", "search=%D1%84%D0%B8%D1%80%D0%BC%D0%B8"):
        try:
            time.sleep(1.2)
            for d in json.loads(R.get("https://www.kaggle.com/api/v1/datasets/list?" + q, 60)):
                if d["ref"] not in vus and re.search("bulgar|companybook|raduloff|\\.bg", str(d), re.I):
                    vus.add(d["ref"]); print("[bg] kaggle", q, d["ref"], d.get("totalBytes"), d.get("licenseName"), str(d.get("lastUpdated"))[:10], flush=True)
        except Exception as e:
            print("[bg] kaggle", q, str(e)[:100])
    t = essai(R, "https://companybook.bg/", 0)
    print("[bg]", set(re.findall(r'https?://[^"\s<>]*(?:kaggle|huggingface|github)[^"\s<>]*', t)), flush=True)
    v = {}
    for q in ("bulgaria", "bulgarian", "българия"):
        time.sleep(1.2); v.update({d["id"]: 1 for d in json.loads(R.get("https://huggingface.co/api/datasets?limit=1000&search=" + urllib.parse.quote(q), 60))})
    print("[bg] HF", len(v), [x for x in v if re.search("compan|firm|regist|busin|gov|procure|open|tender|eop|legal", x, re.I)][:60], flush=True)
    for u in ("https://2020.eufunds.bg/swagger/opendata-v1/swagger.json", "https://2020.eufunds.bg/swagger/exports-v1/swagger.json"):
        t = essai(R, u, 0)
        try:
            j = json.loads(t); print("[bg]", j.get("info"), j.get("servers"))
            for c, x in j["paths"].items():
                print("[bg]    ", c, [(m, (y.get("summary") or "")[:90], [z.get("name") for z in y.get("parameters", [])]) for m, y in x.items()], flush=True)
        except Exception as e:
            print("[bg] swagger", str(e)[:80])
    for u in ("https://minimis.minfin.bg/", "https://stateaid.minfin.bg/", "https://ntr.tourism.government.bg/", "https://rta.government.bg/", "https://register.ksb.bg/index-top.php", "https://register.ksb.bg/index-bottom.php", "https://www.cpdp.bg/", "https://212.122.187.196:84/", "https://www.fsc.bg/", "https://bulstat.registryagency.bg/", "https://eservices.bfsa.egov.bg/", "https://www.nap.bg/", "https://portal.nra.bg/", "https://iaaa.government.bg/", "https://www.nsi.bg/", "https://www.bcci.bg/", "https://opendata.government.bg/", "https://opendata.sofia.bg/", "https://egov.government.bg/", "https://www.mtitc.government.bg/", "https://www.bta.bg/"):
        t = essai(R, u, 160); liens(t, r"регистър|register|открит|отворен|opendata|\.xlsx?|\.csv|\.xml")


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

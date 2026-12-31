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


def sonde(R):
    t = essai(R, NAP, 1500); liens(t, r"csv|zip|xml|txt|ДДС|DDS|download|/dms/|wcm/connect")
    t = essai(R, "https://nra.bg/wps/portal/nra/registers-i-spisuci", 300); liens(t, r"registers|spis|списъ|регист")
    for u in ("https://storage.eop.bg/", "https://app.eop.bg/today", "https://2020.eufunds.bg/en/0/0/Beneficiary", "https://register.ksb.bg/", "https://www.dfz.bg/"):
        liens(essai(R, u, 200), r"csv|xls|export|open|отворен|benef|регист")
    for q in ("bulgaria", "bulgarian company", "търговски регистър", "sigma eop", "data.egov.bg"):
        try:
            print("[bg] HF", q, [(d["id"], d.get("downloads")) for d in json.loads(R.get("https://huggingface.co/api/datasets?limit=60&search=" + urllib.parse.quote(q), 60))], flush=True)
        except Exception as e:
            print("[bg] HF", q, str(e)[:100], flush=True)
        time.sleep(1.2)
    for r in ("StanislavBG/sigma", "konstantinndimitrov/Bulgaria_OSINT", "danni-bg/danni-bg", "micikulev/Network-analysis-of-corporate-interconnections", "SeventhSG/dokoga"):
        d = "/tmp/dep/" + r.replace("/", "_")
        c = subprocess.run(["git", "clone", "-q", "--depth", "1", "https://github.com/" + r, d], capture_output=True, text=True, env={**os.environ, "GIT_TERMINAL_PROMPT": "0"})
        if c.returncode:
            print("[bg] dépôt", r, c.stderr[:150]); continue
        s = {}
        for a, _, ff in os.walk(d):
            if "/.git" in a or "node_modules" in a:
                continue
            for f in ff:
                try:
                    for u in re.findall(r"https?://[^\s\"'`<>)\\]+", open(os.path.join(a, f), encoding="utf-8", errors="ignore").read(3_000_000)):
                        if re.search(r"\.bg|zenodo|huggingface|releases|r2\.dev|kaggle", u):
                            k = re.sub(r"\d{6,}", "N", u)[:130]; s[k] = s.get(k, 0) + 1
                except OSError:
                    pass
        gros = sorted(((os.path.getsize(os.path.join(a, f)), f[:60]) for a, _, ff in os.walk(d) if "/.git" not in a for f in ff if os.path.isfile(os.path.join(a, f))), reverse=True)[:6]
        print("[bg] dépôt", r, gros, flush=True)
        for k, v in sorted(s.items(), key=lambda z: -z[1])[:45]:
            print("[bg]    ", v, k, flush=True)


def recolte(R):
    raise RuntimeError("bg : pas encore de source lue")

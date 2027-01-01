"""Honduras : essais de sources officielles (fisc, achats publics, licences, portail de transparence)."""
import html as H, io, json, re, subprocess, urllib.parse

PU = "https://portalunico.iaip.gob.hn/ver_archivo/"
DOCS = """MTQ0MDM3MA== MzM3MTIx MTk2MzIxNQ== MTg5MjU1OA== MTc0OTAyNA== MTQwNTQyMg== ODIzMjI= MjI4NDMxMQ== MjA5MTI2Ng== MjA5MzI3OQ== MjI3MjAzMA== MTk1OTQ4OA== MTk3NjkxMA== MjM3MjQ4OA== MjA1NzAy NjMzMDE= NjM0MzM= MTAwMDQxOA== MzcyOTY0 MjAzOTQ2 MjIyNjU5NA==
MTQ2Mjc0OA== MTUzNDM1NA== OTk2MzQz NjY5MDY2 MTQ2MTY4NA== MjAxNjc4OA== MTYwMjA1Mg== OTk1NzM0 Njk2MDU3 MTg1ODg2MA== MTQ4NzkwMQ== NzUxMzc= MjMxNzA0NA== MzA2Nzg1 ODI5NjIz""".split()
SITES = ["https://oncae.gob.hn/", "https://honducompras.gob.hn/", "https://h1.honducompras.gob.hn/", "https://sicc.honducompras.gob.hn/", "https://www.sar.gob.hn/", "https://www.conatel.gob.hn/", "https://conatel.gob.hn/", "https://arsa.gob.hn/", "https://www.arsa.gob.hn/", "https://www.ip.gob.hn/", "https://www.ccichonduras.org/", "https://ccichonduras.org/", "https://miempresaenlinea.org/", "https://www.miempresaenlinea.org/", "https://tegucigalpa.eregulations.org/", "https://datos.gob.hn/", "https://datosabiertos.gob.hn/", "https://www.cnbs.gob.hn/", "https://sde.gob.hn/", "https://www.iht.hn/", "https://www.transporte.gob.hn/", "https://www.aduanas.gob.hn/", "https://www.sefin.gob.hn/", "https://www.ihss.hn/", "https://consucoop.hn/", "https://www.consucoop.hn/", "https://senasa.gob.hn/", "https://www.ccit.hn/", "https://www.ccit.hn/registromercantil", "https://www.gaceta.hn/", "https://portalunico.iaip.gob.hn/", "https://portalunico.iaip.gob.hn/datosabierto/", "https://www.sit.gob.hn/", "https://iht.gob.hn/", "https://www.iht.gob.hn/"]


def sonde(R):
    P = R.Poli()
    try:
        R.r2().download_file("openfirm-site", "_state/europe/hn/entreprises.parquet", "/tmp/a.parquet"); d = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", len(d), d["source"].value_counts().to_dict(), d["individuelle"].value_counts(dropna=False).to_dict(), d.notna().mean().round(2).to_dict())
        print(d["numero_registre"].dropna().map(R.masque).value_counts().head(12).to_dict(), R.r2_json("hn/stats.json"))
    except Exception as e:
        print("BASE", type(e).__name__, str(e)[:200])
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for u in [PU + x for x in DOCS] + ["https://www.conatel.gob.hn/wp-content/uploads/2026/02/Operadores-con-TH-por-vencer-marzo-abril-y-mayo-2026.pdf"]:
        try:
            c, e, b = P.lire(u, timeout=60)
        except Exception as x:
            print("DOC", u[-20:], type(x).__name__, str(x)[:100]); continue
        t = ""; pg = ""
        if b[:4] == b"%PDF":
            open("/tmp/d.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/d.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); pg = t.count("\f")
        print("DOC", u[-20:], c, e.get("Content-Type"), len(b), b[:4], "pages", pg, "car", len(t), "SA", len(re.findall(r"(?i)\bS\. ?A\.|S\. ?DE ?R", t)), "|", re.sub(r"\s+", " ", t)[:260])
    for u in SITES:
        try:
            c, e, b = P.lire(u, timeout=45)
        except Exception as x:
            print("SITE", u, type(x).__name__, str(x)[:110]); continue
        t = b.decode("utf-8", "replace"); L = {}
        for a, k in re.findall(r'(?is)<a [^>]*href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', t):
            k = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", k))).strip()[:50]
            if re.search(r"(?i)regist|list|provee|empres|operador|contribuy|consult|datos|licenci|estable|cat[aá]logo|export|cooperat|patron|aduaner|publicac|edict|directorio|xls|csv|imprent|exoner", a + k):
                L.setdefault(urllib.parse.urljoin(u, a), k)
        ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        print("SITE", u, c, len(b), (ti.group(1).strip()[:80] if ti else None), len(L), " ; ".join(f"{k}={a}" for a, k in list(L.items())[:28])[:2600])

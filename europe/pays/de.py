"""Allemagne : recherche d'une source libre plus récente que la copie du Handelsregister de fin 2018."""
import json
import re
import urllib.parse


def txt(b):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace")))


def sonde(R):
    P = R.Poli()

    def lire(u, **k):
        try:
            c, e, b = P.lire(u, **k); print(c, len(b), e.get("Content-Type"), e.get("Content-Length"), u[:130], flush=True); return b
        except Exception as x:
            print("raté", u[:130], type(x).__name__, str(x)[:150], flush=True); return b""
    b = lire("https://www.marktstammdatenregister.de/MaStR/Datendownload"); t = b.decode("utf-8", "replace")
    print(txt(b)[:2500]); print(re.findall(r'(?:href|src|action)="([^"]*(?:zip|ownload)[^"]*)"', t)[:15])
    for u in re.findall(r'href="([^"]*\.zip[^"]*)"', t)[:1]:
        u = urllib.parse.urljoin("https://www.marktstammdatenregister.de/MaStR/Datendownload", u.replace("&amp;", "&"))
        x = lire(u, maxi=2000, timeout=200); print(x[:4])
    for u in ("https://www.verpackungsregister.org/verpackungsregister-lucid/oeffentliche-register/auf-einen-blick-oeffentliche-register", "https://offeneregister.de/daten/"):
        b = lire(u); print(txt(b)[:3500]); print([x for x in re.findall(r'href="([^"]+)"', b.decode("utf-8", "replace")) if re.search(r"register|daten|\.(gz|bz2|db|zip|csv)", x)][:40])
    for q in ('"Handelsregister"', "German companies register", "Handelsregisterbekanntmachungen", "Unternehmensregister Deutschland", "German firm panel names"):
        b = lire("https://zenodo.org/api/records?size=15&type=dataset&q=" + urllib.parse.quote(q))
        try:
            for h in json.loads(b)["hits"]["hits"]:
                m = h["metadata"]; print("  Z", h["id"], m.get("publication_date"), (m.get("license") or {}).get("id"), sum(f["size"] for f in h.get("files", [])) // 10**6, "Mo", m["title"][:110])
        except Exception as x:
            print("  ", type(x).__name__)
    vus = set()
    for q in ("handelsregister", "german-compan", "germany compan", "german firms", "bundesanzeiger", "gmbh", "impressum", "insolven", "unternehmen"):
        b = lire("https://huggingface.co/api/datasets?limit=40&search=" + urllib.parse.quote(q))
        try:
            for d in json.loads(b):
                if d["id"] not in vus:
                    vus.add(d["id"]); print("  HF", d["id"], [g for g in d.get("tags", []) if g.startswith(("license", "size"))], d.get("lastModified", "")[:10])
        except Exception as x:
            print("  ", type(x).__name__)
    R.r2().download_file("openfirm-site", "_state/europe/de/entreprises.parquet", "/tmp/de.parquet"); d = R.pd.read_parquet("/tmp/de.parquet")
    print(len(d), list(d.columns), d["statut"].value_counts().to_dict(), d["source"].value_counts().to_dict()); print(d["numero"].sample(4, random_state=1).tolist(), d["numero_registre"].nunique())

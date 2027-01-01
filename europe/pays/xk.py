"""Kosovo : essais de sources ouvertes."""
import json, re, urllib.parse


def txt(b):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", b.decode("utf8", "replace")); return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def sonde(R):
    P = R.Poli()

    def lit(u, n=700, liens=None, **k):
        try:
            c, e, b = P.lire(u, **k)
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:160]); return None
        print("##", u, c, e.get("Content-Type"), len(b))
        if n:
            print("   ", txt(b)[:n])
        if liens:
            print("   liens", sorted({h for h in re.findall(r"(?:href|src)=[\"']([^\"']+)", b.decode("utf8", "replace")) if re.search(liens, h, re.I)})[:70])
        return b if c == 200 else None
    try:
        R.r2().download_file("openfirm-site", "_state/europe/xk/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", len(a), a["source"].value_counts().to_dict(), a["licence"].value_counts().to_dict(), a["numero"].map(lambda v: R.masque(v)).value_counts().head(5).to_dict())
    except Exception as x:
        print("BASE", type(x).__name__, str(x)[:100])
    b = lit("https://biznesetehapura.com/", 1500, ".")
    if b:
        for s in re.findall(r"src=[\"']([^\"']+\.js[^\"']*)", b.decode("utf8", "replace"))[:6]:
            s = urllib.parse.urljoin("https://biznesetehapura.com/", s)
            if "biznesetehapura" not in s:
                continue
            j = lit(s, 0)
            if j:
                t = j.decode("utf8", "replace")
                print("   urls", sorted(set(re.findall(r"https?://[\w./:-]+", t)))[:60])
                for m in list(re.finditer(r"(?i)licen[cs]e?|creative commons|terms of|kushtet", t))[:25]:
                    print("   >", t[max(0, m.start() - 100):m.end() + 150].replace("\n", " "))
    for u in ("https://opendata.rks-gov.net/", "https://opendata.rks-gov.net/api/3/action/package_list", "https://opendata.rks-gov.net/en/dataset"):
        lit(u, 1200, "dataset|organiz|group|api")
    lit("https://www.atk-ks.org/open-data/", 1500, r"xls|csv|zip|open|lista|debit")
    lit("https://www.atk-ks.org/", 300, r"list|debit|borx|tvsh|open|regjist")
    for q in ("kosovo", "arbk", "opendatakosovo"):
        b = lit("https://api.github.com/search/repositories?per_page=60&q=" + q + ("" if q != "kosovo" else "+business"), 0)
        if b:
            for r in json.loads(b)["items"]:
                print("   ", r["full_name"], "|", (r["description"] or "")[:110], "|", (r["license"] or {}).get("spdx_id"), r["size"], r["pushed_at"][:10])
    b = lit("https://api.github.com/orgs/opendatakosovo/repos?per_page=100", 0)
    if b:
        for r in json.loads(b):
            print("   ", r["name"], "|", (r["description"] or "")[:90], "|", (r["license"] or {}).get("spdx_id"), r["size"])
    for q in ("kosovo", "kosovo companies", "arbk"):
        b = lit("https://huggingface.co/api/datasets?limit=60&search=" + urllib.parse.quote(q), 0)
        if b:
            print("   ", [r["id"] for r in json.loads(b)])
    for q in ("kosovo business register", "kosovo enterprises", "kosovo companies NUI"):
        b = lit("https://zenodo.org/api/records?size=20&type=dataset&q=" + urllib.parse.quote(q), 0)
        if b:
            for h in json.loads(b)["hits"]["hits"]:
                print("   ", h["id"], h["metadata"]["title"][:110], (h["metadata"].get("license") or {}).get("id"))

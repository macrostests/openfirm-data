import re, html as H, io, urllib.parse


def _txt(x):
    return re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x)))).strip()


def _base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", cc, len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["id"].head(3).tolist())
    except Exception as e:
        print("BASE", cc, type(e).__name__, str(e)[:100])


def _voir(R, P, u, motif=r".", n=40, t=500):
    try:
        c, e, b = P.lire(u, timeout=60)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:150]); return b""
    s = b.decode("utf-8", "replace"); print("##", u, c, e.get("Content-Type"), len(b), "|", _txt(s)[:t] if b[:4] != b"%PDF" else "pdf")
    L = []
    for l, z in re.findall(r"(?s)<a[^>]*href=[\"']([^\"']+)[^>]*>(.*?)</a>", s):
        if re.search(motif, l + " " + _txt(z)) and (l, _txt(z)[:60]) not in L:
            L.append((l[:160], _txt(z)[:60]))
    print("   liens", len(L), L[:n]); return b


def sonde(R):
    P = R.Poli(); _base(R, "bq")
    S = "https://repository.overheid.nl/sru?operation=searchRetrieve&version=2.0&x-connection=officielepublicaties&maximumRecords={}&startRecord=1&query="
    for q in ("dt.creator=Bonaire", "dt.creator=Saba", "dt.creator=\"Sint Eustatius\"", "dt.spatial=Bonaire", "cql.textAndIndexes=\"kamer van koophandel Bonaire\"", "dt.creator=Bonaire and dt.title=vergunning", "dt.creator=Bonaire and dt.title=\"B.V.\"", "dt.title=\"BES\" and dt.title=vergunning"):
        try:
            c, e, b = P.lire(S.format(5) + urllib.parse.quote(q), timeout=90); s = b.decode("utf-8", "replace")
            print("SRU", q, c, re.findall(r"numberOfRecords>(\d+)", s), [_txt(z)[:200] for z in re.findall(r"(?s)<dcterms:title[^>]*>(.*?)</dcterms:title>", s)][:5], re.findall(r"(?s)<dcterms:type[^>]*>(.*?)</dcterms:type>", s)[:5], _txt(s)[:200] if c != 200 else "")
        except Exception as x:
            print("SRU", q, type(x).__name__, str(x)[:200])
    for u in ("https://www.dnb.nl/openbare-registers-caribisch-nederland/", "https://www.dnb.nl/openbare-registers-caribisch-nederland/openbaar-register-trustkantoren-caribisch-nederland", "https://www.afm.nl/nl-nl/sector/registers/vergunningenregisters", "https://www.afm.nl/en/sector/registers/vergunningenregisters/bes", "https://www.afm.nl/nl-nl/sector/themas/caribisch-nederland"):
        _voir(R, P, u, r"(?i)regist|carib|bes\b|csv|xls|xml", 60)
    for u in ("https://bonairechamber.com/", "https://www.sabachamber.com/", "https://www.statiachamber.com/", "https://www.bonairegov.com/", "https://bonairegov.com/vergunningen", "https://www.sabagov.nl/", "https://www.statiagovernment.com/", "https://www.belastingdienst-cn.nl/", "https://www.rijksdienstcn.com/"):
        _voir(R, P, u, r"(?i)regist|vergunn|licen|lijst|list|member|business|bedrijv|xls|csv|directory|openbar", 50, 250)

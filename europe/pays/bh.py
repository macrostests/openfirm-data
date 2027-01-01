"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, urllib.parse


def sonde(R):
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, stdout=subprocess.DEVNULL)
    try:
        R.r2().download_file("openfirm-site", "_state/europe/bh/entreprises.parquet", "/tmp/anc.parquet"); a = R.pd.read_parquet("/tmp/anc.parquet")
        print("base", len(a), a.statut.value_counts().to_dict(), a.groupby(["source", "licence"], dropna=False).size().to_dict()); print(a.head(4).to_dict("records"), a.numero_registre.notna().sum())
    except Exception as x:
        print("base", type(x).__name__, x)
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, n=0, saut=0, mode="-layout", **k):
        try:
            c, e, b = P.lire(u, **k)
            if b[:4] == b"%PDF":
                open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", mode, "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
                print("## PDF", u[:160], len(b), t.count("\f"), "pages", len(t)); print(t[saut:saut + n]); return t
            t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            if n:
                print("   ", T(t)[saut:saut + n] if "<html" in t[:3000].lower() else t[saut:saut + n])
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    for s in ("https://www.tenderboard.gov.bh", "https://etendering.tenderboard.gov.bh", "https://www.lloc.gov.bh", "https://bahrainbourse.com"):
        voir(s + "/robots.txt", 400); t = voir(s + "/") or ""
        L = [(h, T(x)[:60]) for h, x in re.findall(r'(?s)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', t)]
        print("   conditions", [q for q in L if re.search(r"(?i)terms|condition|polic|privacy|disclaim|شروط|سياسة|الخصوصية|إخلاء", q[0] + q[1])][:12], "liens", [q for q in L if re.search(r"(?i)open|award|dash|supplier|vendor|list|issuer", q[0] + q[1])][:25])
        print("   droits", [T(t)[max(0, m.start() - 150):m.start() + 200] for m in re.finditer(r"(?i)copyright|©|rights reserved|الحقوق", T(t))][:3])
    t = voir("https://www.tenderboard.gov.bh/Tenders/OpenedBids/", 1800, 1000)
    t = voir("https://etendering.tenderboard.gov.bh/Tenders/publicDash", 3500) or ""
    print(re.findall(r"""(?:url|href|action|location)\s*[:=]\s*["']([^"']{4,160})["']""", t)[:80])
    t = voir("https://www.tenderboard.gov.bh/Tenders/AwardedTenders/") or ""; L = list(dict.fromkeys(re.findall(r'href="([^"]*Awarded/[^"]+)"', t))); print(L)
    for i in (1, 30, 70, 120):
        if i < len(L):
            voir("https://www.tenderboard.gov.bh" + urllib.parse.quote(L[i]), 1800, 1500)
    for n, pg in ((3904, 36), (3904, 30), (3850, 0), (3600, 0), (3300, 0)):
        t = voir(f"https://www.lloc.gov.bh/OG/{n}.pdf") or ""; p = t.split("\f"); print(p[0][:200], "\n".join(p[1:4])[:3000] if not pg else (p[pg] if pg < len(p) else "")[:3500])

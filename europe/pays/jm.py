"""Jamaïque : base partielle réunie à partir de listes officielles publiées (le registre de la Companies Office n'est pas lu)."""
import re, html, json, collections, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[jm] {c} {len(b)} {e.get('Content-Type')} {u[:170]}", flush=True)
        return c, b
    except R.Refus as x:
        print(f"[jm] REFUS {x} {u[:120]}", flush=True)
    except Exception as x:
        print(f"[jm] {type(x).__name__} {str(x)[:110]} {u[:120]}", flush=True)
    return 0, b""


def pdf(b):
    import subprocess, sys
    try:
        import pymupdf
    except ImportError:
        subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pymupdf"], check=True); import pymupdf
    return pymupdf.open(stream=b, filetype="pdf")


def liens(u, b):
    return [(urllib.parse.urljoin(u, html.unescape(l)), re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()) for l, t in re.findall(r'(?s)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


D = "https://data.gov.jm/sites/default/files/resources/"
G = "https://www.gojep.gov.jm/epps/"


def sonde(R):
    import io
    P = R.Poli(); texte = lambda b: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", b.decode("utf8", "replace"))))).strip()
    c, b = lire(R, P, "https://data.gov.jm/data.json"); J = json.loads(b)["dataset"]
    for d in J:
        if re.search("Contracts", d["title"]):
            for x in d["distribution"]:
                u = x.get("downloadURL"); c, b = lire(R, P, u); t = R.pd.read_csv(io.BytesIO(b), dtype=str, encoding="utf8", encoding_errors="replace", on_bad_lines="skip"); n = t["Contractor"].fillna("").str.strip(); k = n.str.upper().str.replace(r"\W+", " ", regex=True).str.strip()
                so = n.str.contains(r"(?i)\b(?:limited|ltd|company|inc|incorporated|corporation|corp|llc|plc)\b"); print("noms", k.nunique(), "sociétés", k[so].nunique()); print("sans forme", n[~so].value_counts().iloc[::400].to_dict()); print("avec forme", n[so].drop_duplicates().sample(60, random_state=1).tolist())
                print("virgules", int(n[so].str.contains(",").sum()), int(n.str.contains("�").sum()), "longueur", n.str.len().describe().to_dict())
                if "Contractor ID" in t:
                    i = t["Contractor ID"]; print("ID remplis", i.notna().mean(), i.dropna().str.len().value_counts().to_dict()); g = t.assign(k=k)[i.notna()].groupby("Contractor ID")["k"].nunique(); print("noms par ID", g.describe().to_dict()); h = t.assign(k=k, so=so)[i.notna() & so].groupby("k")["Contractor ID"].nunique(); print("ID par nom", h.describe().to_dict())
                    v = t.assign(k=k)[i.notna()].groupby("Contractor ID")["k"].unique(); print(v[v.map(len) > 3].head(5).map(lambda z: list(z)[:5]).to_dict())
    for u in ("viewCaNotices.do?T01_ps=100&d-16531-p=2", "ncc/listNccCategoryApprovedSuppliers.do?categoryType=gs&T01_ps=100&d-16564-p=2", "reports/viewBiReports.do?mode=view&reportResourceKey=prompt.bi.report.car", "reports/viewBiReports.do?mode=view&reportResourceKey=prompt.bi.report.eo.top10.car.by.cn"):
        c, b = lire(R, P, G + u); x = b.decode("utf8", "replace"); print(texte(b)[400:1500]); l = re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x); print("  lignes", len(l), (l[3] if len(l) > 3 else "")[:1800]); print("  form", re.findall(r"<form[^>]+>", x)[:4], "champs", re.findall(r"<(?:input|select)[^>]+name=.([^ \"']+)", x)[:40], "cadres", re.findall(r"<(?:iframe|script)[^>]+src=.([^\"']+)", x)[-12:]); print("  options", re.findall(r"<option[^>]*>([^<]*)", x)[:30])
        if "CaNot" in u:
            m = [a for a in liens(G, b) if re.search(r"(?i)notice|pdf|download", a[0])]; print(m[:12]); m = [v for v, _ in m if re.search(r"(?i)resourceId|noticeId|formId|download|pdf", v)]
            for v in m[:3]:
                c, z = lire(R, P, v); print(pdf(z)[0].get_text("text", sort=True)[:2500] if z[:4] == b"%PDF" else texte(z)[:1500])

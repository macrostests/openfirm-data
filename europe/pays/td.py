"""Tchad : noms commerciaux publiés par l'OAPI (bulletin officiel), base d'avant."""
import re, io, html, urllib.parse


def voir(R, P, u, n=300, l=30, motif="."):
    try:
        c, e, b = P.lire(u, timeout=60, maxi=6000000)
    except R.Refus as x:
        print("REFUS", u, x); return b""
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:120]); return b""
    print("==", c, u, len(b), e.get("Content-Type"))
    if b[:4] == b"%PDF":
        try:
            t = R._pdf_texte(b); print("  PDF", t.count("\f"), "pages", len(t), "car"); print(t[:n])
        except Exception as x:
            print("  PDF ERR", str(x)[:100])
    else:
        x = b.decode("utf-8", "replace"); t = re.sub(r"(?s)<(script|style)\b.*?</\1>", " ", x)
        print("  T:", re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))[:n])
        L = list(dict.fromkeys(re.findall(r'(?:href|src|data)=["\']([^"\']+)["\']', x)))
        print("  L:", len(L), [q[:150] for q in L if re.search(motif, q, re.I) and not re.search(r"\.(css|js|png|jpe?g|svg|ico|woff2?)|wp-json|xmlrpc", q)][:l])
    return b


def base(R, cc):
    try:
        R.r2().download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("BASE", cc, len(a), a.source.value_counts().to_dict(), a.statut.value_counts().to_dict(), a.individuelle.value_counts(dropna=False).to_dict())
    except Exception as x:
        print("BASE", cc, str(x)[:120])


def fichiers(R, P):   # bulletins « Noms commerciaux » de l'OAPI
    import json
    M = {}
    for q in ("NC", "BOPI"):
        for p in range(1, 9):
            c, e, b = P.lire("https://oapi.int/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url,date&search=" + q + f"&page={p}")
            if c != 200:
                break
            j = json.loads(b); M.update({d["source_url"]: d["date"][:10] for d in j})
            if len(j) < 100:
                break
    return {u: d for u, d in M.items() if re.search(r"(?i)NC", u.rsplit("/", 1)[1]) and re.search(r"(?i)bopi|\d+_?NC", u.rsplit("/", 1)[1])}


def brut(b):   # texte dans l'ordre de lecture (pages en deux colonnes)
    import subprocess
    open("/tmp/o.pdf", "wb").write(b); return subprocess.run(["pdftotext", "-enc", "UTF-8", "/tmp/o.pdf", "-"], capture_output=True, check=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli(); R._pdf_texte(P.lire("https://oapi.int/wp-content/uploads/2026/08/BOPI_08NC2026.pdf")[2])
    for f in ("2025/02/BOPI_01NC2025", "2025/07/BOPI_05NC2025", "2025/09/BOPI_08NC2025", "2026/04/BOPI_04NC2026", "2026/05/BOPI_05NC2026", "2026/10/BOPI_09NC2026", "2026/12/BOPI_12NC2026"):
        t = brut(P.lire(f"https://oapi.int/wp-content/uploads/{f}.pdf", timeout=300)[2]); L = [m.start() for m in re.finditer(r"\((?:TD|CF)\)", t)] or [len(t) // 2]
        print("=====", f, len(t), len(L), "Dép", len(re.findall(r"D[ée]p\.", t)), "enr", len(re.findall(r"(?i)d.enregistrement\s*:?\s*\d+", t))); k = L[len(L) // 2]; print(t[max(0, k - 700):k + 500]); print("----- FIN", t[-900:])
    import collections
    for u in ("https://eiti.org/sites/default/files/Rapport-ITIE-Tchad-2023-version-finale-301225.pdf", "https://eiti.org/sites/default/files/2024-02/Rapport-ITIE-Tchad-2021_Version-Finale-23-02-2024.pdf"):
        try:
            b = P.lire(u, timeout=300)[2]; t = R._pdf_texte(b)
        except Exception as x:
            print(u, x); continue
        print("=====", u[-40:], len(t), {k: len(re.findall(k, t)) for k in ("NIF", "SARL", "SA\\b", "RCCM", "sous-traitant", "carrière", "Annexe")})
        for m in list(re.finditer(r"(?i)liste des (?:entreprises|soci[ée]t[ée]s|sous|permis|titres|autoris|d[ée]tent)[^\n]{0,80}", t))[:40]:
            print(m.start(), m.group(0))
        for m in list(re.finditer("NIF", t))[:6:2]:
            print(">>", t[m.start() - 200:m.start() + 900])

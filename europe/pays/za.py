"""Afrique du Sud : listes publiées par le CIPC (registre des sociétés)."""
import re, json, time, urllib.request, urllib.error, html as H
B = "https://www.cipc.co.za"


def _lire(R, u, t=120):
    if not R.permis(u):
        raise RuntimeError("interdit par robots.txt : " + u)
    time.sleep(1.2)
    with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
        return r.read().decode("utf-8", "replace")


GARDE = re.compile(r"(?i)dereg|publication|[ab][-_ .]?list|conversion|proceeding|terminat|close.?corp|private|npc|public_comp|companies.*part|final.*20[12]")
PAS = re.compile(r"(?i)rescue.pract|BRP|taxonomy|bid|sbd|presentation|practice|[.](png|jpe?g|webp)$|media")


def _mediatheque(R):
    """Tous les documents de la bibliothèque du site (interface publique de WordPress)."""
    M = []; p = 1
    while p < 80:
        try:
            r = json.loads(_lire(R, f"{B}/index.php?rest_route=/wp/v2/media&per_page=100&page={p}&media_type=application&_fields=source_url,date,media_details,mime_type"))
        except urllib.error.HTTPError as e:
            print(f"[médiathèque] page {p} : HTTP {e.code}", flush=True); break
        M += [(m["date"][:10], m["source_url"].replace(".za//", ".za/"), (m.get("media_details") or {}).get("filesize") if isinstance(m.get("media_details"), dict) else None) for m in r]
        p += 1
    return M


CODE = re.compile(r"\b([A-Z]{1,3})? ?((?:18|19|20)\d\d)(\d{6})\b|\b((?:18|19|20)\d\d) ?/ ?(\d{4,7}) ?/ ?(\d\d)\b")
CACHE = "_state/europe/za-avance/textes/"
SAUTE = re.compile(r"(?i)notice[^/]*$|step|checklist|-APP|plan|strateg|report|rescue|procedure|_ACT_|Boards_of_SOC|Lapse|CONTRAVENING|Information_Sess|automation|TOR_|tender")
ARCHIVES = [("2025-01-10", f"https://web.archive.org/web/{t}id_/https://www.cipc.co.za/wp-content/uploads/2025/01/List-{k}.csv", None) for t, k in (("20261208113741", "15"), ("20250820202148", "17"), ("20250825121118", "J"))]


def _texte(ch):
    import subprocess, zipfile
    e = ch.rsplit(".", 1)[-1].lower()
    if e == "docx":
        x = zipfile.ZipFile(ch).read("word/document.xml").decode("utf-8", "replace")
        x = re.sub(r"</w:tc>", "\t", re.sub(r"</w:tr>", "\n", re.sub(r"</w:p>(?!</w:tc>)", "\n", re.sub(r"</w:p>(?=</w:tc>)", "", re.sub(r"<w:(tab|br)/>", " ", x)))))
        return H.unescape(re.sub(r"<[^>]+>", "", x))
    if e == "xlsx":
        import openpyxl
        return "\n".join("\t".join("" if c is None else str(c) for c in l) for w in openpyxl.load_workbook(ch, read_only=True).worksheets for l in w.iter_rows(values_only=True))
    if e == "csv":
        b = open(ch, "rb").read(); return b.decode("utf-8", "replace") if b[:2] not in (b"\xff\xfe",) else b.decode("utf-16", "replace")
    r = subprocess.run(["pdftotext", "-layout", ch, "-"], capture_output=True, timeout=1500); return r.stdout.decode("utf-8", "replace")


def _documents(R):
    """Télécharge une fois chaque publication (une demande à la fois) et garde son texte dans l'espace privé."""
    import subprocess, shutil, hashlib, gzip, os
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get update -qq >/dev/null 2>&1; sudo apt-get install -y -qq poppler-utils >/dev/null 2>&1", shell=True)
    s3 = R.r2(); la = set()
    for p in s3.get_paginator("list_objects_v2").paginate(Bucket="openfirm-site", Prefix=CACHE):
        la |= {o["Key"] for o in p.get("Contents", [])}
    M = _mediatheque(R); G = []; x = {}
    for m in M:
        n = m[1].split("/")[-1]
        if re.search(r"(?i)(proceeding|terminat).*xlsx$", n):
            k = "p" if re.search("(?i)proceeding", n) else "t"
            if k not in x:
                x[k] = 1; G.append(m)
        elif GARDE.search(n) and not PAS.search(n) and not SAUTE.search(n) and n.lower().endswith(("pdf", "docx")):
            G.append(m)
    G += ARCHIVES; print(f"[médiathèque] {len(M)} documents, {len(G)} publications, {len(la)} textes déjà gardés", flush=True); t0 = time.time(); D = []; neufs = 0
    for m in G:
        k = CACHE + hashlib.md5(m[1].encode()).hexdigest() + ".txt.gz"
        if k in la:
            t = gzip.decompress(s3.get_object(Bucket="openfirm-site", Key=k)["Body"].read()).decode()
        else:
            if time.time() - t0 > 3.8 * 3600:
                print("[temps] passage terminé avant la fin", flush=True); break
            f = "/tmp/za_x." + m[1].rsplit(".", 1)[-1].lower()
            try:
                if not R.permis(m[1]):
                    print("robots", m[1][-60:], flush=True); continue
                time.sleep(1.5); R.telecharger(m[1], f); t = _texte(f)
            except urllib.error.HTTPError as e:
                print(m[1][-90:], "HTTP", e.code, flush=True)
                if e.code in (403, 429):
                    raise
                continue
            except Exception as e:
                print(m[1][-90:], type(e).__name__, str(e)[:120], flush=True); continue
            s3.put_object(Bucket="openfirm-site", Key=k, Body=gzip.compress(t.encode())); neufs += 1
            if neufs % 25 == 0:
                print(f"[lu] {neufs} documents, {time.time() - t0:.0f} s", flush=True)
        D.append((m[0], m[1], t))
    return D


def sonde(R):
    import collections
    D = _documents(R); tous = set(); C = collections.Counter(); sig = collections.Counter(); ex = {}; masque = lambda l: re.sub("[a-z]+", "a", re.sub("[A-Z]+", "A", re.sub("[0-9]", "9", l)))[:110]
    for d, u, t in D:
        F = CODE.findall(t); N = {(x[1] + x[2]) or (x[3] + x[4].zfill(6)) for x in F}; neuf = len(N - tous); tous |= N; n = u.split("uploads/")[-1][-60:]
        L = [l for l in t.split("\n") if l.strip()]; vide = sum(1 for l in L if CODE.search(l) and len(re.sub(r"[\W\d]", "", CODE.sub("", l))) < 2)
        print(f"{n} : {len(L)} lignes, {len(N)} n., {neuf} neufs, sans nom {vide}, {collections.Counter(x[0] or '/' + x[5] for x in F).most_common(4)}", flush=True)
        for l in L:
            if CODE.search(l):
                sig[masque(re.sub(r"\s{2,}", "  ", l.strip()))[:40]] += 1
            elif re.search(r"(?i)deregist|struck|removed|re-?instat|restor|expiration|final|list|process", l) and not re.search(r"(?i)\bpty|\bcc\b|\d{5}", l) and len(l.split()) > 4:
                k = re.sub(r"\s+", " ", re.sub(r"\d", "9", l)).strip()[:170]; C[k] += 1; ex.setdefault(k, n[-40:])
    print("[total]", len(tous), flush=True)
    for k, v in sig.most_common(25):
        print("[forme]", v, k, flush=True)
    for k, v in C.most_common(90):
        if v > 2:
            print("[phrase]", v, k, "|", ex[k], flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

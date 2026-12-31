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
    D = _documents(R); masque = lambda l: re.sub("[a-z]", "a", re.sub("[A-Z]", "A", re.sub("[0-9]", "9", l)))[:130]
    net = lambda t: re.sub(r"\s+", " ", " ".join(l for l in t.split("\n") if not re.search(r"(?i)adv[.]|commissioner|kommissaris|voller|ludin|registrar:|@|tel", l)))
    for k in ("202602-ALIST", "202503.docx", "202510-B-LIST", "202310.pdf", "201902.pdf", "CIPC_PUBLICATION_201612", "Private_Companies_part_2", "B_List_CC_part_1", "Dereg_Gazz.pdf", "Dereg_Gazz_3", "Part_5_CC", "AR_Prt_4", "202105_AR_003-1-1", "AR_Final_Der_201611", "AR_FINAL_DEREGISTRATION_1", "AR_DEREGISTRATION_version_K", "version_2.1_B_opt", "201432", "2010192", "202307-AR-Private-Companies-Part-A", "2026-1508", "PART-3", "WITHOUT_ACCOUNTING_OFFICERS_26", "INSTATEMENTS_201907_002", "201429"):
        x = next((x for x in D if k in x[1]), None)
        if not x:
            print("absent", k, flush=True); continue
        L = x[2].split("\n"); pos = [i for i, l in enumerate(L) if CODE.search(l)] or [0]
        print(f"[tête] {k} : {net(chr(10).join(L[:pos[0]]))[:900]}", flush=True)
        for a, b in list(zip(pos, pos[1:])):
            if b - a > 5:
                print(f"    [entre {pos.index(a)}] {net(chr(10).join(L[a + 1:b]))[:330]}", flush=True)
                if a > pos[0] + 3000:
                    break
        print("    ", [masque(L[i]) for i in pos[5:8]], flush=True)
    for k in ("Part_10", "DEREGISTRATION-LIST-18", "version_K", "INSTATEMENTS_201907_002", "Part_5_CC"):
        x = next((x for x in D if k in x[1]), None); L = [l for l in x[2].split("\n") if l.strip()]
        print(f"[masque] {k}", flush=True)
        for l in L[300:330] + L[len(L) // 2:len(L) // 2 + 12]:
            print("     ", masque(l), flush=True)
    for x in D:
        if x[1].endswith(("csv", "xlsx")):
            L = x[2].split("\n"); print("[table]", x[1][-40:], len(L), repr(L[0][:200]), repr(masque(L[5])), flush=True)
            if x[1].endswith("csv"):
                for c in (2, 3, 4):
                    print("     ", c, collections.Counter(l.rstrip("\r").split(",")[-1][:30] for l in L[1:] if len(l.split(",")) > c).most_common(6), flush=True)
    for u in ("https://www.sars.gov.za/businesses-and-employers/tax-exempt-institutions/approved-section18a-pbos/", "https://www.npo.gov.za/", "https://npo.eservices.gov.za/"):
        try:
            x = _lire(R, u); t = net(H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))))
            print("[page]", u, len(x), t[2200:3200], [q for q in re.findall(r'(?:href|src)="([^"]+)"', x) if re.search(r"(?i)xls|csv|18a|[.]js|pbo", q)][-40:], flush=True)
        except Exception as e:
            print("[page]", u, type(e).__name__, str(e)[:120], flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

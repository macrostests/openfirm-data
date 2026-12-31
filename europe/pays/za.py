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
    import http.cookiejar
    op = urllib.request.build_opener(urllib.request.HTTPCookieProcessor(http.cookiejar.CookieJar())); mort = set()
    for u in ("https://www.npo.gov.za/", "https://www.npo.gov.za/PublicNpo/Npo", "https://npo.dsd.gov.za/", "https://www.npo.gov.za/PublicNpo/Npo/NpoList?page=1", "https://www.ncr.org.za/register_of_registrants/registered_cp.php", "https://www.ncr.org.za/register_of_registrants/index.html",
              "https://www.sars.gov.za/businesses-and-employers/tax-exempt-institutions/", "https://www.sars.gov.za/types-of-tax/public-benefit-organisations/", "https://www.fsca.co.za/Fais/Search_FSP.htm", "https://www.psira.co.za/", "https://www.medicalschemes.co.za/", "https://data.etenders.gov.za/", "https://www.etenders.gov.za/Home/opportunities?id=2", "https://www.thedtic.gov.za/", "https://www.liquor.gov.za/", "https://eservices.cipc.co.za/Search.aspx"):
        h = u.split("/")[2]
        if h in mort:
            continue
        try:
            if not R.permis(u):
                print("[robots interdit]", u, flush=True); continue
            time.sleep(1.2)
            with op.open(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
                x = r.read(3000000).decode("utf-8", "replace"); f = r.geturl()
        except urllib.error.HTTPError as e:
            print(u, "HTTP", e.code, flush=True)
            if e.code in (403, 429):
                mort.add(h)
            continue
        except Exception as e:
            print(u, type(e).__name__, str(e)[:130], flush=True); mort.add(h); continue
        t = re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))))
        print(f"[page] {u} -> {f[:120]} : {len(x)} car., captcha {'captcha' in x.lower()} ; {re.findall(r'(?i)(?:records? found|total|showing)[^<]{0,60}', t)[:4]}", flush=True)
        print("   texte", t[:350] if "registrants/registered" not in u else "", flush=True)
        print("   formulaires", re.findall(r'<form[^>]*action="([^"]*)"', x)[:5], [n for n in re.findall(r'<(?:input|select)[^>]*name="([^"]+)"', x) if "VIEWSTATE" not in n][:20], flush=True)
        print("   liens", [q for q in dict.fromkeys(re.findall(r'href="([^"]+)"', x)) if re.search(r"(?i)xls|csv|18a|search|register|npo|list|page=|licen", q)][:35], flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

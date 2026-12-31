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
        if len(r) < 100:
            break
        p += 1
    return M


def _texte(ch):
    import subprocess, zipfile
    if ch.lower().endswith("docx"):
        x = zipfile.ZipFile(ch).read("word/document.xml").decode("utf-8", "replace")
        x = re.sub(r"</w:tc>", "\t", re.sub(r"</w:tr>", "\n", re.sub(r"</w:p>(?!</w:tc>)", "\n", x)))
        return H.unescape(re.sub(r"<[^>]+>", "", x))
    return subprocess.run(["pdftotext", "-layout", ch, "-"], capture_output=True, timeout=900).stdout.decode("utf-8", "replace")


def sonde(R):
    import shutil, os, subprocess
    M = _mediatheque(R); G = [m for m in M if GARDE.search(m[1].split("/")[-1]) and not PAS.search(m[1].split("/")[-1])]
    print(f"[médiathèque] {len(M)} documents, {len(G)} gardés ; pdftotext {shutil.which('pdftotext')}", flush=True)
    print(" ".join(f"{m[1].split('uploads/')[-1]}|{round((m[2] or 0) / 1e6, 1)}" for m in G), flush=True)
    masque = lambda l: re.sub("[a-z]", "a", re.sub("[A-Z]", "A", re.sub("[0-9]", "9", l)))[:150]
    if not shutil.which("pdftotext"):
        subprocess.run("sudo apt-get install -y -q poppler-utils >/dev/null 2>&1", shell=True)
    for k in ("2026/08/DEREGISTRATION-LIST-18", "2026-1781", "202307-AR-Private", "201906_-_Part_12", "B_List_Private_Companies_part_1", "AR-DEREGISTRATION-PART-3", "2026/10/CO-OPERATIVE", "Close_Corporations_Without_Accounting_Officers__30"):
        m = next((m for m in M if k in m[1]), None)
        if not m:
            print("absent", k, flush=True); continue
        f = "/tmp/za_x." + m[1].rsplit(".", 1)[-1]
        try:
            time.sleep(1.2); R.telecharger(m[1], f); t = _texte(f)
        except Exception as e:
            print(k, type(e).__name__, str(e)[:120], flush=True); continue
        L = [l for l in t.split("\n") if l.strip()]; N = re.findall(r"(?:[A-Z]{1,2} ?)?\b(?:19|20)\d\d ?/ ?\d{6} ?/ ?\d\d\b|\bB?\d{10}\b", t)
        print(f"[doc] {k} : {os.path.getsize(f)} o, {len(t)} car., {len(L)} lignes, numéros {len(N)} dont {len(set(N))} distincts", flush=True)
        for l in L[:4] + L[60:66] + L[len(L) // 2:len(L) // 2 + 6]:
            print("      ", masque(l), flush=True)
    for u in ("https://web.archive.org/cdx/search/cdx?url=cipc.co.za/wp-content/uploads/*&filter=mimetype:.*(spreadsheet|excel|csv).*&filter=statuscode:200&fl=timestamp,original,length&collapse=urlkey&limit=3000",):
        try:
            x = [l.split() for l in _lire(R, u, 300).split("\n") if l]; print("[archive]", len(x), flush=True)
            for l in x:
                if int(l[2]) > 3e5 and "erminat" not in l[1] and "roceed" not in l[1]:
                    print("   ", l, flush=True)
        except Exception as e:
            print("[archive]", type(e).__name__, str(e)[:150], flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

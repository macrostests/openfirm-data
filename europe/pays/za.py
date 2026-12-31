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


def _texte(ch):
    import subprocess, zipfile
    if ch.lower().endswith("docx"):
        x = zipfile.ZipFile(ch).read("word/document.xml").decode("utf-8", "replace")
        x = re.sub(r"</w:tc>", "\t", re.sub(r"</w:tr>", "\n", re.sub(r"</w:p>(?!</w:tc>)", "\n", x)))
        return H.unescape(re.sub(r"<[^>]+>", "", x))
    return subprocess.run(["pdftotext", "-layout", ch, "-"], capture_output=True, timeout=900).stdout.decode("utf-8", "replace")


CODE = re.compile(r"\b([A-Z]{1,3})?((?:18|19|20)\d\d)(\d{6})\b|\b((?:18|19|20)\d\d) ?/ ?(\d{4,7}) ?/ ?(\d\d)\b")


def sonde(R):
    import os, collections
    for k in ("15", "17", "J"):
        try:
            time.sleep(1.2)
            with urllib.request.urlopen(urllib.request.Request(f"{B}/wp-content/uploads/2025/01/List-{k}.csv", headers=R.UA), timeout=100) as r:
                print("[csv]", k, r.status, r.headers.get("Content-Length"), flush=True)
        except urllib.error.HTTPError as e:
            print("[csv]", k, "HTTP", e.code, flush=True)
    M = _mediatheque(R); G = [m for m in M if GARDE.search(m[1].split("/")[-1]) and not PAS.search(m[1].split("/")[-1])]
    print(f"[médiathèque] {len(M)} documents, {len(G)} gardés", flush=True); tous = set()
    for m in [m for m in G if m[1].lower().endswith(("pdf", "docx", "xlsx"))]:
        n = m[1].split("uploads/")[-1]; f = "/tmp/za_x." + m[1].rsplit(".", 1)[-1].lower()
        if re.search(r"(?i)notice|step|checklist|APP|terminat|proceeding|strateg|report|rescue", n):
            continue
        try:
            time.sleep(1.2); R.telecharger(m[1], f); t = _texte(f)
        except Exception as e:
            print(n, type(e).__name__, str(e)[:120], flush=True); continue
        N = {"".join(x) for x in CODE.findall(t)}; pf = collections.Counter(x[0] or ("/" + x[5] if x[5] else "") for x in CODE.findall(t)); neuf = len(N - tous); tous |= N
        ti = [re.sub(r"\s+", " ", l).strip() for l in t.split("\n") if not re.search(r"\d{5}", l) and re.search(r"(?i)deregist|section|notice|list|publication|regulation|finally|act,", l)]
        print(f"[doc] {n} ({round((m[2] or 0) / 1e6, 1)} Mo) : {len(t)} car., {len(N)} numéros, {neuf} nouveaux, préfixes {pf.most_common(8)} ; titres {[a[:110] for a, _ in collections.Counter(x for x in ti if len(x) > 25 and not re.search('PTY|Pty| CC$', x)).most_common(5)]}", flush=True)
    print("[total]", len(tous), flush=True)
    for q in ("filter=original:.*[.](csv|xlsx|xlsb|zip|xls)$&filter=!original:.*(XBRL|axonomy|escue|roceed|erminat|cipc_20|sample).*", "filter=original:.*(?i)(dereg|AR_|LIST|publication).*pdf$"):
        try:
            x = [l.split() for l in _lire(R, "https://web.archive.org/cdx/search/cdx?url=cipc.co.za/&matchType=domain&filter=statuscode:200&fl=timestamp,original,length&collapse=urlkey&limit=5000&" + q.replace(" ", "%20"), 400).split("\n") if l]; print("[archive]", len(x), flush=True)
            for l in x[:400]:
                print("   ", l[0][:8], l[1].split("cipc.co.za")[-1][-110:], l[2], flush=True)
        except Exception as e:
            print("[archive]", type(e).__name__, str(e)[:150], flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

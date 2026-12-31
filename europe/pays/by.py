import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 40), **k)
    except R.Refus as x:
        print("[by] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[by] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[by]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif, base=""):
    L = sorted(set(re.findall(r'(?i)href="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:40], flush=True); return L


def cle(p8):
    """UNP numérique : huit chiffres puis le chiffre de contrôle ; None si le numéro n'existe pas (reste 10)."""
    r = sum(int(a) * b for a, b in zip(p8, (29, 23, 19, 17, 13, 7, 5, 3))) % 11
    return None if r > 9 else p8 + str(r)


API = "https://grp.nalog.gov.by/api/grp-public/data?unp=%s&charset=UTF-8&type=json"


def sonde(R):
    P = R.Poli()
    _essai(R, P, "https://grp.nalog.gov.by/robots.txt", voir=600)
    b = _essai(R, P, API % "100582333")
    try:
        j = json.loads(b); r = j.get("ROW") or j.get("row") or j
        print("    champs :", {k: R.masque(v) for k, v in (r[0] if isinstance(r, list) else r).items()}, flush=True)
    except Exception as x:
        print("    json", type(x).__name__, flush=True)
    b = _essai(R, P, "https://www.portal.nalog.gov.by/grp/", voir=600)
    for s in sorted(set(re.findall(r'(?:src|href)="([^"]+)"', b.decode("utf-8", "replace")))):
        print("    ressource", s, flush=True)
        if s.endswith(".js") and "main" in s or "index" in s or "app" in s:
            t = _essai(R, P, urllib.parse.urljoin("https://www.portal.nalog.gov.by/grp/", s)).decode("utf-8", "replace")
            print("    adresses :", sorted(set(re.findall(r"[\"'`](/?(?:api|grp)[^\"'`\s]{2,90}|https?://[^\"'`\s]{5,110})", t)))[:60], flush=True)
            print("    captcha dans le programme :", len(re.findall("(?i)captcha", t)), flush=True)
            print("    textes :", [x for x in sorted(set(re.findall(r"[А-Яа-я][А-Яа-я ,.()«»0-9-]{25,220}", t)))][:60], flush=True)
    # accepte-t-elle plusieurs numéros, un début de numéro, et quels sont les numéros attribués ? (comptes seulement)
    a = [x for x in (cle(f"1905{n:04d}") for n in range(8)) if x]
    for q in ("%2C".join(a), a[0] + "&unp=" + a[1], "1905"):
        b = _essai(R, P, API % q); print("    réponse : UNP rendus", len(re.findall(rb"(?i)vunp", b)), "| forme", R.masque(b[:60].decode("utf-8", "replace")), flush=True)
    for d in ("10", "19", "1938", "29", "39", "49", "59", "69", "79", "80", "97"):
        n = ok = 0; et = {}
        for k in range(12):
            x = cle((d + "00000000")[:4] + f"{(k * 397 + 1234) % 10000:04d}")
            if not x:
                continue
            try:
                c, e, b = P.lire(API % x, timeout=40)
            except R.Refus as f:
                print("[by] REFUS", str(f)[:120], flush=True); return
            except Exception as f:
                et[type(f).__name__] = et.get(type(f).__name__, 0) + 1; continue
            n += 1; ok += b"VUNP" in b.upper(); et[c] = et.get(c, 0) + 1
        print("[by] début", d, ":", n, "numéros essayés,", ok, "attribués, codes", et, flush=True)
    for u, m in (("https://lkfl.portal.nalog.gov.by/en/smp-registry", r"."), ("https://nalog.gov.by/taxation/risk/", "xls|risk|reestr"), ("https://nalog.gov.by/debtors/", "xls|csv|zip"),
                 ("https://justbel.info/", r"liquid|likvid|claim|pdf|xls"), ("https://park.by/residents/", r"resid|xls")):
        b = _essai(R, P, u, voir=700)
        if b:
            _liens(b, m)
    b = _essai(R, P, "https://nalog.gov.by/")
    if b:
        print("    menus :", [(re.sub(r"\s+", " ", re.sub("<[^>]+>", "", t)).strip()[:80], h[:110]) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b.decode("utf-8", "replace")) if re.search("(?i)реестр|перечень|список|сведения|плательщик", t)][:40], flush=True)

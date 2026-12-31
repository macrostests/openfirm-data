"""Maroc : recherche de listes officielles d'entreprises."""
import re, json, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[ma] {c} {e.get('Content-Type')} {len(b)} {e.get('Content-Length')} {u[:150]}", flush=True); return b if c == 200 else b""
    except Exception as x:
        print(f"[ma] {type(x).__name__} {str(x)[:150]} {u[:150]}", flush=True); return b""


def sonde(R):
    import subprocess, collections, urllib.request
    P = R.Poli(); S = "https://www.sgg.gov.ma"
    for h in ("https://data.gov.ma", S, "https://www.annonceslegales.gov.ma", "https://www.marchespublics.gov.ma", "https://www.equipement.gov.ma"):
        try:
            with urllib.request.urlopen(urllib.request.Request(h + "/robots.txt", headers=R.UA), timeout=30) as r:
                print("[robots]", h, r.status, r.headers.get("Content-Type"), re.sub(r"\s+", " ", r.read(5000).decode("utf-8", "replace"))[:700], flush=True)
        except Exception as x:
            print("[robots]", h, type(x).__name__, str(x)[:150], flush=True)
    b = lire(R, P, "https://www.annonceslegales.gov.ma/").decode("utf-8", "replace")
    print("   titre", re.findall(r"<title>(.*?)</title>", b)[:1], sorted(set(re.findall(r'(?:href|src|action)="([^"]+)"', b)))[:60])
    b = lire(R, P, S + "/BulletinOfficiel.aspx").decode("utf-8", "replace")
    print("   module", R.masque_html(b)[-2500:]); print("   js", [x[:900] for x in re.findall(r"(?s)<script[^>]*>(.*?)</script>", b) if re.search(r"(?i)ajax|TableListBO|\.pdf", x)][:6], flush=True)
    b = lire(R, P, S + "/BO/AR/3111/2026/BOAL_5954.pdf", timeout=900)
    if b[:4] != b"%PDF":
        return
    open("/tmp/a.pdf", "wb").write(b)
    print(subprocess.run("which pdftotext || (sudo apt-get install -y -q poppler-utils >/dev/null 2>&1; which pdftotext); pdfinfo /tmp/a.pdf; pdffonts -l 20 /tmp/a.pdf | head -20; pdfimages -list -l 20 /tmp/a.pdf | head -8; pdftotext -l 60 /tmp/a.pdf /tmp/a.txt", shell=True, capture_output=True, text=True).stdout[:4000])
    t = open("/tmp/a.txt", encoding="utf8", errors="replace").read(); print("   car.", len(t), "arabe", len(re.findall(r"[\u0600-\u06ff]", t)))
    M = re.compile(r"(?i)^(sarl.*|soci[eé]t[eé].*|constitution.*|dissolution|liquidation|cl[oô]ture.*|au capital.*|si[eè]ge.*|objet.*|dur[eé]e.*|d[eé]nomination.*|r\.?c.*|registre.*|i\.?c\.?e.*|forme.*|capital.*|pour avis.*|pour extrait.*|cession.*|tribunal.*|le d[eé]p[oô]t.*)$")
    gen = set("sarl sarlau au société societe à a responsabilité limitée associé unique constitution dissolution liquidation clôture de la du des d capital siège social objet durée dénomination registre commerce n° numéro ice rc forme juridique pour avis extrait et mention cession parts sociales tribunal le dépôt légal a été effectué au greffe dirhams dh anonyme transfert modification statuts gérant par acte sous seing privé en date il établi les d'une ayant caractéristiques suivantes suite aux termes assemblée générale extraordinaire associés ont décidé qui précède l'original annonce légale est immatriculé immatriculation première instance commercial i ii iii iv v".split())
    def m(l):
        return " ".join(w if w.lower().strip(".,:;()«»-") in gen else R.masque(w) for w in l.split())[:110]
    print("   LIGNES"); print("\n".join("   |" + m(l) for l in t.splitlines()[1500:1950]), flush=True)
    c = collections.Counter(m(l) for l in t.splitlines() if M.match(l.strip())); print(c.most_common(80))


def recolte(R):
    raise RuntimeError("pas encore de source")

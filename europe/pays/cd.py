"""République démocratique du Congo : listes officielles d'entreprises."""
import html, re, urllib.parse

MOTS = re.compile(r"(?i)liste|r[ée]pertoire|assujetti|contribuable|attribut|entreprise|soci[ée]t|titulaire|agr[ée]|annuaire|membre|operateur|sous-?trait|registre|\.(?:pdf|xlsx?|csv|zip)(?:$|\?)")
SITES = """https://www.dgi.gouv.cd/ https://dgi.gouv.cd/ https://dgi.gouv.cd/wp-json/wp/v2/search?search=assujettis&per_page=50 https://dgi.webmodev.com/ https://arsp.cd/ https://www.arsp.cd/ https://arsp.gouv.cd/ https://arsp-rdc.cd/
https://armp-rdc.cd/ https://www.armp-rdc.cd/ https://armp.cd/ https://www.armp-rdc.org/ https://dgcmp.gouv.cd/ https://cami.cd/ https://www.cami.cd/ https://drclicences.cami.cd/ https://portals.landfolio.com/drc/ https://fec-rdc.com/ https://www.fec-rdc.com/ https://fec.cd/ https://www.bcc.cd/
https://www.itierdc.net/ https://itierdc.net/ https://www.arptc.gouv.cd/ https://arptc.gouv.cd/ https://www.cnss.cd/ https://cnss.cd/ https://www.investindrc.cd/ https://anapi.cd/ https://www.douane.gouv.cd/ https://douane.gouv.cd/ https://arca.cd/ https://www.arca.cd/
https://www.ins.cd/ https://ins.cd/ https://caid.cd/ https://www.caid.cd/ https://caid.cd/mkengela/RAPPORT-RGE.pdf https://www.leganet.cd/ https://journalofficiel.cd/ https://www.journalofficiel.cd/ https://inpp.cd/ https://onem.cd/ https://www.onem.gouv.cd/ https://opendata.cd/ https://data.gouv.cd/ https://congomines.org/ https://minfin.gouv.cd/ https://finances.gouv.cd/ https://economie.gouv.cd/ https://commerce.gouv.cd/ https://occ.cd/ https://segucerdc.cd/ https://www.segucerdc.cd/ https://ccife-rdcongo.org/ https://www.ccife-rdcongo.org/ https://www.guichetunique.cd/ https://guichetunique.cd/""".split()


def texte(b):
    t = b.decode("utf-8", "replace")
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?is)<(script|style)\b.*?</\1>", " ", t)))).strip()


def liens(b, u):
    v = {}
    for h, x in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", b.decode("utf-8", "replace")):
        v.setdefault(urllib.parse.urljoin(u, html.unescape(h)), re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()[:70])
    return v


def voir(P, u, tous=False, n=25, t=150):
    try:
        c, e, b = P.lire(u, timeout=40, maxi=3000000)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:130]); return None
    L = liens(b, u); print("##", u, c, e.get("Content-Type"), e.get("Content-Length"), len(b), "|", texte(b)[:t] if b"<" in b[:500] else b[:60])
    if c == 200:
        for h, x in [q for q in L.items() if tous or MOTS.search(q[0] + " " + q[1])][:n]:
            print("   ", h[:170], "|", x)
    return b


def js(P, u, motif, borne=12):
    """Adresses de données citées dans les scripts d'une page (les scripts ne sont que lus)."""
    try:
        c, e, b = P.lire(u, timeout=40)
    except Exception as x:
        print("##", u, type(x).__name__, str(x)[:150]); return
    t = b.decode("utf-8", "replace"); S = list(dict.fromkeys(re.findall(r'(?:src|href)="(/[^"]+\.js[^"]*)"', t) + re.findall(r'"(/assets/[^"]+\.js)"', t)))[:45]
    print("##", u, c, len(t), "| scripts", len(S))
    for q in S:
        try:
            j = P.lire(urllib.parse.urljoin(u, q), timeout=60)[2].decode("utf-8", "replace")
        except Exception as x:
            print("  ", q, type(x).__name__, str(x)[:100]); continue
        v = [j[max(0, m.start() - 130):m.end() + 200].replace("\n", " ") for m in re.finditer(motif, j)][:borne]
        if v:
            print("  ", q, len(j))
            for x in v:
                print("      >", x)


def sonde(R):
    P = R.Poli(); B = "https://economie.gouv.cd"
    print(P.lire(B + "/robots.txt")[2].decode()[:1500]); b = P.lire(B + "/sitemap.xml")[2]; print("SITEMAP", len(b), b[:600], b.count(b"<loc>"), b.count(b"/entreprises/"))
    b = P.lire(B + "/entreprises")[2]; t = b.decode("utf-8", "replace"); i = t.find("<main"); m = re.sub(r'(?is)<svg.*?</svg>| class="[^"]*"', "", t[i:t.find("</main")])
    print(re.sub(r"\s+", " ", m)[:14000])
    print("SCRIPT", re.findall(r'<script[^>]+src="([^"]+)"', t)[:25], sorted(set(re.findall(r"(?i)captcha|turnstile|challenge", t))))
    f = re.search(r'href="(/entreprises/[^"?]+)"', t) or re.search(r'href="https://economie.gouv.cd(/entreprises/[^"?]+)"', t)
    if f:
        voir(P, B + f.group(1), False, 5, 3500)
    for u in ("/entreprises?page=2", "/entreprises?page=5000"):
        x = P.lire(B + u); T = x[2].decode("utf-8", "replace"); print(u, x[0], len(T), len(set(re.findall(r"/entreprises/[a-z0-9-]+-ent-[a-z0-9-]+", T))), texte(x[2])[2200:3200])
    for u in ("/aide/guide", "/politique-de-confidentialite", "/mentions-legales"):
        voir(P, B + u, False, 3, 6000)

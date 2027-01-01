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


def sonde(R):
    P = R.Poli()
    for u in ("https://guichetunique.cd/robots.txt", "https://guichetunique.cd/repertoire", "https://guichetunique.cd/retrouver-entreprise", "https://arsp.cd/robots.txt", "https://arsp.cd/registre-des-entreprises-enregistrees", "https://journalofficiel.cd/robots.txt", "https://journalofficiel.cd/"):
        b = voir(P, u, True, 60, 3500)
        if b:
            t = b.decode("utf-8", "replace")
            if u.endswith("robots.txt"):
                print(t[:1500]); continue
            print("FORM", re.findall(r"(?is)<(?:form|input|select|button)\b[^>]*>", t)[:40]); print("SCRIPT", re.findall(r'<script[^>]+src="([^"]+)"', t)[:25])
            print("ANTIROBOT", sorted(set(re.findall(r"(?i)captcha|turnstile|challenge|hcaptcha|livewire|inertia|__NEXT_DATA__|csrf", t)))); print("API", sorted(set(re.findall(r"""["'](/?(?:api|wp-json|ajax)[^"'\s]{0,100})["']""", t)))[:20])
            for x in re.findall(r"(?is)<script(?![^>]+src=)[^>]*>(.*?)</script>", t):
                print("JS", len(x), re.sub(r"\s+", " ", x)[:700])
            m = re.search(r"(?is)<table.*?</table>", t); print("TABLE", m and re.sub(r"\s+", " ", m.group(0))[:2500])
    for u in ("https://marche.armp-rdc.cd/categorie-poste/attributions-definitives/", "https://marche.armp-rdc.cd/wp-json/wp/v2/types", "https://www.armp-rdc.org/index_php/fr/attributions-travaux", "https://douane.gouv.cd/entreprises/commissionnaires-en-douane/liste-des-commissionaires-en-douane-agrees/", "https://congomines.org/", "https://economie.gouv.cd/entreprises", "https://www.itierdc.net/", "https://cami.cd/", "https://anapi.cd/listes-publications", "https://marche.armp-rdc.cd/categorie-poste/attributions-provisoires/"):
        voir(P, u, True, 70, 900)

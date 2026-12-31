"""Algérie : le registre du commerce (Sidjilcom, CNRC) demande un compte. Recherche de listes publiques officielles."""
import collections, hashlib, html, io, json, re, sys, time, urllib.parse

MOTS = r"(?i)\bliste|annuaire|agr[eé]ment|agr[eé]{2}|r[eé]pertoire|fichier|registre|recherche|boal|exportateur|importateur|adh[eé]rent|membres|op[eé]rateur|qualifi|label|données|datasets?|sommiers|radi[eé]|fraudeur|قائمة|دليل|معتمد|سجل|بحث|شركات|مؤسسات"


def propre(s):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", str(s or ""))))).strip()


def voir(R, P, u, liens=True, n=30):
    try:
        c, e, b = P.lire(u, timeout=45, maxi=6_000_000)
    except R.Refus as x:
        print("REFUS", u[:130], "|", str(x)[:120], flush=True); return None
    except Exception as x:
        print("ÉCHEC", u[:130], "|", type(x).__name__, str(x)[:110], flush=True); return None
    ct = str(e.get("Content-Type") or ""); print("HTTP", c, len(b), ct[:40], u[:140], flush=True)
    if "html" not in ct:
        return b
    s = b.decode("utf-8", "replace"); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", s); print("   titre", propre(t.group(1))[:90] if t else None, "; tableaux", s.count("<table"), "lignes", s.count("<tr"))
    if liens and c == 200:
        vus = {}
        for a, x in re.findall(r'(?is)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', s):
            x = propre(x)[:60]
            if re.search(MOTS, x + " " + urllib.parse.unquote(a)) or re.search(r"(?i)\.(pdf|xlsx?|csv|zip)$", a):
                vus.setdefault(a, x)
        for a, x in list(vus.items())[:n]:
            print("     ", x, "|", urllib.parse.unquote(a)[:150])
    return b


def sonde(R):
    P = R.Poli()
    for u in ("https://sidjilcom.cnrc.dz/", "https://www.cnrc.dz/", "https://www.commerce.gov.dz/fr", "https://www.commerce.gov.dz/fr/annuaires-des-chambres-de-commerce-et-d-industrie", "https://www.algex.dz/", "https://www.caci.dz/", "https://www.miph.gov.dz/fr/",
              "https://www.industrie.gov.dz/", "https://startup.dz/", "https://www.anae.dz/", "https://www.arpce.dz/fr", "https://www.mta.gov.dz/", "https://www.cosob.org/", "https://www.mhuv.gov.dz/", "https://www.sante.gov.dz/", "https://www.mfdgi.gov.dz/",
              "https://www.douane.gov.dz/", "https://aapi.dz/", "https://www.fgcmpi.org.dz/", "https://www.onpo.dz/", "https://www.mtp.gov.dz/", "https://www.energy.gov.dz/", "https://www.algerac.dz/", "https://www.ianor.dz/", "https://www.inapi.org/", "https://www.bank-of-algeria.dz/", "https://www.mdipi.gov.dz/",
              "https://www.ons.dz/", "https://data.gov.dz/", "https://www.anem.dz/", "https://bomop.anep.dz/", "https://www.cci-mezghenna.dz/", "https://www.cc.lu/fileadmin/user_upload/tx_ccagenda/Listing_Entreprises_Algeriennes.pdf", "https://www.ambassade-algerie.ch/economie/algerie-exportateurs.pdf",
              "https://www.madr.gov.dz/", "https://www.mtess.gov.dz/", "https://www.nic.dz/", "https://www.mf.gov.dz/", "https://marches-publics.gov.dz/", "https://www.mcepe.gov.dz/"):
        voir(R, P, u)

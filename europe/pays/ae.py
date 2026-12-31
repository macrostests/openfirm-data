"""Émirats arabes unis : sources officielles publiées (portails de données ouvertes, registres de zones franches)."""
import json, re, urllib.parse

Q = urllib.parse.quote


def lire(R, P, u, **k):
    try:
        c, h, b = P.lire(u, timeout=60, **k)
        print(f"[ae] {u[:150]} : {c} {h.get('Content-Type')} {len(b)} o", flush=True); return b if c == 200 else None
    except R.Refus as e:
        print(f"[ae] REFUS {e}", flush=True)
    except Exception as e:
        print(f"[ae] {u[:110]} : {type(e).__name__} {str(e)[:120]}", flush=True)


def liens(b, m):
    x = b.decode("utf-8", "replace")
    return list(dict.fromkeys(h[:170] for h in re.findall(r'(?:href|src|action)="([^"]+)"', x) if re.search(m, h)))


def forme(b, n=1500):   # balises de formulaire, noms de champs, adresses de scripts : aucune donnée
    x = b.decode("utf-8", "replace")
    t = [re.sub(r"\s+", " ", re.sub(r'value="[^"]{40,}"', 'value="…"', q))[:200] for q in re.findall(r"(?s)<(?:form|input|select|iframe|script|table|th)\b[^>]*>", x)]
    print("    balises", t[:45]); print("    appels", list(dict.fromkeys(re.findall(r"""["'](?:https?:)?[/\w.:-]*(?:api|search|director|regist|remot)[\w./?=&-]*["']""", x, re.I)))[:30], "lignes", len(re.findall("<tr", x)), "options", len(re.findall("<option", x)), flush=True)


def sonde(R):
    P = R.Poli()
    for u in ("https://dmccsf.my.salesforce-sites.com/Business_directory_Page", "https://dmcc.ae/business-directory", "https://dmcc.ae/public-register",
              "https://www.adgm.com/operating-in-adgm/e-services/online-registry-solution", "https://www.uaecma.gov.ae/en/open-data/licensed-companies", "https://www.uaecma.gov.ae/en/open-data/companies",
              "https://www.dhcc.ae/", "https://www.dso.ae/", "https://www.dafz.ae/en/", "https://www.hfza.ae/", "https://www.dubaichamber.com/", "https://www.sharjah.gov.ae/robots.txt", "https://www.sedd.ae/", "https://www.ajmanded.ae/", "https://www.jafza.ae/", "https://dic.ae/", "https://dmc.ae/", "https://www.dubaisouth.ae/", "https://www.rakchamber.ae/", "https://www.sharjah.gov.ae/", "https://www.fujcci.ae/", "https://www.ajmanchamber.ae/"):
        b = lire(R, P, u)
        if b:
            print("    liens", liens(b, r"(?i)regist|director|\.csv|\.xls|open-?data|compan|member|/api")[:22])
            if re.search("dmcc|uaecma", u): forme(b)


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")

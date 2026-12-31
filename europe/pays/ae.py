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
    P = R.Poli(); import urllib.request, urllib.error
    for h in ("dmccsf.my.salesforce-sites.com", "www.moet.gov.ae", "data.bayanat.ae", "opendata.fcsc.gov.ae", "data.sharjah.ae", "opendata.rak.ae", "www.ajmanded.ae", "newreg.adgm.com", "bayanat.ae", "dcdigitalservices.dubaichamber.com", "data.abudhabi"):
        if h in ("x",): continue
        try:   # le texte de robots.txt, pour savoir s'il interdit ou s'il est illisible
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=40) as r:
                t = r.read(3000).decode("utf-8", "replace"); print(f"[ae] robots {h} : {r.status} {r.headers.get('Content-Type')} {t[:350]!r}", flush=True)
        except urllib.error.HTTPError as e:
            print(f"[ae] robots {h} : HTTP {e.code}", flush=True)
        except Exception as e:
            print(f"[ae] robots {h} : {type(e).__name__} {str(e)[:100]}", flush=True)
    for u in ("https://dic.ae/the-community/community-directory", "https://dmc.ae/the-community/community-directory", "https://www.dubaisouth.ae/en/company-directory", "https://www.dhcc.ae/patient/community-directory",
              "https://newreg.adgm.com/s/sitemap.xml", "https://www.dubaichamber.com/robots.txt", "https://scc.ajman.ae/en/datasets", "https://data.abudhabi/opendata/search",
              "https://www.uaecma.gov.ae/en/open-data/companies/financial-auditors-for-pjscs-and-mutual-funds", "https://www.dm.gov.ae/municipality-business/planning-and-construction/consultants-contractors-and-suppliers-data-3/", "https://afz.gov.ae/en/resources/open-data.html"):
        b = lire(R, P, u)
        if b:
            print("    liens", liens(b, r"(?i)regist|director|\.csv|\.xls|\.pdf|open-?data|compan|page=|/api|\.js|dataset")[:40]); forme(b)
            x = b.decode("utf-8", "replace"); print("    données", len(re.findall("__NEXT_DATA__|__NUXT", x)), re.findall(r"(?i)(?:of|total\w*)\W{1,5}[\d,]{2,7}|[\d,]{2,7} (?:results|companies)", x)[:12], flush=True)


def recolte(R):
    raise RuntimeError("ae : aucune récolte définie")

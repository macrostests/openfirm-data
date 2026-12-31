"""Maroc : recherche de listes officielles d'entreprises."""
import re, json, urllib.parse


def lire(R, P, u, **k):
    try:
        c, e, b = P.lire(u, **k); print(f"[ma] {c} {e.get('Content-Type')} {len(b)} {e.get('Content-Length')} {u[:150]}", flush=True); return b if c == 200 else b""
    except Exception as x:
        print(f"[ma] {type(x).__name__} {str(x)[:150]} {u[:150]}", flush=True); return b""


def sonde(R):
    P = R.Poli()
    for u in ("http://www.sgg.gov.ma/", "https://www.sgg.gov.ma/", "https://www.sgg.gov.ma/BulletinOfficiel.aspx", "http://www.sgg.gov.ma/BulletinOfficiel.aspx", "https://www.sgg.gov.ma/Legislation/BulletinsOfficiels.aspx",
              "https://www.equipement.gov.ma/", "https://www.marchespublics.gov.ma/", "https://www.onssa.gov.ma/", "https://www.anrt.ma/", "https://www.ammc.ma/", "https://www.tourisme.gov.ma/", "https://www.asmex.org/", "https://www.oc.gov.ma/", "https://www.tax.gov.ma/", "https://www.cnss.ma/", "https://www.imprimerie-officielle.ma/", "https://www.charika.ma/"):
        b = lire(R, P, u, maxi=400000)
        if b[:300].lstrip()[:1] == b"<":
            t = b.decode("utf-8", "replace")
            L = sorted({x for x in re.findall(r'(?:href|src|action)="([^"]+)"', t) if re.search(r"(?i)bo[_/]|bulletin|annonce|entrepri|liste|qualif|classif|registre|agenc|transport|operateur|\.xls|\.pdf|open.?data|agr[eé]", x)})
            print("   ", len(L), [x[:110] for x in L][:45], flush=True)
    for q in ("entreprises", "société", "transporteur", "agences de voyages", "établissements agréés", "exportateurs", "laboratoires", "pharmacies", "assurance", "liste"):
        b = lire(R, P, "https://data.gov.ma/data/api/3/action/package_search?rows=100&q=" + urllib.parse.quote(q))
        try:
            r = json.loads(b)["result"]; print("   ", q, r["count"], [x["title"][:80] + " | " + str((x.get("organization") or {}).get("title"))[:30] for x in r["results"]][:60], flush=True)
        except Exception as x:
            print("   ", type(x).__name__)


def recolte(R):
    raise RuntimeError("pas encore de source")

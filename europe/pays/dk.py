"""Danemark : listes officielles ouvertes (fisc, contrôle alimentaire, comptes annuels publiés, portails ouverts)."""
import json, re, urllib.parse


def liens(b, u):
    return [(urllib.parse.urljoin(u, h), re.sub(r"<[^>]+>|\s+", " ", t).strip()[:70]) for h, t in re.findall(r'(?is)<a[^>]+href="([^"]+)"[^>]*>(.*?)</a>', b.decode("utf8", "replace"))]


def sonde(R):
    P = R.Poli()

    def va(u, maxi=None, **k):
        try:
            c, e, b = P.lire(u, maxi=maxi, **k); print("==", u[:150], c, e.get("Content-Type"), e.get("Content-Length"), len(b), flush=True); return b
        except Exception as x:
            print("==", u[:150], type(x).__name__, str(x)[:150], flush=True); return b""
    for u in ("https://sktst.dk/skattelister", "https://skat.dk/skattelister", "https://www.findsmiley.dk/", "https://www.foedevarestyrelsen.dk/_layouts/15/sdata/smiley_xml.xml",
              "https://foedevarestyrelsen.dk/kontrol/smiley/smileydata", "https://www.finanstilsynet.dk/", "https://www.sik.dk/"):
        b = va(u, 3000000); t = b.decode("utf8", "replace"); print("  titre", re.findall(r"(?is)<title>(.*?)</title>", t)[:1])
        L = [x for x in liens(b, u) if re.search(r"(?i)csv|zip|xls|xml|skatteliste|download|hent|åbne|data|register|media/", x[0] + x[1])]
        for x in list(dict.fromkeys(L))[:15]:
            print("   ", x)
    for b in (va("http://distribution.virk.dk/offentliggoerelser/_search?size=1"), va("http://distribution.virk.dk/offentliggoerelser/_mapping")):
        print("  ", b[:1800].decode("utf8", "replace"))
    for api in ("https://admin.opendata.dk/api/3/action/package_search", "https://www.opendata.dk/api/3/action/package_search"):
        for q in ("virksomheder", "cvr", "erhverv", "leverandører"):
            b = va(f"{api}?rows=40&q=" + urllib.parse.quote(q))
            try:
                r = json.loads(b)["result"]; print("  ", q, r["count"])
                for x in r["results"]:
                    print("    ", x["name"][:60], "|", x.get("license_title"), "|", (x.get("organization") or {}).get("name"), "|", sorted({str(y.get("format")) for y in x["resources"]})[:5])
            except Exception as x:
                print("  illisible", type(x).__name__); break

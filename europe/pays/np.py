"""Népal : essais des sources officielles."""
import re, json, html, urllib.parse


def voir(R, P, u, n=600, motif=None, **k):
    try:
        c, e, b = P.lire(u, timeout=40, **k)
    except R.Refus as x:
        print("REFUS", u, x, flush=True); return None
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:150], flush=True); return None
    print("\n==", c, e.get("Content-Type"), len(b), u, flush=True)
    t = b.decode("utf-8", "replace")
    if "html" in (e.get("Content-Type") or ""):
        L = re.findall(r'(?s)<a\b[^>]*href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', t)
        L = [(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", html.unescape(q))).strip()[:70], l[:160]) for l, q in L]
        L = [q for q in dict.fromkeys(L) if re.search(motif or "(?i)compan|कम्पनी|list|सूची|विवरण|search|data|industr|उद्योग|licen|agenc|download|report|pan", q[0] + q[1])]
        print(re.sub(r"\s+", " ", re.sub("<[^>]+>", " ", re.sub("(?s)<(script|style).*?</\\1>", " ", t)))[:n]); print("liens", L[:45]); print("scripts", re.findall(r'src=["\']([^"\']+?[.]js[^"\']*)', t)[-4:])
    else:
        print(t[:n])
    return b


def sonde(R):
    P = R.Poli()
    for u in """https://ocr.gov.np/
https://ird.gov.np/
https://doind.gov.np/
https://imis.doind.gov.np/
https://dcsi.gov.np/
https://ppmo.gov.np/
https://www.bolpatra.gov.np/egp/
https://tourismdepartment.gov.np/
https://www.tourism.gov.np/
https://dofe.gov.np/
https://www.deoc.gov.np/
https://www.nrb.org.np/
https://www.sebon.gov.np/
https://www.nepalstock.com/company
https://nta.gov.np/
https://opendatanepal.com/
https://data.gov.np/
https://www.fncci.org/
https://www.nepalstock.com.np/
https://nepaltradeportal.gov.np/
https://www.customs.gov.np/
https://dda.gov.np/
https://dftqc.gov.np/
https://www.dotm.gov.np/
https://nsonepal.gov.np/
https://microdata.nsonepal.gov.np/index.php/catalog
https://swc.org.np/
https://neksap.org.np/
https://www.taan.org.np/members
https://cdscnp.com/""".split():
        voir(R, P, u)
    for u in ("https://huggingface.co/api/datasets?search=nepal&limit=300&full=false", "https://api.github.com/search/repositories?q=nepal+companies&per_page=40", "https://api.github.com/search/repositories?q=nepal+company+list+dataset&per_page=40", "https://zenodo.org/api/records?q=nepal+companies+enterprises&size=25", "https://data.humdata.org/api/3/action/package_search?q=nepal+companies&rows=10"):
        try:
            j = json.loads(P.lire(u)[2])
            if isinstance(j, list): print([q["id"] for q in j if re.search("compan|busin|regist|firm|industr|tax|pan", q["id"].replace("Nepal", ""), re.I)], len(j))
            elif "items" in j: print([(q["full_name"], (q["description"] or "")[:80]) for q in j["items"]])
            elif "hits" in j: print([(q["id"], q["metadata"]["title"][:90]) for q in j["hits"]["hits"]])
            else: print([q["title"] for q in j["result"]["results"]])
        except Exception as x: print(u, type(x).__name__, x)

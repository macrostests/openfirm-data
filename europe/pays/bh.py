"""Bahreïn : recherche de listes officielles d'entreprises. lloc.gov.bh a répondu 401 le 01.01.2027 : site arrêté, ne plus l'interroger."""
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("##", u[:170], c, e.get("Content-Type"), len(b), flush=True); return t
        except Exception as x:
            print("##", u[:170], type(x).__name__, str(x)[:160], flush=True); return ""
    for q in ("bahrain companies", "bahrain business", "sijilat", "bahrain"):
        try:
            print([(d["id"], d.get("tags", [])[:4]) for d in json.loads(voir("https://huggingface.co/api/datasets?limit=40&search=" + urllib.parse.quote(q)) or "[]")])
        except Exception as x:
            print(type(x).__name__)
    for q in ("sijilat", "bahrain companies", "bahrain commercial registration"):
        try:
            print([(d["full_name"], (d.get("description") or "")[:80], (d.get("license") or {}).get("spdx_id")) for d in json.loads(voir("https://api.github.com/search/repositories?per_page=30&q=" + urllib.parse.quote(q)) or "{}").get("items", [])])
        except Exception as x:
            print(type(x).__name__)
    try:
        print([(d["id"], d["metadata"]["title"][:90]) for d in json.loads(voir("https://zenodo.org/api/records?size=25&q=" + urllib.parse.quote("title:bahrain AND (companies OR firms) AND type:dataset")) or "{}")["hits"]["hits"]])
    except Exception as x:
        print(type(x).__name__)
    t = voir("https://bahrainbourse.com/"); print([q for q in dict.fromkeys(re.findall(r'href="([^"#]{2,160})"', t)) if re.search(r"(?i)equit|issuer|listed|member|broker|secur", q)][:30])
    for u in ("https://www.btea.bh/en/tourism-licensing-services", "https://www.btea.bh/en/"):
        t = voir(u); print([q for q in dict.fromkeys(re.findall(r'href="([^"#]{2,160})"', t)) if re.search(r"(?i)hotel|agenc|guide|director|restaur|xls|pdf|list", q)][:40])
    Q = 'SELECT (COUNT(DISTINCT ?c) AS ?n) WHERE { ?c wdt:P17 wd:Q398 ; wdt:P31/wdt:P279* wd:Q4830453 . }'
    print(voir("https://query.wikidata.org/sparql?format=json&query=" + urllib.parse.quote(Q))[:400])

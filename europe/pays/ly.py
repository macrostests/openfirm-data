"""Libye : essais."""
import json, re, io, subprocess, sys, urllib.parse


def marques(s):   # page du registre des marques : la liste est dans les données de la page
    t = "".join(json.loads('"' + x + '"') for x in re.findall(r'self\.__next_f\.push\(\[1,"((?:[^"\\]|\\.)*)"\]\)', s))
    i = t.find('"trademarks":'); d = json.JSONDecoder(); L = []; m = re.search(r'"pagination":(\{[^}]*\})', t)
    for q in re.finditer(r'\{"id":\d+,"documentId":"[a-z0-9]+","mark_name"', t):
        try: L.append(d.raw_decode(t[q.start():])[0])
        except ValueError: pass
    return L, json.loads(m.group(1)) if m else {}


def sonde(R):
    import collections
    P = R.Poli()
    def t(u, motif="zzz", n=1500, deb="<main", N=40):
        try:
            c, e, b = P.lire(urllib.parse.quote(urllib.parse.unquote(u), safe=":/?&=%,+"), timeout=90); s = b.decode("utf8", "replace").replace("\0", "")
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:200]); return ""
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", s[max(0, s.find(deb)):]))
        L = list(dict.fromkeys(h for h in re.findall(r"""(?:href|src)=["']([^"'#]+)""", s) if re.search(motif, h)))
        print("##", u, c, e.get("content-type"), len(b), "|", x[:n]); print("   liens", len(L)); [print("   ", urllib.parse.unquote(h)[:200]) for h in L[:N]]
        return s
    nat = collections.Counter(); mots = collections.Counter(); ex = []; A = []
    for p in (1, 60, 120, 180, 240, 300, 376):
        try:
            c, e, b = P.lire(f"https://cca.gov.ly/ar/trademarks?page={p}"); L, m = marques(b.decode("utf8", "replace")); print(p, c, len(L), m); A += L
        except Exception as x: print(type(x).__name__, x)
    for q in A:
        nat[q.get("applicant_nationality")] += 1; mots[((q.get("applicant_name") or "").split() or [""])[0]] += 1
    print(nat.most_common(40)); print(mots.most_common(40)); print([(q["applicant_name"], q["applicant_address"], q["order_date"], q["desicion_number"]) for q in A if (q.get("applicant_name") or "").strip().startswith("شرك")][::4][:25])
    print([(q["agent_name"], q["agent_address"]) for q in A if "شرك" in (q.get("agent_name") or "")][::4][:15])
    t("https://cca.gov.ly/commercial-registry-01"); t("https://cca.gov.ly/ar/resolutions", "pdf")
    W = "https://economy.gov.ly/"
    for u in ("joint-companies", "digital-services/platforms/misurata-chamber", "digital-services/platforms/libyan-stock-market", "foreign-companies-license", "entities/commercial-registry", "entities/chambers-of-commerce", "legislation/decisions", "media-center/announcements", "reports/statistical"): t(W + u, r"\.pdf|\.xls|announcements/|^https?://(?!economy)")
    t("https://gucc.ly/rooms.html", "http", deb="<body"); t("https://tcci.ly/library/", r"pdf|xls", deb="<body"); t("https://tcci.ly/view-library/", r"pdf|xls", deb="<body")
    t("https://ltnet.gov.ly/ar/", r"ltnet.gov.ly/ar/[^w]|pdf", 100)
    for u in ("https://huggingface.co/api/datasets?search=libya&limit=100", "https://api.github.com/search/repositories?q=libya+companies&per_page=30", "https://zenodo.org/api/records?q=libya+companies&size=25", "https://data.humdata.org/api/3/action/package_search?fq=groups:lby&rows=200&fl=title"):
        try:
            c, e, b = P.lire(u); j = json.loads(b); print("##", u, c, [q.get("id") for q in j][:100] if isinstance(j, list) else [q.get("full_name") or q.get("title") or q.get("metadata", {}).get("title") for q in (j.get("items") or (j.get("hits") or {}).get("hits") or (j.get("result") or {}).get("results") or [])][:200])
        except Exception as x: print("##", u, type(x).__name__, str(x)[:200])

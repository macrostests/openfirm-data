# relit le robots.txt des sites déjà lus avec les règles corrigées du 1.01.2027 : quelles adresses connues étaient permises à tort ?
def sonde(R):
    import re, os, glob, urllib.parse, urllib.robotparser, concurrent.futures as cf
    d = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))if os.path.basename(os.path.dirname(os.path.abspath(__file__)))=="pays" else "."
    H = {}
    for f in glob.glob(d + "/pays/*.py") + [d + "/recolte.py"]:
        t = open(f, encoding="utf8").read(); blocs = [("", t)] if "pays/" in f else re.findall(r"(?m)^def (\w+)\(.*?\n((?:[ \t].*\n|\n)+)", t)
        for nom, b in blocs:
            if nom.startswith("sonde"): continue
            for u in re.findall(r"https?://[A-Za-z0-9._:-]+(?:/[^\s\"'`<>\\)]*)?", b):
                q = urllib.parse.urlsplit(u)
                if "{" in q.netloc or "." not in q.netloc: continue
                H.setdefault(f"{q.scheme}://{q.netloc}", {}).setdefault(u, set()).add(os.path.basename(f) + ":" + nom)
    print(len(H), "sites")
    import urllib.request
    def un(b):
        try:
            with urllib.request.urlopen(urllib.request.Request(b + "/robots.txt", headers=R.UA), timeout=20) as x:
                t = x.read(200000).decode("utf-8-sig", "replace")
                if "html" in (x.headers.get("Content-Type") or ""): return []
        except Exception as e:
            return []
        v = urllib.robotparser.RobotFileParser(); v.parse([re.sub(r"(?i)^(\s*(?:dis)?allow\s*:\s*/)\*+\s*(?:#.*)?$", r"\1", l) for l in t.splitlines()]); v.modified(); n = R.Robots(t); o = []
        for u, w in H[b].items():
            c = re.sub(r"\{[^}]*\}", "1", u); a, z = v.can_fetch(R.UA["User-Agent"], c), n.can_fetch(None, c)
            if a != z: o.append(f"{'PERMIS A TORT' if a else 'refusé à tort'} {u[:170]} {sorted(w)}")
        if n.delai > 1: o.append(f"délai {n.delai} {b} {sorted(set().union(*H[b].values()))}")
        return o
    with cf.ThreadPoolExecutor(24) as ex:
        for o in ex.map(un, H):
            for l in o: print(l)

import requests, time
S = requests.Session(); S.headers["User-Agent"] = "OpenFirm/1.0 (estimations)"
for base in ("px-x-0602010000_", "px-x-0602020000_", "px-x-0602030000_"):
    for i in range(100, 116):
        T = base + str(i)
        r = S.get("https://www.pxweb.bfs.admin.ch/api/v1/fr/%s/%s.px" % (T, T), timeout=60)
        if r.status_code != 200:
            continue
        m = r.json()
        print(T, "|", m.get("title", "")[:110], "|", " ; ".join("%s(%d)" % (v["text"], len(v["values"])) for v in m["variables"]))
        time.sleep(0.5)

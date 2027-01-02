"""Massachusetts : listes officielles ouvertes (le registre du Secretary of the Commonwealth n'est pas lu)."""
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def j(u):
        try:
            c, e, b = P.lire(u); print("##", u[:150], c, len(b), e.get("content-type"))
            return b
        except Exception as x:
            print("##", u[:150], type(x).__name__, str(x)[:150])
    r = R.robots("https://dls-gw.dor.state.ma.us/robots.txt"); print("robots refus", r.refus, "délai", r.delai, "règles", [(m.pattern, ok) for _, ok, m in r.regles][:20])
    b = j("https://dls-gw.dor.state.ma.us/gateway/dlspublic/corpbooksearch/")
    if b:
        t = b.decode("utf-8", "replace")
        print(re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t))[:2500])
        for m in re.findall(r"(?s)<(?:form|input|select|button|a|script)\b[^>]*>", t)[:90]: print("  ", re.sub(r"\s+", " ", m)[:260])
        for m in re.findall(r"(?s)<script[^>]*>(.{20,}?)</script>", t): print("JS", re.sub(r"\s+", " ", m)[:2500])
    q = urllib.parse.quote
    for d in ("pegc-naaa", "kv7m-35wn"):
        for s in ("count(*),count(distinct vendor),count(distinct vendor_id),max(date),min(date)",):
            b = j(f"https://cthru.data.socrata.com/resource/{d}.json?$select={q(s)}"); print(b and b[:400])
    b = j("https://cthru.data.socrata.com/api/views/pegc-naaa.json")
    if b:
        v = json.loads(b); print(v.get("license"), v.get("licenseId"), v.get("attribution"), str(v.get("description"))[:800])
    b = j(f"https://cthru.data.socrata.com/resource/pegc-naaa.json?$select={q('object_class,count(distinct vendor) as n')}&$group=object_class&$order={q('n desc')}&$limit=40"); print(b and b[:3000].decode())
    b = j(f"https://cthru.data.socrata.com/resource/pegc-naaa.json?$select={q('state,count(distinct vendor) as n')}&$group=state&$order={q('n desc')}&$limit=8"); print(b and b[:800].decode())

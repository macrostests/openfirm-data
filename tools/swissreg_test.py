"""Test de connexion Swissreg (lecture seule) : n'affiche que des codes HTTP et des noms de champs."""
import os, json, re, urllib.request, urllib.parse, uuid, datetime
U, P = os.environ.get("SWISSREG_USER", ""), os.environ.get("SWISSREG_PASSWORD", "")
print("secrets présents :", bool(U), bool(P))
data = urllib.parse.urlencode({"client_id": "datadelivery-api-client", "grant_type": "password",
                               "username": U, "password": P}).encode()
req = urllib.request.Request("https://idp.ipi.ch/auth/realms/egov/protocol/openid-connect/token", data=data,
                             headers={"Content-Type": "application/x-www-form-urlencoded"})
try:
    r = urllib.request.urlopen(req, timeout=60); j = json.loads(r.read())
    print("jeton : ACCEPTÉ", r.status, "champs :", sorted(j.keys()), "durée :", j.get("expires_in"))
    tok = j["access_token"]
except urllib.error.HTTPError as e:
    b = e.read().decode("utf-8", "replace")
    try: err = json.loads(b); print("jeton : REFUSÉ", e.code, err.get("error"), "|", err.get("error_description"))
    except Exception: print("jeton : REFUSÉ", e.code)
    raise SystemExit(0)
import xml.etree.ElementTree as ET
L = lambda e: e.tag.split('}')[-1]
def appel(inner):
    ts = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
    body = (f'<ApiRequest xmlns="urn:ige:schema:xsd:datadeliverycore-1.0.0" xmlns:tm="urn:ige:schema:xsd:datadeliverytrademark-1.0.0" uuid="{uuid.uuid4()}" timestamp="{ts}">' + inner + '</ApiRequest>').encode()
    req = urllib.request.Request("https://www.swissreg.ch/public/api/v1", data=body, headers={
        "Authorization": "Bearer " + tok, "Accept": "application/xml", "Content-Type": "application/xml"})
    r = urllib.request.urlopen(req, timeout=120); b = r.read()
    print("HTTP", r.status, "octets", len(b), "poids", r.headers.get("Ratelimit-Weight"), "restant", r.headers.get("Ratelimit-Remaining"), r.headers.get("RateLimit"))
    return ET.fromstring(b), b
for rep in ("Default", "Maximal"):
    root, b = appel(f'<Action type="TrademarkSearch"><tm:TrademarkSearchRequest xmlns="urn:ige:schema:xsd:datadeliverycommon-1.0.0"><Representation details="{rep}"/><Page size="64"/><Query><LastUpdate/></Query><Sort><LastUpdateSort>Ascending</LastUpdateSort></Sort></tm:TrademarkSearchRequest></Action>')
    meta = {L(e): e.text for e in root.iter() if L(e) in ("TotalItemCount","ItemCountOffset","ItemCount")}
    print(rep, meta, "par marque", len(b)//max(1,int(meta.get("ItemCount") or 1)))
    tm = next(e for e in root.iter() if L(e) == "Trademark")
    def chemins(e, p=""):
        for c in e:
            q = p + "/" + L(c)
            if (c.text or "").strip() and len(list(c)) == 0: print("  ", q, "=", (c.text or "").strip()[:70])
            chemins(c, q)
    if rep == "Default": chemins(tm)
    conts = [e for e in root.iter() if L(e) == "Continuation"]
    print("continuations", [c.get("name") for c in conts])
# page 2 via continuation
if conts:
    root2, b2 = appel("".join(ET.tostring(c, encoding="unicode") for c in conts if c.get("name") == "NextPage"))
    print("page 2", {L(e): e.text for e in root2.iter() if L(e) in ("TotalItemCount","ItemCountOffset","ItemCount")})

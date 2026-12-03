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
ts = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
body = f"""<ApiRequest xmlns="urn:ige:schema:xsd:datadeliverycore-1.0.0" xmlns:tm="urn:ige:schema:xsd:datadeliverytrademark-1.0.0" uuid="{uuid.uuid4()}" timestamp="{ts}">
<Action type="TrademarkSearch"><tm:TrademarkSearchRequest xmlns="urn:ige:schema:xsd:datadeliverycommon-1.0.0">
<Representation details="Maximal" /><Page size="40"/><Query><Any>galaxus</Any></Query>
<Sort><LastUpdateSort>Descending</LastUpdateSort></Sort></tm:TrademarkSearchRequest></Action></ApiRequest>""".encode()
req = urllib.request.Request("https://www.swissreg.ch/public/api/v1", data=body, headers={
    "Authorization": "Bearer " + tok, "Accept": "application/xml", "Content-Type": "application/xml"})
try:
    r = urllib.request.urlopen(req, timeout=60); t = r.read().decode("utf-8", "replace")
    print("API : OK", r.status, len(t))
    import xml.etree.ElementTree as ET
    root = ET.fromstring(t.encode())
    L = lambda e: e.tag.split('}')[-1]
    for tm in root.iter():
        if L(tm) != "Trademark": continue
        d = {}
        for e in tm.iter():
            k = L(e); v = (e.text or "").strip()
            if not v: continue
            if k in ("ClassNumber","PersonFullName","AddressLineText","FileName"): d.setdefault(k, []).append(v)
            elif k not in d: d[k] = v
        print(json.dumps({k: d.get(k) for k in ("RegistrationOfficeCode","RegistrationNumber","ApplicationNumberText","ApplicationDate","RegistrationDate","ExpiryDate","MarkCurrentStatusCode","MarkFeatureCategory","MarkSignificantVerbalElementText","ClassNumber","PersonFullName","AddressLineText","FileName")}, ensure_ascii=False))
except urllib.error.HTTPError as e:
    print("API : ERREUR", e.code, re.sub(r"\s+", " ", e.read().decode("utf-8", "replace"))[:600])

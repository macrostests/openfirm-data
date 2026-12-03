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
os.makedirs("imgs", exist_ok=True)
def t(e, n):
    for c in e.iter():
        if L(c) == n and (c.text or "").strip(): return c.text.strip()
for REQ in ("Romande Energie", "galaxus"):
    ts = datetime.datetime.now(datetime.timezone.utc).replace(microsecond=0).isoformat()
    body = (f'<ApiRequest xmlns="urn:ige:schema:xsd:datadeliverycore-1.0.0" xmlns:tm="urn:ige:schema:xsd:datadeliverytrademark-1.0.0" uuid="{uuid.uuid4()}" timestamp="{ts}">'
            f'<Action type="TrademarkSearch"><tm:TrademarkSearchRequest xmlns="urn:ige:schema:xsd:datadeliverycommon-1.0.0"><Representation details="Default" images="Link"/><Page size="80"/>'
            f'<Query><Any>{REQ}</Any></Query><Sort><LastUpdateSort>Descending</LastUpdateSort></Sort></tm:TrademarkSearchRequest></Action></ApiRequest>').encode()
    req = urllib.request.Request("https://www.swissreg.ch/public/api/v1", data=body, headers={"Authorization": "Bearer " + tok, "Accept": "application/xml", "Content-Type": "application/xml"})
    root = ET.fromstring(urllib.request.urlopen(req, timeout=120).read())
    for tm in root.iter():
        if L(tm) != "Trademark" or t(tm, "MarkCurrentStatusCode") != "Registration published": continue
        num = t(tm, "RegistrationNumber")
        for c in tm.iter():
            if L(c) == "FileName" and (c.text or "").startswith("https://www.swissreg.ch/"):
                r = urllib.request.urlopen(urllib.request.Request(c.text.strip(), headers={"Authorization": "Bearer " + tok}), timeout=60)
                ct = r.headers.get("Content-Type", ""); b = r.read()
                ext = {"image/png": "png", "image/jpeg": "jpg", "image/gif": "gif", "image/svg+xml": "svg", "image/tiff": "tif"}.get(ct.split(";")[0], "bin")
                open(f"imgs/{num}.{ext}", "wb").write(b)
                print("image", num, ct, len(b))
                break

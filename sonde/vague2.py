"""Sonde : associations de Nouvelle-Zélande et liste tchèque des tailles. Colonnes et codes seulement."""
import json, re, urllib.request
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}
def p(u, t=50):
    try: return urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t).read()
    except Exception as e: return f"erreur {type(e).__name__} {str(e)[:100]}".encode()
B = "http://www.odata.charities.govt.nz/"
print("## racine", re.findall(rb'href="([^"]+)"', p(B)))
m = p(B + "$metadata").decode()
for t, c in re.findall(r'<EntityType Name="([^"]+)".*?>(.*?)</EntityType>', m, re.S):
    print("##", t, " ".join(re.findall(r'Property Name="([^"]+)"', c))[:4500])
print("## robots", p(B + "robots.txt")[:200])
x = p("https://apl2.czso.cz/iSMS/cisexp.jsp?kodcis=579&typdat=0&cisvaz=80004_2&datpohl=30.12.2026&cisjaz=203&format=2&separator=%2C")
print("## cz", x[:300], re.findall(r"(\d{3})[^\d]{1,40}?([\d ]+ ?- ?[\d ]+[^<,\"]*|[^<,\"]+a více[^<,\"]*)", x.decode("cp1250", "replace"))[:40])

"""Saint-Marin."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', re.sub(r'(?s)<(script|style).*?</\1>|<[^>]+>', ' ', t))[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def sonde(R):
    P = R.Poli()
    for h in ("www.camcom.sm", "registroimprese.cc.sm", "www.bollettinoufficiale.sm", "www.gov.sm", "www.bcsm.sm", "www.statistica.sm", "www.agency.sm"):
        try:
            print(h, R.get(f"https://{h}/robots.txt", 40)[:600])
        except Exception as x:
            print(h, repr(x)[:200])
    for u in ("https://registroimprese.cc.sm/sportello.asp", "https://registroimprese.cc.sm/", "https://www.camcom.sm/en/business-directory/", "https://www.camcom.sm/", "https://www.bollettinoufficiale.sm/", "https://www.statistica.sm/", "https://www.bcsm.sm/", "https://www.agency.sm/"):
        t = voir(R, P, u, 1500); print("FORMES", re.findall(r'(?s)<(?:form|input|select|iframe)[^>]*>', t)[:40]); print("LIENS", sorted(set(re.findall(r'(?:href|src|action)="([^"#]+)"', t)))[:170])

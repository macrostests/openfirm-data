"""Saint-Marin."""
import json, re, urllib.parse


def voir(R, P, u, n=1500, **k):
    try:
        c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace"); print(f"== {u} : {c} {e.get('Content-Type')} {len(b)}\n   {re.sub(r'\s+', ' ', re.sub(r'(?s)<(script|style).*?</\1>|<[^>]+>', ' ', t))[:n]}"); return t
    except Exception as x:
        print(f"== {u} : {type(x).__name__} {str(x)[:200]}"); return ""


def net(t):
    return re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style|nav|header|footer).*?</\1>|<[^>]+>", " | ", t)).replace("| |", "|")


def sonde(R):
    P = R.Poli(); B = "https://www.camcom.sm"
    for q in ("text-impresa=srl", "text-impresa=srl&page=2", "text-impresa=", "text-impresa=sm0586", "text-coe=SM05864"):
        t = voir(R, P, f"{B}/annuario-imprese/ricerca/?{q}", 10); k = t.find("ts-camcom-card-list"); I = [int(x) for x in re.findall(r"data-id=\"(\d+)\"|company=(\d+)", t) for x in x if x]
        print(q, "ids", len(I), len(set(I)), sorted(set(I))[:5], sorted(set(I))[-5:], re.findall(r'href="([^"]*(?:page|pag=|ricerca/)[^"]*)"', t)[-12:])
        x = re.sub(r"(\| *)+", "| ", net(t[k:])); print(len(x), x[:700], "....", x[-900:])
        if q == "text-impresa=srl":
            print("BRUT", t[k - 200:k + 4500])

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
    for q in ("text-coe=SM", "text-coe=sm0", "text-impresa=a", "text-impresa=srl", "text-impresa=di", "text-address=via", "text-address=strada"):
        t = voir(R, P, f"{B}/annuario-imprese/ricerca/?{q}", 10); p = [int(x) for x in re.findall(r"your-page=(\d+)", t)]; print(q, "pages", max(p or [0]), "fiches", len(re.findall(r'/scheda/[^"/]+-\d+/', t)))
        n = max(p or [0])
        if n > 1:
            t = voir(R, P, f"{B}/annuario-imprese/ricerca/?{q}&your-page={n}&your-per_page=20", 10); print("  dernière page :", re.findall(r'/scheda/([^"/]+)/', t)[:25])
    for s in re.findall(r"(?s)<select.*?</select>", t)[:3]:
        print(re.sub(r"\s+", " ", s)[:900])

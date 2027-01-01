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
    t = voir(R, P, f"{B}/annuario-imprese/ricerca/?text-impresa=srl", 10); F = re.findall(r'(?s)<h4 class="info-box-title.*?/annuario-imprese/scheda/[^"]+', t); print(len(F), F[2])
    for g in re.findall(r"/annuario-imprese/scheda/[^\"]+", t)[2:14:3]:
        x = voir(R, P, B + g, 10); k = x.find("ts-camcom-card-single"); h = re.findall(r'(?s)<h4 class="info-box-title.*?</div>', x[k:])[:1]; print(re.sub(r"\s+", " ", h[0]) if h else "")
        print(re.findall(r"(?s)<strong[^>]*>(.*?)</strong>\s*(?:<!--.*?-->\s*)?<p>(.*?)</p>", x[k:])[:15])
    for q in ("sm0", "sm1", "sm2", "sm3", "sm4"):
        t = voir(R, P, f"{B}/annuario-imprese/ricerca/?text-coe={q}", 10); print(q, max([int(x) for x in re.findall(r"your-page=(\d+)", t)] or [0]))

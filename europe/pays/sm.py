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
    t = voir(R, P, f"{B}/annuario-imprese/", 10)
    for x in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t):
        if "text-impresa" in x or "wpcf7mailsent" in x or "wpcf7submit" in x:
            k = x.find("wpcf7"); print("SCRIPT", len(x), x[2200:9000])
    print([u for u in re.findall(r'src="([^"]+\.js[^"]*)"', t) if "ts-camcom" in u or "camcom-child" in u])
    for f in re.findall(r"(?s)<form.*?</form>", t)[1:2]:
        print("CHAMPS", re.findall(r"<(?:input|select|option)[^>]*>", f)[:60])
    t = voir(R, P, f"{B}/privacy-policy/", 10); x = net(t); print(len(x)); [print("..", x[max(0, m.start() - 300):m.start() + 500]) for m in list(re.finditer(r"(?i)copyright|riprodu|riutilizz|propriet. intell", x))[:6]]
    for u in ("https://registroimprese.camcom.sm/robots.txt", "https://registroimprese.camcom.sm/"):
        t = voir(R, P, u, 2500); print(re.findall(r'(?s)<(?:form|input|select|a) [^>]*>', t)[:60])

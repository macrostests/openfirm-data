"""Soudan : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def corps(b, motif=None, n=3000):   # texte utile d'une page, après le menu
    x = re.sub(r"(?s)<(script|style|nav|header|footer)\b.*?</\1>", " ", b.decode("utf-8", "replace"))
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x)); t = re.sub(r"[| ]*\|[| ]*", " | ", t); i = t.rfind(motif) if motif else 0
    return len(t), t[max(i, 0):max(i, 0) + n]


def sonde(R):
    T = _td(); P = R.Poli()
    for u in ("en/content/authorized-exchange-bureaus", "en/content/operating-banks-sudan", "en/commercial-bank-locator", "ar/commercial-bank-locator", "en/branch-locator"):
        c, e, b = P.lire("https://cbos.gov.sd/" + u); x = b.decode("utf8", "replace"); i = x.find("region-content"); print("=====", u, c, len(x), i); print(corps(x[i:].encode(), None, 2500)[1]); print(re.sub(r"\s+", " ", x[i:i + 2500]))
        print([(h, re.sub("<[^>]+>", "", t).strip()) for h, t in re.findall(r'(?s)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', x[i:])][:30])
    x = P.lire("https://cbos.gov.sd/en")[2].decode("utf8", "replace"); print([(h, re.sub("<[^>]+>", "", t).strip()[:60]) for h, t in re.findall(r'(?s)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', x) if re.search("(?i)financ|institution|compan|copy", t)])

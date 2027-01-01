"""Soudan : sources officielles publiées."""
import os, re, importlib.util


def _td():
    s = importlib.util.spec_from_file_location("pays_td_commun", os.path.join(os.path.dirname(os.path.abspath(__file__)), "td.py")); m = importlib.util.module_from_spec(s); s.loader.exec_module(m); return m


def corps(b, motif=None, n=3000):   # texte utile d'une page, après le menu
    x = re.sub(r"(?s)<(script|style|nav|header|footer)\b.*?</\1>", " ", b.decode("utf-8", "replace"))
    t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", "|", x)); t = re.sub(r"[| ]*\|[| ]*", " | ", t); i = t.rfind(motif) if motif else 0
    return len(t), t[max(i, 0):max(i, 0) + n]


def sonde(R):
    T = _td(); P = R.Poli(); v = lambda *a: T.voir(R, P, *a)
    import urllib.parse, json
    b = v("https://cbos.gov.sd/en", 50, 200, r"node|locator|exchange|bureau|prices|branches"); x = b.decode("utf8", "replace"); print([(h, re.sub("<[^>]+>", "", t).strip()[:60]) for h, t in re.findall(r'(?s)<a [^>]*href="([^"]+)"[^>]*>(.*?)</a>', x)][:160])
    b = v("https://cbos.gov.sd/en/commercial-bank-locator", 50, 30, "page=|bank"); print(corps(b, None, 9000)[1][-5000:])
    for q in ("files/index/30", "files/index/29"):
        b = v("https://moj.gov.sd/" + q, 50, 60, r"download|assets|index"); print(corps(b, "مركز التحميل", 1500))
    for h in ("tax.gov.sd", "tpra.gov.sd"):
        c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/media?per_page=100&media_type=application&_fields=source_url"); print(h, [urllib.parse.unquote(d["source_url"].rsplit("/", 1)[1]) for d in json.loads(b)])
        for s in ("شركات", "الشركات المرخصة", "قائمة"):
            c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/search?per_page=40&_fields=title,url&search=" + urllib.parse.quote(s)); print(h, s, [(d["title"][:90], urllib.parse.unquote(d["url"])[-50:]) for d in json.loads(b)][:40])

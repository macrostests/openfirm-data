"""Kosovo : essais de sources ouvertes."""
import json, re, urllib.parse


def txt(b):
    t = re.sub(r"(?is)<(script|style).*?</\1>", " ", b.decode("utf8", "replace")); return re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", t)).strip()


def sonde(R):
    P = R.Poli()

    def lit(u, n=700, liens=None, **k):
        try:
            c, e, b = P.lire(u, **k)
        except Exception as x:
            print("##", u, type(x).__name__, str(x)[:160]); return None
        print("##", u, c, e.get("Content-Type"), len(b))
        if n:
            print("   ", txt(b)[:n])
        if liens:
            print("   liens", sorted({h for h in re.findall(r"(?:href|src)=[\"']([^\"']+)", b.decode("utf8", "replace")) if re.search(liens, h, re.I)})[:70])
        return b if c == 200 else None
    lit("https://arbk.rks-gov.net/robots.txt", 300)
    b = lit("https://arbk.rks-gov.net/OpenData", 1500, ".")
    if b:
        t = b.decode("utf8", "replace")
        print("   captcha", re.findall(r"(?i).{60}captcha.{60}", t)[:5], "scripts", re.findall(r"(?is)<script(?![^>]*src)[^>]*>(.{0,1500})", t)[:6])
    lit("https://lejelicenca.rks-gov.net/", 800, ".")
    b = lit("https://www.atk-ks.org/open-data/", 0)
    if b:
        print(sorted({urllib.parse.unquote(h.split("/")[-1]) for h in re.findall(r"href=[\"']([^\"']+(?:xlsx?|csv|zip|pdf))", b.decode("utf8", "replace"))}))
        print([(h, x) for h, x in re.findall(r"<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>([^<]{3,60})", b.decode("utf8", "replace")) if re.search("icencuar|aktiv|regjist|Lista", x)][:20])
    for r in ("opendatakosovo/open-arbk", "burbuqebeqiraj/ARBKScraper", "opendatakosovo/csv-server", "opendatakosovo/arbk-data-mapper"):
        b = lit(f"https://api.github.com/repos/{r}", 0)
        if not b:
            continue
        b = lit(f"https://api.github.com/repos/{r}/git/trees/{json.loads(b)['default_branch']}?recursive=1", 0)
        if b:
            T = [(t["path"], t.get("size")) for t in json.loads(b)["tree"] if t["type"] == "blob"]; print("   ", len(T), sorted(T, key=lambda q: -q[1])[:25])
        b = lit(f"https://api.github.com/repos/{r}/readme", 0, entetes={"Accept": "application/vnd.github.raw"})
        if b:
            print("   ", b.decode("utf8", "replace")[:900])

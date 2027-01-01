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
    for h in ("arbk", "opendata", "lejelicenca", "krpp", "me", "kiesa"):   # cause exacte de l'échec de robots.txt, une fois
        R.permis_chaine(f"https://{h}.rks-gov.net/")
    for u in ("https://www.atk-ks.org/portfolio/kompanite-e-licencuara/", "https://www.atk-ks.org/portfolio/tatimpaguesit-jo-aktiv/"):
        lit(u, 2500, r"xls|pdf|csv|sheet|uploads/.*(?:list|komp)")
    lit("https://bqk-kos.org/", 200, "regjist|lista|register|institucion")
    lit("https://data.open-contracting.org/en/publication/115", 2500, "download|licen")
    c, e, b = P.lire("https://www.atk-ks.org/wp-content/uploads/2023/07/Nr_punto_ID-2018.xlsx")
    open("/tmp/n.xlsx", "wb").write(b); d = R.pd.read_excel("/tmp/n.xlsx", dtype=str, nrows=5); print(len(b), list(d.columns), d.map(R.masque).values.tolist())

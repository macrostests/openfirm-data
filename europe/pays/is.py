"""Islande. Base provisoire : lecture du registre déjà faite et gardée dans R2, sources ouvertes de l'État. skatturinn.is n'est plus jamais demandé."""
import collections, io, json, re, urllib.parse


KT = re.compile(r"(?<![\d-])([4-7]\d{5}) ?-? ?(\d{4})(?!\d)")


def sonde(R):
    P = R.Poli()
    U = ["https://island.is/opnir-reikningar-rikisins", "https://island.is/listi-farthegaflutningar", "https://island.is/s/syslumenn/frett/rekstrarleyfi-adgengileg-med-csv-skra", "https://island.is/rekstrarleyfi-veitingastada/utgefin-rekstrarleyfi-veitingastada", "https://island.is/s/skatturinn/listi-yfir-vidurkennda-utflytjendur",
         "https://island.is/s/fjarsyslan/um-opna-reikninga-rikisins", "https://island.is/s/syslumenn/heimagisting", "https://island.is/skilmalar-island-is", "https://gogn.fiskistofa.is/", "https://utbodsvefur.is/birgjalisti-fyrir-ut-verktaka/", "https://reykjavik.is/starfsleyfi-i-gildi-i-reykjavik", "https://reykjavik.is/heilbrigdiseftirlit/starfsleyfi-i-gildi",
         "https://www.ferdamalastofa.is/is/leyfi", "https://www.ferdamalastofa.is/is/gogn/landupplysingar-kortagogn/gagnagrunnur-um-thonustuadila", "https://gagnagatt.reykjavik.is/api/3/action/package_list", "https://gogn.reykjavik.is/api/3/action/package_list", "https://www.mast.is/is/matvaelafyrirtaeki", "https://www.fme.is/leyfisveitingar/starfsleyfi-og-skraningar/", "https://opinskjol.reykjavik.is/", "https://island.is/robots.txt"]
    for u in U:
        try:
            k, en, b = P.lire(u, timeout=60); t = b.decode("utf-8", "replace"); n = set(KT.findall(t))
            print("==", k, len(b), en.get("Content-Type"), u, re.findall(r"<title[^>]*>([^<]*)", t)[:1], "kennitala", len(n))
            print("   liens", sorted({x for x in re.findall(r'href="([^"]+)"', t) if re.search(r"(?i)leyfisha|listi|xls|csv|json|leyfi|download|skilm", x)})[:25])
            m = re.search(r'<script id="__NEXT_DATA__"[^>]*>(.*?)</script>', t, re.S)
            if m:
                x = m.group(1); print("   next", len(x), collections.Counter(re.findall(r'"__typename":"(\w+)"', x)).most_common(12), re.findall(r'"componentType":"([^"]+)"|"configJson":(\{.{0,300})', x)[:5])
            if n:
                p = KT.search(t).start(); print("   autour", re.sub(r"\s+", " ", t[max(0, p - 300):p + 300]))
            if k == 200 and ("json" in (en.get("Content-Type") or "") or "robots" in u or "reikninga" in u or "skilm" in u or "csv-skra" in u or "fiskistofa" in u): print("   ", re.sub(r"\s+", " ", re.sub(r"(?s)<(script|style).*?</\1>|<[^>]+>", " ", t))[:3000])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:120])

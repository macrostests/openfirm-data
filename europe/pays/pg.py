"""Papouasie-Nouvelle-Guinée : listes officielles d'entreprises (avis publics de l'IPA, Gazette, agences)."""
import re, io, subprocess


def outil():
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def texte(b, mise=True):
    open("/tmp/pg.pdf", "wb").write(b)
    return subprocess.run(["pdftotext"] + (["-layout"] if mise else []) + ["/tmp/pg.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")


BASE = "https://www.ipa.gov.pg/Documentation/PG/PublicNotices/"
FIN = re.compile(r"^(.*?)\s*(Companies)?\s+(\d{1,2}/\d{1,2}/\d{4})\s+(\w+)\s+(\w+)\s+(\d{1,2}/\d{1,2}/\d{4})?\s*$")
NUM = re.compile(r"^\s*(\d+-\d+)\s+(.*?)\s{2,}(Companies|Overseas Companies)?\s*(\w+)\s+(\d\d-\d\d-\d{4})?\s*$")


def sonde(R):
    import collections
    outil(); P = R.Poli()
    t = texte(P.lire(BASE + "PG.EntitiesRemovedForLateAR.PDF", timeout=600)[2]); L = [l.replace("\f", "") for l in t.split("\n")]; L = [l for l in L if l.strip()]
    ok = [FIN.match(l) for l in L]; print("radiées", len(L), sum(map(bool, ok)), collections.Counter((m[2], m[4], m[5], bool(m[6])) for m in ok if m).most_common(20))
    print("dates fin", collections.Counter(m[3] for m in ok if m).most_common(60)); print("mois formation > 12", sum(int(m[6].split("/")[1]) > 12 for m in ok if m and m[6]))
    print("noms vides", sum(not m[1].strip() for m in ok if m)); reste = collections.Counter(l.strip() for l, m in zip(L, ok) if not m); print("reste", len(reste), reste.most_common(8))
    vu = 0
    for i, m in enumerate(ok):
        if (not m and L[i].strip() not in ("Overseas",) and "corptype" not in L[i]) or (m and not m[1].strip()):
            print("\n".join(L[max(0, i-2):i+3])); print("--"); vu += 1
            if vu > 14:
                break
    d = collections.Counter((m[1], m[6]) for m in ok if m); print("couples uniques", len(d), "noms uniques", len({m[1] for m in ok if m}), [k for k, v in d.items() if v > 1][:5])
    t = texte(P.lire(BASE + "EntitiesToBeStruckOff.pdf")[2]); L = [l.replace("\f", "") for l in t.split("\n") if l.strip()]; q = [NUM.match(l) for l in L]
    print("à radier", len(L), sum(map(bool, q)), collections.Counter((m[3], m[4], bool(m[5])) for m in q if m), "communs", len({m[2].strip() for m in q if m} & {m[1].strip() for m in ok if m}))
    print([l for l, m in zip(L, q) if not m and not re.search("Entity|Registration|Number", l)][:25])
    for u in [BASE + "Default-Companies.pdf", BASE + "Compliance-explanatory-notice-final-for-publication.pdf", "https://customs.gov.pg/trade/brokers/list", "https://www.pngx.com.pg/companies/listed-companies/",
              "https://www.irc.gov.pg/pages/about-irc/list-of-gazette-notices", "https://png-data.sprep.org/dataset/118", "https://mra.gov.pg/regulatory/map-portal-registration/", "https://www.health.gov.pg/", "https://www.labour.gov.pg/", "https://sia.gov.pg/"]:
        try:
            c, e, b = P.lire(u)
        except R.Refus as x:
            print("REFUS", u, x); continue
        except Exception as x:
            print("ERREUR", u, type(x).__name__, x); continue
        print("==", u, c, e.get("Content-Type"), len(b))
        if b[:4] == b"%PDF":
            x = texte(b); print(x.count("\f"), "pages", x[:1800])
        else:
            x = b.decode("utf8", "replace"); print(re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", x))[-3500:][:1800]); print(x.count("<tr"), "lignes de tableau", [h for h in re.findall(r"""(?:href|src)=["']([^"']+)""", x) if re.search(r"(?i)pdf|xls|csv|zip|shp|arcgis|list|gazet", h)][:40])

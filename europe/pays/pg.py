"""Papouasie-Nouvelle-Guinée : listes officielles d'entreprises (avis publics de l'IPA, Gazette, agences)."""
import re, io, subprocess


def outil():
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def texte(b, mise=True):
    open("/tmp/pg.pdf", "wb").write(b)
    return subprocess.run(["pdftotext"] + (["-layout"] if mise else []) + ["/tmp/pg.pdf", "-"], capture_output=True).stdout.decode("utf8", "replace")


def sonde(R):
    outil(); P = R.Poli()
    def va(u, n=900, liens=None):
        try:
            c, e, b = P.lire(u)
        except R.Refus as x:
            print("REFUS", u, x); return
        except Exception as x:
            print("ERREUR", u, type(x).__name__, x); return
        print("==", u, c, e.get("Content-Type"), len(b), e.get("Last-Modified"))
        if b[:4] == b"%PDF":
            t = texte(b); L = t.split("\n"); print("pages", t.count("\f"), "lignes", len(L)); print("\n".join(L[:70])); print("...milieu"); print("\n".join(L[len(L)//2:len(L)//2+25]))
        else:
            t = b.decode("utf8", "replace"); print(re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", t))[:n])
            h = sorted(set(re.findall(r"""href=["']([^"']+)""", t)))
            h = [x for x in h if re.search(liens or r"(?i)pdf|xls|csv|list|notice|award|contract|member|direct|licen|regist", x)]; print(len(h), "liens", h[:90])
    for u in ["https://www.ipa.gov.pg/Documentation/PG/PublicNotices/Removed_Companies_List_and_Extension_of_Time_for_Administrative_Reinstatement_2_FEB_2026.pdf",
              "https://www.ipa.gov.pg/Documentation/PG/PublicNotices/PG.EntitiesRemovedForLateAR.PDF", "https://www.ipa.gov.pg/Documentation/PG/PublicNotices/EntitiesToBeStruckOff.pdf",
              "https://www.ipa.gov.pg/", "https://rms.paclii.org/robots.txt", "https://rms.paclii.org/pg/other/PGGovGaz/2025/50.pdf", "https://www.paclii.org/robots.txt",
              "https://pacliirms.austlii.edu.au/robots.txt", "https://pacliirms.austlii.edu.au/pg/other/PGGovGaz/2025/50.pdf", "https://pacliirms.austlii.edu.au/pg/other/PGGovGaz/2025/137.pdf",
              "https://pngiportal.org/directory/national-gazette-g701-800-2022", "https://customs.gov.pg/trade/brokers", "https://pngports.com.pg/licensed-service-providers",
              "https://www.irc.gov.pg/", "https://www.procurement.gov.pg/", "https://procurement.gov.pg/", "https://www.pngx.com.pg/", "https://portal.mra.gov.pg/", "https://mra.gov.pg/",
              "https://www.pngcci.org.pg/", "https://www.pomcci.com/", "https://www.nicta.gov.pg/", "https://www.bankpng.gov.pg/", "https://www.papuanewguinea.travel/", "https://devpolicy.org/png-databases/", "https://pngforests.gov.pg/", "https://smecorp.gov.pg/"]:
        va(u)

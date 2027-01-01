"""Tadjikistan : registre d'État unique des personnes morales (comité fiscal), marchés publics, licences."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def sonde(R):
    P = R.Poli(); import collections
    def voir(u, n=1500, deb=0, liens=None):
        try:
            c, e, b = P.lire(u, timeout=60); x = b.decode("utf-8", "replace")
        except Exception as z:
            print(f"== {u[:150]} : {type(z).__name__} {str(z)[:150]}"); return ""
        L = [[txt(t)[:70] for t in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
        print(f"== {urllib.parse.unquote(u)[:170]} : {c} {len(b)} ; lignes {len(L)} {L[:5]} ; {txt(x)[deb:deb + n]}")
        if liens:
            print("   liens", [(a, txt(t)[:80]) for a, t in re.findall(r'(?s)<a[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', x) if re.search(liens, a + txt(t))][:45])
        return x
    voir("https://ctd.tj/robots.txt", 300); x = voir("https://ctd.tj/", 10)
    for u in sorted({a for a, t in re.findall(r'(?s)<a[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', x) if re.search(r"Туристические компании", t)}):
        y = voir(u, 1800, 1500, r"(?i)\.xlsx?|\.pdf|\.docx?|гостин|меҳмон")
    G = "https://gumruk.tj/"; g = voir(G, 10, 0, r"(?i)реестр|рӯйхат|феҳрист|анбор")
    for a in re.findall(r'href="(/index.php/2018-06-12-04-34-10/[^"]+)"', g):
        if re.search("07-54-36$", a):
            voir("https://gumruk.tj" + a, 1500, 2500, r"(?i)\.xlsx?|\.pdf|\.docx?"); break
    y = voir("https://export.tj/ru/companies", 2500, 0, r"compan|page="); z = re.findall(r'href="([^"]*/compan[^"]+)"', y)
    if z:
        voir(urllib.parse.urljoin("https://export.tj/", z[min(12, len(z) - 1)]), 2500)
    voir("https://dif.tj/baroi-pasandozdoron/tashkilothoi-karzii-uzvi-khazina/", 1500, 700)
    for u in ("https://nbt.tj/en/banking_system/non_bank.php", "https://nbt.tj/en/banking_system/submenu/spisok-sar-tash-karzii-gayribonk.php", "https://nbt.tj/en/banking_system/organizations/"):
        voir(u, 1500, 3500, r"banking_system|insur|sugurt|payment|exchange")
    voir("https://tajtrade.tj/menu/40?l=ru", 3000, 60000)
    for u in ("https://egov.tj/", "https://moh.tj/", "https://www.minenergo.tj/", "https://mewr.tj/", "https://moa.tj/", "https://tajstandart.tj/", "https://investcom.tj/", "https://dushanbe.tj/", "https://sughd.tj/", "https://amcu.gov.tj/", "https://maorif.tj/", "https://alokai.tj/", "https://mintrans.tj/", "https://tochikiston.tj/", "https://amit.tj/", "https://cbrt.tj/", "https://gki.tj/", "https://fsaz.tj/", "https://aci.tj/", "https://sanoatsodirotbank.tj/", "https://case.tj/", "https://ncpi.tj/", "https://sodirot.tj/", "https://dangara-fez.tj/", "https://fezsughd.tj/", "https://pharm.tj/", "https://nbt.tj/en/"):
        voir(u, 130, 0, r"(?i)реестр|список|перечень|феҳрист|рӯйхат|register|list of|иҷозатнома|лиценз|\.xlsx?")

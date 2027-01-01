"""Tadjikistan : registre d'État unique des personnes morales (comité fiscal), marchés publics, licences."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def sonde(R):   # gumruk.tj et dushanbe.tj : page de vérification anti-robot le 01.01, sites arrêtés
    import collections
    P = R.Poli(); lg = lambda x: [[txt(t) for t in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
    def lire(u):
        try:
            return P.lire(u, timeout=90)[2].decode("utf-8", "replace")
        except Exception as z:
            print("==", u[:150], type(z).__name__, str(z)[:150]); return ""
    x = lire("https://tajtrade.tj/menu/40?l=ru"); T = list(re.finditer(r"(?s)<table[^>]*>.*?</table>", x)); print("tables", len(T)); d = 0
    for t in T:
        L = lg(t.group(0)); print("  table", len(L), dict(collections.Counter(len(r) for r in L)), L[0], L[1][:3] if len(L) > 1 else "", "avant:", txt(x[max(d, t.start() - 1500):t.start()])[-160:]); d = t.end()
    L = [r for t in T for r in lg(t.group(0)) if len(r) == 3]; print(len(L), "noms uniques", len({r[1].upper() for r in L}), "nom+lieu", len({(r[1].upper(), r[2]) for r in L})); print(collections.Counter(r[2] for r in L).most_common(100)); print(collections.Counter(re.split(r'[\s"«“]', r[1])[0] for r in L).most_common(50))
    i = x.find("Наименование организации"); print("intro", txt(x[max(0, i - 12000):i])[-900:]); j = x.rfind("</table>"); print("apres", txt(x[j:j + 20000])[:600]); print("date", re.findall(r"(?i)[^<>]{0,80}(?:обновл|по состоянию|источник)[^<>]{0,120}", x)[:10])
    for u in sorted({a for a, t in re.findall(r'(?s)<a[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', lire("https://ctd.tj/")) if "Туристические компании" in t}):
        y = lire(u); s = txt(y); k = s.find("ООО"); print("==", urllib.parse.unquote(u), len(s), "ООО", s.count("ООО"), "ҶДММ", s.count("ҶДММ"), "|", s[max(0, k - 300):k + 900] if k > 0 else s[3300:5500]); print("   src", [q for q in re.findall(r'(?:src|href|data-[a-z-]+)="([^"]+)"', y) if re.search(r"(?i)uploads.*\.(pdf|xls|doc)|docs\.google|iframe", q)][:30])
    N = "https://nbt.tj/"
    for u in ("en/sugurta/insurance_companies.php", "en/sugurta/fehrist.php", "ru/banking_system/tashkilot_karzii_khurd.php", "ru/banking_system/tashkilot_amonatii_karzii_khurd.php", "ru/banking_system/fondhoi_karzii_khurd.php", "ru/banking_system/banks.php", "ru/banking_system/audit_list.php", "en/banking_system/tashkilothoi_karzii_dar_holati_barhamdi_karordoshta.php"):
        L = lg(lire(N + u)); print("==", u, len(L), [[c[:50] for c in r] for r in L[:9]])
    y = lire("https://export.tj/ru/company/71"); print("== export", [r[0] for r in lg(y) if r], txt(y)[-700:])
    y = lire("https://search.worldbank.org/api/contractdata?format=json&rows=2&os=0&fl=supp_name,supplier_countryshortname,suppinfo,contr_sgn_date&supplier_countryshortname_exact=Tajikistan"); print("== bm", y[:900])

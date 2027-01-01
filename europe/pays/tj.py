"""Tadjikistan : registre d'État unique des personnes morales (comité fiscal), marchés publics, licences."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def sonde(R):
    import json, socket
    P = R.Poli()
    for h in ("registry.andoz.tj", "andoz.tj", "ijozat.tj", "ijozat.gov.tj", "eprocurement.gov.tj", "zakupki.gov.tj", "opendata.tj", "data.gov.tj", "adliya.tj", "gumruk.tj", "export.tj", "medt.tj", "investcom.tj", "agroinform.tj"):
        try:
            c, e, b = P.lire(f"https://dns.google/resolve?name={h}&type=A"); j = json.loads(b); d = [j.get("Status"), [a["data"] for a in j.get("Answer", [])], j.get("Comment")]
        except Exception as z:
            d = str(z)[:100]
        try:
            s = socket.gethostbyname(h)
        except Exception as z:
            s = type(z).__name__
        print("dns", h, d, "| local", s)
    try:
        R.r2().download_file("openfirm-site", "_state/europe/tj/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base actuelle", len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["numero"].head(5).tolist())
    except Exception as z:
        print("base actuelle", type(z).__name__, str(z)[:200])
    for u in ("https://tajtrade.tj/menu/40?l=ru", "https://tajtrade.tj/menu/28?l=ru", "https://gumruk.tj/", "https://medt.tj/", "https://sanoat.tj/", "https://export.tj/", "https://agroinform.tj/", "https://dif.tj/", "https://ctd.tj/", "https://opendata.tj/", "https://adliya.tj/", "https://mmk.tj/", "https://fez.tj/", "https://www.eprocurement.gov.tj/en/register/contract", "https://wto.tj/", "https://trade.tj/", "https://khovar.tj/"):
        try:
            c, e, b = P.lire(u, timeout=45); x = b.decode("utf-8", "replace"); print(f"== {u} : {c} {len(b)} ; {txt(x)[:250]} ... {len(txt(x))}"); A = [(a, txt(t)[:70]) for a, t in re.findall(r'(?s)<a[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', x)]
            print("  ", [q for q in A if re.search(r"(?i)реестр|список|перечень|экспорт[её]р|предприяти|компани|брокер|каталог|феҳрист|рӯйхат|корхона|ширкат|иҷозат|лиценз|производител|\.xlsx?|\.pdf|\.docx?", q[0] + q[1])][:40])
            if "tajtrade" in u:
                print("  texte", txt(x)[1500:5000])
        except Exception as z:
            print(f"== {u} : {type(z).__name__} {str(z)[:150]}")
    for u in ("https://search.worldbank.org/api/contdata?format=json&fl=*&rows=3&countryshortname_exact=Tajikistan", "https://search.worldbank.org/api/v2/contractdata?format=json&rows=3&countryshortname=Tajikistan", "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?datasetId=DS00028&resourceId=RS00025&top=3&type=json&filter=borrower_country%3D%27Tajikistan%27", "https://datacatalogapi.worldbank.org/dexapps/fone/api/apiservice?datasetId=DS00005&resourceId=RS00005&top=3&type=json&filter=borrower_country%3D%27Tajikistan%27"):
        try:
            c, e, b = P.lire(u); print("==", u[:150], c, len(b), b[:900])
        except Exception as z:
            print("==", u[:150], type(z).__name__, str(z)[:150])

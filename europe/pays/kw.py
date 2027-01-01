"""Koweït : essais de sources officielles."""
import html as H, io, json, re

txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", s or "")))).strip()

PAGES = """https://pai.gov.kw/documents/d/guest/dalil2023
https://pai.gov.kw/web/guest/industrial-directory
https://pai.gov.kw/en/web/guest/registered-consultant-directory
https://pai.gov.kw/en/web/guest/quality-labs-directory
https://www.iru.gov.kw/CertifiedEntities
https://kdipa.gov.kw/investors-service-center/listed-companies-offices/
https://epa.gov.kw/RecycleFactory
https://epa.gov.kw/ConsultantsOffices
https://www.cma.gov.kw/en/web/cma/licensed-persons
https://www.cma.gov.kw/sitemap.xml
https://www.citra.gov.kw/sites/ar/Pages/licenses.aspx
https://www.citra.gov.kw/sites/en/Pages/Home.aspx
https://www.dgca.gov.kw/en/travel-agents
https://www.pafn.gov.kw/AR/Companies
https://www.knpc.com/en/suppliers-and-contractors
https://www.kockw.com/sites/EN/Pages/Home.aspx
https://www.kuwaitstock.com.kw/
https://www.maqasa.com/
https://www.kia.gov.kw/
https://www.awqaf.gov.kw/
https://www.kipic.com.kw/
https://www.pic.com.kw/
https://www.kfas.org/
https://www.customs.gov.kw/
https://www.mew.gov.kw/
https://www.mosa.gov.kw/
https://www.tec.com.kw/
https://www.kotc.com.kw/
https://www.ppp.gov.kw/
https://www.kapp.gov.kw/
https://www.acck.com.kw/
https://www.kuwaitbanks.com/
https://www.kba.com.kw/
https://www.unioninvest.org/
https://data.gov.kw/
https://opendata.gov.kw/""".split()


def sonde(R):
    from concurrent.futures import ThreadPoolExecutor
    def une(u):
        P = R.Poli(); o = [f"\n### {u}"]
        try:
            c, e, b = P.lire(u, timeout=60); o.append(f"HTTP {c} {e.get('Content-Type')} {len(b)} o")
            if b[:4] == b"%PDF":
                try:
                    import pypdf
                except ImportError:
                    import subprocess, sys
                    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pypdf"]); import pypdf
                d = pypdf.PdfReader(io.BytesIO(b)); o.append(f"pages {len(d.pages)}")
                for i in (39, 40, 41, 120, 250, 400):
                    if i < len(d.pages):
                        o.append(f"p{i}: " + (d.pages[i].extract_text() or "")[:1800].replace("\n", " | "))
            else:
                x = b.decode("utf-8", "replace"); o.append(txt(x)[:250] + f" [tr {x.count(chr(60)+chr(116)+chr(114))}, iframe {re.findall(chr(60)+r'iframe[^>]+src=.([^ >]+)', x)[:4]}] " + txt(x)[1500:3300])
                o.append(" ; ".join(dict.fromkeys(f"{txt(t)[:45]}>{l[:130]}" for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x) if re.search(r"(?i)compan|contractor|supplier|director|member|licen|register|regist|list|open|data|guide|factor|partic|شرك|مقاول|مورد|دليل|قائم|مرخص|مسجل|بيانات|مصن|كشف|أعضاء|اعضاء|مكاتب", l + txt(t))))[:3500])
        except Exception as z:
            o.append(f"{type(z).__name__} {str(z)[:200]}")
        return "\n".join(o)
    with ThreadPoolExecutor(8) as ex:
        for s in ex.map(une, PAGES):
            print(s, flush=True)

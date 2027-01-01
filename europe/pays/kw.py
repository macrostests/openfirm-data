"""Koweït : essais de sources officielles."""
import html as H, io, json, re

txt = lambda s: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", " ", s or "")))).strip()

PAGES = """https://pai.gov.kw/statistics
https://pai.gov.kw/en/general-publications
https://pai.gov.kw/documents/d/guest/dalil2023
https://moci.gov.kw/en/
https://moci.gov.kw/media/filer_public/f8/c0/f8c05f1e-1e8e-48d4-8873-9ea29026f728/new1.pdf
https://capt.gov.kw/en/
https://capt.gov.kw/ar/
https://www.kuwaitchamber.org.kw/
https://www.kcci.org.kw/
https://www.cma.gov.kw/en
https://www.cbk.gov.kw/en/
https://www.boursakuwait.com.kw/en/
https://kdipa.gov.kw/
https://www.iru.gov.kw/
https://iru.gov.kw/
https://www.baladia.gov.kw/
https://www.moh.gov.kw/
https://www.manpower.gov.kw/
https://e.gov.kw/sites/kgoEnglish/Pages/OtherTopics/OpenData.aspx
https://www.csb.gov.kw/
https://www.mpw.gov.kw/
https://www.pahw.gov.kw/
https://pahw.gov.kw/Contractors_en
https://www.knpc.com/
https://www.kockw.com/
https://kuwaitalyawm.media.gov.kw/
https://www.nationalfund.gov.kw/
https://www.citra.gov.kw/
https://www.dgca.gov.kw/
https://www.paci.gov.kw/
https://gis.paci.gov.kw/
https://kse.org.kw/
https://www.pafn.gov.kw/
https://www.kuwaitindustries.com/
https://kiu.org.kw/
https://epa.gov.kw/""".split()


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
                for i in (0, 5, 20, 21):
                    if i < len(d.pages):
                        o.append(f"p{i}: " + (d.pages[i].extract_text() or "")[:700].replace("\n", " | "))
            else:
                x = b.decode("utf-8", "replace"); o.append(txt(x)[:250])
                o.append(" ; ".join(dict.fromkeys(f"{txt(t)[:45]}>{l[:130]}" for l, t in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', x) if re.search(r"(?i)compan|contractor|supplier|director|member|licen|register|regist|list|open|data|guide|factor|partic|شرك|مقاول|مورد|دليل|قائم|مرخص|مسجل|بيانات|مصن|كشف|أعضاء|اعضاء|مكاتب", l + txt(t))))[:3500])
        except Exception as z:
            o.append(f"{type(z).__name__} {str(z)[:200]}")
        return "\n".join(o)
    with ThreadPoolExecutor(8) as ex:
        for s in ex.map(une, PAGES):
            print(s, flush=True)

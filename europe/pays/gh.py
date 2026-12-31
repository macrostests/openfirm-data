"""Ghana : bulletins et listes de l'Office of the Registrar of Companies, listes officielles de contribuables, d'entrepreneurs et de titulaires de licence."""
import json, re

MOTS = re.compile(r"(?i)list|regist|licen|bulletin|gazette|compan|strik|struck|dissol|defaul|taxpayer|withhold|vat|contractor|supplier|operator|exporter|member|approved|establishment|facilit")


def medias(R, P, h, types=("application",), pages=30):
    n = 0
    try:
        for p in range(1, pages + 1):
            c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/media?per_page=100&page={p}&media_type={types[0]}&_fields=source_url,date,mime_type")
            if c != 200 or b[:1] != b"[":
                print(f"[{h}] médias p{p} : HTTP {c}, {len(b)} o", flush=True); break
            L = json.loads(b); n += len(L)
            for x in L:
                f = x["source_url"].split("/uploads/")[-1]
                if MOTS.search(f):
                    print(f"[{h}] {f[:110]}", flush=True)
            if len(L) < 100:
                break
        print(f"[{h}] {n} documents", flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"[{h}] {type(x).__name__} {str(x)[:120]}", flush=True)


def sonde(R):
    from concurrent.futures import ThreadPoolExecutor
    P = R.Poli()
    H = ["orc.gov.gh", "gra.gov.gh", "ppa.gov.gh", "mrh.gov.gh", "www.mincom.gov.gh", "gipc.gov.gh", "fdaghana.gov.gh", "nca.org.gh", "www.petrocom.gov.gh", "npa.gov.gh", "www.energycom.gov.gh", "www.bog.gov.gh", "sec.gov.gh",
         "www.gepaghana.org", "www.epa.gov.gh", "visitghana.com", "gta.gov.gh", "gfza.gov.gh", "nicgh.org", "agighana.org", "www.ghanachamber.org", "moen.gov.gh", "mwh.gov.gh", "www.gse.com.gh", "hefra.gov.gh"]
    with ThreadPoolExecutor(8) as x:
        list(x.map(lambda h: medias(R, P, h), H))

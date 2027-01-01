"""Madagascar : listes officielles d'entreprises (fisc, zones franches, mines, tourisme, marchés publics)."""
import html, json, re, urllib.parse

MOTS = re.compile(r"(?i)list|entrepris|soci[eé]t|contribuable|nif|registre|r[eé]pertoire|annuaire|op[eé]rateur|agr[eé][eé]|agr[eé]ment|licenc|permis|titulaire|attributaire|franche|membre|adh[eé]rent|recherche|export|import|xls|csv|donn[eé]es|d[eé]faillant|immatricul|excel|[eé]tablissement|hotel|h[oô]tel|agence")
SITES = ["https://www.impots.mg/", "https://portal.impots.mg/", "https://nifonline.impots.mg/", "https://e-hetraonline.impots.mg/", "https://hetraonline.impots.mg/",
         "https://www.instat.mg/", "https://edbm.mg/", "https://www.armp.mg/", "https://siigmp.mg/", "https://www.douanes.gov.mg/", "https://www.bcmm.mg/", "https://bcmm.mg/", "https://portal.bcmm.mg/",
         "https://www.mines.gov.mg/", "https://www.mta.gov.mg/", "https://www.tourisme.gov.mg/", "https://www.artec.mg/", "https://www.cci.mg/", "https://ccia.mg/", "https://www.gem-madagascar.com/", "https://gem.mg/",
         "https://www.mica.gov.mg/", "https://www.commerce.gov.mg/", "https://data.gov.mg/", "https://opendata.mg/", "https://www.mef.gov.mg/", "https://www.tresorpublic.mg/", "https://eitimadagascar.org/", "https://www.agmed.mg/",
         "https://www.ccifm.mg/", "https://www.fivmpama.mg/", "https://www.sim.mg/", "https://www.csbf.mg/", "https://www.ome.mg/", "https://www.cnlegis.gov.mg/", "https://www.transport.gov.mg/", "https://www.cnaps.mg/", "https://www.acm.mg/", "https://www.ore.mg/", "https://www.mtp.gov.mg/"]


def liens(u, b):
    t = b.decode("utf-8", "replace"); V = {}
    for h, x in re.findall(r"(?is)<a\b[^>]*?href=[\"']([^\"'#]+)[\"'][^>]*>(.*?)</a>", t):
        x = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", x))).strip()
        V.setdefault(urllib.parse.urljoin(u, html.unescape(h)), x)
    return V


def page(R, P, u, tout=False, n=45):
    try:
        c, e, b = P.lire(u, timeout=50)
        t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
        V = liens(u, b); K = [(h, x) for h, x in V.items() if tout or MOTS.search(h.split("/", 3)[-1] + " " + x)]
        print(f"## {u} HTTP {c} {len(b)} o {e.get('content-type')} | {ti.group(1).strip()[:90] if ti else ''} | {len(V)} liens, {len(K)} utiles", flush=True)
        for h, x in K[:n]:
            print("   ", h[:170], "|", x[:80], flush=True)
        return c, e, b
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"## {u} {type(x).__name__} {str(x)[:130]}", flush=True)
    return None, None, b""


def medias(R, P, h, pages=30):
    n = 0
    try:
        for p in range(1, pages + 1):
            c, e, b = P.lire(f"https://{h}/wp-json/wp/v2/media?per_page=100&page={p}&media_type=application&_fields=source_url,date", timeout=60)
            if c != 200 or b[:1] != b"[":
                print(f"[{h}] médias p{p} : HTTP {c}", flush=True); break
            L = json.loads(b); n += len(L)
            for x in L:
                if MOTS.search(x["source_url"].split("/uploads/")[-1]):
                    print(f"   [{h}] {x['source_url'].split('/uploads/')[-1][:140]}", flush=True)
            if len(L) < 100:
                break
        print(f"[{h}] {n} documents", flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"[{h}] {type(x).__name__} {str(x)[:120]}", flush=True)


def tableau(R, P, u, n=6):
    import io
    try:
        c, e, b = P.lire(u); print(f"## {u.split('/')[-1]} HTTP {c} {len(b)} o", flush=True)
        for nom, d in R.pd.read_excel(io.BytesIO(b), sheet_name=None, header=None, dtype=str).items():
            print("  feuille", nom, d.shape); print(d.dropna(how="all").head(n).to_csv(index=False, header=False)[:900], flush=True)
    except R.Refus as x:
        print("REFUS", x, flush=True)
    except Exception as x:
        print(f"## {u} {type(x).__name__} {str(x)[:130]}", flush=True)


def texte(b, a=0, n=2500):
    t = re.sub(r"(?is)<(script|style|nav|header)\b.*?</\1>", " ", b.decode("utf-8", "replace")); t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t))); print("TEXTE", len(t), t[a:a + n], flush=True)


SOC = re.compile(r"(?i)\b(s\.?\s?a\.?\s?r\.?\s?l\.?(?:\s?u\.?)?|s\.?a\.?(?:u\.?)?|soci[eé]t[eé]|soci[eé]dad|ste|ets|[eé]tablissements?|etabs?|entreprise|company|co|compagnie|cie|ltd|limited|inc|corp\w*|group\w*|holdings?|mining|mines?|mini[eè]re|min[eé]ra\w*|resources?|ressources?|international|madagascar|malagasy|madagasikara|exploitation|exploration|import|export|graphite|gold|gems?|stones?|trading|coop[eé]rative|association|gie|consult\w*|invest\w*|industr\w*|services?|travaux|construction|energy|petroleum|oil|uranium|nickel|cement|ciment\w*|sarl\w*|eurl|sas|snc|gmbh|plc|pty|projet|office|consortium|carri[eè]re\w*|transport\w*|d[eé]veloppement|metals?|[eé]nergie|bois|brique\w*|commune|ong)\b")
ITIE = ["https://eiti.org/sites/default/files/2025_12_31_RAPPORT-ITIE-2023.pdf", "https://eiti.org/sites/default/files/2024_12_30_RAPPORT-ITIE-2022.pdf", "https://api.eiti.org/sites/default/files/2024-02/Madagascar_rapport-ITIE-2021-0602_2024.pdf",
        "https://api.eiti.org/sites/default/files/2022-07/EITI_Annexes%20du%20rapport%20assoupli.pdf", "https://eiti.org/sites/default/files/attachments/eiti_2017_-_annexes_au_rapport_final_11112019.pdf",
        "https://eiti.org/sites/default/files/attachments/eiti_2018_-_rapport_final_du_13122019.pdf", "https://eiti.org/sites/default/files/attachments/2014_madagascar_eiti_report_fr_annex.pdf",
        "https://eiti.org/sites/default/files/attachments/2013_madagascar_eiti_report_annex_fr.pdf", "https://eiti.org/sites/default/files/attachments/2012_madagascar_eiti_report_annex_fr.pdf"]


def pdf(b):
    import subprocess
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open("/tmp/mg.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", "/tmp/mg.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    import io, collections
    P = R.Poli(); pd = R.pd
    c, e, b = page(R, P, "https://bcmm.mg/donnees-tabulaires-3/"); texte(b, 0, 1000); print(re.findall(rb'(?i)(?:href|src)="([^"]+\.(?:xlsx?|csv|pdf|json)[^"]*)"', b)[:10], re.findall(rb"<iframe[^>]+", b)[:4], b.count(b"<tr"))
    for u in ["https://bcmm.mg/mentions-legales/", "https://eiti.org/terms-use", "https://eiti.org/disclaimer", "https://eiti.org/privacy-policy"]:
        c, e, b = page(R, P, u, n=0); t = re.sub(r"<[^>]+>", " ", b.decode("utf-8", "replace")); print([t[max(0, m.start() - 150):m.start() + 250] for m in re.finditer(r"(?i)creative commons|licen[cs]e|reproduc|copyright", t)][:4])
    T = set()
    for f in ["2023/07/20230531154815-1.xls", "2023/07/20230531154815.xls", "2023/05/20230505153749.xls", "2023/05/20230427110103-2.xlsx", "2023/07/20230531154815_map.xls", "2021/05/dt-27-05-2021-1.xls"]:
        c, e, b = P.lire("https://bcmm.mg/wp-content/uploads/" + f); d = pd.read_excel(io.BytesIO(b), dtype=str); d.columns = [str(x).strip().lower() for x in d.columns]
        print("##", f, d.shape, list(d.columns), flush=True)
        if "titulaire" not in d.columns:
            continue
        for k in ("type", "classification", "en_cours", "dernier_fa"):
            if k in d.columns:
                print("  ", k, d[k].value_counts(dropna=False).head(12).to_dict())
        N = {re.sub(r"\s+", " ", str(x)).strip() for x in d["titulaire"].dropna()}; print("  titulaires", len(N), "reconnus", sum(bool(SOC.search(x)) for x in N), "nouveaux", len(N - T)); T |= N
    reste = [x for x in T if not SOC.search(x)]; print("total", len(T), "reste", len(reste))
    print("nombre de mots", collections.Counter(len(x.split()) for x in reste).most_common(10))
    print("mots du reste", [k for k in collections.Counter(w.upper() for x in reste for w in re.findall(r"[^\W\d_]+", x)).most_common(220)])
    print("sans minuscules, un mot", sorted(x for x in reste if len(x.split()) == 1)[:300])
    for u in ITIE:
        try:
            c, e, b = P.lire(u); t = pdf(b); L = [l for l in t.splitlines() if re.search(r"(?<!\d)[1-9]\d{9}(?!\d)", l)]; F = {m for l in L for m in re.findall(r"(?<!\d)[1-9]\d{9}(?!\d)", l)}
            print("ITIE", u.split("/")[-1][:60], c, len(b), t.count(chr(12)), "p ; lignes NIF", len(L), "NIF", len(F)); print("\n".join("    " + re.sub(r" {3,}", "  |  ", l)[:170] for l in L[2:12] + L[len(L) // 2:len(L) // 2 + 4]), flush=True)
        except R.Refus as x:
            print("REFUS", x)
        except Exception as x:
            print("ERR", u[-50:], type(x).__name__, str(x)[:120], flush=True)

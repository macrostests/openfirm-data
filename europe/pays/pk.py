"""Pakistan : listes publiques de sociétés (SECP, autorités provinciales, chambres, données ouvertes)."""
import re, io, sys, subprocess, time, json, html as H, urllib.request, urllib.error, urllib.parse
from concurrent.futures import ThreadPoolExecutor

PAGES = {
    "kcci": ["https://www.kcci.com.pk/active-members.php", "https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26corp.pdf", "https://www.kcci.com.pk/kccidownloads/election-2024-26/vl26asoci.pdf", "https://www.kcci.com.pk/provisional-voterlist-associate.php"],
    "lcci": ["https://lcci.com.pk/directory.php", "https://lcci.com.pk/directory2.php"],
    "scci": ["https://scci.com.pk/members-directory/", "https://scci.com.pk/general-body-members/"],
    "icci": ["https://icci.app/ords/r/chamber/directory/directory"],
    "exportateurs": ["https://pakistanexportersdirectory.gov.pk/"],
    "pseb": ["https://techdestination.com/pseb/member-directory/"],
    "pasha": ["https://www.pasha.org.pk/members-directory/"],
    "drap": ["https://eapp.dra.gov.pk/pharma_units.php"],
    "aptma": ["https://aptma.org.pk/members/"],
    "doi": ["https://doi.punjab.gov.pk/node/68", "https://doi.punjab.gov.pk/system/files/DPIS_Faisalabad.pdf"],
    "tdap": ["https://tdap.gov.pk/pakistani-exporters/"],
    "kpra": ["https://kpra.gov.pk/compulsory-registered-taxpayers/"],
    "fbr1": ["https://download1.fbr.gov.pk/Docs/20221519130962STGO7of2022.pdf", "https://download1.fbr.gov.pk/Docs/202112317124255573SalesTaxGeneralOrderno.6of2022.pdf", "https://download1.fbr.gov.pk/Docs/20244231541226508STGOfor236H02.04.2024.pdf"],
    "fcci": ["https://fcci.com.pk/", "https://www.fcci.com.pk/members-directory/"],
    "gcci": ["https://gcci.org.pk/", "https://gcci.org.pk/members-directory/"],
    "rcci": ["https://rcci.org.pk/", "https://rcci.org.pk/members-directory/"],
    "mcci": ["https://www.mccipk.org/", "https://mcci.org.pk/"],
    "sarhad": ["https://www.scci.org.pk/", "https://scci.org.pk/members-directory/"],
    "reap": ["https://reap.com.pk/", "https://www.reap.com.pk/members/"],
    "phma": ["https://phmaonline.com/", "https://phma.com.pk/"],
    "prgmea": ["https://prgmea.org/"],
    "towel": ["https://towelassociation.com/"],
    "pcga": ["https://pcga.org/"],
    "surgical": ["https://simap.org.pk/"],
    "psga": ["https://psga.org.pk/"],
    "psma": ["https://www.psmacentre.com/"],
    "pafla": ["https://www.pleatherga.com/"],
    "pbc": ["https://www.pbc.org.pk/"],
    "oicci": ["https://oicci.org/our-members/"],
    "pta": ["https://www.pta.gov.pk/en/telecom-operators"],
    "sindh": ["https://industries.sindh.gov.pk/"],
    "smeda": ["https://smeda.org/"],
}
SORTI = {}
txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def lire(R, u, m=6000000, t=50):
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
            return r.status, r.read(m), r.headers, r.geturl()
    except urllib.error.HTTPError as e:
        return e.code, b"", e.headers, u
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:110]}", b"", {}, u


def pdf(b):   # forme seulement : lettres et chiffres masqués
    import pdfplumber
    with pdfplumber.open(io.BytesIO(b)) as p:
        n = len(p.pages); q = p.pages[min(1, n - 1)]; w = q.extract_text() or ""; t = q.extract_table()
        return f"{n} pages ; page 2 : {len(w)} car., {len(w.splitlines())} lignes ; tableau {len(t) if t else 0} x {len(t[0]) if t else 0} ; entêtes {(p.pages[0].extract_table() or [[]])[0]} ; forme {[re.sub('[a-z]', 'a', re.sub('[A-Z]', 'A', re.sub('[0-9]', '9', l)))[:110] for l in w.splitlines()[3:7]]}"


def sonde(R):
    def une(t):
        nom, us = t; out = SORTI.setdefault(nom, [])
        for u in us:
            if not R.permis(u):
                q = urllib.parse.urlsplit(u); s = lire(R, f"{q.scheme}://{q.netloc}/robots.txt", 3000)
                out.append(f"[{nom}] robots refuse ou illisible : {s[0]} {s[1][:150]!r}"); break
            time.sleep(1.5); s, b, h, f = lire(R, u); x = b.decode("utf-8", "replace")
            out.append(f"[{nom}] {s} {h.get('Content-Type') if h else ''} {len(b)} o {f[:110]}")
            if s in (403, 429) or not b:
                break
            if b[:4] == b"%PDF":
                out.append("   pdf " + pdf(b)); continue
            if x[:1] in "[{":
                j = json.loads(x)
                if isinstance(j, dict) and "result" in j:
                    P = j["result"].get("results") or [j["result"]]
                    for p in P:
                        out.append(f"   {p.get('title')} | {p.get('license_title')} | " + " ; ".join(f"{r.get('format')} {r.get('size')} {r.get('url')}" for r in p.get("resources", [])[:4])[:500])
                else:
                    out.append(f"   {type(j).__name__} {len(j)} {list(j[0]) if isinstance(j, list) and isinstance(j[0], dict) else ''}")
                continue
            L = [(H.unescape(a), txt(c)[:90]) for a, c in re.findall(r"(?is)<a[^>]+href=[\"']([^\"']+)[\"'][^>]*>(.*?)</a>", x)]
            g = [l for l in dict.fromkeys(L) if re.search(r"\.(xlsx?|csv|zip|pdf|docx?)\b|wpdmdl|member|director|list|taxpayer|licen|search|compan|registr|exporter", l[0] + l[1], re.I)]
            out.append("   titre " + txt(" ".join(re.findall(r"(?is)<title.*?</title>", x)))[:100] + f" ; tableaux {len(re.findall('<table', x))}, lignes {len(re.findall('<tr', x))} ; champs {re.findall(r'<(?:input|select)[^>]*name=.([^ >]+)', x)[:14]}")
            T = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", x)
            out.append(f"   entêtes {[txt(c)[:30] for c in re.findall(r'(?is)<th[^>]*>(.*?)</th>', x)][:16]} ; cellules {len(re.findall('<td', T[1])) if len(T) > 1 else 0} ; formulaires {re.findall(r'<form[^>]*>', x)[:3]} ; api {[z[:140] for z in dict.fromkeys(re.findall(r'''(?:url|ajax|fetch\(|axios[.a-z]*\()\s*:?\s*["\']([^"\']{4,})["\']''', x))][:14]} ; pages {re.findall(r'href=.([^ >]*(?:page|start|offset|letter|alpha|cat)[=/][^ >]*)', x)[:12]}")
            for a, c in g[:25]:
                out.append(f"   {c} -> {a[:170]}")
        return "\n".join(out)
    def sur(t):
        try:
            return une(t)
        except Exception as e:
            return "\n".join(SORTI.get(t[0], [])) + f"\n[{t[0]}] erreur {type(e).__name__} {str(e)[:200]}"
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"], check=True)
    with ThreadPoolExecutor(12) as ex:
        for o in ex.map(sur, PAGES.items()):
            print(o, flush=True)


def recolte(R):
    raise RuntimeError("pk : pas encore de lecture")

"""Sri Lanka : sondes des sources officielles (Gazette, exportateurs, pharmacies, tourisme, fournisseurs publics, données ouvertes)."""
import re, json, subprocess, html as H, urllib.parse, collections


def liens(b, u):
    t = b.decode("utf-8", "replace"); return [urllib.parse.urljoin(u, H.unescape(x)) for x in re.findall(r"""(?i)href\s*=\s*["']([^"'#]+)["']""", t)]


def sonde(R):
    P = R.Poli()
    def v(u, maxi=3000000):
        try:
            c, e, b = P.lire(u, maxi=maxi, timeout=60)
            t = b.decode("utf-8", "replace") if "html" in (e.get("Content-Type") or "") else ""
            ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
            print("##", c, len(b), e.get("Content-Type"), u[:150], "|", (ti.group(1).strip()[:80] if ti else ""), flush=True); return b
        except R.Refus as x:
            print("## REFUS", x, flush=True)
        except Exception as x:
            print("##", type(x).__name__, str(x)[:100], u[:120], flush=True)
        return b""
    def chemins(b, u, k=40):
        c = collections.Counter(re.sub(r"[0-9]+", "9", urllib.parse.urlsplit(x).path)[:90] for x in liens(b, u)); print("    formes de liens", c.most_common(k), flush=True)
    for u in ("https://documents.gov.lk/", "https://documents.gov.lk/view/gazettes/gz_2012.html", "https://documents.gov.lk/view/gz/gz_2012.html", "https://documents.gov.lk/view/gazettes/2012.html", "https://documents.gov.lk/view/gazettes/2012/1/", "https://documents.gov.lk/view/gazettes/find_gazette.html", "https://documents.gov.lk/view/gz/gz_2026.html"):
        b = v(u)
        if b:
            chemins(b, u, 25)
    b = v("https://documents.gov.lk/view/gazettes/2012/1/2012-01-27(I-IIB)E.pdf", None)
    if b[:4] == b"%PDF":
        open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True, text=True, errors="replace").stdout
        print("   texte", len(t), "numéros PV/PB/GL/GA", len(set(re.findall(r"\b(P\s?V|P\s?B|GL|GA|N\s?\(PVS\)|N\s?\(PBS\))[\s.:/-]*(\d{2,8})\b", t))), "constitutions", len(re.findall(r"(?i)section\s*9\s*\(\s*1\s*\)", t)), flush=True)
    for u in ("https://www.srilankabusiness.com/exporters-directory/", "https://www.nmra.gov.lk/announcements/list-of-licensed-retail-pharmacies-in-sri-lanka", "https://srilanka.travel/travel-agents?page=7", "https://srilanka.travel/accommodation",
              "https://data.gov.lk/search/type/dataset", "https://data.gov.lk/api/3/action/package_list", "https://rda.gov.lk/images/publications/registered_suppliers_2026/Goods_Services/2026_05_13_Goods_and_Services.pdf",
              "https://slpost.gov.lk/documents/supplierregistrationlistofservices/Western.pdf", "https://www.cida.gov.lk/", "https://cida.gov.lk/", "https://promise.lk/", "https://www.cse.lk/", "https://www.investsrilanka.com/", "https://www.slbfe.lk/", "https://www.sltda.gov.lk/", "https://www.industry.gov.lk/web/", "https://www.drc.gov.lk/",
              "https://huggingface.co/api/datasets?author=nuuuwan&limit=200", "https://api.github.com/search/repositories?q=sri+lanka+companies", "https://api.github.com/search/repositories?q=documents.gov.lk+gazette"):
        b = v(u)
        if not b:
            continue
        if b[:1] in b"[{":
            try:
                j = json.loads(b); j = j.get("items") or j.get("result") if isinstance(j, dict) else j; print("   ", len(j), [(x.get("full_name") or x.get("id")) + "|" + str((x.get("license") or {}).get("spdx_id") if isinstance(x.get("license"), dict) else "") if isinstance(x, dict) else x for x in j][:130])
            except Exception as x:
                print("   ", type(x).__name__)
        elif b[:4] != b"%PDF":
            chemins(b, u, 30)

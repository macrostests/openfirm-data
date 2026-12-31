"""Qatar : portail national de données ouvertes (Opendatasoft) et listes officielles."""
import json, re, urllib.parse


def essai(R, P, u, n=0, **k):
    try:
        c, e, b = P.lire(u, **k)
        print(f"[qa] {u[:150]} : {c} {e.get('Content-Type')} {len(b)} octets", flush=True)
        return c, e, b
    except Exception as x:
        print(f"[qa] {u[:150]} : {type(x).__name__} {str(x)[:160]}", flush=True)
        return 0, {}, b""


def page(R, P, u, motif=r"(?i)compan|director|regist|licen|contractor|supplier|tenant|factor|\.pdf|\.xls|member|export|page=|search|api", n=25):
    c, e, b = essai(R, P, u, timeout=60)
    if not b:
        return ""
    x = b.decode("utf-8", "replace"); t = re.search(r"(?is)<title[^>]*>(.*?)</title>", x)
    H = {re.sub(r"[?#].*", lambda m: m.group(0)[:40], h) for h in re.findall(r'(?:href|src|action)="([^"]+)"', x) if re.search(motif, h)}
    G = {}
    for h in H:   # adresses groupées par dossier : pas de nom de société dans le journal
        G.setdefault(h.rsplit("/", 2)[0] if h.count("/") > 4 else h, []).append(h)
    print("   titre", (t.group(1).strip()[:90] if t else None), "| lignes de tableau", x.count("<tr"), "| liens", {k: len(v) for k, v in sorted(G.items(), key=lambda t: -len(t[1]))[:n]})
    print("   formulaires", re.findall(r'<(?:input|select)[^>]*?name="([^"]{1,60})"', x)[:20], "| api", sorted(set(re.findall(r"""["'](/?(?:https?://[^"']{4,60})?/?(?:api|rest|ajax|wp-json)[^"'\s]{0,80})["']""", x)))[:12])
    print("   th", [re.sub(r"<[^>]+>|\s+", " ", h).strip()[:40] for h in re.findall(r"(?is)<th[^>]*>(.*?)</th>", x)][:12], "| pdf", len(re.findall(r"(?i)\.pdf", x)))
    return x


def sonde(R):
    P = R.Poli()
    for u in ("https://www.data.gov.qa/api/", "https://monaqasat.mof.gov.qa/TendersOnlineServices/", "https://businessmap.moci.gov.qa/", "https://www.qcb.gov.qa/en/", "https://www.moci.gov.qa/", "https://eservices.qfc.qa/"):
        print("[qa] permis", u, R.permis_chaine(u))
    x = page(R, P, "https://businessmap.moci.gov.qa/")
    for s in re.findall(r'src="([^"]+\.js[^"]*)"', x)[:8]:
        u = urllib.parse.urljoin("https://businessmap.moci.gov.qa/", s)
        if "businessmap" in u:
            c, e, b = essai(R, P, u); print("   appels", sorted(set(re.findall(r"""["'`](/?[\w./:-]*(?:api|rest/services|FeatureServer|MapServer)[\w./${}?=&-]*)["'`]""", b.decode("utf-8", "replace"))))[:60])
    for u in ("https://www.qatarchamber.com/qcci-directory/", "https://qatarcid.com/", "https://qatarcid.com/sitemap.xml", "https://qatarcid.com/robots.txt", "https://www.km.qa/Consultant/Pages/AuthorizedElectricalContractors.aspx", "https://www.km.qa/Consultant/Pages/AuthorizedWaterContractors.aspx",
              "https://www.qdb.qa/en/develop-your-business/access-to-global-markets/exporters-directory", "https://www.qdb.qa/ar-QA/develop-your-business/access-to-global-markets/exporters-directory", "https://www.qdb.qa/sitemap.xml", "https://qstp.qa/directory/", "https://www.qfcra.com/public-registers/",
              "https://www.qe.com.qa/en/listed-companies", "https://www.mm.gov.qa/cui/index.dox", "https://www.moph.gov.qa/arabic/OurServices/Companies/Pages/default.aspx", "https://www.qatartourism.com/en/licensing-e-services", "https://qfz.gov.qa/sitemap.xml", "https://geoportal.gisqatar.org.qa/portal/sharing/rest/search?q=business&f=json&num=50"):
        page(R, P, u)
    c, e, b = essai(R, P, "https://services.gisqatar.org.qa/server/rest/services?f=json"); print("   ", b[:200])


def recolte(R):
    raise RuntimeError("pas encore écrit")

"""Thaïlande : listes officielles ouvertes (usines du DIW, catalogues des provinces)."""
import json, re, time, urllib.parse


def _voir(R, u, n=0, maxi=3_000_000):
    import urllib.request
    try:
        if not R.permis(u):
            print(f"[th] robots interdit ou illisible : {u}", flush=True); return b""
        time.sleep(1.2)
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=60) as r:
            b = r.read(maxi); print(f"[th] {r.status} {len(b)} o {r.headers.get('Content-Type')} modifié {r.headers.get('Last-Modified')} {r.geturl()[:140]}", flush=True)
        if n:
            print("[th]   ", re.sub(r"\s+", " ", re.sub(r"<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace"), flags=re.S))[:n], flush=True)
        return b
    except Exception as x:
        print(f"[th] {u[:140]} : {type(x).__name__} {str(x)[:140]}", flush=True); return b""


def _liens(b, u, motif):
    t = b.decode("utf-8", "replace")
    return sorted({urllib.parse.urljoin(u, h) for h in re.findall(r"""href=["']([^"']+)""", t) if re.search(motif, h)})


PROV = "krabi kanchanaburi kalasin kamphaengphet khonkaen chanthaburi chachoengsao chonburi chainat chaiyaphum chumphon chiangrai chiangmai trang trat tak nakhonnayok nakhonpathom nakhonphanom nakhonratchasima nakhonsithammarat nakhonsawan nonthaburi narathiwat nan buengkan buriram pathumthani prachuapkhirikhan prachinburi pattani ayutthaya phayao phangnga phatthalung phichit phitsanulok phetchaburi phetchabun phrae phuket mahasarakham mukdahan maehongson yasothon yala roiet ranong rayong ratchaburi lopburi lampang lamphun loei sisaket sakonnakhon songkhla satun samutprakan samutsongkhram samutsakhon sakaeo saraburi singburi sukhothai suphanburi suratthani surin nongkhai nongbualamphu angthong amnatcharoen udonthani uttaradit uthaithani ubonratchathani".split()


def sonde(R):
    q = urllib.parse.quote("นิติบุคคล"); vus = {}
    for i, v in enumerate(PROV):
        u = f"https://{v}.gdcatalog.go.th/dataset/?q={q}"
        try:
            b = _voir(R, u, 0)
        except Exception as x:
            print("[prov]", v, type(x).__name__, flush=True); continue
        t = b.decode("utf-8", "replace")
        L = {h: re.sub(r"\s+", " ", re.sub("<[^>]+>", "", n)).strip()[:90] for h, n in re.findall(r'(?s)<h[23][^>]*dataset-heading[^>]*>.*?<a href="([^"]+)"[^>]*>(.*?)</a>', t)}
        K = {h: n for h, n in L.items() if re.search("รายชื่อ|ทะเบียน|ผู้ประกอบ|นิติบุคคล", n)}
        print("[prov]", v, len(L), list(K.items())[:14], flush=True)
    b = _voir(R, "https://data.moc.go.th/OpenData/Juristic"); t = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", b.decode("utf-8", "replace"))); i = t.find("307818"); print("[moc]", t[i - 100:i + 1800], flush=True)
    j = b.decode("utf-8", "replace"); print("[moc]", sorted(set(re.findall(r"""["'](/?[^"'\s]*(?:api|Juristic|OpenData)[^"'\s]*)["']""", j)))[:40], flush=True)

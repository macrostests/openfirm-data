"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, urllib.parse


def sonde(R):
    P = R.Poli()
    def voir(u, n=0, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), (re.findall(r"(?is)<title[^>]*>(.*?)</title>", t) or [""])[0].strip()[:90], flush=True)
            if n:
                print(t[:n])
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    t = voir("https://www.data.gov.bh/api/explore/v2.1/catalog/exports/json?select=dataset_id,metas,fields&limit=-1", timeout=200)
    if t:
        try:
            J = json.loads(t); print(len(J), "jeux")
            for d in J:
                m = (d.get("metas") or {}).get("default") or {}
                print(d.get("dataset_id"), "|", m.get("title"), "|", m.get("records_count"), "|", m.get("license"), "|", m.get("publisher"), "|", ",".join(f["name"] for f in d.get("fields") or [])[:200])
        except Exception as x:
            print(type(x).__name__, x, t[:500])
    for u in ["https://www.tenderboard.gov.bh/", "https://etendering.tenderboard.gov.bh/", "https://www.bahrainchamber.bh/", "https://bahrainchamber.bh/en/", "https://www.nbr.gov.bh/", "https://www.nhra.bh/", "https://www.cbb.gov.bh/", "https://www.crpep.bh/", "https://www.lmra.gov.bh/", "https://lmra.gov.bh/en/home", "https://bahrainbourse.com/", "https://www.moic.gov.bh/", "https://www.legalaffairs.gov.bh/", "https://www.lloc.gov.bh/", "https://www.tamkeen.bh/", "https://www.mlsd.gov.bh/", "https://www.btea.bh/", "https://www.rera.gov.bh/", "https://www.tra.org.bh/"]:
        t = voir(u, timeout=40)
        if t:
            print("   liens", [q for q in dict.fromkeys(re.findall(r'href="([^"#]{2,160})"', t)) if re.search(r"(?i)list|director|licen|regist|compan|suppl|facilit|award|tender|gazet|member|open.?data", q)][:45])

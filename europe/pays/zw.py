"""Zimbabwe : listes officielles publiées (Banque de réserve, gazette, PRAZ)."""
import re, subprocess, urllib.parse


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli()
    import html as H
    for u in ("https://www.rbz.co.zw/", "https://www.rbz.co.zw/index.php/financial-markets/auction", "https://www.dcip.gov.zw/", "https://www.cipz.gov.zw/", "https://www.zimra.co.zw/", "https://www.praz.org.zw/", "https://gazettes.africa/gazettes/zw/2024", "https://archive.gazettes.africa/archive/zw/2024/", "https://www.zimstat.co.zw/", "https://www.zimtrade.co.zw/", "https://www.nssa.org.zw/", "https://www.cifoz.co.zw/", "https://www.zta.co.zw/", "https://www.ema.co.zw/", "https://www.mcaz.co.zw/", "https://data.gov.zw/", "https://www.zida.co.zw/", "https://veritaszim.net/", "https://www.potraz.gov.zw/", "https://www.zera.co.zw/", "https://www.minesandminerals.gov.zw/", "https://zimlii.org/gazettes/"):
        try:
            c, e, b = P.lire(u, timeout=45); t = b.decode("utf-8", "replace")
            L = [(re.sub(r"<[^>]+>|\s+", " ", x).strip()[:50], h[:140]) for h, x in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', t)]
            G = [l for l in L if re.search(r"(?i)compan|regist|list|auction|allot|licen|supplier|director|download|public|gazette|member|strik|struck|contractor", " ".join(l))]
            print("==", u, c, len(b), (re.findall(r"(?s)<title>(.*?)</title>", t) or [""])[0].strip()[:80], len(L), "\n  ", G[:22], flush=True)
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:150], flush=True)
    for u in ("https://www.263chat.com/wp-content/uploads/2022/09/FOREIGN_EXCHANGE_AUCTION_SYSTEM_ALLOTMENTS_-_AUGUST_2022.pdf", "https://t792ae.c2.acecdn.net/wp-content/uploads/2021/12/AUCTION-ALLOTMENTS-FOR-THE-YEAR-2021-30.12.2021.pdf",
              *("https://archive.gazettes.africa/archive/zw/" + x + ".pdf" for x in ("2024/zw-government-gazette-dated-2024-10-07-no-80", "2022/zw-government-gazette-dated-2022-12-16-no-143", "2020/zw-government-gazette-dated-2020-11-17-no-214", "2013/zw-government-gazette-dated-2013-06-07-no-41", "2024/zw-government-gazette-dated-2024-07-26-no-59")),
              "https://zilslib.co.zw/wp-content/uploads/2026/09/Government-Gazette-Vol.-66-Extraordinary-PRAZ-Approved-List-4.9.26.pdf"):
        try:
            c, e, b = P.lire(u); t = _pdf(b); L = [l for l in t.split("\n") if l.strip()]
            n = len(re.findall(r"(?i)\b(?:limited|ltd|p/l|pvt)\b", t)); print("==", u[-70:], c, len(b), "pages", t.count("\f"), "lignes", len(L), "mots de société", n, flush=True)
            s = [i for i, l in enumerate(L) if re.search(r"(?i)\b(?:limited|ltd|p/l|pvt)\b", l)]
            print("\n".join(l[:170] for l in L[:12] + (L[s[len(s) // 2] - 2: s[len(s) // 2] + 6] if s else [])), flush=True)
            print([l.strip()[:120] for l in L if re.search(r"(?i)struck off|strik|registrar of compan|COMPANIES (AND|ACT)", l)][:8], flush=True)
        except Exception as x:
            print("==", u[-70:], type(x).__name__, str(x)[:150], flush=True)

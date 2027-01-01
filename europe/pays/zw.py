"""Zimbabwe : listes officielles publiées (Banque de réserve, gazette, PRAZ)."""
import re, subprocess, urllib.parse


def _pdf(b, k="x"):
    subprocess.run("which pdftotext >/dev/null || sudo apt-get install -y -qq poppler-utils", shell=True, check=True, stdout=subprocess.DEVNULL)
    open(f"/tmp/{k}.pdf", "wb").write(b)
    return subprocess.run(["pdftotext", "-layout", f"/tmp/{k}.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")


def sonde(R):
    P = R.Poli(); soc = r"(?i)\b(?:limited|ltd|p/l|pvt)\b"
    R.r2().download_file("openfirm-site", "_state/europe/zw/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
    print(len(a), a["source"].value_counts().to_dict(), a["statut"].value_counts().to_dict(), a["individuelle"].value_counts(dropna=False).to_dict(), a["numero"].str[:5].value_counts().head(4).to_dict(), a["date_debut"].max(), a.columns.tolist(), flush=True)
    try:
        print(R.r2_json("zw/stats.json"))
    except Exception as x:
        print(x)
    print(a["nom"].head(6).tolist(), a["ville"].value_counts().head(12).to_dict())
    c, e, b = P.lire("https://zilslib.co.zw/wp-content/uploads/2026/09/Government-Gazette-Vol.-66-Extraordinary-PRAZ-Approved-List-4.9.26.pdf"); t = _pdf(b); L = [l for l in t.split("\n") if l.strip()]
    sans = lambda l: re.sub(r"\S+@\S+", "@", re.sub(r"\+?\d{9,}", "TEL", l))[:170]
    for i in (12, 9000, 20000, 33000, len(L) - 30):
        print("--", i); print("\n".join(sans(l) for l in L[i:i + 28]), flush=True)
    print("TITRES", R.pd.Series([l.strip()[:110] for l in L if not re.match(r"\s*\d+\s", l) and "@" not in l and len(l.strip()) > 12 and not re.search(soc, l)]).value_counts().head(70).to_dict(), flush=True)
    for u in ("https://www.zera.co.zw/liquid-fuels-licensees/", "https://www.zera.co.zw/lpg-licensees/", "https://ipec.co.zw/regulated-entities/", "https://ipec.co.zw/regulated-entities-2/", "https://portal.mcaz.co.zw/licensing-establishment-li/", "https://www.praz.org.zw/debarment-list/"):
        try:
            c, e, b = P.lire(u); h = b.decode("utf-8", "replace"); T = re.findall(r"(?s)<table.*?</table>", h)
            print("==", u, c, len(b), len(T))
            for x in T[:6]:
                l = re.findall(r"(?s)<tr.*?</tr>", x); print("  ", len(l), [[re.sub(r"<[^>]+>|\s+", " ", k).strip()[:40] for k in re.findall(r"(?s)<t[dh].*?</t[dh]>", y)] for y in l[:4]], flush=True)
            if len(T) == 0 or "ipec" in u:
                print([(k[-130:], re.sub(r"<[^>]+>|\s+", " ", v).strip()[:50]) for k, v in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', h) if re.search(r"(?i)pdf|xls|list|licens|premis|insur|broker", k + v)][:30])
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:150], flush=True)
    for u in ("https://www.hpa.co.zw/", "https://www.zimbabwetourism.net/", "https://www.ama.co.zw/", "https://www.paab.org.zw/", "https://www.eac.co.zw/", "https://lawsociety.org.zw/", "https://www.caaz.co.zw/", "https://www.zncc.co.zw/", "https://www.czi.co.zw/", "https://www.ctc.co.zw/", "https://www.zimbabweyellowpages.com/", "https://www.zida.gov.zw/", "https://www.zimdef.org.zw/", "https://www.bcc.co.zw/", "https://www.hararecity.co.zw/", "https://www.veritaszim.net/taxonomy/term/3", "https://www.deedsoffice.gov.zw/", "https://egp.praz.org.zw/", "https://www.zimconnect.gov.zw/", "https://www.zela.org/", "https://www.zimeye.net/", "https://www.zcfu.org.zw/"):
        try:
            c, e, b = P.lire(u, timeout=30); h = b.decode("utf-8", "replace")
            G = [(re.sub(r"<[^>]+>|\s+", " ", v).strip()[:45], k[:120]) for k, v in re.findall(r'(?s)<a[^>]+href="([^"#]+)"[^>]*>(.*?)</a>', h)]
            print("==", u, c, len(b), list(dict.fromkeys(g for g in G if re.search(r"(?i)regist|list|member|licen|director|firms|operator|institution|award|merchant", " ".join(g))))[:14], flush=True)
        except Exception as x:
            print("==", u, type(x).__name__, str(x)[:110], flush=True)

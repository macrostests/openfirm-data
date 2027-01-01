"""Brunei : avis de radiation du registre (ROCBN, ministère des Finances) et listes officielles."""
import re, subprocess, urllib.parse, html as H


def liens(x, base):
    r = []
    for h, t in re.findall(r'(?is)<a[^>]+href=["\']([^"\']+)["\'][^>]*>(.*?)</a>', x):
        r.append((urllib.parse.urljoin(base, H.unescape(h)), re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", t))).strip()[:90]))
    return list(dict.fromkeys(r))


def sonde(R):
    import json
    P = R.Poli()
    def lis(u, **k):
        try:
            c, e, b = P.lire(u, **k); print(f"## {u[:150]} : {c} {e.get('Content-Type')} {len(b)} ; total {e.get('X-WP-Total')}", flush=True); return b if c == 200 else b""
        except Exception as x:
            print(f"## {u[:130]} : {type(x).__name__} {str(x)[:120]}", flush=True); return b""
    tx = lambda b: re.sub(r"\s+", " ", H.unescape(re.sub(r"(?s)<(script|style|nav|header|footer).*?</\1>|<[^>]+>", " ", b.decode("utf-8", "replace") if isinstance(b, bytes) else b)))
    subprocess.run("which pdftotext || (sudo apt-get update -qq && sudo apt-get install -yqq poppler-utils)", shell=True, stdout=subprocess.DEVNULL)
    for u in ("https://www.mof.gov.bn/footer_termsandcondition/", "https://www.bdcb.gov.bn/terms-of-use", "https://www.mod.gov.bn/"):
        b = tx(lis(u)); print(len(b)); [print("   ", b[max(0, m.start() - 250):m.start() + 350]) for m in list(re.finditer(r"(?i)intellectual property|copyright|reproduc|scrap|automat|hak cipta|terma", b))[:5]]
    x = lis("https://www.mod.gov.bn/").decode("utf-8", "replace"); print([q for q in liens(x, "https://www.mod.gov.bn/") if re.search("(?i)terma|terms|penafian|syarat|syarikat|kontraktor|abci|daftar", q[0] + q[1])])
    for h, qs in (("https://www.agc.gov.bn", ("struck", "strik", "register of companies", "GN-")), ("https://www.mod.gov.bn", ("SENARAI", "daftar", "pembekal"))):
        for q in qs:
            z = lis(f"{h}/wp-json/wp/v2/media?per_page=100&_fields=source_url&search={urllib.parse.quote(q)}")
            try:
                print("  ", [v["source_url"].split("uploads/")[-1][:110] for v in json.loads(z)][:45])
            except Exception as e:
                print("  ", type(e).__name__); break
    for f in ("PEMBINA", "KONTRAKTOR-1", "PEMBEKAL-1", "PENGIKLAN"):
        b = lis(f"https://www.mod.gov.bn/wp-content/uploads/2026/03/SENARAI-SYARIKAT-{f}.pdf")
        if b[:4] != b"%PDF":
            continue
        open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", "-layout", "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace"); l = [q for q in t.split("\n") if q.strip()]
        print(t.count("\f"), "pages", len(l), "lignes ; SDN", len(re.findall(r"(?i)\bS(?:dn|endirian)\b", t))); print("\n".join(q[:220] for q in l[:16] + ["..."] + l[len(l) // 2:len(l) // 2 + 10] + ["..."] + l[-4:]))
    for f in ("LOCAL-COMPANIES", "1-Registration-Of-Comp", "2-Newly-Reg"):
        for v in [v for v in json.loads(lis("https://www.data.gov.bn/wp-json/wp/v2/media?per_page=100&_fields=source_url&search=compan") or b"[]") if v["source_url"].split("/")[-1].startswith(f)]:
            b = lis(v["source_url"])
            if b[:2] == b"PK":
                open("/tmp/a.xlsx", "wb").write(b)
                for n, d in R.pd.read_excel("/tmp/a.xlsx", sheet_name=None, header=None, dtype=str).items():
                    print(n, d.shape); print(d.tail(9).to_string(max_colwidth=40)[:2200])

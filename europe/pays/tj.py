"""Tadjikistan : registre d'État unique des personnes morales (comité fiscal), marchés publics, licences."""
import re, html as H, urllib.parse

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()


def sonde(R):   # cause exacte de chaque « illisible » : robots.txt seul, une demande par hôte
    import urllib.request, urllib.error, socket, ssl, subprocess
    for h in ("registry.andoz.tj", "eprocurement.gov.tj", "ijozat.tj", "tpp.tj"):
        try:
            print("==", h, socket.gethostbyname(h))
            with urllib.request.urlopen(urllib.request.Request(f"https://{h}/robots.txt", headers=R.UA), timeout=45) as r:
                print("  ", r.status, r.headers.get("Content-Type"), r.read(3000).decode("utf-8", "replace"))
        except urllib.error.HTTPError as x:
            print("   HTTP", x.code, x.headers.get("Server"), x.read(300))
        except Exception as x:
            print("  ", type(x).__name__, str(x)[:300])
            if "CERT" in str(x).upper():
                s = subprocess.run(f"echo | timeout 40 openssl s_client -connect {h}:443 -servername {h} -showcerts 2>/dev/null | grep -E '^ *[0-9]+ s:|^ *i:|NotAfter|Verif'", shell=True, capture_output=True, text=True).stdout; print(s)
    P = R.Poli()
    for u in ("https://nbt.tj/en/banking_system/banks.php", "https://nbt.tj/en/banking_system/non_bank.php", "https://nbt.tj/en/banking_system/fondhoi_karzii_khurd.php", "https://nbt.tj/en/banking_system/audit_list.php"):
        try:
            c, e, b = P.lire(u, timeout=60); x = b.decode("utf-8", "replace"); L = [[txt(t) for t in re.findall(r"(?s)<t[dh][^>]*>(.*?)</t[dh]>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]
            print(u, c, len(b), "lignes", len(L), L[:3])
        except Exception as z:
            print(u, type(z).__name__, str(z)[:200])
    for u in ("https://tajtrade.tj/?l=ru", "https://tajtrade.tj/menu/46?l=ru"):
        c, e, b = P.lire(u); x = b.decode("utf-8", "replace"); print(u, [(a, txt(t)[:80]) for a, t in re.findall(r'(?s)<a[^>]*href="([^"#]+)"[^>]*>(.*?)</a>', x) if re.search(r"(?i)реестр|список|экспорт[её]р|предприяти|компани|брокер|каталог|menu", a + txt(t))][:50])

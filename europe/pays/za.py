"""Afrique du Sud : listes publiées par le CIPC (registre des sociétés)."""
import re, json, time, urllib.request, urllib.error, html as H
B = "https://www.cipc.co.za"


def _lire(R, u, t=120):
    if not R.permis(u):
        raise RuntimeError("interdit par robots.txt : " + u)
    time.sleep(1.2)
    with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=t) as r:
        return r.read().decode("utf-8", "replace")


def sonde(R):
    try:
        print("[robots]", _lire(R, B + "/robots.txt")[:600].replace("\n", " | "), flush=True)
    except Exception as e:
        print("[robots]", type(e).__name__, str(e)[:100], flush=True)
    F = {}
    for u in ("/?page_id=4745", "/", "/?page_id=4447", "/wp-sitemap.xml", "/sitemap_index.xml", "/wp-json/wp/v2/pages?per_page=100&_fields=id,link,title", "/wp-json/wp/v2/pages?per_page=100&page=2&_fields=id,link,title",
              "/wp-json/wp/v2/pages?per_page=100&page=3&_fields=id,link,title", "/wp-json/wp/v2/media?per_page=100&search=list&_fields=source_url,date", "/wp-json/wp/v2/media?per_page=100&search=xlsx&_fields=source_url,date",
              "/wp-json/wp/v2/media?per_page=100&mime_type=application/vnd.openxmlformats-officedocument.spreadsheetml.sheet&_fields=source_url,date"):
        try:
            x = _lire(R, B + u)
        except urllib.error.HTTPError as e:
            print(f"[page] {u} : HTTP {e.code}", flush=True)
            if e.code in (403, 429):
                break
            continue
        except Exception as e:
            print(f"[page] {u} : {type(e).__name__} {str(e)[:150]}", flush=True); continue
        x2 = x.replace("\\/", "/"); print(f"[page] {u} : {len(x)} car. ; captcha {'captcha' in x.lower()}", flush=True)
        if "/pages?" in u:
            print("   " + " ; ".join(f"{p['id']} {H.unescape(p['title']['rendered'])[:60]}" for p in json.loads(x)), flush=True)
        for m in re.findall(r"""https?://[^"'<>\s]+?[.](?:xlsx?|zip|csv|pdf|xlsb|7z|rar)\b""", x2):
            if m not in F and (not m.lower().endswith("pdf") or "4745" in u or re.search(r"(?i)list|dereg|entit", m)):
                F[m] = u; print("   fichier", m, flush=True)
        if "4745" in u:
            t = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", x))); i = t.lower().find("beneficial"); print("   texte", t[max(0, i - 300):i + 2500], flush=True)
            print("   liens", [q for q in re.findall(r'href="([^"]+)"', x2) if not re.search(r"cipc[.]co[.]za/(wp-|$)|facebook|twitter", q)][:120], flush=True)


def recolte(R):
    raise RuntimeError("à écrire")

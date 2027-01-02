"""Russie : données de recherche sous licence libre sur les entreprises (registre des petites et moyennes entreprises du fisc)."""
import json, re, html as H, urllib.parse


def page(P, R, u, n=700, maxi=None):
    try:
        c, e, b = P.lire(u, timeout=90, maxi=maxi)
        t = b.decode("utf-8", "replace"); print(f"== {u} HTTP {c} {len(b)} o {e.get('Content-Type')} long {e.get('Content-Length')} {e.get('Content-Disposition')}", flush=True)
        x = re.sub(r"\s+", " ", re.sub(r"(?s)<script.*?</script>|<style.*?</style>|<[^>]+>", " ", H.unescape(t))) if "html" in str(e.get("Content-Type")) else t
        print("  ", x[:n], flush=True)
        return t
    except R.Refus as x:
        print("REFUS", u, x, flush=True)
    except Exception as x:
        print("ERR", u, type(x).__name__, str(x)[:150], flush=True)
    return ""


def sonde(R):
    P = R.Poli(); b = "https://data.rcsi.science"
    page(P, R, b + "/robots.txt", 500)
    t = page(P, R, b + "/data-catalog/datasets/205/", 2500)
    L = sorted(set(re.findall(r"""(?:href|src|action|data-[a-z-]+)=["']([^"']+)["']""", t)))
    for l in [l for l in L if re.search(r"(?i)download|file|205|csv|zip|api|licen|term|rule|polic|agree|соглаш|\.js|storage", l)][:50]:
        print("   ", l[:200], flush=True)
    for d in ("10.5281/zenodo.14622209",):
        pass
    page(P, R, "https://zenodo.org/api/records/10718808", 900)
    for q in ("egrul", "russian companies", "rmsp", "russian sme", "inn ogrn", "юридические лица", "юрлица", "ЕГРЮЛ"):
        t = page(P, R, "https://huggingface.co/api/datasets?limit=40&search=" + urllib.parse.quote(q), 0)
        try:
            print("   ", q, [(x["id"], x.get("downloads"), [g for g in x.get("tags", []) if "license" in g]) for x in json.loads(t)][:25], flush=True)
        except Exception as x:
            print("   ", type(x).__name__, flush=True)

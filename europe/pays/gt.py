"""Guatemala : listes officielles d'entreprises."""
import collections, html as H, json, re, urllib.parse


def liens(t, u):
    return sorted({(re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", H.unescape(b))).strip()[:50], urllib.parse.urljoin(u, H.unescape(a))[:170]) for a, b in re.findall(r'(?s)<a[^>]+href=["\']([^"\'#]+)["\'][^>]*>(.*?)</a>', t)})


def essai(P, u, f, **k):
    try:
        c, e, b = P.lire(u, timeout=60, **k); print(f"[gt] {u[:170]} HTTP {c} {e.get('Content-Type')} {len(b)}", flush=True)
        if c == 200:
            f(b)
        return b if c == 200 else None
    except Exception as x:
        print(f"[gt] {u[:170]} {type(x).__name__} {str(x)[:140]}", flush=True)


def page(u, motif=None, n=70):
    def f(b):
        t = b.decode("utf-8", "replace"); L = liens(t, u); print("   titre", re.findall(r"(?s)<title[^>]*>(.*?)</title>", t)[:1], len(L), "liens", [x for x in L if not motif or re.search(motif, " ".join(x), re.I)][:n], "scripts", re.findall(r'<script[^>]+src=["\']([^"\']+)', t)[-6:], flush=True)
    return f


def ckan(b):
    j = json.loads(b); r = j["result"]; print("   total", r["count"], flush=True)
    for d in r["results"]:
        print("   -", d.get("name", "")[:90], "|", (d.get("organization") or {}).get("name"), "|", d.get("license_id"), "|", [(x.get("format"), x.get("size"), (x.get("name") or "")[:40], (x.get("url") or "")[-90:]) for x in d.get("resources", [])][:3], flush=True)


def noms(u, m=None, n=200):   # adresses seules, compactes
    def f(b):
        t = b.decode("utf-8", "replace"); L = sorted({(x[0][:45], x[1].replace("https://", "")) for x in liens(t, u) if not m or re.search(m, " ".join(x), re.I)})
        for i in range(0, min(len(L), n), 6):
            print("   ", " | ".join(f"{a} > {c}" for a, c in L[i:i + 6]), flush=True)
    return f


def wp(b):
    for d in json.loads(b):
        print("   ", (d.get("date") or "")[:10], d.get("mime_type") or d.get("subtype") or d.get("type"), H.unescape((d.get("title") or {}).get("rendered", "") if isinstance(d.get("title"), dict) else str(d.get("title")))[:80], (d.get("source_url") or d.get("url") or d.get("link") or "").replace("https://", "")[:150], flush=True)


def sonde(R):
    P = R.Poli()
    essai(P, "https://portal.sat.gob.gt/robots.txt", lambda b: print(b.decode()[:600]))
    essai(P, "https://portal.sat.gob.gt/portal/", noms("https://portal.sat.gob.gt/portal/", r"list|retenci|contribuyent|omiso|descarg|estad|regist|autoriz|import|export|aduan|transpar|informaci|especial"))
    S = "https://portal.sat.gob.gt/portal/wp-json/wp/v2/"
    for q in ("listado", "agentes de retencion", "contribuyentes especiales", "omisos", "no autorizados", "NIT", "importadores", "emisores", "inactivos", "cancelados"):
        essai(P, S + "media?per_page=40&_fields=date,mime_type,title,source_url&search=" + urllib.parse.quote(q), wp)
    for h in ("https://principal.registromercantil.gob.gt/", "https://www.registromercantil.gob.gt/datos-estadisticos/", "https://www.registromercantil.gob.gt/informacion-publica/", "https://eportal.registromercantil.gob.gt/"):
        essai(P, h, noms(h, n=90))
    essai(P, "https://principal.registromercantil.gob.gt/wp-json/wp/v2/media?per_page=60&_fields=date,mime_type,title,source_url", wp)
    M = "https://www.mineco.gob.gt/"; essai(P, M, noms(M))
    essai(P, "https://www.inguat.gob.gt/", noms("https://www.inguat.gob.gt/", r"regist|direct|informaci|empresa|transpar|estad"))
    for q in ("listado", "empresas", "hospedaje", "agencias de viaje", "registro", "directorio"):
        essai(P, "https://inguat.gob.gt/wp-json/wp/v2/media?per_page=40&_fields=date,mime_type,title,source_url&search=" + urllib.parse.quote(q), wp)
    for h in ("https://www.mspas.gob.gt/", "https://www.maga.gob.gt/", "https://www.diaco.gob.gt/", "https://www.marn.gob.gt/", "https://www.igssgt.org/", "https://www.mintrabajo.gob.gt/", "https://export.com.gt/", "https://www.bvnsa.com.gt/", "https://www.registrospropiedadintelectual.gob.gt/", "https://www.rpi.gob.gt/", "https://www.camaradecomercio.org.gt/", "https://ccg.com.gt/", "https://www.industriaguate.com/", "https://dca.gob.gt/", "https://www.dgac.gob.gt/", "https://www.cnee.gob.gt/", "https://inacop.gob.gt/", "https://www.ingecop.gob.gt/", "https://conred.gob.gt/", "https://www.minfin.gob.gt/"):
        essai(P, h, noms(h, r"list|direct|empres|registr|establecim|licenc|autoriz|estad|socios|agremiad|cooperat|abiert", 60))


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

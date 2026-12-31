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


def sonde(R):
    P = R.Poli()
    for q in ("empresas", "proveedores", "NIT", "sociedades", "establecimientos", "registro mercantil", "contribuyentes", "licencias"):
        essai(P, "https://datos.gob.gt/api/3/action/package_search?rows=25&q=" + urllib.parse.quote(q), ckan)
    for q in ("proveedores", "NIT", "adjudicaciones", "empresas"):
        essai(P, "https://datos.minfin.gob.gt/api/3/action/package_search?rows=25&q=" + urllib.parse.quote(q), ckan)
    for u, m in (("https://www.guatecompras.gt/", None), ("https://www.guatecompras.gt/proveedores/busquedaProvee.aspx", None), ("https://ocds.guatecompras.gt/", None), ("https://www.registromercantil.gob.gt/", None), ("https://portal.sat.gob.gt/portal/", r"list|retenci|contribuyent|omiso|descarg|estad|registro|autoriz"),
                 ("https://www.mineco.gob.gt/", r"maquila|empres|calific|list|zona|direct|abiert"), ("https://www.sib.gob.gt/", r"entidad|list|supervis"), ("https://www.inguat.gob.gt/", r"direct|empres|registr|list|servicios"),
                 ("https://www.mem.gob.gt/", r"list|empres|estacion|licenc|catastro"), ("https://sit.gob.gt/", r"list|operador|registr"), ("https://www.ine.gob.gt/", r"direct|empres"), ("https://agn.gt/lanzan-directorio-comercial-de-empresas-proveedoras-del-estado/", r"direct|proveed|guatecompras"),
                 ("https://portal.sat.gob.gt/portal/robots.txt", None)):
        essai(P, u, page(u, m))
    for q in ("guatemala companies", "guatemala empresas", "guatemala nit", "guatecompras", "registro mercantil guatemala", "guatemala business"):
        essai(P, "https://huggingface.co/api/datasets?limit=30&search=" + urllib.parse.quote(q), lambda b: print("   ", [x["id"] for x in json.loads(b)], flush=True))
    for q in ("guatecompras", "guatemala empresas", "guatemala nit", "registro mercantil guatemala", "guatemala companies"):
        essai(P, "https://api.github.com/search/repositories?per_page=30&q=" + urllib.parse.quote(q), lambda b: print("   ", [(x["full_name"], x["size"], (x["license"] or {}).get("spdx_id"), (x["description"] or "")[:60]) for x in json.loads(b)["items"]], flush=True))
    for q in ('guatemala AND (empresas OR companies OR firms) AND resource_type.type:dataset', "guatecompras"):
        essai(P, "https://zenodo.org/api/records?size=25&q=" + urllib.parse.quote(q), lambda b: print("   ", [(x["id"], x["metadata"]["title"][:80], (x["metadata"].get("license") or {}).get("id")) for x in json.loads(b)["hits"]["hits"]], flush=True))


def recolte(R):
    raise RuntimeError("gt : pas encore de source")

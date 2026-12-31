"""Venezuela : le registre du commerce (SAREN) n'a pas de consultation ouverte. Essai des listes officielles d'entreprises."""
import io, re, json, time, urllib.parse


def voir(R, P, u, liens=r"(?i)empres|contrat|provee|regist|listad|consult|autoriz|operador|\.pdf|\.xls|\.csv|\.ods|busc", n=45, muet=False, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 45), **k)
    except R.Refus as x:
        print(f"[ve] {u} : REFUS {x}", flush=True); return b""
    except Exception as x:
        print(f"[ve] {u} : {type(x).__name__} {str(x)[:110]}", flush=True); return b""
    t = b.decode("utf-8", "replace"); ti = re.search(r"(?is)<title[^>]*>(.*?)</title>", t)
    print(f"[ve] {u} : {c} {e.get('Content-Type')} {len(b)} o ; {(ti.group(1).strip()[:90] if ti else '')} ; RIF {len(re.findall(r'[JG]-?[0-9]{8}-?[0-9]', t))}", flush=True)
    if not muet and c == 200:
        L = [q for q in dict.fromkeys(re.findall(r'''(?:href|action|src)=["']([^"'#]+)''', t)) if re.search(liens, q) and not re.search(r"\.(?:css|png|jpe?g|svg)|wp-includes|wp-content/(?:plugins|themes)", q)]
        if L:
            print("     liens", len(L), [q[:130] for q in L[:n]], flush=True)
        F = re.findall(r'''<(?:input|select)[^>]*name=["']([^"']+)''', t)
        F and print("     champs", F[:25], flush=True)
    return b


def sonde(R):
    P = R.Poli()
    try:
        R.r2().download_file("openfirm-site", "_state/europe/ve/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print("[ve] base actuelle", len(a), a["source"].value_counts().to_dict(), "formes", a["numero"].map(R.masque).value_counts().head(5).to_dict(), flush=True)
    except Exception as x:
        print("[ve] base actuelle", type(x).__name__, str(x)[:100], flush=True)
    for u in ("http://rncenlinea.snc.gob.ve/", "http://rncenlinea.snc.gob.ve/reportes/resumen_inscritos", "https://www.snc.gob.ve/", "https://www.bcv.org.ve/", "https://www.bcv.org.ve/system/files/resultadosubasta/no_adjudicados_subasta_cs-so-005-17.pdf",
              "http://www.cencoex.gob.ve/", "https://www.sudeban.gob.ve/", "https://www.sudeaseg.gob.ve/", "https://www.sunaval.gob.ve/", "https://www.conatel.gob.ve/", "https://www.inac.gob.ve/", "https://www.mintur.gob.ve/",
              "https://www.bolsadecaracas.com/", "https://www.conindustria.org/", "https://fedecamaras.org.ve/", "https://www.camaradecaracas.com/", "https://www.cavidea.org/", "https://www.cavecol.org/", "https://www.venamcham.org/",
              "http://www.gacetaoficial.gob.ve/", "http://www.tsj.gob.ve/gaceta-oficial", "http://www.saren.gob.ve/", "https://www.seniat.gob.ve/", "http://www.sapi.gob.ve/", "https://sapi.gob.ve/", "http://www.inea.gob.ve/", "https://www.sunagro.gob.ve/", "https://www.ivss.gob.ve/", "http://www.ivss.gov.ve/", "https://www.inces.gob.ve/",
              "http://www.ine.gob.ve/", "http://www.ine.gov.ve/", "https://www.mincomercionacional.gob.ve/", "https://www.sacs.gob.ve/", "http://www.sencamer.gob.ve/", "https://www.sundde.gob.ve/", "https://www.bancoex.gob.ve/", "https://www.vuce.gob.ve/", "http://www.insai.gob.ve/", "https://www.vicepresidencia.gob.ve/", "https://siex.gob.ve/", "https://www.intt.gob.ve/", "https://datos.gob.ve/"):
        voir(R, P, u)
    for q in ("venezuela empresas", "venezuela rif", "cadivi", "cencoex", "rnc venezuela contratistas", "seniat rif", "venezuela companies"):
        b = voir(R, P, "https://api.github.com/search/repositories?per_page=30&q=" + urllib.parse.quote(q), muet=True)
        try:
            print("   ", [(x["full_name"], x["size"], (x.get("license") or {}).get("spdx_id"), (x["description"] or "")[:70]) for x in json.loads(b)["items"]], flush=True)
        except Exception:
            pass
        b = voir(R, P, "https://huggingface.co/api/datasets?limit=30&search=" + urllib.parse.quote(q), muet=True)
        try:
            print("    HF", [x["id"] for x in json.loads(b)], flush=True)
        except Exception:
            pass
        b = voir(R, P, "https://zenodo.org/api/records?size=15&type=dataset&q=" + urllib.parse.quote(q), muet=True)
        try:
            print("    ZEN", [(x["id"], x["metadata"]["title"][:80], (x["metadata"].get("license") or {}).get("id")) for x in json.loads(b)["hits"]["hits"]], flush=True)
        except Exception:
            pass
    for q in ("venezuela empresas", "cadivi", "venezuela companies"):
        b = voir(R, P, "https://data.humdata.org/api/3/action/package_search?rows=20&q=" + urllib.parse.quote(q), muet=True)
        try:
            print("    HDX", [(x["title"][:80], x.get("license_id")) for x in json.loads(b)["result"]["results"]], flush=True)
        except Exception:
            pass


def recolte(R):
    raise RuntimeError("ve : pas de source")

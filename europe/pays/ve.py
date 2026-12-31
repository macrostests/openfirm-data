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
    import urllib.request
    for h in ("http://rncenlinea.snc.gob.ve", "https://rncenlinea.snc.gob.ve", "http://www.snc.gob.ve", "https://www.bcv.org.ve", "https://bcv.org.ve", "http://www.cencoex.gob.ve", "http://www.cadivi.gob.ve", "https://www.sunaval.gob.ve", "http://www.sunaval.gob.ve", "https://www.bolsadecaracas.com", "http://www.saren.gob.ve",
              "https://www.seniat.gob.ve", "http://www.seniat.gob.ve", "http://www.inea.gob.ve", "http://www.sunagro.gob.ve", "http://www.ine.gob.ve", "http://www.sencamer.gob.ve", "http://www.bancoex.gob.ve", "http://www.vuce.gob.ve", "http://siex.gob.ve", "http://datos.gob.ve", "http://www.minec.gob.ve", "http://www.pdvsa.com", "http://www.contraloria.gob.ve", "http://www.cgr.gob.ve"):
        try:
            time.sleep(1.2)
            with urllib.request.urlopen(urllib.request.Request(h + "/robots.txt", headers=R.UA), timeout=25) as r:
                print("[robots]", h, r.status, r.headers.get("Content-Type"), len(r.read(5000)), flush=True)
        except Exception as x:
            print("[robots]", h, type(x).__name__, str(x)[:120], flush=True)
    W = dict(liens=r"(?i)empres|contrat|provee|regist|listad|consult|autoriz|operador|\.pdf|\.xls|\.csv|\.ods|busc|habilit|sociedad|corretaj|reasegur|api/|page|directorio|afiliad|miembro|camara", n=70)
    for u in ("https://www.sudeaseg.gob.ve/otros-registros", "https://www.sudeaseg.gob.ve/api/access", "https://sudeban.gob.ve/index.php/registro-proveedores-puntos-de-venta/", "https://sudeban.gob.ve/index.php/operadores-cambiarios-fronterizos/", "https://www.sudeban.gob.ve/", "https://www.conatel.gob.ve/",
              "https://sistemas.sacs.gob.ve/consultas/importaciones", "https://sistemas.sacs.gob.ve/consultas/alimento", "https://sistemas.sacs.gob.ve/consultas/clv", "https://sistemas.sacs.gob.ve/titulos/clv_sacs/modulos/empresas/", "http://www.insai.gob.ve/", "http://www.insai.gob.ve/contrataciones-publicas", "https://www.mintur.gob.ve/",
              "https://www.camaradecaracas.com/", "https://www.conindustria.org/", "https://fedecamaras.org.ve/", "https://www.cavecol.org/", "https://www.venamcham.org/", "https://www.inac.gob.ve/", "https://www.intt.gob.ve/", "https://www.inces.gob.ve/", "https://www.sundde.gob.ve/", "https://sapi.gob.ve/", "https://www.sudeaseg.gob.ve/"):
        voir(R, P, u, **({**W, "liens": "."} if "sudeaseg" in u or "sudeban" in u or "conatel" in u or "mintur" in u or "camarade" in u else W))
    b = voir(R, P, "http://www.gacetaoficial.gob.ve/?" + urllib.parse.urlencode({"texto": "contribuyentes especiales RIF"}), liens=r"gacetas?/|page|pdf", n=20)
    for q in ("cadivi rif filename:csv",):
        pass
    for rep in ("ovedatos/Data-Cadivi-2004-2012", "phillipadsmith/cadivi", "backgroundcheck/ve_cmp_list"):
        b = voir(R, P, f"https://api.github.com/repos/{rep}", muet=True)
        try:
            j = json.loads(b); print("   ", rep, j["license"], j["pushed_at"], j["homepage"], j["description"][:200], flush=True)
            t = json.loads(voir(R, P, f"https://api.github.com/repos/{rep}/git/trees/{j['default_branch']}?recursive=1", muet=True)); print("   ", [(x["path"], x.get("size")) for x in t["tree"]][:40], flush=True)
        except Exception as x:
            print("   ", type(x).__name__, flush=True)


def recolte(R):
    raise RuntimeError("ve : pas de source")

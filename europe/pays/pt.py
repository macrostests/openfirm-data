"""Portugal : listes officielles ouvertes d'entreprises, réunies par NIF/NIPC."""
import io, json, os, re, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, n=3000000, h=None):
    try:
        if not R.permis(u):
            return "robots", b"", {}
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(h or {})}), timeout=60) as r:
            return r.status, r.read(n), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, b"", {}
    except Exception as e:
        return type(e).__name__ + " " + str(e)[:80], b"", {}


def sonde(R):
    pd = R.pd
    R.r2().download_file("openfirm-site", "_state/europe/pt/entreprises.parquet", "/tmp/b.parquet"); b = pd.read_parquet("/tmp/b.parquet")
    print("[pt] base", len(b), {c: int(b[c].notna().sum()) for c in b.columns}, b["source"].value_counts().to_dict(), b["licence"].value_counts().to_dict(), "formes de numéro", b["numero"].fillna("").str.replace(r"\d", "9", regex=True).str.replace(r"[A-Za-z]", "a", regex=True).value_counts().head(8).to_dict(), "1er chiffre", b["numero"].fillna("").str[0].value_counts().head(12).to_dict())
    vus = {}
    for q in ("empresas", "NIF", "NIPC", "entidades", "beneficiários", "PRR", "Portugal 2020", "Portugal 2030", "contratos", "alvará", "sociedades", "registo comercial", "alojamento local", "empreendimentos turísticos", "agentes de animação turística", "agências de viagens", "transportadores", "licenciamento", "estabelecimentos", "operadores", "certificados", "devedores", "fornecedores", "subvenções", "pagamentos", "PME", "indústria", "associações", "marcas", "farmácias", "saúde estabelecimentos", "importadores", "exportadores", "startups", "layoff", "beneficiários efetivos", "IPSS", "cooperativas", "fundações", "seguros mediadores", "imobiliárias"):
        for p in (1, 2):
            s, d, _ = lire(R, f"https://dados.gov.pt/api/1/datasets/?q={urllib.parse.quote(q)}&page_size=50&page={p}", 20000000); time.sleep(1)
            if s != 200:
                print("[pt] dados.gov", q, s); break
            j = json.loads(d); L = j["data"]
            for x in L:
                x["_q"] = q; vus.setdefault(x["id"], x)
            if len(L) < 50:
                break
    print("[pt] jeux", len(vus))
    for x in vus.values():
        o = (x.get("organization") or {}).get("name") or ""; rs = x.get("resources") or []; rs = rs.get("total") if isinstance(rs, dict) else len(rs)
        if re.search(r"(?i)^instituto nacional de estat", o):
            continue
        print("[jeu]", x.get("slug", "")[:70], "|", o[:30], "|", rs, "|", x.get("license"), "|", str(x.get("last_modified"))[:10])


def recolte(R):
    raise RuntimeError("pt : pas prêt")

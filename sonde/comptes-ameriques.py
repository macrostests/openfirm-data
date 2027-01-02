"""Sonde du lot « comptes des Amériques » : bases présentes, statut des sources, colonnes, licence, forme des numéros. Aucune ligne de données n'est montrée."""
import csv, io, json, re, sys, time, urllib.parse, urllib.request, zipfile
sys.path.insert(0, "europe")
UA = {"User-Agent": "Mozilla/5.0 (compatible; open-data-reader)"}


def o(u, n=None, t=90):
    with urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=t) as r:
        return r.status, r.headers, r.read(n) if n else r.read()


def essai(nom, f):
    try:
        print("##", nom, f(), flush=True)
    except Exception as e:
        print("##", nom, "ÉCHEC", type(e).__name__, getattr(e, "code", ""), str(getattr(e, "reason", ""))[:80], flush=True)
    time.sleep(1)


def bases():
    import duckdb
    from comptes import SEAU, RACINE, r2
    s3, c = r2(), duckdb.connect()
    cles = [x["Key"] for p in s3.get_paginator("list_objects_v2").paginate(Bucket=SEAU, Prefix=RACINE) for x in p.get("Contents", [])]
    for cc in "cl pe mx ar bo uy py cr pa do gt sv hn ni jm tt br co ec ca".split() + ["monde"]:
        L = [k[len(RACINE):] for k in cles if k.startswith(f"{RACINE}{cc}/") or k.startswith(f"{RACINE}{cc}-")]
        print("==", cc, [x for x in L if not x.endswith("_stats.json")][:70])
        for k in L:
            if re.fullmatch(rf"{cc}(-\w+)?/entreprises\.parquet", k):
                s3.download_file(SEAU, RACINE + k, "/tmp/b.parquet")
                col = [x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/b.parquet'").fetchall()]
                print("  ", k, c.execute("SELECT count(*) FROM '/tmp/b.parquet'").fetchone()[0], col)
                print("    numéros", c.execute("SELECT regexp_replace(CAST(numero AS VARCHAR), '[0-9]', '9', 'g') f, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 5").fetchall())
                for x in set(col) & {"individuelle", "source", "licence"}:
                    print("   ", x, c.execute(f"SELECT {x}, count(*) FROM '/tmp/b.parquet' GROUP BY 1 ORDER BY 2 DESC LIMIT 4").fetchall(), flush=True)


def ckan(b, q, n=12):
    j = json.loads(o(f"{b}/api/3/action/package_search?rows={n}&q={urllib.parse.quote(q)}")[2])["result"]
    return j["count"], [(p["name"], p.get("license_title"), [(r.get("format"), r["url"][-110:]) for r in p["resources"]][-3:]) for p in j["results"]]


def tete(u):
    s, h, b = o(u, 3000)
    x = b.decode("utf-8", "replace") if b"\xc3" in b else b.decode("latin-1")
    return s, h.get("Content-Type"), h.get("Content-Length"), x.split("\n")[0][:600] if "csv" in u or "csv" in str(h.get("Content-Type")) else b[:4]


def socrata(b, q):
    j = json.loads(o(f"https://api.us.socrata.com/api/catalog/v1?domains={b}&limit=40&q={urllib.parse.quote(q)}")[2])
    return [(x["resource"]["id"], x["resource"]["name"][:90], x["resource"]["type"], x["metadata"].get("license"), x["resource"]["updatedAt"][:10], x["resource"]["columns_name"][:0] or len(x["resource"]["columns_name"])) for x in j["results"]]


def liens(u, motif):
    s, h, b = o(u)
    L = list(dict.fromkeys(urllib.parse.urljoin(u, x) for x in re.findall(r'(?:href|src)="([^"]+)"', b.decode("utf-8", "replace")) if re.search(motif, x, re.I)))
    return s, len(b), len(L), L[:40]


def sources():
    for u, q in (("https://datosabiertos.gob.ec", "x"), ("https://www.datosabiertos.gob.pe", "x")):
        essai("robots " + u, lambda: o(u + "/robots.txt", 300)[2])
    essai("br ANS", lambda: liens("https://dadosabertos.ans.gov.br/FTP/PDA/demonstracoes_contabeis/", "20"))
    essai("br ANS cadop", lambda: liens("https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_ativas/", "csv"))
    essai("br ANS cadop -", lambda: liens("https://dadosabertos.ans.gov.br/FTP/PDA/operadoras_de_plano_de_saude_canceladas/", "csv"))
    essai("br IFDATA", lambda: o("https://olinda.bcb.gov.br/olinda/servico/IFDATA/versao/v1/odata/ListaDeRelatorio()?$format=json")[2][:1500])
    essai("br IFDATA cad", lambda: o("https://olinda.bcb.gov.br/olinda/servico/IFDATA/versao/v1/odata/IfDataCadastro(AnoMes=@AnoMes)?@AnoMes=202412&$top=1&$format=json")[2].decode()[:120])
    essai("br IFDATA meta", lambda: re.findall(r'Name="([^"]+)"', o("https://olinda.bcb.gov.br/olinda/servico/IFDATA/versao/v1/odata/$metadata")[2].decode()))
    essai("br SUSEP", lambda: tete("https://www2.susep.gov.br/menuestatistica/SES/download/BaseCompleta.zip"))
    essai("br SUSEP page", lambda: liens("https://www2.susep.gov.br/menuestatistica/SES/principal.aspx", "zip|csv|download|aspx"))
    for q in ("contab balancete", "financeir", "empreg"):
        essai("br ANEEL " + q, lambda: ckan("https://dadosabertos.aneel.gov.br", q))
    for x in ("CIA_ABERTA/DOC/FRE/DADOS", "CIA_ABERTA/DOC/ITR/DADOS", "FI/DOC/INF_DIARIO/DADOS", "FI/DOC/BALANCETE/DADOS", "FIDC/DOC/INF_MENSAL/DADOS", "FII/DOC/INF_MENSAL/DADOS", "FI/CAD/DADOS", "CIA_INCENT/CAD/DADOS", ""):
        essai("br CVM " + x, lambda: liens("https://dados.cvm.gov.br/dados/" + x + "/", r"zip|csv|/$"))
    for q in ("estatais", "empresas estatais balan", "financiamento operacoes", "subvencao"):
        essai("br Tesouro " + q, lambda: ckan("https://www.tesourotransparente.gov.br/ckan", q))
        essai("br BNDES " + q, lambda: ckan("https://dadosabertos.bndes.gov.br", q))
    essai("br renuncias", lambda: liens("https://portaldatransparencia.gov.br/download-de-dados/renuncias", "renunc|download"))
    essai("br DIRBI", lambda: liens("https://www.gov.br/receitafederal/pt-br/acesso-a-informacao/dados-abertos", "dirbi|benef|incent|renunc|csv|zip"))
    for q in ("estados financieros", "balance general", "grandes contribuyentes", "subsidios empresas beneficiarios", "supertransporte estados financieros", "superfinanciera", "entidades financieras"):
        essai("co " + q, lambda: socrata("www.datos.gov.co", q))
    for b, Q in {"https://datosabiertos.gob.ec": ("estados financieros", "balances", "contribuyentes", "incentivos"), "https://www.datosabiertos.gob.pe": ("estados financieros", "contribuyentes", "reactiva", "beneficiarios empresas"),
                 "https://datos.gob.cl": ("estados financieros", "corfo", "subsidio empresas", "beneficiarios empresas", "grandes contribuyentes", "sercotec"), "https://datos.gob.ar": ("estados contables", "balances", "beneficiarios empresas", "economia del conocimiento", "credito empresas", "cnv"),
                 "https://datos.produccion.gob.ar": ("empresas", "beneficiarios", "credito"), "https://catalogodatos.gub.uy": ("estados contables balances", "proyectos de inversion", "empresas subsidios", "contribuyentes"),
                 "https://www.datos.gob.mx": ("estados financieros", "apoyos empresas", "contribuyentes", "estimulo fiscal"), "https://datos.gob.do": ("estados financieros", "contribuyentes", "empresas incentivos", "bancos"), "https://www.datosabiertos.gob.pa": ("empresas", "bancos", "incentivos"), "https://www.datosabiertos.gob.do": ("empresas",),
                 "https://open.canada.ca/data": ("grants and contributions", "financial institutions balance sheet", "large corporations financial", "subsidies business recipients", "OSFI"), "https://www.donneesquebec.ca/recherche": ("subventions entreprises", "aide financière entreprises", "entreprises actionnaire"),
                 "https://open.alberta.ca": ("grants disclosure", "corporate"), "https://data.ontario.ca": ("grants", "transfer payments", "business support"), "https://catalogue.data.gov.bc.ca": ("grants recipients", "financial corporations")}.items():
        for q in Q:
            essai(b[8:] + " : " + q, lambda: ckan(b, q, 10))
    essai("ca grants", lambda: tete("https://open.canada.ca/data/dataset/432527ab-7aac-45b5-81d6-7597107a7013/resource/1d15a62f-5656-49ad-8c88-f40ce689d831/download/grants.csv"))


if __name__ == "__main__":
    for x in sys.argv[1:]:
        globals()[x]()

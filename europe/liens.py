"""OpenFirm Monde — sociétés propriétaires d'autres sociétés, publiées par les registres (30.12.2026).

Seulement les propriétaires qui sont des sociétés ou des entités : les personnes ne sont ni gardées ni comptées.
Sortie privée (R2) : _state/europe/<cc>/detentions.parquet et detentions_stats.json, mêmes colonnes que le Royaume-Uni, plus la part.
detenteur_id est rempli par le numéro officiel, jamais d'après le nom seul. Journal : totaux et libellés seulement.
Usage : python europe/liens.py br|cz|ee|lv|sk|tw|ua
"""
import csv, gzip, json, os, re, sys, time, urllib.parse, urllib.request, zipfile
import duckdb
from comptes import RACINE, SEAU, UA, r2, telecharger
import dirigeants   # masque aussi le détail des erreurs dans le journal

CHAMPS = ("societe", "detenteur", "numero", "pays_brut", "forme", "nature", "part", "depuis")
json_de = lambda u: json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=300).read())
vus = {}


def compter(genre, v):
    d = vus.setdefault(genre, {}); d[v] = d.get(v, 0) + 1


def estonie():
    """RIK, associés (osanikud), CC BY 4.0. Le numéro peut être étranger : le nom doit aussi concorder."""
    import ijson
    telecharger("https://avaandmed.ariregister.rik.ee/sites/default/files/avaandmed/ettevotja_rekvisiidid__osanikud.json.zip", "/tmp/ee.zip")
    with zipfile.ZipFile("/tmp/ee.zip") as z, z.open([x for x in z.namelist() if x.endswith(".json")][0]) as f:
        for e in ijson.items(f, "item"):
            for p in e.get("osanikud") or []:
                compter("type", p.get("isiku_tyyp"))
                if p.get("isiku_tyyp") != "J":
                    continue
                for k in p:
                    compter("champs", k)
                if p.get("lopp_kpv"):
                    continue
                d = p.get("algus_kpv") or ""
                if re.fullmatch(r"\d\d\.\d\d\.\d{4}", d):
                    d = "-".join(reversed(d.split(".")))
                yield (e.get("ariregistri_kood"), p.get("nimi_arinimi"), p.get("isikukood_registrikood") or p.get("valis_kood"), p.get("valis_kood_riik") or p.get("aadress_riik"),
                       None, p.get("isiku_roll_tekstina"), p.get("osaluse_protsent"), d)


def lettonie():
    """Uzņēmumu reģistrs (data.gov.lv, CC0) : associés de SIA et actionnaires de AS, entités seulement."""
    urls = {}
    for q in ("members", "stockholders", "dalībnieki", "akcionāri"):
        for p in json_de("https://data.gov.lv/dati/api/3/action/package_search?rows=50&q=" + urllib.parse.quote(q))["result"]["results"]:
            for r in p["resources"]:
                n = r["url"].rsplit("/", 1)[-1].lower()
                if n in ("members.csv", "stockholders.csv"):
                    urls[n] = r["url"]
    print("fichiers :", sorted(urls), flush=True)
    if not urls:
        raise RuntimeError("aucun fichier trouvé")
    for n, u in sorted(urls.items()):
        telecharger(u, "/tmp/lv.csv")
        with open("/tmp/lv.csv", encoding="utf-8-sig", newline="") as f:
            t = f.readline(); f.seek(0)
            lecteur = csv.DictReader(f, delimiter=";" if t.count(";") > t.count(",") else ",")
            print(n, lecteur.fieldnames, flush=True)
            for r in lecteur:
                g = r.get("entity_type"); compter("type " + n, g)
                if g in ("LEGAL_ENTITY", "FOREIGN_ENTITY"):
                    yield (r.get("at_legal_entity_registration_number"), r.get("name"), r.get("legal_entity_registration_number") if g == "LEGAL_ENTITY" else None,
                           "LV" if g == "LEGAL_ENTITY" else "étranger", None, "associé" if n[0] == "m" else "actionnaire",
                           f"{r['number_of_shares']} parts" if r.get("number_of_shares") else None, r.get("date_from"))


def tchequie():
    """Registre public (dataor.justice.cz) : associés et actionnaire unique, entités seulement."""
    import xml.etree.ElementTree as ET
    formes = {"as", "sro", "ks", "vos"}
    jeux = json_de("https://dataor.justice.cz/api/3/action/package_list")["result"]
    an = max(x.rsplit("-", 1)[-1] for x in jeux)
    for x in sorted(x for x in jeux if "-actual-" in x and x.endswith("-" + an) and x.split("-")[0] in formes):
        for essai in range(4):
            try:
                telecharger(f"https://dataor.justice.cz/api/file/{x}.xml.gz", "/tmp/cz.xml.gz"); break
            except (OSError, RuntimeError) as e:
                if essai == 3:
                    raise RuntimeError(f"{x} : {type(e).__name__}")
                time.sleep(10)
        with gzip.open("/tmp/cz.xml.gz") as f:
            racine = None
            for ev, e in ET.iterparse(f, events=("start", "end")):
                if racine is None:
                    racine = e
                if ev == "start" or e.tag != "Subjekt":
                    continue
                ico = e.findtext("ico")
                if ico and not e.findtext("vymazDatum"):
                    for u in e.iter("Udaj"):
                        code = u.findtext("udajTyp/kod") or ""
                        o = u.find("osoba")
                        if o is None or u.findtext("vymazDatum") or not re.search("SPOLECNIK|AKCIONAR|KOMANDIT|KOMPLEMENT", code):
                            continue
                        compter("codes", code)
                        if o.findtext("prijmeni") or not o.findtext("nazev"):
                            continue
                        part = None
                        for p in u.iter("souhrn"):
                            part = p.findtext("textValue") or part
                        for p in u.iter("splaceni"):
                            compter("champs", "splaceni")
                        yield (ico.zfill(8), o.findtext("nazev"), o.findtext("ico").zfill(8) if o.findtext("ico") else None, "CZ" if o.findtext("ico") else None, None, u.findtext("udajTyp/nazev"), part, u.findtext("zapisDatum"))
                racine.clear()
        os.remove("/tmp/cz.xml.gz")


def slovaquie():
    """Registre des personnes morales (RPO, CC BY 4.0) : associés et fondateurs qui sont des entités."""
    base = "https://frkqbrydxwdp.compat.objectstorage.eu-frankfurt-1.oraclecloud.com/susr-rpo/"
    lire = lambda u: urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=600).read()
    cles = re.findall(r"<Key>(batch-init/init_[^<]+\.json\.gz)</Key>", lire(base).decode("utf-8", "replace"))
    der = max(k.split("_")[1] for k in cles)

    def valeur(x):
        x = [e for e in x or [] if isinstance(e, dict) and not e.get("validTo")] if isinstance(x, list) else [x] if x else []
        x = x[-1] if x else None
        return x.get("value") if isinstance(x, dict) else x
    for k in sorted(k for k in cles if k.split("_")[1] == der):
        b = gzip.decompress(lire(base + k))
        try:
            d = json.loads(b)
        except ValueError:
            d = [json.loads(l) for l in b.splitlines() if l.strip()]
        if isinstance(d, dict):
            d = next(v for v in d.values() if isinstance(v, list))
        for e in d:
            num = valeur(e.get("identifiers"))
            for m in e.get("stakeholders") or []:
                if m.get("personName") or not m.get("fullName") or m.get("validTo") or not num:
                    continue
                for x in m:
                    compter("champs", x)
                r = m.get("stakeholderType") or {}; r = r.get("value") if isinstance(r, dict) else r
                compter("rôles", r)
                if re.search("(?i)správca|iná zaint|imanie|neurčené|predseda", str(r)):    # pas des propriétaires
                    continue
                a = (m.get("address") or {}).get("country") or {}
                i = m.get("identifier") or m.get("identifiers")
                yield num, m["fullName"], valeur(i) if isinstance(i, list) else i, a.get("value") if isinstance(a, dict) else a, None, r, None, m.get("validFrom")


def ukraine():
    """EDR, personnes morales : fondateurs qui ont un code de société à 8 chiffres. Une personne n'en a pas : sa ligne n'est pas gardée."""
    import xml.etree.ElementTree as ET
    j = json_de("https://data.gov.ua/api/3/action/package_show?id=03cc1239-3988-4451-aa0d-aadb77448714")["result"]
    telecharger(next(r["url"] for r in j["resources"] if r["url"].lower().endswith("/uo.zip")), "/tmp/ua.zip")
    n = 0
    with zipfile.ZipFile("/tmp/ua.zip") as z:
        for m in [x for x in z.namelist() if x.lower().endswith(".xml")]:
            with z.open(m) as f:
                pile = []
                for ev, el in ET.iterparse(f, events=("start", "end")):
                    if ev == "start":
                        pile.append(el); continue
                    pile.pop()
                    if len(pile) != 1:
                        continue
                    num = el.findtext("EDRPOU")
                    for s in el.iter("FOUNDER"):
                        t = " ".join((s.text or "").split()); n += 1
                        x = re.search(r"(?<!\d)(\d{8})(?!\d)", t)
                        if n < 300000:
                            compter("forme", ("8 chiffres " if x else "sans code ") + re.sub(r"\d", "9", re.sub(r"[^\W\d]+", "x", t))[:45])
                        nom = t[:x.start()] if x else ""
                        nom = re.sub(r"(?i)[\s,;(]*(код|єдрпоу|засновника|ідентифікаційний|:|\s|-)*$", "", nom).strip(" ,;")
                        if x and num and len(nom) > 3:
                            p = re.search(r"([\d ]+[.,]\d\d)", t[x.end():])
                            yield num, nom[:300], x[1], "UA", None, "засновник", p[1].strip() + " UAH" if p else None, None
                    el.clear(); pile[0].clear()
    print("fondateurs lus :", n, flush=True)


def taiwan():
    """Ministère de l'Économie : la société représentée par un administrateur. Le fichier ne donne que son nom."""
    telecharger("https://data.gcis.nat.gov.tw/od/file?oid=7E5201D9-CAD2-494E-8920-5319D66F66A1", "/tmp/tw.csv")
    with open("/tmp/tw.csv", encoding="utf-8-sig", newline="") as f:
        r = csv.reader(f); t = [x.strip() for x in next(r)]; print("colonnes :", t, flush=True)
        a, b = t.index("統一編號"), next(i for i, x in enumerate(t) if "法人" in x)
        for l in r:
            if len(l) == len(t) and len(l[b].strip()) > 3:
                yield l[a].strip().zfill(8), l[b].strip(), None, None, None, "所代表法人", None, None


def bresil():
    """Associés qui sont des sociétés, déjà lus dans le fichier de la Receita Federal : relus depuis notre stockage."""
    r2().download_file(SEAU, f"{RACINE}br/dirigeants.parquet", "/tmp/br.parquet")
    c = duckdb.connect()
    print("numéros liés, formes :", c.execute("SELECT type, regexp_replace(numero_lie, '[0-9]', '9', 'g') m, count(*) FROM '/tmp/br.parquet' WHERE type = 'societe' GROUP BY ALL ORDER BY 3 DESC LIMIT 8").fetchall(),
          c.execute("SELECT count(*), max(length(CAST(numero AS VARCHAR))) FROM '/tmp/br.parquet'").fetchall(), flush=True)
    q = c.execute("""SELECT numero, nom, numero_lie, role_brut, depuis FROM '/tmp/br.parquet' WHERE type = 'societe' AND NOT contains(role_brut, 'Pessoa Física')
        AND regexp_matches(role_brut, '(?i)s[óo]ci|acionista|titular|cotista|quotista|participante')""")
    while lot := q.fetchmany(100000):
        for num, nom, lie, role, d in lot:
            compter("rôles", role)
            lie = re.sub(r"\D", "", lie or ""); compter("longueur du numéro", len(lie))
            yield num, nom, lie[:8] if len(lie) in (8, 14) else None, "BR" if len(lie) in (8, 14) else None, None, role, None, str(d) if d else None


# fonction, source, licence, numéro forcément national (sinon le nom doit aussi concorder)
PAYS = {"br": (bresil, "Receita Federal do Brasil (dados abertos CNPJ)", "ODbL (dados.gov.br)", True),
        "cz": (tchequie, "Ministerstvo spravedlnosti, veřejný rejstřík (dataor.justice.cz)", "à confirmer", True),
        "ee": (estonie, "e-Äriregister (RIK), osanikud", "CC BY 4.0", False),
        "lv": (lettonie, "Uzņēmumu reģistrs (data.gov.lv)", "CC0 1.0", True),
        "sk": (slovaquie, "Štatistický úrad SR, RPO", "CC BY 4.0", False),
        "tw": (taiwan, "經濟部商業發展署 (董監事資料集, data.gov.tw)", "Open Government Data License v1 (Taïwan)", False),
        "ua": (ukraine, "Єдиний державний реєстр (data.gov.ua)", "CC BY", True)}


def main(cc):
    f, source, licence, national = PAYS[cc]
    lues = 0
    with open("/tmp/l.csv", "w", newline="", encoding="utf-8") as s:
        w = csv.writer(s, quoting=csv.QUOTE_ALL)
        for x in f():
            w.writerow(["" if v is None else " ".join(str(v).split()) for v in x]); lues += 1
    for k, d in vus.items():
        print(k, ":", sorted(d.items(), key=lambda t: -t[1])[:25], flush=True)
    c = duckdb.connect("/tmp/l.duckdb"); c.execute("SET memory_limit='10GB'")
    un = lambda q: c.execute(q).fetchone()
    s3 = r2(); s3.download_file(SEAU, f"{RACINE}{cc}/entreprises.parquet", "/tmp/base.parquet")
    cols = {x[0] for x in c.execute("DESCRIBE SELECT * FROM '/tmp/base.parquet'").fetchall()}
    ind = "coalesce(TRY_CAST(individuelle AS BOOLEAN), false)" if "individuelle" in cols else "false"
    norme = lambda x: f"regexp_replace(upper(strip_accents({x})), '[^A-Z0-9]', '', 'g')"
    c.execute(f"CREATE TABLE b AS SELECT DISTINCT ON (numero) CAST(numero AS VARCHAR) numero, nom, {ind} ind FROM '/tmp/base.parquet' WHERE coalesce(CAST(numero AS VARCHAR), '') <> ''")
    c.execute(f"""CREATE TABLE l AS SELECT DISTINCT {', '.join(f"nullif({k}, '') {k}" for k in CHAMPS)} FROM read_csv('/tmp/l.csv', header=false, auto_detect=false,
        delim=',', quote='"', escape='"', columns={{{', '.join(f"'{k}':'VARCHAR'" for k in CHAMPS)}}})""")
    accord = "true" if national else f"jaro_winkler_similarity({norme('l.detenteur')}, {norme('d.nom')}) > 0.85"
    # Ukraine : deux à quatre mots simples, sans guillemets ni forme juridique, qui ne sont pas le nom de la fiche du même numéro : peut-être une personne, non gardé
    doute = "false"
    if cc == "ua":
        doute = f"""(regexp_full_match(l.detenteur, '[\\p{{L}}''’ʼ`-]+( [\\p{{L}}''’ʼ`-]+){{1,3}}')
            AND NOT regexp_matches(upper(l.detenteur), 'ТОВ|АКЦІОН|ПІДПРИЄМ|КОМПАН|ФОНД|РАД[АИ]|МІНІСТ|УПРАВЛ|ОРГАНІЗ|СПІЛК|КООПЕР|БАНК|LTD|LLC|LIMITED')
            AND coalesce(jaro_winkler_similarity(upper(l.detenteur), upper(d.nom)), 0) < 0.9)"""
    # Propriétaire inscrit comme entreprise individuelle : c'est une personne, la ligne n'est pas gardée
    c.execute(f"""CREATE TABLE f AS SELECT '{cc}:' || l.societe AS id, l.detenteur, CASE WHEN d.numero IS NOT NULL AND {accord} THEN '{cc}:' || d.numero END detenteur_id,
        l.numero detenteur_numero_brut, l.pays_brut detenteur_pays_brut, l.forme detenteur_forme, l.nature, l.part, TRY_CAST(left(l.depuis, 10) AS DATE) depuis, NULL::DATE fin,
        '{source}' AS source, '{licence}' licence
        FROM l JOIN b ON b.numero = l.societe LEFT JOIN b d ON d.numero = l.numero AND l.numero <> l.societe
        WHERE NOT b.ind AND NOT coalesce(d.ind, false) AND NOT {doute} AND l.detenteur IS NOT NULL AND NOT regexp_matches(l.detenteur, '@|(^|[^0-9])[0-9]{{11}}($|[^0-9])')""")
    if cc == "tw":
        # Le nom légal d'une société taïwanaise est unique par la loi : relié seulement si le nom complet, forme comprise, est identique et porté par une seule fiche
        c.execute("""UPDATE f SET detenteur_id = 'tw:' || u.numero FROM (SELECT replace(nom, ' ', '') x, any_value(numero) numero FROM b WHERE nom LIKE '%公司' GROUP BY 1 HAVING count(*) = 1) u
            WHERE replace(f.detenteur, ' ', '') = u.x AND f.id <> 'tw:' || u.numero""")
    st = {"pays": cc, "lu_le": time.strftime("%Y-%m-%d"), "lignes_lues": lues, "distinctes": un("SELECT count(*) FROM l")[0],
          "sans_fiche": un("SELECT count(*) FROM l ANTI JOIN b ON b.numero = l.societe")[0]}
    st["liens"], st["societes_detenues"], st["deux_fiches_reliees"], st["proprietaires_relies"], st["avec_numero"], st["avec_part"] = un(
        "SELECT count(*), count(DISTINCT id), count(detenteur_id), count(DISTINCT detenteur_id), count(detenteur_numero_brut), count(part) FROM f")
    st["plus_grand_proprietaire"] = un("SELECT max(n) FROM (SELECT count(DISTINCT id) n FROM f WHERE detenteur_id IS NOT NULL GROUP BY detenteur_id)")[0]
    print(json.dumps(st, ensure_ascii=False, indent=1), flush=True)
    if not st["liens"] or st["sans_fiche"] > 0.7 * st["distinctes"]:
        raise RuntimeError("trop peu de liens, rien n'est écrit")
    c.execute("COPY (SELECT * FROM f ORDER BY id) TO '/tmp/det.parquet' (FORMAT parquet, COMPRESSION zstd)")
    s3.upload_file("/tmp/det.parquet", SEAU, f"{RACINE}{cc}/detentions.parquet")
    s3.put_object(Bucket=SEAU, Key=f"{RACINE}{cc}/detentions_stats.json", Body=json.dumps(st, ensure_ascii=False).encode())
    print("écrit :", f"{RACINE}{cc}/detentions.parquet", flush=True)


if __name__ == "__main__":
    main(sys.argv[1])

"""OpenFirm Monde — Espagne reconstruite depuis le BORME (Boletín Oficial del Registro Mercantil), 20.12.2026.

Le Registro Mercantil n'a pas de fichier ouvert, mais le BORME publie chaque jour ouvré, par province, les actes inscrits
(constitution, nomination, dissolution, extinction…). L'API ouverte du BOE (sans clé) donne le sommaire du jour et les PDF.
  python europe/borme.py annee 2024      -> sortie/es-actes/2024.parquet (un acte par ligne)
  python europe/borme.py assembler       -> sortie/es/entreprises.parquet + stats.json (une société par feuille registrale)
Clé d'une société : province + feuille registrale (« H M 123456 » dans « Datos registrales »). Journal : comptes seulement.
"""
import datetime, io, json, os, re, subprocess, sys, time, urllib.request
import pandas as pd

UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)", "Accept": "application/json"}
SORTIE = "sortie"


def get(url, timeout=120, essais=4, strict=False):
    """strict (22.12) : une panne lève une erreur au lieu de passer pour un jour sans publication (404)."""
    der = None
    for i in range(essais):
        try:
            with urllib.request.urlopen(urllib.request.Request(url, headers=UA), timeout=timeout) as r:
                return r.read()
        except urllib.error.HTTPError as e:
            if e.code == 404:
                return None
            der = e.code; time.sleep(3 * (i + 1))
        except Exception as e:
            der = type(e).__name__
            time.sleep(3 * (i + 1))
    if strict:
        raise RuntimeError(f"BOE sans réponse ({der}) : {url}")
    return None


def items_du_jour(jour, strict=False):
    b = get(f"https://boe.es/datosabiertos/api/borme/sumario/{jour:%Y%m%d}", strict=strict)
    if not b:
        return []
    j = json.loads(b)
    out = []
    diarios = (((j.get("data") or {}).get("sumario") or {}).get("diario")) or []
    for di in (diarios if isinstance(diarios, list) else [diarios]):
        secs = di.get("seccion") or []
        for sec in (secs if isinstance(secs, list) else [secs]):
            if str(sec.get("codigo")) != "A":
                continue
            its = sec.get("item") or []
            for it in (its if isinstance(its, list) else [its]):
                u = it.get("url_pdf"); u = u.get("texto") if isinstance(u, dict) else u
                if u:
                    out.append((it.get("titulo", ""), u))
    return out


ENTREE = re.compile(r"(?ms)^\s*(\d{1,7}) - (.+?)\.\s*$\n(.*?)(?=^\s*\d{1,7} - |\Z)")
HOJA = re.compile(r"\bH\s+([A-Z]{1,3})\s*[- ]?\s*(\d{1,7})\b")
ACTES = ["Constitución", "Disolución", "Extinción", "Cambio de denominación social", "Cambio de domicilio social", "Transformación de sociedad",
         "Fusión por absorción", "Declaración de unipersonalidad", "Nombramientos", "Ceses/Dimisiones", "Situación concursal", "Reactivación"]


def lire_pdf(u, strict=False):
    b = get(u, timeout=180, strict=strict)
    if not b:
        return ""
    try:   # 21.12 : 2022-2 a tourné 6 h sans finir ; un PDF bloquait sans doute pdftotext
        p = subprocess.run(["pdftotext", "-layout", "-", "-"], input=b, capture_output=True, timeout=90)
    except subprocess.TimeoutExpired:
        print(f"[es] pdftotext trop long, ignoré : {u}", flush=True)
        return ""
    return p.stdout.decode("utf-8", "replace")


def autorise(u):
    m = sys.modules["__main__"]
    if not hasattr(m, "permis"):
        import recolte as m
    return m.permis(u)


def lire_jour(j, strict=False, pause=0.0):
    lignes, its = [], items_du_jour(j, strict)
    for prov, u in its:
        if not autorise(u):   # 1.01.2027 : bulletin retiré par le BOE dans son robots.txt
            continue
        time.sleep(pause)
        for m in ENTREE.finditer(lire_pdf(u, strict)):
            corps = m.group(3)
            h = HOJA.search(corps)
            lignes.append({"jour": j.isoformat(), "province": prov.strip(), "nom": re.sub(r"\s+", " ", m.group(2)).strip(),
                           "feuille": (h.group(1) + "-" + h.group(2)) if h else None, "actes": "|".join(x for x in ACTES if x in corps)})
    return len(its), lignes


def annee(a, moitie=0):
    """20.12 : 2022 et 2023 dépassaient 6 h -> « annee 2022 1 » (janvier-juin) et « annee 2022 2 » (juillet-décembre)."""
    lignes = []
    # moitie : 1 = janvier-juin, 2 = juillet-décembre, 3 = juillet-septembre, 4 = octobre-décembre
    debut_m = {0: 1, 1: 1, 2: 7, 3: 7, 4: 10}[moitie]
    fin_d = {0: (12, 31), 1: (6, 30), 2: (12, 31), 3: (9, 30), 4: (12, 31)}[moitie]
    j = datetime.date(a, debut_m, 1)
    fin = min(datetime.date(a, *fin_d), datetime.date.today())
    jours = 0
    while j <= fin:
        if j.weekday() < 5:
            n, l = lire_jour(j)
            jours += n > 0; lignes += l
        j += datetime.timedelta(days=1)
    os.makedirs(f"{SORTIE}/es-actes", exist_ok=True)
    d = pd.DataFrame(lignes)
    d.to_parquet(f"{SORTIE}/es-actes/{a}{'-' + str(moitie) if moitie else ''}.parquet", index=False, compression="zstd")
    print(f"[es] {a} : {jours} jours publiés, {len(d)} actes, {d['feuille'].notna().sum() if len(d) else 0} avec feuille registrale", flush=True)


def client():
    import boto3
    return boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                        aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                        region_name="auto")


def lire_actes(cli):
    """Tous les actes déjà récoltés (une table par année, plus « maj » = jours ajoutés depuis le 22.12.2026)."""
    cles = [o["Key"] for pg in cli.get_paginator("list_objects_v2").paginate(Bucket="openfirm-site", Prefix="_state/europe/es-actes/")
            for o in pg.get("Contents", []) if o["Key"].endswith(".parquet")]
    parts = []
    for k in sorted(cles):
        cli.download_file("openfirm-site", k, "/tmp/a.parquet"); parts.append(pd.read_parquet("/tmp/a.parquet"))
    manque = [a for a in range(2009, datetime.date.today().year) if not any(f"/{a}" in k for k in cles)]
    if manque:
        raise RuntimeError(f"BORME : années absentes de R2 {manque}, rien n'est écrit")
    return pd.concat(parts, ignore_index=True)


def maj(budget_s=3 * 3600):
    """22.12.2026 : mise à jour. Lit seulement les jours ouvrés absents (nouveaux jours et trous), puis réassemble."""
    cli, t0 = client(), time.time()
    d = lire_actes(cli); connus = set(d["jour"].astype(str).str[:10])
    try:
        vides = set(json.loads(cli.get_object(Bucket="openfirm-site", Key="_state/europe/es-actes/jours_vides.json")["Body"].read()))
    except Exception:
        vides = set()
    auj = datetime.date.today(); j = datetime.date(2009, 1, 2); manque = []
    while j <= auj:
        if j.weekday() < 5 and j.isoformat() not in connus and j.isoformat() not in vides:
            manque.append(j)
        j += datetime.timedelta(days=1)
    print(f"[es] dernier jour connu {max(connus)} ; {len(manque)} jours ouvrés à vérifier", flush=True)
    neufs, lus = [], []
    for j in reversed(manque):   # les plus récents d'abord
        if time.time() - t0 > budget_s:
            print("[es] budget de temps atteint, suite au prochain passage", flush=True); break
        time.sleep(1)
        try:
            n, l = lire_jour(j, strict=True, pause=1.0)
        except RuntimeError as e:   # 2.01.2027 : un jour tout récent qui ne répond pas est repris la nuit suivante, les autres sont lus quand même
            if (auj - j).days > 5:
                raise
            print(f"[es] {j} : {e} ; repris au prochain passage", flush=True); continue
        if n == 0 and (auj - j).days > 3:   # férié confirmé ; un jour récent peut encore paraître
            vides.add(j.isoformat())
        if l:
            lus.append(j.isoformat()); neufs += l
    print(f"[es] {len(lus)} jours ajoutés ({', '.join(sorted(lus)[-12:])}) ; {len(neufs)} actes ; {len(vides)} jours sans BORME", flush=True)
    os.makedirs(f"{SORTIE}/es-actes", exist_ok=True)
    json.dump(sorted(vides), open(f"{SORTIE}/es-actes/jours_vides.json", "w"))
    if neufs:
        n = pd.DataFrame(neufs)
        try:
            cli.download_file("openfirm-site", "_state/europe/es-actes/maj.parquet", "/tmp/m.parquet")
            n = pd.concat([pd.read_parquet("/tmp/m.parquet"), n], ignore_index=True)
        except Exception:
            pass
        n.to_parquet(f"{SORTIE}/es-actes/maj.parquet", index=False, compression="zstd")
        d = pd.concat([d, pd.DataFrame(neufs)], ignore_index=True)
    assembler(d)


def assembler(d=None):
    d = lire_actes(client()) if d is None else d
    d = d[d["feuille"].notna()].sort_values("jour")
    g = d.groupby("feuille")
    out = pd.DataFrame({"numero": g.size().index,
                        "nom": g["nom"].last().values, "ville": g["province"].last().values,
                        "date_debut": d[d["actes"].str.contains("Constitución", na=False)].groupby("feuille")["jour"].first().reindex(g.size().index).values,
                        "date_fin": d[d["actes"].str.contains("Extinción", na=False)].groupby("feuille")["jour"].last().reindex(g.size().index).values})
    nom_low = out["nom"].fillna("").str.upper()
    forme = nom_low.str.extract(r"\b(S\.?L\.?U?|S\.?A\.?U?|S\.?L\.?L\.?|S\.?COOP\.?|S\.?C\.?|S\.?L\.?P\.?|S\.?A\.?L\.?|AIE|SOCIEDAD LIMITADA|SOCIEDAD ANONIMA)\.?\s*$")[0]
    out = out.assign(pays="es", forme_brute=forme, statut=out["date_fin"].isna().map({True: "actif", False: "radie"}), code_postal=None,
                     activite_brute=None, source="BORME (Boletín Oficial del Registro Mercantil, API ouverte du BOE), reconstruit depuis 2009",
                     licence="réutilisation libre des données du BOE", individuelle=False, lei=None, numero_registre=out["numero"])
    if len(out) < 3200000:
        raise RuntimeError(f"Espagne : {len(out)} sociétés seulement, rien n'est écrit")
    out["id"] = "es:" + out["numero"].astype(str)
    os.makedirs(f"{SORTIE}/es", exist_ok=True)
    out.to_parquet(f"{SORTIE}/es/entreprises.parquet", index=False, compression="zstd")
    st = {"pays": "es", "total": int(len(out)), "actives": int((out["statut"] == "actif").sum()), "radiees": int((out["statut"] == "radie").sum()),
          "lu_le": time.strftime("%Y-%m-%d"), "dernier_borme": str(d["jour"].max())[:10], "note": "sociétés ayant eu au moins un acte publié au BORME depuis 2009 ; actives = sans extinction publiée"}
    json.dump(st, open(f"{SORTIE}/es/stats.json", "w"), ensure_ascii=False)
    print(json.dumps(st, ensure_ascii=False), flush=True)


# ---------------------------------------------------------------- 1.01.2027 : champs en plus, sociétés seulement (domicile social, objet, capital). Jamais un nom d'associé ni d'administrateur.
FIN = r"(?=\s*(?:\.\s*)?(?:Domicilio|Capital|Duraci[oó]n|Comienzo de operaciones|Objeto social|Declaraci[oó]n de unipersonalidad|Socio [uú]nico|Nombramientos|Ceses/Dimisiones|Revocaciones|Reelecciones|Datos registrales|Otros conceptos|Ampliaci[oó]n de capital|Reducci[oó]n de capital|Cambio de|Modificaci|P[aá]gina web|Fe de erratas|Extinci[oó]n|Disoluci[oó]n|Transformaci[oó]n|Fusi[oó]n|Escisi[oó]n|Situaci[oó]n concursal|Emisi[oó]n|Ampliacion del objeto|Desembolso|Sociedad unipersonal|P[eé]rdida|Art[ií]culo)\b|\Z)"


def champs_acte(corps):
    """Domicile, objet, capital et début d'activité d'un acte ; None si l'acte ne les donne pas."""
    c = re.sub(r"\s+", " ", re.sub(r"(?m)^\s*(?:BOLET[IÍ]N OFICIAL DEL REGISTRO MERCANTIL|N[uú]m\. \d+ .*|cve: .*|Verificable en .*|P[aá]g\. \d+.*)$", " ", corps)).strip(); o = {}
    c = re.split(r"\bDatos registrales\b", c)[0]
    def un(m, k, maxi):
        if m:
            v = m.group(1).strip(" .;,"); o[k] = v[:maxi] if len(v) > 2 else None
    un(re.search(r"Objeto social:\s*(.+?)\.?\s+(?=Domicilio:|Capital:|Duraci)", c) or re.search(r"Cambio de objeto social\.\s*(.+?)" + FIN, c), "objet", 1500)
    un(re.search(r"Domicilio:\s*(.+?\([^()]{2,80}\))", c) or re.search(r"Domicilio:\s*(.{5,200}?)\.?\s+(?=Capital:|Objeto social:)", c) or re.search(r"Cambio de domicilio social\.\s*(.{5,200}?\([^()]{2,80}\))", c), "adresse", 250)
    m = re.search(r"Resultante Suscrito:\s*([\d.]+(?:,\d+)?)\s*Euros", c, re.I) or re.search(r"(?<!de )Capital:\s*([\d.]+(?:,\d+)?)\s*Euros", c) if "Constituci" in c or "Resultante Suscrito" in c else None
    if m:
        o["capital"] = m.group(1).replace(".", "").replace(",", "."); o["monnaie"] = "EUR"
    m = re.search(r"Comienzo de operaciones:\s*(\d{1,2})\.(\d{1,2})\.(\d{2,4})", c)
    if m:
        a = int(m.group(3)); a += (2000 if a < 50 else 1900) if a < 100 else 0; o["debut_activite"] = f"{a:04d}-{int(m.group(2)):02d}-{int(m.group(1)):02d}"
    return {k: v for k, v in o.items() if v}


def details(R, budget_s=4.2 * 3600, essai=False):
    """Relit le BORME du plus récent au plus ancien, une demande par seconde ; avancement dans R2 (_state/europe/es-details/). Arrêt au premier refus."""
    cli = client(); P = R.Poli(pause=1.0); K = "_state/europe/es-details/"; t0 = time.time(); H = {"Accept": "application/json"}
    try:
        faits = set(json.loads(cli.get_object(Bucket="openfirm-site", Key=K + "jours.json")["Body"].read()))
    except cli.exceptions.NoSuchKey:
        faits = set()
    j = datetime.date.today(); file = []
    while j >= datetime.date(2009, 1, 2):
        if j.weekday() < 5 and j.isoformat() not in faits:
            file.append(j)
        j -= datetime.timedelta(days=1)
    if essai:
        file = [datetime.date(2026, 12, 15), datetime.date(2010, 3, 9)]
    print(f"[es-details] {len(faits)} jours lus, {len(file)} à lire", flush=True); L, n, pdf, vus, motif, sauve = [], 0, 0, set(), "", time.time()
    def garder():
        nonlocal L, sauve
        if essai:
            return
        if L:
            pd.DataFrame(L).astype("string").to_parquet("/tmp/td.parquet", index=False, compression="zstd"); cli.upload_file("/tmp/td.parquet", "openfirm-site", K + f"{time.strftime('%Y%m%d%H%M%S')}.parquet")
        cli.put_object(Bucket="openfirm-site", Key=K + "jours.json", Body=json.dumps(sorted(faits)).encode()); L = []; sauve = time.time()
        print(f"[es-details] {n} jours, {pdf} bulletins dans ce passage ({int(time.time() - t0)} s)", flush=True)
    stat = {"actes": 0, "constitutions": 0}
    for j in file:
        if time.time() - t0 > budget_s:
            break
        try:
            c, _, b = P.lire(f"https://boe.es/datosabiertos/api/borme/sumario/{j:%Y%m%d}", entetes=H)
            if c not in (200, 404):
                raise RuntimeError(f"HTTP {c}")
            U = []
            for di in (lambda x: x if isinstance(x, list) else [x])(((json.loads(b).get("data") or {}).get("sumario") or {}).get("diario") or []) if c == 200 else []:
                for s in (lambda x: x if isinstance(x, list) else [x])(di.get("seccion") or []):
                    if str(s.get("codigo")) == "A":
                        for it in (lambda x: x if isinstance(x, list) else [x])(s.get("item") or []):
                            u = it.get("url_pdf"); u = u.get("texto") if isinstance(u, dict) else u
                            if u:
                                U.append(u)
            J = []
            for u in U[:6] if essai else U:
                if not R.permis(u):   # le BOE retire des bulletins précis (robots.txt) : jamais lus, le reste du jour l'est
                    stat["retires"] = stat.get("retires", 0) + 1; continue
                c, _, b = P.lire(u, timeout=180)
                if c != 200 or b[:4] != b"%PDF":
                    raise RuntimeError(f"bulletin : HTTP {c}")
                pdf += 1; x = subprocess.run(["pdftotext", "-layout", "-", "-"], input=b, capture_output=True, timeout=90).stdout.decode("utf-8", "replace")
                for m in ENTREE.finditer(x):
                    h = HOJA.search(m.group(3)); stat["actes"] += 1; k = "Constitución" in m.group(3); stat["constitutions"] += k
                    o = champs_acte(m.group(3))
                    if h and o:
                        J.append({"jour": j.isoformat(), "feuille": h.group(1) + "-" + h.group(2), **o})
                        for q in o:
                            stat[q] = stat.get(q, 0) + 1
                            if k:
                                stat[q + "_const"] = stat.get(q + "_const", 0) + 1
            L += J; n += 1
            if U or (datetime.date.today() - j).days > 3:
                faits.add(j.isoformat())
        except (R.Refus, subprocess.TimeoutExpired) as e:
            motif = f"{type(e).__name__} {str(e)[:120]}"
            if isinstance(e, R.Refus):
                break
        except Exception as e:   # panne : ce jour sera relu ; trois pannes de suite arrêtent le passage
            motif = f"{type(e).__name__} {str(e)[:120]}"; vus.add(j)
            if len(vus) >= 3:
                break
            time.sleep(60); continue
        vus.clear()
        if time.time() - sauve > 1800:
            garder()
    garder(); print(f"[es-details] {stat} ; arrêt : {motif or 'temps du passage ou fin de la liste'}", flush=True)
    if essai:
        d = pd.DataFrame(L); print("[es-details] longueurs médianes", {c: int(d[c].dropna().str.len().median()) for c in d.columns}, "; mots interdits", int(d.filter(["objet", "adresse"]).fillna("").apply(lambda s: s.str.contains(r"Socio|Adm\.|Nombramiento|Apoderado")).any(axis=1).sum())); return
    F = [o["Key"] for pg in cli.get_paginator("list_objects_v2").paginate(Bucket="openfirm-site", Prefix=K) for o in pg.get("Contents", []) if o["Key"].endswith(".parquet")]; D = []
    for k in F:
        cli.download_file("openfirm-site", k, "/tmp/td.parquet"); D.append(pd.read_parquet("/tmp/td.parquet"))
    if not D:
        return
    d = pd.concat(D, ignore_index=True).sort_values("jour", kind="stable"); d = d.reindex(columns=["feuille", "adresse", "objet", "capital", "monnaie", "debut_activite"]); d = d.groupby("feuille").last().reset_index()   # la dernière valeur connue de chaque champ
    cli.download_file("openfirm-site", "_state/europe/es/entreprises.parquet", "/tmp/es.parquet"); i = set(pd.read_parquet("/tmp/es.parquet", columns=["id"])["id"])
    d.insert(0, "id", "es:" + d.pop("feuille").astype(str)); d = d[d["id"].isin(i)]; d.to_parquet("/tmp/details.parquet", index=False, compression="zstd"); cli.upload_file("/tmp/details.parquet", "openfirm-site", "_state/europe/es/details.parquet")
    print(f"[es-details] {len(d)} sociétés avec des champs en plus, { {c: str(round(100 * d[c].notna().mean())) + ' %' for c in d.columns if c != 'id'} } ; reste {len(file) - n} jours", flush=True)


def sonde(jour):
    b = get(f"https://boe.es/datosabiertos/api/borme/sumario/{jour}")
    print(f"[es] réponse : {len(b or b'')} octets ; début : {(b or b'')[:1500]!r}", flush=True)
    its = items_du_jour(datetime.datetime.strptime(jour, "%Y%m%d").date())
    print(f"[es] éléments section A trouvés : {len(its)} ; {its[:3]}", flush=True)
    if its:
        t = lire_pdf(its[0][1])
        print(f"[es] texte PDF ({len(t)} car.) : {t[:1200]!r}", flush=True)
        print(f"[es] entrées lues : {len(list(ENTREE.finditer(t)))} ; feuilles : {len(HOJA.findall(t))}", flush=True)


if __name__ == "__main__":
    if sys.argv[1] == "sonde":
        sonde(sys.argv[2])
    elif sys.argv[1] == "annee":
        annee(int(sys.argv[2]), int(sys.argv[3]) if len(sys.argv) > 3 else 0)
    elif sys.argv[1] == "maj":
        maj()
    else:
        assembler()

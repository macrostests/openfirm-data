"""Myanmar : le registre (MyCO, DICA) demande un captcha. Base PARTIELLE réunie à partir de listes officielles ou libres :
fisc (IRD, sociétés ayant demandé ou reçu un numéro d'impôt, liste mensuelle avec numéro du registre), annuaires de MyanTrade (exportateurs, prestataires),
ministère du Tourisme (agences agréées, hôtels), bourse (YSX), Open Development Myanmar (sociétés publiques et permis de jade CC BY, permis de culture perlière CC BY-SA).
Contacts, téléphones et courriels jamais gardés. Les listes mensuelles du fisc s'ajoutent : la source porte le mois."""
import re, sys, io, csv, hashlib, subprocess, html as H, urllib.parse
from collections import Counter

txt = lambda c: re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style)[ >].*?</\1>", "", c)))).strip()
SOC = re.compile(r"(?i)\b(co|company|ltd|limited|pte|corporation|corp|inc|group|enterprises?|cooperative|co-operative|trading|industr\w+|services?|bank|plc|public)\b")
VILLES = "Yangon Mandalay Naypyitaw Nay\\s?Pyi\\s?Taw Mawlamyine Bago Pathein Monywa Sittwe Meiktila Myeik Taunggyi Lashio Myitkyina Magway Pyay Hpa-?An Dawei Muse Tachileik Myawaddy Pakokku Hinthada Sagaing Loikaw Kawthaung Taungoo Kalay Nyaung\\s?Shwe Bagan Nyaung\\s?U Pyin\\s?Oo\\s?Lwin Thandwe Hakha Kyaing\\s?Tong Keng\\s?Tung Tamu Shwebo".split()
RV = re.compile(r"(?i)\b(" + "|".join(VILLES) + r")\b")
REG = re.compile(r"(?i)\b(Yangon|Mandalay|Bago|Magway|Sagaing|Tanintharyi|Ayeyarwady|Ayeyarwaddy|Kachin|Kayah|Kayin|Chin|Mon|Rakhine|Shan|Nay\s?Pyi\s?Taw)\s+(?:Region|State|Union Territory)|Nay\s?Pyi\s?Taw")
MOIS = {m: k + 1 for k, m in enumerate("jan feb mar apr may jun jul aug sep oct nov dec".split())}


def liens(b, base):
    x = b.decode("utf-8", "replace"); return [(urllib.parse.urljoin(base, H.unescape(u).strip()), txt(t)[:110]) for u, t in re.findall(r"""(?is)<a\b[^>]*?href=["']([^"']+)["'][^>]*>(.*?)</a>""", x)]


def q(u):
    p = urllib.parse.urlsplit(u); return urllib.parse.urlunsplit((p.scheme, p.netloc, urllib.parse.quote(urllib.parse.unquote(p.path)), p.query, ""))


def cellules(b):
    x = b.decode("utf-8", "replace"); return [[txt(c) for c in re.findall(r"(?s)<td[^>]*>(.*?)</td>", r)] for r in re.findall(r"(?s)<tr[^>]*>(.*?)</tr>", x)]


def cle(n):
    n = re.sub(r"\bLIMITED\b", "LTD", re.sub(r"\bCOMPANY\b", "CO", n.upper().replace("&", " AND "))); c = re.sub(r"[^A-Z0-9]", "", n)
    return c if len(c) >= 3 else hashlib.md5(n.encode()).hexdigest()[:16].upper()


def forme(n):
    u = n.upper()
    return "Public Company Limited" if re.search(r"\bPUBLIC\b|\bPLC\b", u) else "Private Company Limited by Shares" if re.search(r"\b(LTD|LIMITED)\b", u) else "Cooperative" if "COOPERATIVE" in u or "CO-OPERATIVE" in u else None


def jour(v):
    m = re.search(r"(\d{1,2})[-/ ]([A-Za-z]{3})[a-z]*[-/ ](\d{4})", v or "")
    if m and m.group(2).lower() in MOIS:
        return f"{m.group(3)}-{MOIS[m.group(2).lower()]:02d}-{int(m.group(1)):02d}"
    m = re.match(r"(\d{4})-(\d\d)-(\d\d)", v or ""); return m.group(0) if m else None


def lieu(a):
    m = RV.findall(a or ""); v = re.sub(r"\s+", " ", m[-1]).title() if m else None
    r = [x.group(0) for x in REG.finditer(a or "")]; return ("Naypyitaw" if v and v.replace(" ", "") in ("Naypyitaw", "NayPyiTaw") else v), (r[-1].title() if r else None)


def lire(P, u):
    import time
    for k in (0, 15, 45, 90):
        time.sleep(k)
        try:
            c, e, b = P.lire(q(u))
            if c == 200:
                return b
            print(f"[mm] HTTP {c}", flush=True)
            if c == 404:
                break
        except (OSError, EOFError) as x:
            print(f"[mm] {type(x).__name__}, nouvel essai", flush=True)
    raise RuntimeError("lecture impossible : " + u.split("?")[0][:90])


def fisc(R, P):
    subprocess.run([sys.executable, "-m", "pip", "install", "-q", "pdfplumber"]); import pdfplumber, logging; logging.getLogger("pdfminer").setLevel(logging.ERROR)
    b = lire(P, "https://ird.gov.mm/announcement-lists"); out = []; vus = {}
    for u, t in liens(b, "https://ird.gov.mm/"):
        if re.search(r"/announcement-lists/\d+$", u):
            vus[u] = max(vus.get(u, ""), t, key=len)
    for u, t in vus.items():
        if "ကုမ္ပဏီ/အဖွဲ့အစည်း" not in t.replace(" ", "") or "၂၀" not in t:
            continue
        an = re.search("[၀-၉]{4}", t); an = "".join(str("၀၁၂၃၄၅၆၇၈၉".index(c)) for c in an.group(0)) if an else ""
        noms = "ဇန်နဝါရီ ဖေဖော်ဝါရီ မတ် ဧပြီ မေ ဇွန် ဇူလိုင် ဩဂုတ် စက်တင်ဘာ အောက်တိုဘာ နိုဝင်ဘာ ဒီဇင်ဘာ".split(); mo = [k + 1 for k, m in enumerate(noms) if m + "လ" in t.replace(" ", "")]
        if not mo or not an:
            print("[mm] fisc : une liste sans mois reconnu, sautée"); continue
        for x in dict.fromkeys(l for l, _ in liens(lire(P, u), u) if "/storage/announcements/" in l and l.lower().endswith(".pdf")):
            open("/tmp/tin.pdf", "wb").write(lire(P, x)); n = p0 = 0; perdues = Counter()
            with pdfplumber.open("/tmp/tin.pdf") as pdf:
                for p in pdf.pages:
                    p0 += 1
                    for l in (l for ta in p.extract_tables() for l in ta):
                        l = [re.sub(r"\s+", " ", c or "").strip() for c in l]; k = [i for i, c in enumerate(l) if re.fullmatch(r"\d{9}", c.replace(" ", ""))]
                        k = [i for i in k if i < 3 and i + 3 < len(l)]
                        r = [c for c in l[k[0] + 1:] if c] if k else []
                        if len(r) < 3 or not re.search(r"[A-Za-z]", r[0]):
                            perdues["sans numéro" if not k else "forme"] += 1; continue
                        d = jour(r[1]); ad = r[2] if d else None; v, reg = lieu(ad); n += 1
                        out.append({"no": l[k[0]].replace(" ", ""), "nom": r[0], "date_debut": d, "ville": v, "x_region": reg, "x_adresse": ad, "source": f"Internal Revenue Department du Myanmar, sociétés ayant demandé ou reçu un numéro d'impôt ({an}-{mo[0]:02d})", "licence": "licence non précisée"})
            print(f"[mm] fisc {an}-{mo[0]:02d} : {p0} pages, {n} sociétés ; lignes écartées {dict(perdues)}", flush=True)
    return out


def tourisme(R, P):   # certaines pages répondent toujours 500 (panne du site) : un essai par page, un second passage, le reste est gardé
    out = []
    for v, act, s in (("inbound-tour-companies", "Agence de voyages (tourisme entrant)", "agences de voyages agréées"), ("outbound-tour-companies", "Agence de voyages (tourisme sortant)", "agences de voyages agréées"), ("hotels-and-resorts", "Hôtel", "hôtels")):
        n = 0; b = lire(P, f"https://tourism.gov.mm/en/{v}?page=1"); fin = int(re.search(r"Page \d+ of (\d+)", txt(b.decode("utf-8", "replace"))).group(1)); reste = list(range(1, fin + 1))
        for tour in (1, 2):
            rate = []
            for p in reste:
                try:
                    c, e, b = P.lire(f"https://tourism.gov.mm/en/{v}?page={p}", timeout=60)
                except OSError:
                    c, b = 0, b""
                L = [[H.unescape(c1) for c1 in l] for l in cellules(b) if len(l) >= 6] if c == 200 else []
                if not L:
                    rate.append(p); continue
                for l in L:
                    hotel = act == "Hôtel"; vi, reg = lieu(l[2]); n += 1
                    out.append({"no": None, "nom": l[1], "hotel": hotel, "ville": (l[5].strip().title() or None) if hotel else vi or lieu(l[5])[0], "x_region": reg if hotel else l[5].strip() or reg, "x_adresse": l[2], "activite_brute": act, "source": f"Ministère des Hôtels et du Tourisme du Myanmar, {s} (tourism.gov.mm)", "licence": "licence non précisée"})
            print(f"[mm] tourisme {v}, passage {tour} : {fin} pages, {len(rate)} illisibles, {n} lignes", flush=True); reste = rate
            if len(rate) > 0.7 * fin:
                break
    return out


def myantrade(R, P):
    out = []
    for v, s in (("exporter-directory", "annuaire des exportateurs"), ("service-directory", "annuaire des prestataires")):
        base = "https://www.myantrade.gov.mm/" + v; b = lire(P, base); fin = max(int(x) for x in re.findall(r"[?&]page=(\d+)", b.decode("utf-8", "replace"))); F = {}
        for p in range(1, fin + 1):
            b = lire(P, f"{base}?page={p}"); x = b.decode("utf-8", "replace"); z = re.findall(r'(?s)<div class="list_item mb-3.*?(?=<div class="list_item mb-3|<ul class="pagination|$)', x)
            if not z:
                raise RuntimeError(f"{v} : page {p} sur {fin} incomplète")
            for y in z:
                n = re.search(r"(?s)<h4[^>]*>(.*?)</h4>", y); a = re.search(r'(?s)<span class="mb-2[^"]*"[^>]*>(.*?)</span>', y); d = re.search(r'href="([^"]+/detail)"', y)
                if n and d:
                    F[re.search(r"/(\d+)/detail", d.group(1)).group(1)] = [txt(n.group(1)), txt(a.group(1)) if a else None]
        print(f"[mm] {v} : {fin} pages, {len(F)} fiches", flush=True); ad = 0
        for k, (n, a) in F.items():   # l'adresse n'est que dans la fiche
            try:
                x = lire(P, f"{base}/{k}/detail").decode("utf-8", "replace"); m = re.search(r'(?s)id="company_profile".*?</h4>\s*<div>\s*<div class="mb-2[^"]*"[^>]*>(.*?)</div>', x); g = txt(m.group(1)) if m else None
            except RuntimeError:
                g = None
            ad += bool(g); vi, reg = lieu(g); out.append({"no": None, "nom": n, "activite_brute": a, "ville": vi, "x_region": reg, "x_adresse": g, "source": f"MyanTrade (ministère du Commerce du Myanmar), {s}", "licence": "licence non précisée"})
        print(f"[mm] {v} : {ad} adresses", flush=True)
    return out


def bourse(R, P):
    out = []
    for l in cellules(lire(P, "https://ysx-mm.com/listing/company/")):
        if len(l) >= 4 and re.fullmatch(r"\d{5}", l[1]):
            out.append({"no": None, "nom": l[0], "x_code_bourse": l[1], "statut": "actif", "source": "Yangon Stock Exchange, sociétés cotées", "licence": "licence non précisée"})
    print(f"[mm] bourse : {len(out)}"); return out


def odm(R, P):
    out = []; api = "https://data.opendevelopmentmekong.net/api/3/action/package_show?id="
    for nom, s in (("regis", "Open Development Myanmar, sociétés publiques enregistrées (DICA, août 2017)"), ("myanmar_eiti_report_december_2015_jade_mining_licenses", "Open Development Myanmar, titulaires de permis de jade (ITIE, décembre 2015)"),
                   ("myanmar-pearl-cultivation-licences-2017-2018", "Open Development Myanmar, permis de culture perlière (ITIE, 2017-2018)")):
        d = __import__("json").loads(lire(P, api + nom))["result"]; vus = 0
        lic = {"cc-by": "CC BY", "cc-by-sa": "CC BY-SA"}.get(d.get("license_id"))
        if not lic:
            print(f"[mm] {nom} : licence changée, non lu"); continue
        for x in d["resources"]:
            if (x.get("format") or "").upper() not in ("CSV", "DB_TABLE") or "/dump/" not in x["url"] and not x["url"].lower().endswith(".csv"):
                continue
            t = csv.DictReader(io.StringIO(lire(P, x["url"]).decode("utf-8-sig", "replace"), newline=None)); K = [c for c in t.fieldnames if re.fullmatch(r"(?i)name_eng|license_holder|licen[sc]ee?_?(holder|name)?|(name_of_)?(the_)?compan(y|ies)(_?name)?(_?en(g|glish)?)?|name_?of_?co.*|licholder|operator|compan.*", c)][:1]
            print(f"[mm] {nom} : colonnes {t.fieldnames}, nom {K}", flush=True)
            for r in t if K else []:
                n = re.sub(r"\s+", " ", r.get(K[0]) or "").strip(); a = r.get("address")
                if n and SOC.search(n):   # un titulaire sans mention de société peut être une personne : écarté
                    vi, reg = lieu(a); vus += 1; out.append({"no": None, "x_ancien_numero": r.get("reg_no"), "nom": n, "date_debut": jour(r.get("reg_date")), "ville": vi, "x_region": reg or r.get("location_region"), "x_adresse": a, "activite_brute": None if nom == "regis" else "Culture perlière" if "pearl" in nom else "Extraction de jade et de pierres précieuses", "source": s, "licence": lic})
        print(f"[mm] {nom} : {vus} lignes de sociétés", flush=True)
    return out


def sonde(R):
    P = R.Poli(); l = odm(R, P) + bourse(R, P); print("[mm]", len(l), "lignes", Counter(r["source"] for r in l))


def recolte(R):
    pd = R.pd; P = R.Poli(); l = []; ok = []
    st = (R.r2_json("mm/stats.json") or {}) if R.r2() else {}; recent = str(st.get("myantrade_lu") or "")
    if not recent and st.get("total") == 3262:   # première lecture complète des annuaires de MyanTrade
        recent = "2026-12-31"
    aj = __import__("time").strftime("%Y-%m-%d"); frais = bool(recent) and (pd.Timestamp(aj) - pd.Timestamp(recent)).days < 60
    if frais:   # une fiche par société, plus d'une heure de lecture : tous les deux mois
        print(f"[mm] MyanTrade : lu le {recent}, lignes gardées", flush=True)
    for f in (fisc, bourse, tourisme, odm) if frais else (fisc, bourse, tourisme, myantrade, odm):   # une source en échec garde ses lignes de la base d'avant
        try:
            x = f(R, P); l += x; ok.append(f"{f.__name__} {len(x)}")
        except Exception as e:
            print(f"[mm] {f.__name__} : {type(e).__name__} {str(e)[:160]}", flush=True)
    G = {}; num = {}
    for r in l:
        r["nom"] = re.sub(r"\s+", " ", r["nom"] or "").strip(" ,;-"); u = r["nom"]
        if len(u) < 2:
            continue
        c = "HOTEL-" + cle(u + " " + (r["ville"] or ""))[:60] if r.get("hotel") else "NOM-" + cle(u)[:60]
        if r["no"]:
            num.setdefault(c, r["no"]); k = r["no"]
        else:
            k = num.get(c, c)
        g = G.setdefault(k, {"numero": k})
        for a, v in r.items():
            if a == "activite_brute" and v and g.get(a) and v not in g[a]:
                g[a] += " ; " + v
            elif v and not g.get(a):
                g[a] = v
    d = pd.DataFrame(G.values()); d["pays"] = "mm"; d["id"] = "mm:" + d["numero"]; d["statut"] = d["statut"].fillna("autre"); d["forme_brute"] = d["nom"].map(forme)
    d["individuelle"] = [bool(re.match(r"(?i)(U|Daw|Ko|Maung|Mg)\.? [A-Za-z]", n)) and not SOC.search(n) for n in d["nom"]]
    d["numero_registre"] = d["numero"].where(d["numero"].str.fullmatch(r"\d{9}")); d = d.drop(columns=["no", "hotel"], errors="ignore")
    print(f"[mm] sources lues : {ok} ; {len(l)} lignes, {len(d)} entreprises, {int(d['numero_registre'].notna().sum())} avec numéro du registre, {int(d['individuelle'].sum())} individuelles", flush=True)
    if len(d) < 200:
        raise RuntimeError("mm : trop peu de lignes, rien n'est écrit")
    d = R.avec_gleif("mm", d); d["source"] = "~" + d["source"]; d = R.avec_ancienne("mm", d); d["source"] = d["source"].str.lstrip("~")   # marque : aucune ligne d'avant n'est retirée, même d'une source relue en partie
    try:   # détails des lignes gardées
        R.r2().download_file("openfirm-site", "_state/europe/mm/details.parquet", "/tmp/det.parquet"); t = pd.read_parquet("/tmp/det.parquet").set_index("id")
        for c in t.columns:
            v = d["id"].map(t[c]); d["x_" + c] = d["x_" + c].where(d["x_" + c].notna(), v) if "x_" + c in d.columns else v
        print(f"[mm] détails repris ; adresses {int(d['x_adresse'].notna().sum())}", flush=True)
    except Exception as e:
        if not re.search("404|NoSuchKey", str(e)):
            raise
    d["individuelle"] = d["individuelle"].fillna(False).astype(bool); print("[mm] par source", d["source"].value_counts().to_dict(), "sans nom", int(d["nom"].fillna("").eq("").sum()), "id doubles", int(d["id"].duplicated().sum()), flush=True)
    R.ecrire("mm", d, {"source": "listes officielles : fisc (IRD), MyanTrade, ministère du Tourisme, bourse (YSX) ; Open Development Myanmar", "licence": "licence non précisée (sources officielles) ; CC BY et CC BY-SA (Open Development Myanmar)", "partiel": True, "myantrade_lu": recent if frais or not any(x.startswith("myantrade") for x in ok) else aj, "lu_le": __import__("time").strftime("%Y-%m-%d"),
                       "note": "registre sous captcha ; base partielle ; statut au registre non fourni ; numéro du registre seulement pour les listes du fisc"})

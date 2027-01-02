"""OpenFirm Europe — formes juridiques de chaque pays, classées dans une liste commune (20.12.2026).

Pour chaque pays récolté : toutes les formes rencontrées (forme_brute) avec leur nombre, leur libellé officiel
(tables nationales quand le registre ne donne qu'un code : France INSEE, Tchéquie ČSÚ, Brésil Receita Federal),
leur code ELF ISO 20275 quand il est trouvé (liste GLEIF, CC0) et une catégorie commune :
  ACTIONS (SA, SAS, AB, AS, plc…), LIMITEE (SARL, Ltd, s.r.o., GmbH…), PERSONNES (SNC, commandite, LLP, société civile),
  COOPERATIVE, ASSOCIATION, FONDATION, INDIVIDUELLE, SUCCURSALE, PUBLIC, AUTRE.
Sortie (comptes seulement) : europe/formes/<cc>.json et europe/formes/resume.json (part classée par pays).
"""
import base64, io, json, os, re, sys, unicodedata, urllib.request, zipfile
import boto3, pandas as pd

UA = {"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}


def get(url, h=None, timeout=600):
    with urllib.request.urlopen(urllib.request.Request(url, headers={**UA, **(h or {})}), timeout=timeout) as r:
        return r.read()


def norm(s):
    s = unicodedata.normalize("NFKD", str(s or "")).encode("ascii", "ignore").decode().lower()
    return re.sub(r"[^a-z0-9]+", " ", s).strip()


# Ordre important : le premier motif qui correspond gagne (« limited partnership » avant « limited »).
REGLES = [
    ("ASSOCIATION", r"non ?profit|not for profit|religious corporation"),   # 22.12 : « Domestic Nonprofit Corporation » n'est pas une société de capitaux
    ("SUCCURSALE", r"succursal|branch|filial|zweignieder|organizacni slozka|odstepn|nuf\b|norskregistrert utenlandsk|utlandsk filial|overseas|foreign company|ulkomaisen|filiaal|podruznic|registered foreign"),
    ("INDIVIDUELLE", r"individu|sole trader|sole propriet|enskild|enkeltperson|fyzick|fyzicka osoba|podnikatel|zivnost|yksityinen elinkeino|toiminimi|samostojn|fuusilisest|ik$|^ik |individualais|empresari[oa] individual|micro ?empreendedor|entrepreneur individuel|^ei$|\bmei\b|kmet|osoba fizyczna|natural person|persona natural|\bind\b"),
    ("PERSONNES", r"limited liability partnership|\bllp\b|limited partnership|\blp\b|kommandit|komandit|commandite|en nom collectif|\bsnc\b|v ?o ?s\b|k ?s\b|handelsbolag|ansvarlig selskap|\bans\b|\bda\b|delt ansvar|avoin yhtio|kommandiittiyhtio|taysuhing|usaldusuhing|pilnsabiedriba|komandit|partnership|sociedade em nome coletivo|sociedade em comandita|societe civile|\bsci\b|\bscp\b|\bscm\b|veřejná obchodní|verejna obchodni|druzba z neomejeno|komanditna|sociedade simples|groupement|indivision|societe en participation|societe de fait"),
    ("LIMITEE", r"limited by guarantee|guarantee|community interest|omejeno odgovornost|rucenim obmedzen|rucenim omezen|limited by shares|private company limited|designated activity|^private$|yugen|godo"),
    ("COOPERATIVE", r"registered society|industrial and provident|credit union"),
    ("PERSONNES", r"economic interest group|groupement europeen|\beeig\b|\bgeie\b"),
    ("ACTIONS", r"^(active|inactive or dissolved) cbca$|kabushiki"),
    ("ACTIONS", r"public limited|\bplc\b|julkinen osakeyhtio|sociedade anonima|societe anonyme|sociedad anonima|anonima|accion simplificada|por acciones"),
    ("PERSONNES", r"comandita|colectiva|capital e industria|societate in nume colectiv|societate in comandita"),
    ("INDIVIDUELLE", r"intreprindere individuala|gospodarie taraneasca|gospodaria taraneasca"),
    ("LIMITEE", r"raspundere limitata"), ("ACTIONS", r"societate pe actiuni"),
    ("PUBLIC", r"intreprindere de stat|intreprindere municipala|institutie publica|autoritate publica"),
    ("SUCCURSALE", r"extranjera"),
    ("PUBLIC", r"sociedad del estado"),
    ("FIDUCIE", r"\btrust\b|fiduci"),
    ("COOPERATIVE", r"cooperat|kooperat|coop|osuuskunta|tulundusuhistu|druzstv|zadrug|ekonomisk forening|samvirke|kooperativ|mutuel|mutual|cooperativa"),
    ("FONDATION", r"fondation|foundation|stiftelse|stiftung|nadac|saatio|sihtasutus|nodibinajums|ustanov|fundac|fondazione|charitable incorporated|\bfond\b|prospesn"),
    ("ASSOCIATION", r"association|asociac|forening|forening|yhdistys|mittetulundus|\bbiedriba\b|drustvo|zdruzen|spolek|spolok|zapsany spolek|ideell|organizacao religiosa|associacao|syndicat|syndikat|partido|politic|union|federation|club|church|kirke|uskonnollinen|religio|kerk|eglise"),
    ("PUBLIC", r"public|kommune|municipal|commune|state |statsforetak|statlig|government|federal|ministere|ministerstvo|\bobec\b|\bkraj\b|kunta|valtio|vald|linn|pasvaldib|obcina|autarqu|autarquia|orgao publico|empresa publica|etablissement public|collectivite|region|departement|fylkes|universit|skola|school|hospital|hopital|sairaala|kirkko|county|national health|crown"),
    ("ACTIONS", r"public limited|\bplc\b|anonym|societe par actions|\bsas\b|\bsasu\b|\bsa\b|aktiebolag|\bab\b|aksjeselskap|\basa?\b|aktieselskab|osakeyhtio|\boyj?\b|akciov|\ba ?s\b|aktsiaselts|akciju sabiedriba|delnisk|d ?d\b|sociedade anonima|s ?a\b|aktiengesellschaft|\bag\b|europaische gesellschaft|societas europaea|\bse\b|naamloze|kabushiki|corporation|incorporated|\binc\b|corp\b|share|actions|unlimited company"),
    ("LIMITEE", r"limited|\bltd\b|responsabilit|s ?r ?o\b|spol s r|osauhing|\bou\b|sabiedriba ar ierobezotu|\bsia\b|d ?o ?o\b|limitada|\bltda\b|\bsarl\b|\beurl\b|gmbh|besloten|\bbv\b|z o o|private company|guarantee|eireli|\bslu\b|unipessoal|company"),
]
# 23.12 : noms des formes de la liste ELF (pays connus par leur LEI) ; lus seulement quand aucune règle ci-dessus ne répond
REGLES_SUITE = [
    ("LIMITEE", r"anpartsselskab|ivrkstterselskab|korlatolt felelossegu|beschrankter haftung|periorismenis euthinis|idiotiki kefale|sociedade por quotas|ogranichennoy otvetstvennost|maswuwliat mahduda|trach nhiem huu han|^brisath ?cakad|^si ren gu fen you xian|terbatas"),
    ("ACTIONS", r"partnerselskab|reszvenytarsasag|aktsionern|anonimi eteria|per azioni|anonim sirket|sharikat musahama|cong ty co phan|brisath mhachn|^gong zhong gu fen|perseroan terbuka|investissement a capital|epargne pension a capital"),
    ("INDIVIDUELLE", r"enkeltmandsvirksomhed|einzelunternehmer|ednolichen targovets|trgovac pojedinac|eenmanszaak|ge ti gong shang hu|sahis sirketi"),
    ("PERSONNES", r"interessentskab|beteti tarsasag|kozkereseti|offene gesellschaft|burgerlichen rechts|sabiratelno|eterorithmi|omorithmi|agrupamento|vennootschap onder firma|maatschap|commanditaire|in nome collettivo|in accomandita|societa semplice|kollektif sirket|sharikat ashkhas|altadamun|tawsiat|lv shi shi wu suo|^firma$"),
    ("COOPERATIVE", r"andelsselskab|genossenschaft|sinetairism|szovetkezet|hop tac xa|he zuo she"),
    ("FONDATION", r"fonde og andre|alapitvany|fondatsia|zaklada|stichting|vakif|yayasan|mulnithi"),
    ("ASSOCIATION", r"^verein|egyesulet|sdruzhenie|udruga|vjerska|vereniging|associazione|ente ecclesiastico|dan bao you xian|assotsiatsii|smakhm"),
    ("PUBLIC", r"offentlichen rechts|drzavne uprave|pubblica amministrazione|shi ye dan wei|javno preduzece|doanh nghiep nha nuoc"),
]
CATS = sorted(set(c for c, _ in REGLES)) + ["AUTRE"]

# Écritures non latines (chinois, hébreu…) : motifs sur le texte brut, avant la translittération
REGLES_BRUT = [
    # Pologne (KRS, 22.12) : le « ł » disparaît à la translittération, donc règles sur le texte brut
    ("PERSONNES", r"SPÓŁKA (KOMANDYTOW|JAWNA|PARTNERSKA)|ZGRUPOWANIE INTERES"), ("ACTIONS", r"SPÓŁKA AKCYJNA|SPÓŁKA EUROPEJSKA"),
    ("LIMITEE", r"SPÓŁKA Z OGRANICZON"), ("COOPERATIVE", r"SPÓŁDZIEL"), ("SUCCURSALE", r"ODDZIAŁ|PRZEDSIĘBIORSTWO ZAGRANICZNE"),
    ("FONDATION", r"FUNDACJA"), ("PUBLIC", r"SAMODZIELNY PUBLICZNY|PRZEDSIĘBIORSTWO PAŃSTWOWE|INSTYTUT BADAWCZY"),
    ("ASSOCIATION", r"STOWARZYSZE|ZWIĄZ|KÓŁKO ROLNICZE|CECH |IZBA |ZRZESZENIE|ORGANIZACJA|ORGANIZACJĄ|FEDERACJA|KOŚCIEL"),
    # Mongolie (22.12)
    ("COOPERATIVE", r"[Хх]оршоо"), ("LIMITEE", r"ХХК"), ("ACTIONS", r"(^| |Ө)ХК\b"), ("PERSONNES", r"Нөхөрлөл"), ("FONDATION", r"^Сан\b"),
    ("PUBLIC", r"[Тт]өрийн|ТҮГ|Орон нутгийн"), ("ASSOCIATION", r"ҮТББ|холбоо|^ШБ$"),
    ("SUCCURSALE", r"Αλλοδαπή"), ("PERSONNES", r"Συνεταιρισμός"), ("ACTIONS", r"Δημόσια"), ("LIMITEE", r"Ιδιωτική|Εγγυήσεως"),
    ("SUCCURSALE", r"分公司|辦事處|חוץ"), ("ACTIONS", r"股份有限公司|ציבורית|אגח|株式会社"), ("INDIVIDUELLE", r"獨資"),
    ("PERSONNES", r"合夥|無限公司|兩合公司|合名|合資"), ("COOPERATIVE", r"合作社"), ("LIMITEE", r"有限公司|פרטית|有限会社|合同会社"),
]
# Codes courts exacts par pays (registres qui ne donnent qu'un sigle)
CODES = {
    "se": {"AB": "ACTIONS", "BAB": "ACTIONS", "FAB": "ACTIONS", "E": "INDIVIDUELLE", "HB": "PERSONNES", "KB": "PERSONNES",
           "EK": "COOPERATIVE", "BRF": "COOPERATIVE", "BF": "COOPERATIVE", "KHF": "COOPERATIVE", "FL": "SUCCURSALE", "I": "ASSOCIATION",
           "S": "FONDATION", "OFB": "COOPERATIVE", "SB": "ACTIONS", "EGTS": "PUBLIC", "TSF": "COOPERATIVE", "MB": "ACTIONS", "BFL": "SUCCURSALE"},
    "us-co": {"DLLC": "LIMITEE", "DPC": "ACTIONS", "DNC": "ASSOCIATION", "DLP": "PERSONNES", "DLLP": "PERSONNES", "DLLLP": "PERSONNES",
              "GP": "PERSONNES", "DCOOP": "COOPERATIVE"},
    "us-nj": {"DP": "ACTIONS", "PA": "ACTIONS", "NP": "ASSOCIATION", "LLC": "LIMITEE", "LP": "PERSONNES", "LLP": "PERSONNES", "FR": "SUCCURSALE", "FLC": "SUCCURSALE", "NV": "SUCCURSALE", "LF": "SUCCURSALE", "NF": "SUCCURSALE", "FLP": "SUCCURSALE", "FGP": "SUCCURSALE", "GP": "PERSONNES"},   # 24.12
    "us-ct": {"LLC": "LIMITEE", "STOCK": "ACTIONS", "NON-STOCK": "ASSOCIATION", "BANK STOCK": "ACTIONS", "INSURANCE STOCK": "ACTIONS",
              "CEMETERY": "ASSOCIATION", "LLP": "PERSONNES", "LP": "PERSONNES", "BENEFIT CORPORATION": "ACTIONS"},
    "es": {"SL": "LIMITEE", "SLU": "LIMITEE", "SLP": "LIMITEE", "SLL": "LIMITEE", "SLNE": "LIMITEE", "SA": "ACTIONS", "SAU": "ACTIONS", "SAL": "ACTIONS",
           "AIE": "PERSONNES", "SC": "PERSONNES", "SCOOP": "COOPERATIVE", "SOCIEDAD LIMITADA": "LIMITEE", "SOCIEDAD ANONIMA": "ACTIONS"},
    # Texas Comptroller, « Taxpayer Organizational Type » : sens repris de mémoire (22.12), la nomenclature officielle reste à relire
    "us-tx": {"CL": "LIMITEE", "CI": "LIMITEE", "CT": "ACTIONS", "CF": "ACTIONS", "CP": "ACTIONS", "CU": "ACTIONS", "CN": "ASSOCIATION", "CM": "ASSOCIATION",
              "PL": "PERSONNES", "PF": "PERSONNES", "PB": "PERSONNES", "PI": "PERSONNES", "PV": "PERSONNES", "PW": "PERSONNES", "AP": "ASSOCIATION", "AF": "ASSOCIATION",
              "AR": "ASSOCIATION", "AB": "ASSOCIATION", "AC": "ASSOCIATION", "TF": "FIDUCIE", "TI": "FIDUCIE", "TR": "FIDUCIE"},
    "de": {"GMBH": "LIMITEE", "UG": "LIMITEE", "AG": "ACTIONS", "SE": "ACTIONS", "KGAA": "ACTIONS", "KG": "PERSONNES", "OHG": "PERSONNES", "GMBH & CO. KG": "PERSONNES",
           "PARTG": "PERSONNES", "GBR": "PERSONNES", "E.K.": "INDIVIDUELLE", "EG": "COOPERATIVE", "E.V.": "ASSOCIATION", "STIFTUNG": "FONDATION"},
    "lu": {"SARL": "LIMITEE", "SA": "ACTIONS", "SAS": "ACTIONS", "SE": "ACTIONS", "SCA": "PERSONNES", "SCS": "PERSONNES", "SCSP": "PERSONNES", "SENC": "PERSONNES",
           "SCI": "PERSONNES", "SC": "PERSONNES", "ASBL": "ASSOCIATION", "SICAV": "ACTIONS", "SICAF": "ACTIONS"},
    "ba": {"DOO": "LIMITEE", "DD": "ACTIONS", "KD": "PERSONNES", "DNO": "PERSONNES", "JP": "PUBLIC", "JU": "PUBLIC", "ZZ": "COOPERATIVE"},
    "hk": {"PRIVATE COMPANY LIMITED BY SHARES": "LIMITEE", "PUBLIC COMPANY LIMITED BY SHARES": "ACTIONS", "COMPANY LIMITED BY GUARANTEE": "ASSOCIATION", "REGISTERED NON-HONG KONG COMPANY": "SUCCURSALE"},
    "pf": {"ENTREPRENEUR INDIVIDUEL": "INDIVIDUELLE", "INDIVISION": "PERSONNES", "SOCIÉTÉ CRÉÉE DE FAIT": "PERSONNES", "SOCIÉTÉ EN PARTICIPATION": "PERSONNES", "SOCIÉTÉ EN COMMANDITE": "PERSONNES", "SOCIÉTÉ CIVILE": "PERSONNES", "GROUPEMENT D'INTÉRÊT ÉCONOMIQUE": "PERSONNES",
           "PERSONNE MORALE DE DROIT ÉTRANGER": "SUCCURSALE", "SOCIÉTÉ PAR ACTIONS SIMPLIFIÉE": "ACTIONS", "COLLECTIVITÉ TERRITORIALE": "PUBLIC", "ADMINISTRATION DE L'ÉTAT": "PUBLIC", "SYNDICAT DE COPROPRIÉTAIRES": "ASSOCIATION", "ORGANISME PROFESSIONNEL": "ASSOCIATION", "COMITÉ D'ENTREPRISE": "ASSOCIATION", "SOCIÉTÉ D'ASSURANCE MUTUELLE": "COOPERATIVE"},
    "mk": {"Земјоделец": "INDIVIDUELLE", "Самостојна дејност": "INDIVIDUELLE", "Здравствена установа": "AUTRE", "ДООЕЛ": "LIMITEE", "ДОО": "LIMITEE", "АД": "ACTIONS", "ТП": "INDIVIDUELLE", "ЈТД": "PERSONNES", "КД": "PERSONNES", "Подружница": "SUCCURSALE", "ЈП": "PUBLIC", "Здружение": "ASSOCIATION", "Фондација": "FONDATION", "Задруга": "COOPERATIVE", "Здравствена установа": "AUTRE"},
    "pr": {"L.L.C.": "LIMITEE", "L.L.P.": "PERSONNES", "Corporation": "ACTIONS", "Close Corp.": "ACTIONS", "Professional Corp.": "ACTIONS", "Non-Profit Corporation": "ASSOCIATION", "Youth Co-op": "COOPERATIVE", "Consumer Co-op": "COOPERATIVE", "Savings & Credit": "COOPERATIVE", "Bank": "ACTIONS", "Int. Banking": "ACTIONS", "Insurance": "ACTIONS", "Trust": "FIDUCIE"},
    "na": {"Close Corporation": "LIMITEE", "Proprietary Limited": "LIMITEE", "Limited": "ACTIONS", "Association not for gain": "ASSOCIATION"},
    "cr": {"3-101": "ACTIONS", "3-102": "LIMITEE", "3-004": "COOPERATIVE", "3-006": "FONDATION", "3-002": "ASSOCIATION"},   # 31.12 : classe du numéro (cédula jurídica)
    "lc": {"Business By Corporation": "AUTRE", "Public Ordinary Foreign Company": "SUCCURSALE", "Ordinary Limited Partnership": "PERSONNES", "Company (CAP 335)": "LIMITEE", "Private Exempt Company": "LIMITEE", "Friendly society": "ASSOCIATION", "Ordinary Foundation": "FONDATION", "Business By Firm": "PERSONNES", "Business By Individual": "INDIVIDUELLE", "Private Ordinary Company": "LIMITEE", "Public Ordinary Company": "ACTIONS", "IBC Company": "LIMITEE", "Private Ordinary Foreign Company": "SUCCURSALE", "Non-Profit Company": "ASSOCIATION"},
    "dm": {"Business By Corporation": "AUTRE", "Public Ordinary Foreign Company": "SUCCURSALE", "Ordinary Limited Partnership": "PERSONNES", "Company (CAP 335)": "LIMITEE", "Business By Firm": "PERSONNES", "Business By Individual": "INDIVIDUELLE", "Private Ordinary Company": "LIMITEE", "Public Ordinary Company": "ACTIONS", "IBC Company": "LIMITEE", "Private Ordinary Foreign Company": "SUCCURSALE", "Non-Profit Company": "ASSOCIATION"},
    "vc": {"Business By Corporation": "AUTRE", "Business By Firm": "PERSONNES", "Business By Individual": "INDIVIDUELLE", "Private Ordinary Company": "LIMITEE", "Public Ordinary Company": "ACTIONS", "IBC Company": "LIMITEE", "Private Ordinary Foreign Company": "SUCCURSALE", "Non-Profit Company": "ASSOCIATION"},
    "vu": {"International Companies": "LIMITEE", "Public": "ACTIONS"}, "tz": {"Partners": "PERSONNES"},
    "us-de": {"LLC": "LIMITEE", "LLP": "PERSONNES", "LP": "PERSONNES", "PC": "ACTIONS", "INC": "ACTIONS"},
    "kz": {"Private Company": "LIMITEE", "Public Company": "ACTIONS", "Private Investment Company": "ACTIONS", "Public Investment Company": "ACTIONS", "Non-Profit Incorporated Organisation": "ASSOCIATION", "Limited Liability Partnership": "PERSONNES", "General Partnership": "PERSONNES", "Limited Partnership": "PERSONNES",
           "Recognised Company": "SUCCURSALE", "Recognised Limited Liability Partnership": "SUCCURSALE", "Recognised General Partnership": "SUCCURSALE", "Recognised Limited Partnership": "SUCCURSALE", "Foundation": "FONDATION"},
    "fo": {"SP/F": "LIMITEE", "P/F": "ACTIONS", "ÍVF": "LIMITEE", "ÍVERKSETARAFELAG": "LIMITEE", "SMBA": "LIMITEE", "K/F": "PERSONNES"},
    "do": {"EIRL": "LIMITEE", "SRL": "LIMITEE", "SA": "ACTIONS", "SAS": "ACTIONS", "COOPERATIVA": "COOPERATIVE", "ASOCIACION": "ASSOCIATION", "FUNDACION O IGLESIA": "ASSOCIATION", "CONDOMINIO O CONSORCIO": "PERSONNES", "ENTIDAD PUBLICA": "PUBLIC"},
    "al": {"Person Fizik": "INDIVIDUELLE", "SHPK": "LIMITEE", "SHA": "ACTIONS", "SHA me oferte publike": "ACTIONS", "Dege/Zyre": "SUCCURSALE", "Shoqeri kolektive": "PERSONNES", "Shoqeri e Thjeshte": "PERSONNES", "Shoqeri komandite": "PERSONNES", "SHBB": "COOPERATIVE", "SHKK": "COOPERATIVE", "SHBR": "COOPERATIVE"},
    "me": {"DOO": "LIMITEE", "AD": "ACTIONS", "DIO STRANOG DRUSTVA": "SUCCURSALE", "OD": "PERSONNES", "UDRUZENJE": "ASSOCIATION", "JAVNO": "PUBLIC", "PREDUZETNIK": "INDIVIDUELLE"},
    "aw": {"EENMANSZAAK": "INDIVIDUELLE", "NAAMLOZE VENNOOTSCHAP": "ACTIONS", "ARUBA VRIJGESTELDE VENNOOTSCHAP": "ACTIONS", "VENNOOTSCHAP MET BEPERKTE AANSPRAKELIJKHEID": "LIMITEE", "BESLOTEN VENNOOTSCHAP": "LIMITEE", "STICHTING": "FONDATION", "VENNOOTSCHAP ONDER FIRMA": "PERSONNES",
           "MAATSCHAP": "PERSONNES", "COMMANDITAIRE VENNOOTSCHAP (EEN BEHEERDER)": "PERSONNES", "VERENIGING": "ASSOCIATION", "VENNOOTSCHAP BUITENLANDS RECHT": "SUCCURSALE", "COÖPERATIE": "COOPERATIVE"},
    "cw": {"Stichting": "FONDATION", "N.V.": "ACTIONS", "B.V.": "LIMITEE", "Vereniging": "ASSOCIATION", "C.V.": "PERSONNES", "V.O.F.": "PERSONNES", "Coöperatie": "COOPERATIVE"},
    "la": {"Individual Enterprise": "INDIVIDUELLE", "Sole Limited Company": "LIMITEE", "Limited Company": "LIMITEE", "Limited Partnership": "PERSONNES", "Ordinary Partnership": "PERSONNES", "Public Company": "ACTIONS"},
    "bb": {"BUSINESS NAMES": "AUTRE", "BUS": "AUTRE", "IC": "LIMITEE", "EXTERNAL COMPANY REGISTER": "SUCCURSALE", "CHARITY REGISTER": "ASSOCIATION", "EC": "SUCCURSALE", "NPC": "ASSOCIATION", "CH": "ASSOCIATION", "Exempt Charity": "ASSOCIATION", "PHARMACIES REGISTER": "AUTRE", "EXTERNAL I.B.C. REGISTER": "SUCCURSALE", "S": "LIMITEE",
           "TRADE UNION REGISTER": "ASSOCIATION", "DOMESTIC REGISTER": "LIMITEE", "EXTERNAL NON-PROFIT REGISTER": "ASSOCIATION", "INTERNATIONAL BUSINESS COMPANY": "LIMITEE", "OFF-SHORE BANK REGISTER": "ACTIONS", "LP": "PERSONNES"},
    "iq": {"شركة محدودة": "LIMITEE", "شركة مساهمة": "ACTIONS", "شركة اجنبية": "SUCCURSALE", "شركة اجنبية في كوردستان": "SUCCURSALE", "شركة بسيطة": "PERSONNES", "شركة تضامنية": "PERSONNES", "مشروع فردي": "INDIVIDUELLE", "شركة عامة": "PUBLIC"},
    "ai": {"Limited": "LIMITEE", "Inc.": "ACTIONS", "LLC": "LIMITEE", "Corporation": "ACTIONS", "Company": "LIMITEE", "Partnership": "PERSONNES"},
    "bs": {"Limited": "LIMITEE", "Inc.": "ACTIONS", "LLC": "LIMITEE", "Corporation": "ACTIONS", "Company": "LIMITEE", "Partnership": "PERSONNES"},
    "gn": {"Société par Action Simplifiée": "ACTIONS", "Société par Action Simplifiée Unipersonnelle": "ACTIONS", "Bureau de Représentation": "SUCCURSALE"},
    "at": {"GESELLSCHAFT MIT BESCHRÄNKTER HAFTUNG": "LIMITEE", "FLEXIBLE KAPITALGESELLSCHAFT": "LIMITEE", "AKTIENGESELLSCHAFT": "ACTIONS", "PRIVATSTIFTUNG": "FONDATION", "GENOSSENSCHAFT": "COOPERATIVE", "KOMMANDITGESELLSCHAFT": "PERSONNES", "OFFENE GESELLSCHAFT": "PERSONNES", "EINGETRAGENER UNTERNEHMER": "INDIVIDUELLE"},   # 25.12 : formes lues dans le nom
    "ca-bc": {"BC": "ACTIONS", "C": "ACTIONS", "ULC": "ACTIONS", "BEN": "ACTIONS", "CC": "ACTIONS", "SP": "INDIVIDUELLE", "GP": "PERSONNES", "LP": "PERSONNES", "LL": "PERSONNES", "S": "ASSOCIATION", "CP": "COOPERATIVE", "FI": "COOPERATIVE", "A": "SUCCURSALE", "XP": "SUCCURSALE", "XL": "SUCCURSALE", "XS": "SUCCURSALE"},
    "ca-ab": {"Alberta Society": "ASSOCIATION", "Non-Profit Private Company": "ASSOCIATION", "Religious Society": "ASSOCIATION", "Extra-Provincial Non-Profit Corporation": "ASSOCIATION", "Non-Profit Public Company": "ASSOCIATION", "Agricultural Society": "ASSOCIATION", "Recreation Public Company": "ASSOCIATION", "Recreation Private Company": "ASSOCIATION", "Private Act Non-Profit Corporation": "ASSOCIATION"},   # 25.12
    "li": {"Einzelfirma": "INDIVIDUELLE", "Kollektivgesellschaft": "PERSONNES", "Eingetragene Treuhänderschaft": "FIDUCIE", "Eingetragenes Treuunternehmen": "FIDUCIE", "Kollektivtreuhänderschaft (Unit Trust)": "FIDUCIE", "TV8Y": "FIDUCIE", "53QF": "FIDUCIE", "1DGT": "FIDUCIE"},   # 26.12 ; l'Anstalt (établissement) n'a pas d'équivalent : reste en « autre »
    "ci": {"SARL": "LIMITEE", "SARLU": "LIMITEE", "SURL": "LIMITEE", "SA": "ACTIONS", "SAS": "ACTIONS", "SASU": "ACTIONS", "GIE": "PERSONNES", "SCI": "PERSONNES", "SNC": "PERSONNES", "SCS": "PERSONNES", "SCOOP": "COOPERATIVE", "SCOOPS": "COOPERATIVE", "COOP-CA": "COOPERATIVE", "COOPCA": "COOPERATIVE"},   # 27.12
    "ls": {"PRIVATE": "LIMITEE", "PUBLIC": "ACTIONS", "EXTERNAL": "SUCCURSALE", "NONPROFIT": "ASSOCIATION"},   # 24.12
    "bf": {"PERSONNE PHYSIQUE": "INDIVIDUELLE", "SARLU": "LIMITEE", "SURL": "LIMITEE", "GIE": "PERSONNES"},   # 25.12 : « Personne Morale » = forme non donnée
    "mc": {"PERSONNE PHYSIQUE": "INDIVIDUELLE", "SOCIÉTÉ ETRANGÈRE": "SUCCURSALE", "X7W6": "INDIVIDUELLE"},   # 24.12
    "gg": {"INCORPORATED CELL": "LIMITEE", "INCORPORATED CELL COMPANY": "LIMITEE", "2AUN": "LIMITEE", "QJBA": "LIMITEE"},   # 24.12 : même famille que « Protected Cell Company »
    "fj": {"BUSINESS NAME": "INDIVIDUELLE", "COMPANY": "LIMITEE", "FOREIGN COMPANY": "SUCCURSALE"},   # 24.12 : comme Sainte-Lucie et la Dominique
    "ga": {"S.A.R.L.": "LIMITEE", "SUARL": "LIMITEE", "SARL UNIPERSONNELLE": "LIMITEE", "SP": "PERSONNES", "SOCIETE EN PARTICIPATION": "PERSONNES", "SOCIETE D ECONOMIE MIXTE": "ACTIONS", "PERSONNES PHYSIQUES/SALARIE": "INDIVIDUELLE"},   # 24.12 : « S.A.R.L. » était lu « S.A. »
    "ne": {"SARL": "LIMITEE", "SARLU": "LIMITEE", "SURL": "LIMITEE", "SA": "ACTIONS", "SAU": "ACTIONS", "SA/CA": "ACTIONS", "SAS": "ACTIONS", "SASU": "ACTIONS", "GIE": "PERSONNES", "SCP": "PERSONNES", "SUCCURSALE": "SUCCURSALE"},
    "cu": {"MIPYMES PRIVADAS": "LIMITEE", "MIPYME": "LIMITEE", "MIPYMES ESTATAL": "PUBLIC", "MIPYME ESTATAL": "PUBLIC", "CCS": "COOPERATIVE", "UBPC": "COOPERATIVE", "CPA": "COOPERATIVE", "SOCIEDADES MERCANTILES": "ACTIONS", "MERC": "ACTIONS", "FILIAL DE SOCIEDADES MERCANTILES": "ACTIONS", "FINANCIERAS SA": "ACTIONS",
           "UNIDADES PRESUPUESTADAS": "PUBLIC", "UNIDADES PRESUPUESTADAS CON TRATAMIENTO ESPECIAL": "PUBLIC", "EMPRESAS ESTATALES": "PUBLIC", "EMPRESA ESTATAL": "PUBLIC", "EMPRESA FILIAL ESTATAL": "PUBLIC", "GRUPOS EMPRESARIALES": "PUBLIC", "OACE": "PUBLIC", "ORGANOS": "PUBLIC", "UNIONES ESTATALES": "PUBLIC", "EMP": "PUBLIC", "UP": "PUBLIC",
           "ORGANIZACIONES ECONÓMICAS ESTATALES TIPO EMPRESA": "PUBLIC", "ORGANIZACIONES ECONÓMICAS ESTATALES TIPO UP": "PUBLIC", "ASOCIACIONES PROFESIONALES": "ASSOCIATION"},
    "kr": {"개인": "INDIVIDUELLE", "주식회사": "ACTIONS", "유한회사": "LIMITEE", "유한책임회사": "LIMITEE", "합자회사": "PERSONNES", "합명회사": "PERSONNES", "사단법인": "ASSOCIATION", "종교법인": "ASSOCIATION", "재단법인": "FONDATION", "학교법인": "FONDATION", "의료법인": "FONDATION", "사회복지법인": "FONDATION", "협동조합": "COOPERATIVE", "사회적협동조합": "COOPERATIVE", "영농조합법인": "COOPERATIVE"},
    "be": {"BESLOTEN VENNOOTSCHAP": "LIMITEE", "BESLOTEN VENNOOTSCHAP MET BEPERKTE AANSPRAKELIJKHEID": "LIMITEE", "NAAMLOZE VENNOOTSCHAP": "ACTIONS", "COMMANDITAIRE VENNOOTSCHAP": "PERSONNES", "GEWONE COMMANDITAIRE VENNOOTSCHAP": "PERSONNES", "VENNOOTSCHAP ONDER FIRMA": "PERSONNES", "MAATSCHAP": "PERSONNES",
           "VENNOOTSCHAP OF VERENIGING ZONDER RECHTSPERSOONLIJKHEID": "PERSONNES", "VERENIGING ZONDER WINSTOOGMERK": "ASSOCIATION", "VERENIGING VAN MEDE-EIGENAARS": "ASSOCIATION", "OPENBARE INSTELLING": "PUBLIC", "COÖPERATIEVE VENNOOTSCHAP (OUD STATUUT)": "COOPERATIVE", "COÖPERATIEVE VENNOOTSCHAP": "COOPERATIVE", "PRIVATE STICHTING": "FONDATION"},
    "ge": {"INDIVIDUAL ENTREPRISES": "INDIVIDUELLE", "LIMITED LIABILITY COMPANIES": "LIMITEE", "NON ENTREPRENEURIAL (NON-COMMERCIAL) LEGAL PERSONS": "ASSOCIATION", "COOPERATIVES": "COOPERATIVE", "PARTNERSHIPS": "PERSONNES", "JOINT STOCK COMPANIES": "ACTIONS", "JOINT LIABILITY COMPANIES": "PERSONNES", "LIMITED PARTNERSHIPS": "PERSONNES",
           "LEGAL ENTITIES OF PUBLIC LAW": "PUBLIC", "STATE INSTITUTIONS": "PUBLIC", "BODIES OF LOCAL SELF-GOVERNMENT": "PUBLIC", "POLITICAL ORGANIZATIONS": "ASSOCIATION", "AFFILIATE OF A FOREIGN ENTERPRISES": "SUCCURSALE", "AFFILIATE OF A FOREIGN NON-ENTREPRENEURIAL LEGAL ENTITIES": "SUCCURSALE",
           "PERMANENT ESTABLISHMENT OF A FOREIGN ENTERPRISES": "SUCCURSALE", "BRANCHES": "SUCCURSALE", "REPRESENTATIVES": "SUCCURSALE"},
    "tg": {"SARLU": "LIMITEE", "S.A.R.L": "LIMITEE", "S.A.R.L.": "LIMITEE", "S.A.R.L.U": "LIMITEE", "SCP": "PERSONNES", "SCI": "PERSONNES", "GIE": "PERSONNES"},
    "uz": {"MCHJ": "LIMITEE", "FERMER XO'JALIGI": "INDIVIDUELLE", "ФЕРМЕР ХУЖАЛИГИ": "INDIVIDUELLE", "ФЕРМЕР ХЎЖАЛИГИ": "INDIVIDUELLE", "DEHQON XO'JALIGI": "INDIVIDUELLE", "XUSUSIY KORXONA": "INDIVIDUELLE", "ХУСУСИЙ КОРХОНА": "INDIVIDUELLE",
           "OILAVIY KORXONA": "INDIVIDUELLE", "ОИЛАВИЙ КОРХОНА": "INDIVIDUELLE", "DAVLAT": "PUBLIC", "UNITAR KORXONA": "PUBLIC", "KOOPERATIV": "COOPERATIVE", "AKSIYADORLIK JAMIYATI": "ACTIONS", "АКЦИЯДОРЛИК ЖАМИЯТИ": "ACTIONS", "JAMOAT FONDI": "FONDATION", "FILIAL": "SUCCURSALE", "QO'SHMA KORXONA": "LIMITEE"},
    "sb": {"LOCAL": "LIMITEE", "OVERSEAS": "SUCCURSALE"},
    "am": {"ՍՊԸ": "LIMITEE", "ՓԲԸ": "ACTIONS", "ԲԲԸ": "ACTIONS", "ԱՁ": "INDIVIDUELLE", "ՀԿ": "ASSOCIATION", "ՀՄՏ": "ASSOCIATION", "Ա/Ձ": "INDIVIDUELLE", "Պ/Ձ": "PUBLIC", "Ա/Կ": "COOPERATIVE", "Ս/Կ": "COOPERATIVE", "Լ(Տ)Ը": "PERSONNES", "ՊՈԱԿ": "PUBLIC", "ՀՈԱԿ": "PUBLIC", "ՀԻՄՆԱԴՐԱՄ": "FONDATION", "ՄԱՍՆԱՃՅՈՒՂ": "SUCCURSALE"},
    "cm": {"SARL": "LIMITEE", "SARLU": "LIMITEE", "SAS": "ACTIONS", "SASU": "ACTIONS", "SA": "ACTIONS", "SAU": "ACTIONS", "SCI": "PERSONNES", "SCP": "PERSONNES", "SNC": "PERSONNES", "SCS": "PERSONNES", "GIE": "PERSONNES",
           "GIC": "COOPERATIVE", "SCOOPS": "COOPERATIVE", "COOPCA": "COOPERATIVE", "COOP": "COOPERATIVE", "ONG": "ASSOCIATION", "MUTUELLE": "ASSOCIATION", "EGLISE": "ASSOCIATION", "LYCEE": "PUBLIC", "COMMUNE": "PUBLIC",
           "ORGANISME À BUT NON LUCRATIF": "ASSOCIATION"},
    "cl": {"SPA": "ACTIONS", "EIRL": "INDIVIDUELLE", "SRL": "LIMITEE", "SCC": "PERSONNES", "SCA": "PERSONNES", "SCS": "PERSONNES", "SAGR": "ACTIONS",
           # 22.12 : sous-types du SII
           "OTRA OSFL": "ASSOCIATION", "SOCIEDADES DE HECHO": "PERSONNES", "JUNTA DE VECINOS, ORG. COMUNITARIA": "ASSOCIATION", "CLUB DEPORTIVO": "ASSOCIATION", "SINDICATO": "ASSOCIATION",
           "CORPORACION": "ASSOCIATION", "ASOC. GREMIAL": "ASSOCIATION", "OTRAS ORGANIZACIONES SIN P. JURIDICA": "ASSOCIATION", "CORPORACION EDUCACIONAL LEY 20845": "ASSOCIATION",
           "ENTIDAD INDIVIDUAL EDUCACIONAL LEY 20845": "ASSOCIATION", "SOC LEGAL MINERA": "PERSONNES", "BANCOS": "ACTIONS", "COMPANIAS DE SEGURO": "ACTIONS", "ADMINISTRADORA FONDOS DE PENSIONES": "ACTIONS",
           "AGENCIA": "SUCCURSALE", "ENTIDAD SIN RESIDENCIA": "SUCCURSALE", "OTRO ESTABLECIMIENTO PERMANENTE": "SUCCURSALE", "ORG. ADMINISTRACION PUBLICA": "PUBLIC", "MUNICIPALIDAD": "PUBLIC", "OTRO ORG. MUNICIPAL": "PUBLIC",
           "ORG. MINISTERIO JUSTICIA": "PUBLIC", "ORG. MINISTERIO DEFENSA": "PUBLIC", "ORG. MINISTERIO SALUD": "PUBLIC", "MINISTERIOS": "PUBLIC", "ORGANISMO AUTONOMO DEL ESTADO": "PUBLIC"},
}


CODES = {c: {k.upper(): v for k, v in t.items()} for c, t in CODES.items()}   # 22.12 : la forme lue est mise en majuscules ; les clés en minuscules (la, bb, ai, bs, gn, na, pr, mk) n'étaient jamais trouvées


# 30.12 : formes restées « autre » au contrôle de toutes les bases ; motifs sur le texte brut, pays par pays (Lituanie, Ukraine… n'étaient presque pas classées)
REGLES_PAYS = {
    # 1.01.2027, troisième et quatrième vagues
    "ad": [("LIMITEE", r"^SLU?$"), ("ACTIONS", r"^SAU?$")],
    "kz": [("LIMITEE", r"^ТОО$"), ("PUBLIC", r"^(ГУ|КГП)$"), ("ASSOCIATION", r"^Общественное объединение"), ("SUCCURSALE", r"^Филиал"), ("COOPERATIVE", r"кооператив|^КСК$"), ("FONDATION", r"(?i)фонд$"), ("ACTIONS", r"^АО$")],
    "kg": [("INDIVIDUELLE", r"^ИП$"), ("LIMITEE", r"^ОсОО$"), ("PUBLIC", r"^Учреждени"), ("ACTIONS", r"^(ОАО|ЗАО)$"), ("ASSOCIATION", r"^ОО$"), ("FONDATION", r"^ОФ$")],
    "tj": [("LIMITEE", r"^ООО$"), ("ACTIONS", r"^(ЗАО|ОАО)$"), ("PUBLIC", r"^ГУП$"), ("SUCCURSALE", r"^Филиал"), ("FONDATION", r"^МКФ$")], "tm": [("LIMITEE", r"^Hojalyk jemg"), ("ACTIONS", r"^Paýdarlar")],
    "dz": [("ACTIONS", r"^SPA$"), ("PUBLIC", r"^OPGI$")], "om": [("LIMITEE", r"^(LLC|SPC)$"), ("ACTIONS", r"^SAO[CG]$")], "cd": [("INDIVIDUELLE", r"^Personne physique")], "ly": [("LIMITEE", r"مسؤولية محدودة"), ("ACTIONS", r"مساهمة")],
    "sn": [("LIMITEE", r"^SUARL$"), ("PERSONNES", r"^GIE$")], "mg": [("LIMITEE", r"^SARLU$"), ("ACTIONS", r"^SAU$")], "cg": [("LIMITEE", r"^SARLU$"), ("ACTIONS", r"^SAU$"), ("PERSONNES", r"^GIE$")], "km": [("LIMITEE", r"^SARLU$")],
    "ml": [("PERSONNES", r"^GIE$")], "td": [("PERSONNES", r"^GIE$")], "xk": [("LIMITEE", r"^SH\.P\.K"), ("ACTIONS", r"^SH\.A"), ("PERSONNES", r"^O\.P\.")], "gl": [("LIMITEE", r"^ApS$"), ("PERSONNES", r"^I/S$")],
    "kw": [("LIMITEE", r"(?i)Almasuliah Almahduda"), ("ACTIONS", r"(?i)musahima|^Sharikat almusa"), ("INDIVIDUELLE", r"^Milkiat fardia"), ("ASSOCIATION", r"^Alsharikat ghayr")], "bq": [("ACTIONS", r"^N\.V\."), ("LIMITEE", r"^B\.V\.")],
    "uy": [("PERSONNES", r"^Sociedad de hecho")], "bm": [("LIMITEE", r"LLC$")], "gu": [("LIMITEE", r"^LLC$"), ("ASSOCIATION", r"(?i)exempt organization"), ("INDIVIDUELLE", r"(?i)^Sole")], "mp": [("ASSOCIATION", r"^Exempt org")], "as": [("ASSOCIATION", r"^Exempt org")], "fm": [("ASSOCIATION", r"^Exempt org")],
    "bn": [("LIMITEE", r"^Sendirian Berhad")], "sm": [("LIMITEE", r"^S\.R\.L\."), ("ACTIONS", r"^S\.P\.A\.")], "sr": [("PUBLIC", r"^Bij Wet")],
    # 31.12, deuxième vague
    "ma": [("PERSONNES", r"^(SCS|GIE)$")], "pa": [("PERSONNES", r"^(SOCIEDAD (ACCIDENTAL|CIVIL)|Sociedad Civil|Consorcio)"), ("ASSOCIATION", r"^(JUNTA DE COPROP|SINDICATO)")],
    "ae": [("LIMITEE", r"LLC$")], "ve": [("ACTIONS", r"^C\.A\.$"), ("LIMITEE", r"^S\.R\.L\.$"), ("PERSONNES", r"^Sociedad civil")], "mm": [("LIMITEE", r"^1 9 5 0")],
    "ir": [("COOPERATIVE", r"^تعاونی"), ("ACTIONS", r"^سهامی"), ("LIMITEE", r"^با مسئولیت"), ("PERSONNES", r"^(تضامنی|نسبی)")],
    "az": [("INDIVIDUELLE", r"^Fərdi"), ("LIMITEE", r"(?i)^Məhdud Məsul"), ("ACTIONS", r"(?i)səhmdar cəmiyyət"), ("PUBLIC", r"^Publik")],
    "by": [("LIMITEE", r"^(ООО|ОДО)$|^Tavarystva z abmezh"), ("ACTIONS", r"^(ОАО|ЗАО)$"), ("INDIVIDUELLE", r"^ИП$"), ("PUBLIC", r"^(КУП|РУП|ГУ|КУ)")],   # « унитарное предприятие » (УП, ЧУП) n'a pas d'équivalent : reste en « autre »
    "qa": [("LIMITEE", r"(?i)Almasuliah Almahduda"), ("ACTIONS", r"Almusahama"), ("PERSONNES", r"^Sharikat Alta|^Sharikat Almahasah")],
    "ca": [("ACTIONS", r"^Canada Business Corporations Act|^Canada Corporations Act Part I - "), ("ASSOCIATION", r"Not-for-profit|^Canada Corporations Act - Part +II$|Boards of Trade"), ("COOPERATIVE", r"Cooperative")],   # 30.12 : loi qui régit la société
    "ro": [("PUBLIC", r"^RA$"), ("LIMITEE", r"^SRL"), ("ACTIONS", r"^SA$"), ("INDIVIDUELLE", r"^(PFA|PF|II)$"), ("PERSONNES", r"^(AF|IF|SNC|SCS)$"), ("COOPERATIVE", r"^(CA|OC[A-Z]?)$")],
    "my": [("LIMITEE", r"Sendirian Berhad"), ("ACTIONS", r"^Berhad"), ("PERSONNES", r"Perkongsian"), ("COOPERATIVE", r"^Koperasi")],
    "lt": [("SUCCURSALE", r"(?i)filial|atstovybė"), ("LIMITEE", r"(?i)uždaroji akcinė|mažoji bendrija"), ("ACTIONS", r"(?i)akcinė bendrovė"), ("PUBLIC", r"(?i)biudžetinė|valstybės įmonė|savivaldybės įmonė"), ("FONDATION", r"(?i)fondas"), ("ASSOCIATION", r"(?i)viešoji įstaiga|^bendrija|asociacija|profesinė sąjunga|sodininkų|religin"), ("INDIVIDUELLE", r"(?i)individuali įmonė"), ("COOPERATIVE", r"(?i)kooperat"), ("PERSONNES", r"(?i)ūkinė bendrija")],
    "ua": [("LIMITEE", r"ОБМЕЖЕНОЮ|ДОДАТКОВОЮ"), ("ACTIONS", r"АКЦІОНЕРН"), ("COOPERATIVE", r"КООПЕРАТ|СПОЖИВЧЕ ТОВАРИСТВО"), ("PERSONNES", r"ПОВНЕ ТОВАРИСТВО|КОМАНДИТНЕ"), ("SUCCURSALE", r"ФІЛІЯ|ПРЕДСТАВНИЦТВО"), ("PUBLIC", r"КОМУНАЛЬН|ДЕРЖАВН|КАЗЕНН|МІСЦЕВОГО САМОВРЯДУВАННЯ"), ("FONDATION", r"БЛАГОДІЙН|^ФОНД"),
           ("ASSOCIATION", r"ГРОМАДСЬК|СПІВВЛАСНИКІВ|ПРОФСПІЛКА|РЕЛІГІЙНА|ПОЛІТИЧНА|САДІВНИЧЕ|АСОЦІАЦІЯ|САМООРГАНІЗАЦІЇ|СПІЛКА")],   # « приватне підприємство » et « фермерське господарство » n'ont pas d'équivalent : restent en « autre »
    "sk": [("INDIVIDUELLE", r"roľník"), ("ACTIONS", r"^Jednoduchá spoločnosť na akcie"), ("PERSONNES", r"^Verejná obchodná"), ("SUCCURSALE", r"rganizačná zložka"), ("ASSOCIATION", r"(?i)spoločenstv|Poľovníck|Cirkevn|^Nezisková"), ("PUBLIC", r"Rozpočtov|Príspevkov")],
    "ee": [("ASSOCIATION", r"Korteriühistu|Ametiühing"), ("PERSONNES", r"Täisühing"), ("PUBLIC", r"(?i)(?<!siht)asutus|avalik-õiguslik")],
    "lv": [("INDIVIDUELLE", r"Zemnieku saimniecība"), ("SUCCURSALE", r"pārstāvniecība"), ("ASSOCIATION", r"Sabiedriskā organizācija|Draudze"), ("PUBLIC", r"Valsts uzņēmums")],
    "si": [("SUCCURSALE", r"Poslovna enota"), ("PUBLIC", r"Javni zavod"), ("ASSOCIATION", r"Sindikat|Verska skupnost"), ("INDIVIDUELLE", r"sobodajal")],
    "cz": [("ASSOCIATION", r"^(145|707|722|761)$"), ("PUBLIC", r"^331$"), ("ACTIONS", r"^932$")],
    "no": [("ASSOCIATION", r"^ESEK$"), ("SUCCURSALE", r"^UTLA$"), ("COOPERATIVE", r"^BRL$"), ("PERSONNES", r"^SAM$"), ("LIMITEE", r"^BA$")],
    "co": [("LIMITEE", r"^EMPRESAS UNIPERSONALES"), ("ASSOCIATION", r"^CORPORACIONES$"), ("COOPERATIVE", r"^FONDO DE EMPLEADOS")],
    "ar": [("PERSONNES", r"CAPITULO I SECCION IV"), ("ACTIONS", r"^ECONOMIA MIXTA")],
    "au": [("FIDUCIE", r"Superannuation Fund|APRA Fund|Approved Deposit"), ("ASSOCIATION", r"^Strata"), ("COOPERATIVE", r"^Co-operative")],
    "ba": [("INDIVIDUELLE", r"^s\.p\.$")], "bg": [("LIMITEE", r"^Е?ООД$"), ("ACTIONS", r"^Е?АД$"), ("PERSONNES", r"^(СД|ДЗЗД|КДА?)$|^Druzhestvo uchredeno"), ("INDIVIDUELLE", r"^ЕТ$"), ("PUBLIC", r"^ДП$"), ("COOPERATIVE", r"^Кооперация"), ("ACTIONS", r"^АДСИЦ$")], "gr": [("LIMITEE", r"^(ΙΚΕ|ΕΠΕ)$|^Idiotiki Etaireia"), ("ACTIONS", r"^ΑΕ$"), ("PERSONNES", r"^(ΟΕ|ΕΕ)$|^Astiki"), ("COOPERATIVE", r"^ΣΥΝΕΤ"), ("PUBLIC", r"^Nomika Prosopa Dim")],
    "hu": [("LIMITEE", r"^Korlátolt"), ("ACTIONS", r"^Részvény"), ("PERSONNES", r"^(Betéti|Közkereseti)|gyvédi Iroda"), ("INDIVIDUELLE", r"^Egyéni"), ("PUBLIC", r"^Önkormányzat|^Költségvetési|^Egyéb köztestület"), ("LIMITEE", r"^Kft"), ("PERSONNES", r"^(Bt|Kkt)\.|^Közjegyzői iroda"), ("ACTIONS", r"^(Zrt|Nyrt)"), ("SUCCURSALE", r"fióktelep"), ("FIDUCIE", r"^Befektetési alap"), ("ASSOCIATION", r"^(Társasház|Egyházi|Szövetség)")], "tr": [("FIDUCIE", r"^Fonlar"), ("INDIVIDUELLE", r"^şahıs"), ("ASSOCIATION", r"^dernek"), ("PUBLIC", r"^kamu tüzel"), ("LIMITEE", r"^Limited Şirketi"), ("ACTIONS", r"^Anonim Şirketi")],
    "vn": [("ACTIONS", r"^Công ty cổ phần"), ("LIMITEE", r"^Công ty trách"), ("INDIVIDUELLE", r"^(Hộ kinh doanh|Doanh nghiệp tư nhân)"), ("SUCCURSALE", r"^(Chi nhánh|Văn phòng đại diện|Địa điểm)"), ("PERSONNES", r"^Công ty hợp danh")], "th": [("ACTIONS", r"มหาชน|^บมจ"), ("PERSONNES", r"^(ห้าง|หจก)"), ("LIMITEE", r"^บริษัท"), ("INDIVIDUELLE", r"^บุคคลธรรมดา")], "ru": [("LIMITEE", r"^ООО"), ("ACTIONS", r"^(АО|НПАО|ПАО)")],
    "jo": [("INDIVIDUELLE", r"مؤسسة فردية"), ("ACTIONS", r"مساهمة عامة"), ("LIMITEE", r"مسؤولية محدودة|almasuwliat almahduda"), ("ACTIONS", r"musahama"), ("PERSONNES", r"altawsia|altadamun")], "mz": [("LIMITEE", r"^Sociedade por quotas"), ("INDIVIDUELLE", r"^Empresa Individual")],
    "sa": [("INDIVIDUELLE", r"^Establishment$"), ("ACTIONS", r"^sharikat 'amwal|(?i:almusahama)"), ("LIMITEE", r"^sharikat dhat ras mal")], "et": [("LIMITEE", r"^Private Limited"), ("ASSOCIATION", r"^Civil Society")], "lb": [("ACTIONS", r"^SAL$"), ("INDIVIDUELLE", r"^Proprietorship")], "bh": [("LIMITEE", r"^W\.L\.L"), ("ACTIONS", r"^B\.S\.C")], "eg": [("ACTIONS", r"^Joint Stock|^ش\.م\.م"), ("LIMITEE", r"^ش\.ذ\.م\.م"), ("ASSOCIATION", r"^جمعية")], "us-ia": [("ACTIONS", r"^1[0-3] - "), ("COOPERATIVE", r"CO-OP")],
    "id": [("LIMITEE", r"^(Perseroan Terbatas|PT$)"), ("PERSONNES", r"^(Persekutuan|CV$)"), ("INDIVIDUELLE", r"^(UD|PD)$|^Usaha Dagang"), ("PUBLIC", r"^BUMDes|^Perusahaan Perseroan"), ("COOPERATIVE", r"^Koperasi")], "is": [("LIMITEE", r"^ehf\.?$"), ("ACTIONS", r"^hf\.?$"), ("PERSONNES", r"^s(l)?f\.?$"), ("LIMITEE", r"^Einkahluta"), ("ACTIONS", r"^Hluta"), ("PERSONNES", r"^Sameignar"), ("COOPERATIVE", r"^Samvinnu"), ("FONDATION", r"^Sjálfseignar")],
    "pe": [("LIMITEE", r"^Empresa Individual")], "py": [("LIMITEE", r"^Empresa Individual")], "gt": [("LIMITEE", r"^(Empresa Individual|Sociedad de Emprend)"), ("ASSOCIATION", r"^Organizacion No Gub")], "za": [("LIMITEE", r"^(Close Corp|Private Comp)"), ("ASSOCIATION", r"^Non-Profit"), ("ACTIONS", r"^Public [Cc]ompany"), ("LIMITEE", r"^Personal Liability"), ("COOPERATIVE", r"^Co-operative"), ("SUCCURSALE", r"^External"), ("FIDUCIE", r"^pension fund")], "cn": [("PERSONNES", r"合伙"), ("LIMITEE", r"有限责任公司")],
    "mx": [("PERSONNES", r"^Sociedad (Civil|de Producción)")], "it": [("ACTIONS", r"^Società (per Azioni|Europea)"), ("PUBLIC", r"^(Pubbliche|Gestori di Pubblici|Stazioni Appaltanti|Enti Nazionali|Ente Pubblico|Azienda Speciale|Societa. in Conto)"), ("PERSONNES", r"^(Consorzio|Contratto Di Rete|Gruppo Europeo)"), ("FIDUCIE", r"^Fondo Pensione"), ("ASSOCIATION", r"^(Ente Morale|Ente Sociale|Società Di Mutuo)")], "nl": [("PUBLIC", r"(?i)^publiekrechtelijke|overheidsorg"), ("FIDUCIE", r"^fonds voor gemene"), ("PERSONNES", r"^rederij"), ("SUCCURSALE", r"(?i)^(buitenlandse|kapitaalvennootschap b|overige buitenlandse)")], "pt": [("FIDUCIE", r"^(Fundo|Organismos de inv)")], "rs": [("ACTIONS", r"^AD$"), ("ASSOCIATION", r"^Association ou"), ("COOPERATIVE", r"^Zadružni")],
    "pk": [("PERSONNES", r"^Association of Persons")], "ke": [("INDIVIDUELLE", r"^Business name")], "ng": [("INDIVIDUELLE", r"^Business name")], "dk": [("LIMITEE", r"^Iværks")],
    "ph": [("INDIVIDUELLE", r"^Single Propriet")], "mo": [("INDIVIDUELLE", r"pessoa singular")], "tn": [("LIMITEE", r"^SUARL$")],
}


def classer_code(cc, forme, lib):
    f = str(forme or "").strip().upper()
    for k, motif in REGLES_PAYS.get(cc, ()):
        if re.search(motif, str(forme or "").strip()) or (len(str(forme or "").strip()) == 4 and re.search(motif, str(lib or "").strip())):   # code ELF : règle lue aussi sur son nom
            return k
    if cc == "se":
        f = f.split("-")[0]
    if cc == "es":
        f = f.replace(".", "").strip()
    if cc in CODES and f in CODES[cc]:
        return CODES[cc][f]
    if cc.startswith("us-"):   # 28.12 : listes fédérales (IRS, SBA)
        k = {"EXEMPT ORGANIZATION": "ASSOCIATION", "SINGLE MEMBER LLC": "LIMITEE", "HOUSING CO-OP": "COOPERATIVE", "PROFESSIONAL CORPORATION": "ACTIONS"}.get(f)
        if k:
            return k
    if cc == "us-co" and f.startswith("F"):
        return "SUCCURSALE"   # entité d'un autre État enregistrée au Colorado
    if cc == "vi":   # Îles Vierges américaines : « Domestic … », « Foreign … »
        return ("SUCCURSALE" if f.startswith(("FOREIGN", "ALIEN")) else "ASSOCIATION" if "NONPROFIT" in f or "LABOR" in f else "COOPERATIVE" if "COOPERATIVE" in f else "PERSONNES" if "PARTNERSHIP" in f
                else "LIMITEE" if "LIMITED LIABILITY COMPANY" in f else "ACTIONS" if "CORPORATION" in f else "AUTRE" if f in ("TRADE NAME", "RESERVED NAME") else None)
    if cc == "br":
        c = f
        if c.startswith("1"): return "PUBLIC"
        if c in ("2135", "4014", "4120") or c.startswith("4"): return "INDIVIDUELLE"
        if c in ("2038", "2046", "2054", "2076"): return "ACTIONS"
        if c in ("2062", "2240", "2305", "2313", "2330"): return "LIMITEE"
        if c in ("2143", "2151", "2178"): return "COOPERATIVE"
        if c in ("3069", "3077", "3301"): return "FONDATION"
        if c.startswith("3"): return "ASSOCIATION"
        if c.startswith("2"): return "PERSONNES"
        if c.startswith("5"): return "SUCCURSALE"
    for k, motif in REGLES_BRUT:
        if re.search(motif, str(lib or "")):
            return k
    return None


def classer(libelle):
    n = norm(libelle)
    for c, motif in REGLES:
        if re.search(motif, n):
            return c
    for c, motif in REGLES_SUITE:
        if re.search(motif, n):
            return c
    return "AUTRE"


def tables_codes():
    """Libellés officiels pour les pays qui ne donnent qu'un code."""
    t = {}
    try:   # France : catégories juridiques INSEE (niveau III), fichier CSV de l'API Sirene (nomenclature)
        b = get("https://www.insee.fr/fr/statistiques/fichier/2028129/cj_septembre_2022.xls")
        x = pd.read_excel(io.BytesIO(b), sheet_name=None, dtype=str, header=None)
        f = {}
        for feuille in x.values():
            for r in feuille.itertuples(index=False):
                if r[0] and re.fullmatch(r"\d{4}", str(r[0]).strip()) and len(r) > 1:
                    f[str(r[0]).strip()] = str(r[1]).strip()
        t["fr"] = f
        print(f"[formes] France : {len(f)} catégories juridiques INSEE", flush=True)
    except Exception as e:
        print(f"[formes] France : table INSEE non lue ({type(e).__name__} {str(e)[:100]})", flush=True)
    t["jp"] = {"101": "Organe de l'État (国の機関)", "201": "Collectivité locale (地方公共団体)", "301": "Kabushiki kaisha (株式会社)",
               "302": "Yugen kaisha (有限会社)", "303": "Gomei kaisha, en nom collectif (合名会社)", "304": "Goshi kaisha, en commandite (合資会社)",
               "305": "Godo kaisha (合同会社)", "399": "Autre société inscrite (その他の設立登記法人)", "401": "Société étrangère (外国会社等)",
               "499": "Autre (その他)"}
    try:   # Norvège : formes d'organisation (Brønnøysund, API ouverte)
        x = json.loads(get("https://data.brreg.no/enhetsregisteret/api/organisasjonsformer"))
        lst = x.get("_embedded", {}).get("organisasjonsformer", [])
        t["no"] = {o["kode"]: o["beskrivelse"] for o in lst}
        print(f"[formes] Norvège : {len(t['no'])} formes Brønnøysund", flush=True)
    except Exception as e:
        print(f"[formes] Norvège : table non lue ({type(e).__name__} {str(e)[:100]})", flush=True)
    try:   # Tchéquie : číselník 56 (právní forma), ČSÚ
        b = None
        for u in ("https://apl.czso.cz/iSMS/do_cis_export?kodcis=56&typdat=0&cisjaz=203&format=2&separator=%2C",
                  "https://apl2.czso.cz/iSMS/do_cis_export?kodcis=56&typdat=0&cisjaz=203&format=2&separator=%2C",
                  "https://apl.czso.cz/iSMS/cisexp.jsp?kodcis=56&typdat=0&cisvaz=&datpohl=&cisjaz=203&format=2&separator=%2C"):
            try:
                b = get(u); break
            except Exception as e:
                print(f"[formes] Tchéquie : {u[:50]}… {type(e).__name__}", flush=True)
        try:
            x = pd.read_csv(io.BytesIO(b), dtype=str, encoding="utf-8", on_bad_lines="skip")
        except UnicodeDecodeError:
            x = pd.read_csv(io.BytesIO(b), dtype=str, encoding="cp1250", on_bad_lines="skip")
        x.columns = [c.lower() for c in x.columns]
        kc = next(c for c in x.columns if c.startswith("chodnota")); kt = next(c for c in x.columns if c.startswith("text"))
        t["cz"] = dict(zip(x[kc].str.strip(), x[kt].str.strip()))
        print(f"[formes] Tchéquie : {len(t['cz'])} formes ČSÚ", flush=True)
    except Exception as e:
        print(f"[formes] Tchéquie : table non lue ({type(e).__name__} {str(e)[:100]})", flush=True)
    try:   # Brésil : Naturezas (Receita Federal, même partage que les données CNPJ)
        auth = {"Authorization": "Basic " + base64.b64encode(b"YggdBLfdninEJX9:").decode()}
        for mois in ("2026-12", "2026-11"):
            try:
                b = get(f"https://arquivos.receitafederal.gov.br/public.php/webdav/{mois}/Naturezas.zip", auth)
                break
            except Exception:
                b = None
        with zipfile.ZipFile(io.BytesIO(b)) as zf:
            x = pd.read_csv(zf.open(zf.namelist()[0]), sep=";", header=None, dtype=str, encoding="cp1252")
        t["br"] = dict(zip(x[0].str.strip(), x[1].str.strip()))
        print(f"[formes] Brésil : {len(t['br'])} naturezas jurídicas", flush=True)
    except Exception as e:
        print(f"[formes] Brésil : table non lue ({type(e).__name__} {str(e)[:100]})", flush=True)
    return t


# Codes français : règles par tranche quand le libellé manque (nomenclature INSEE)
def classer_fr(code, lib):
    c = str(code or "")
    if c == "1000": return "INDIVIDUELLE"
    if lib:
        k = classer(lib)
        if k != "AUTRE": return k
    if c.startswith("54"): return "LIMITEE"
    if c[:2] in ("55", "56") or c.startswith("57"): return "ACTIONS"
    if c[:2] in ("52", "53", "65") or c.startswith("2"): return "PERSONNES"
    if c.startswith("51") or c.startswith("63"): return "COOPERATIVE"
    if c.startswith("92"): return "ASSOCIATION"
    if c.startswith("93"): return "FONDATION"
    if c.startswith("7") or c.startswith("4"): return "PUBLIC"
    return "AUTRE"


def elf_liste():
    b = get("https://www.gleif.org/lei-data/code-lists/iso-20275-entity-legal-forms-code-list/2026-02-19-elf-code-list-v1.6.csv")
    d = pd.read_csv(io.BytesIO(b), dtype=str, encoding="utf-8-sig")
    print(f"[formes] liste ELF : {len(d)} lignes ; colonnes {list(d.columns)[:12]}", flush=True)
    return d


def elf_index(elf, cc):
    cpays = next((c for c in elf.columns if "country code" in c.lower() and "sub" not in c.lower()), None)
    loc = [c for c in elf.columns if any(m in c.lower() for m in ("local", "transliterated", "abbreviation"))]
    ccode = next(c for c in elf.columns if c.lower().startswith("elf code"))
    e = elf[elf[cpays].str.upper() == cc.upper()] if cpays else elf.iloc[0:0]
    idx = {}
    for _, r in e.iterrows():
        for c in loc:
            for part in str(r[c] or "").split(";"):
                k = norm(part)
                if k and k != "nan":
                    idx.setdefault(k, r[ccode])
    return idx


# 23.12 : territoires dont les sociétés sont inscrites au registre d'un autre pays : mêmes codes de formes
PARENT = {**dict.fromkeys(("gp", "mq", "gf", "re", "pm", "yt", "bl", "mf", "wf"), "fr"), "ax": "fi", "sj": "no", "nf": "au", "cx": "au", "cc": "au"}


if __name__ == "__main__":
    cli = boto3.client("s3", endpoint_url=f"https://{os.environ['R2_ACCOUNT_ID']}.r2.cloudflarestorage.com",
                       aws_access_key_id=os.environ["R2_ACCESS_KEY_ID"], aws_secret_access_key=os.environ["R2_SECRET_ACCESS_KEY"],
                       region_name="auto")
    elf = elf_liste(); codes = tables_codes()
    ccode = next(c for c in elf.columns if c.lower().startswith("elf code"))
    cloc = next(c for c in elf.columns if "local name" in c.lower())
    ctr = next((c for c in elf.columns if "transliterated name" in c.lower()), cloc)
    elf_nom = {}
    for _, r in elf.iterrows():   # code ELF -> nom (translittéré si possible, pour les règles)
        elf_nom.setdefault(r[ccode], str(r[ctr] if isinstance(r[ctr], str) and r[ctr] else r[cloc]))
    os.makedirs("europe/formes", exist_ok=True)
    resume = {}; lei_formes = None
    for cc in sys.argv[1].split(","):
        try:
            cli.download_file("openfirm-site", f"_state/europe/{cc}/entreprises.parquet", "/tmp/f.parquet")
            import pyarrow.parquet as pq
            cols = [c for c in ("forme_brute", "statut", "individuelle", "lei") if c in pq.ParquetFile("/tmp/f.parquet").schema.names]
            d = pd.read_parquet("/tmp/f.parquet", columns=cols); os.remove("/tmp/f.parquet")
            if pd.api.types.is_numeric_dtype(d["forme_brute"]):   # 23.12 : outre-mer, codes INSEE lus comme des nombres (5710) -> texte
                d["forme_brute"] = d["forme_brute"].map(lambda v: None if pd.isna(v) else (str(int(v)) if isinstance(v, (int, float)) else str(v))).astype(object)
            if "lei" in d:   # 23.12 : forme absente mais société avec LEI -> code ELF du fichier GLEIF
                sans = d["lei"].notna() & (d["forme_brute"].isna() | d["forme_brute"].astype(str).str.contains("non précisée"))
                if sans.any():
                    if lei_formes is None:
                        cli.download_file("openfirm-site", "_state/europe/monde/lei.parquet", "/tmp/lei.parquet")
                        g = pd.read_parquet("/tmp/lei.parquet", columns=["LEI", "Entity.LegalForm.EntityLegalFormCode"]).dropna()
                        lei_formes = g[~g["Entity.LegalForm.EntityLegalFormCode"].isin(["8888", "9999"])].drop_duplicates("LEI").set_index("LEI")["Entity.LegalForm.EntityLegalFormCode"]
                    d["forme_brute"] = d["forme_brute"].astype(object); t = d.loc[sans, "lei"].map(lei_formes).astype(object)
                    d.loc[t[t.notna()].index, "forme_brute"] = t[t.notna()]
            if "individuelle" in d:
                vide = d["forme_brute"].isna() | (d["forme_brute"].astype(str).str.strip() == "")
                ind = d["individuelle"].fillna(False).astype(bool)
                d.loc[vide & ind, "forme_brute"] = "(entreprise individuelle)"
                d.loc[vide & ~ind, "forme_brute"] = "(société, forme non précisée)"
            vc = d.groupby(d["forme_brute"].fillna("(vide)").astype(str)).agg(total=("statut", "size"),
                                                                              actives=("statut", lambda s: int((s == "actif").sum())))
            base = PARENT.get(cc, cc); idx = elf_index(elf, base); table = codes.get(base, {})
            formes = []
            for f, r in vc.sort_values("total", ascending=False).iterrows():
                lib = table.get(f.strip(), f) if table else f
                if f.strip() in elf_nom:   # socle GLEIF : la forme est un code ELF
                    lib = elf_nom[f.strip()]
                if f == "(entreprise individuelle)":
                    cat = "INDIVIDUELLE"
                elif base == "fr":
                    cat = classer_fr(f, table.get(f.strip()))
                else:
                    cat = classer_code(base, f, lib) or classer(lib)
                elf_code = (f.strip() if f.strip() in elf_nom else None) or idx.get(norm(lib)) or idx.get(norm(f))
                formes.append({"forme": f, "libelle": lib, "categorie": cat, "elf": elf_code, "total": int(r.total), "actives": int(r.actives)})
            tot = sum(x["total"] for x in formes); cl = sum(x["total"] for x in formes if x["categorie"] != "AUTRE")
            par_cat = {}
            for x in formes:
                par_cat[x["categorie"]] = par_cat.get(x["categorie"], 0) + x["actives"]
            resume[cc] = {"formes": len(formes), "classees_pct": round(100 * cl / max(tot, 1), 2),
                          "elf_trouves": sum(1 for x in formes if x["elf"]), "actives_par_categorie": par_cat}
            json.dump(formes, open(f"europe/formes/{cc}.json", "w"), ensure_ascii=False, indent=0)
            print(f"[{cc}] {json.dumps(resume[cc], ensure_ascii=False)}", flush=True)
        except Exception as e:
            print(f"[{cc}] ÉCHEC : {type(e).__name__}: {str(e)[:200]}", flush=True)
    old = {}
    try:
        old = json.load(open("europe/formes/resume.json"))
    except Exception:
        pass
    old.update(resume)
    json.dump(old, open("europe/formes/resume.json", "w"), ensure_ascii=False, indent=1)

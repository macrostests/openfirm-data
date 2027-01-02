"""Delaware : le registre lui-même est payant. Sociétés de droit du Delaware citées dans des listes publiques (essais)."""
import json, re, urllib.parse


def sonde(R):
    pd = R.pd; c = R.r2(); B = "openfirm-site"
    def essai(f):
        try:
            f()
        except Exception as e:
            print(f.__name__, type(e).__name__, str(e)[:200], flush=True)
    def lei():
        c.download_file(B, "_state/europe/monde/lei.parquet", "/tmp/lei.parquet"); d = pd.read_parquet("/tmp/lei.parquet"); d = d[d["Entity.LegalJurisdiction"].eq("US-DE")]
        print("LEI droit US-DE", len(d), d["Entity.EntityStatus"].value_counts().to_dict(), d["Entity.EntityCategory"].value_counts(dropna=False).to_dict(), d["Entity.RegistrationAuthority.RegistrationAuthorityID"].value_counts().head(8).to_dict())
        n = d["Entity.RegistrationAuthority.RegistrationAuthorityEntityID"]; print("numéros", n.notna().sum(), n.nunique(), n.dropna().map(R.masque).value_counts().head(15).to_dict())
        print("formes", d["Entity.LegalForm.EntityLegalFormCode"].value_counts().head(12).to_dict(), "creation", d["Entity.EntityCreationDate"].notna().sum())
    def bases():
        r = c.list_objects_v2(Bucket=B, Prefix="_state/europe/us-"); K = [x["Key"] for x in r["Contents"]]
        for k in K:
            if k.endswith("details.parquet"):
                c.download_file(B, k, "/tmp/x.parquet"); d = pd.read_parquet("/tmp/x.parquet"); j = "x_juridiction"
                if j in d:
                    v = d[j].fillna("").str.upper(); m = v.str.contains("DELAWARE") | v.eq("DE"); print(k.split("/")[2], len(d), "Delaware", int(m.sum()), v[m].value_counts().head(4).to_dict())
                else:
                    print(k.split("/")[2], len(d), "sans juridiction", [x for x in d.columns if x[:2] == "x_"][:14])
    P = R.Poli()
    def soc(dom, i, col):
        q = urllib.parse.urlencode({"$select": f"{col}, count(*) as n", "$where": f"upper({col}) like '%DELAWARE%' or upper({col})='DE'", "$group": col, "$order": "n desc", "$limit": 5})
        print(dom, i, P.lire(f"https://{dom}/resource/{i}.json?{q}")[2][:300])
    def s1(): soc("data.colorado.gov", "4ykn-tg5h", "jurisdictonofformation")
    def s2(): soc("data.oregon.gov", "tckn-sxa6", "jurisdiction")
    def s3(): soc("data.ny.gov", "n9v6-gdp6", "jurisdiction")
    def s4(): print("ny all filings", P.lire("https://data.ny.gov/resource/63wc-4exh.json?$limit=1")[2][:900])
    def s5(): print("ct", P.lire("https://data.ct.gov/resource/n7gp-d28j.json?$limit=1")[2][:1500])
    def cat():
        for q in ("foreign corporations jurisdiction", "state of incorporation", "business entities registered", "corporations"):
            j = json.loads(P.lire("https://api.us.socrata.com/api/catalog/v1?" + urllib.parse.urlencode({"q": q, "only": "dataset", "limit": 100}))[2])
            for x in j["results"]:
                n = " ".join(x["resource"]["columns_field_name"]).lower()
                if re.search(r"juris|incorporat|state_of_(form|org|inc)|home_?state|formation_state|domicil", n):
                    print(x["metadata"]["domain"], x["resource"]["id"], x["resource"]["name"][:60], re.findall(r"\S*(?:juris|incorp|state_of|home_?state|formation_state|domicil)\S*", n)[:4])
        j = json.loads(P.lire("https://api.us.socrata.com/api/catalog/v1?domains=data.delaware.gov&search_context=data.delaware.gov&only=dataset&limit=400")[2]); print("delaware", len(j["results"]), " | ".join(x["resource"]["id"] + " " + x["resource"]["name"][:45] for x in j["results"])[:7000])
    def liens(u, motif):
        k, e, b = P.lire(u); t = b.decode("utf-8", "replace"); L = re.findall(r'href="([^"]+)"', t); L = [x for x in L if re.search(motif, x)]; print(u, k, len(b), len(L), L[:4], L[-3:]); return L
    def uspto(): liens("https://www.uspto.gov/ip-policy/economic-research/research-datasets/trademark-case-files-dataset", r"(?i)zip|csv|data\.uspto|bulkdata")
    def sec(): liens("https://www.sec.gov/data-research/sec-markets-data/form-d-data-sets", r"(?i)zip")
    for f in (lei, bases, s1, s2, s3, s4, s5, cat, uspto, sec):
        essai(f)

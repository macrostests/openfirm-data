# Mariannes du Nord : annuaire public du registre des sociétés (portail de dépôt du registraire) ; listes officielles et fédérales à défaut


def sonde(R):
    import re, json
    P = R.Poli(); B = "https://efs.registrar.cnmi.gov/assets/"; L = lambda x: P.lire(B + x)[2].decode("utf8", "replace")
    def dit(s):
        for i in range(0, len(s), 1000): print("|", s[i:i + 1000])
    d = L("Directory-D3lkGBQp.js"); dit(d); s = L("core-CCb-fEHC.js")
    i = s.find("async function $(e,t)"); dit(s[i - 3500:i + 9000])
    for x in re.finditer(r"knackPublic|publicDirectory|searchDirectory|[Dd]irectory", s): print(">", s[max(0, x.start() - 150):x.end() + 250])
    i = L("index-Bxv-Veki.js"); print([i[max(0, x.start() - 200):x.end() + 300] for x in re.finditer(r"/directory", i)][:4])

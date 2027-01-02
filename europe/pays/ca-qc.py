"""Québec : listes ouvertes portant le numéro d'entreprise (NEQ). Le fichier du Registraire des entreprises n'est pas lu (usage commercial interdit)."""
import json, re, io, urllib.parse


def sonde(R):
    P = R.Poli(); B = "https://www.donneesquebec.ca/recherche/api/3/action/"; vus = {}
    for q in ("NEQ", "numéro d'entreprise du Québec", "entreprises", "permis titulaires", "licences", "registre", "fournisseurs contrats", "employeurs", "établissements", "commerces", "organismes", "SEAO", "transport véhicules lourds", "subventions", "lobbyistes", "agréments", "certificats autorisation"):
        try:
            c, e, b = P.lire(B + "package_search?rows=60&q=" + urllib.parse.quote(q)); r = json.loads(b)["result"]; print("#", q, c, r["count"])
            for p in r["results"]:
                if p["name"] in vus: continue
                vus[p["name"]] = 1
                F = [x for x in p["resources"] if (x.get("format") or "").upper() in ("CSV", "XLSX", "XLS", "JSON", "ZIP", "XML", "GEOJSON", "TXT")]
                if F and re.search(r"(?i)entrepri|NEQ|permis|licenc|regist|titulair|commerc|employeur|fourniss|contrat|organis|établiss|société|agré|exploitant|certifi|subvent|aliment|occup", json.dumps([p["title"], p.get("notes")], ensure_ascii=False)):
                    print("  ", p["name"][:75], "|", (p.get("organization") or {}).get("name", "")[:25], "|", (p.get("license_id") or "")[:12], "|", len(F), "|", str(F[0].get("size")), (F[0].get("last_modified") or "")[:10], "NEQ" if re.search(r"\bNEQ\b", json.dumps(p, ensure_ascii=False)) else "")
        except Exception as x: print("ERR", type(x).__name__, str(x)[:150])

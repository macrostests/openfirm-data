"""Montana : essais des sources ouvertes de l'État et des listes fédérales."""
import json, re


def voir(P, R, u, n=900, motif=None):
    try:
        c, h, b = P.lire(u, timeout=90, maxi=400000); t = b.decode("utf-8", "replace")
        if "f=json" in u or "/api/" in u:
            try:
                j = json.loads(t)
                if "layers" in j or "fields" in j or "services" in j:
                    print("##", u, c, "|", re.sub(r"<[^>]+>", " ", str(j.get("copyrightText")))[:200], "|", re.sub(r"<[^>]+>|\s+", " ", str(j.get("description") or j.get("serviceDescription")))[:400], "| max", j.get("maxRecordCount"), "|", [(l["id"], l["name"]) for l in j.get("layers", [])][:25], [s["name"] for s in j.get("services", [])][:80], j.get("folders"), [f["name"] for f in j.get("fields") or []][:70], flush=True); return
                if "result" in j:
                    r = j["result"]; r = r if isinstance(r, dict) else {}
                    print("##", u, c, r.get("license_title"), [(x.get("name"), x.get("url"), x.get("size")) for x in r.get("resources", [])][:20], [(x["name"], x["title"]) for x in r.get("results", [])][:60], flush=True); return
                print("##", u, c, t[:n], flush=True); return
            except ValueError:
                pass
        L = re.findall(r'href=["\']?([^"\' >]+)', t); x = re.sub(r"(?s)<script.*?</script>|<style.*?</style>", " ", t); x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", x))
        print("##", u, c, h.get("Content-Type"), h.get("Content-Length"), len(b), x[:n], "| LIENS", [l for l in dict.fromkeys(L) if re.search(motif or r"(?i)\.(zip|csv|xlsx?|txt|gdb)", l)][:40], flush=True)
    except Exception as e:
        print("##", u, type(e).__name__, str(e)[:160], flush=True)


def sonde(R):
    P = R.Poli()
    for u in ("https://gisservice.mt.gov/ArcGIS/rest/services/msdi_cadastral_map_v1/MapServer?f=json", "https://gisservice.mt.gov/ArcGIS/rest/services/msdi_cadastral_map_v1/MapServer/1?f=json", "https://gis.dnrc.mt.gov/arcgis/rest/services/DNRALL/Cadastral/MapServer/0?f=json",
              "https://gis2.statelands.wyo.gov/arcgis/rest/services/oslisde/Parcels2025/MapServer?f=json", "https://gis2.statelands.wyo.gov/arcgis/rest/services/oslisde/Parcels2025/MapServer/0?f=json", "https://gis.deq.wyo.gov/arcgis/rest/services/WY_PARCELS/MapServer?f=json",
              "https://gis.transportation.wv.gov/arcgis/rest/services/Economic/MapServer?f=json", "https://services.wvgis.wvu.edu/arcgis/rest/services/Planning_Cadastre/WV_Parcels/MapServer/0?f=json",
              "https://sdgis.sd.gov/host/rest/services/Hosted/South_Dakota_DOR/FeatureServer?f=json", "https://sdgis.sd.gov/host/rest/services/Hosted?f=json", "https://services1.arcgis.com/GOcSXpzwBHyk2nog/ArcGIS/rest/services?f=json",
              "https://data.sba.gov/api/3/action/package_show?id=7-a-504-foia", "https://data.sba.gov/api/3/action/package_search?rows=100"):
        voir(P, R, u)
    voir(P, R, "https://www.msl.mt.gov/geoinfo/msdi/cadastral", 2500, r"(?i)\.(zip|gdb)|ftp|cadast")
    voir(P, R, "https://data.wvgis.wvu.edu/pub/Clearinghouse/planningLanduseCadastres/Parcels/WVGISTC_2025/", 1500, ".")
    voir(P, R, "https://www.sba.gov/funding-programs/loans/covid-19-relief-options/eidl/eidl-data", 1500, r"(?i)eidl|\.csv|box")
    voir(P, R, "https://www.fsa.usda.gov/tools/informational/freedom-information-act-foia/electronic-reading-room/frequently-requested/payment-files", 1500)
    voir(P, R, "https://arlweb.msha.gov/OpenGovernmentData/OGIMSHA.asp", 300, r"(?i)\.zip")
    voir(P, R, "https://www.faa.gov/licenses_certificates/aircraft_certification/aircraft_registry/releasable_aircraft_download", 500, r"(?i)\.zip|registry")
    voir(P, R, "https://www.atf.gov/firearms/listing-federal-firearms-licensees", 500, r"(?i)xlsx|csv|complete|list")
    voir(P, R, "https://www.fcc.gov/uls/transactions/daily-weekly", 300, r"(?i)\.zip")

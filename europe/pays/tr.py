import re, time, json, urllib.request, urllib.error, urllib.parse, http.cookiejar


def _voir(R, u, n=500, liens=r"(?i)\.(xlsx?|csv|zip|xml|json)\b|firma|uye|rehber|liste|sorgu|lisans"):
    try:
        if not R.permis(u):
            print(f"[tr] {u} : robots.txt interdit", flush=True); return ""
        time.sleep(1)
        with urllib.request.urlopen(urllib.request.Request(u, headers=R.UA), timeout=45) as r:
            b = r.read(6000000); t = b.decode("utf-8", "replace"); c = r.status; f = r.geturl(); ct = r.headers.get("Content-Type")
    except urllib.error.HTTPError as e:
        print(f"[tr] {u} : HTTP {e.code}", flush=True); return ""
    except Exception as e:
        print(f"[tr] {u} : {type(e).__name__} {str(e)[:110]}", flush=True); return ""
    x = re.sub(r"\s+", " ", re.sub(r"<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t))).strip()
    l = list(dict.fromkeys(h for h in re.findall(r"""(?:href|action|src)=["']([^"']+)""", t) if re.search(liens, h)))
    ch = list(dict.fromkeys(re.findall(r"""<(?:input|select)[^>]*name=["']([^"']+)""", t)))
    print(f"[tr] {u} : {c} {ct} {len(b)} o ; {f if f != u else ''} ; captcha {bool(re.search('(?i)captcha|turnstile|guvenlik ?kod', t))} ; tr {t.count('<tr')} ; champs {ch[:14]} ; liens {len(l)} {[i[:110] for i in l[:14]]} ; {x[:n]!r}", flush=True)
    return t


def sonde(R):
    for u in ("https://lisans.epdk.gov.tr/epvys-web/faces/pages/lisans/petrolBayilik/petrolBayilikOzetSorgula.xhtml",
              "https://www.epdk.gov.tr/Detay/Icerik/3-0-86/elektronik-basvurulisans-islemleri",
              "http://sanayi.tobb.org.tr/", "https://sanayi.tobb.org.tr/firma_ara.php", "http://sanayi.tobb.org.tr/ana_urun.php",
              "https://www.sanayi.gov.tr/istatistikler/yatirim-istatistikleri/mi0803011622", "https://www.sanayi.gov.tr/destek-ve-tesvikler/yatirim-tesvik-sistemleri",
              "https://ebelge.gib.gov.tr/efaturakayitlikullanicilar.html", "https://ebelge.gib.gov.tr/earsivkayitlikullanicilar.html", "https://sorgu.efatura.gov.tr/kullanicilar/xliste.php",
              "https://ggbs.tarim.gov.tr/cis/servlet/StartCISPage?PAGEURL=/FSIS/ggbs.onayliIsletmeSorgula.html&POPUPTITLE=x",
              "https://bilgibankasi.ito.org.tr/tr/bilgi-bankasi/firma-bilgileri", "https://www.ito.org.tr/tr/bilgi-bankasi/firma-bilgileri",
              "https://www.atonet.org.tr/", "https://www.izto.org.tr/tr/firma-rehberi", "https://www.btso.org.tr/", "https://www.kap.org.tr/tr/bist-sirketler",
              "https://www.tursab.org.tr/acenta-arama", "https://www.tursab.org.tr/tr/seyahat-acentalari", "https://ttbs.gtb.gov.tr/Home/BelgeSorgula", "https://ttbs.ticaret.gov.tr/",
              "https://www.eticaret.gov.tr/siteprofil", "https://www.btk.gov.tr/yetkilendirilen-isletmeciler", "https://www.bddk.org.tr/Kurulus/Liste/77",
              "https://www.kso.org.tr/", "https://www.kto.org.tr/", "https://www.kayso.org.tr/", "https://www.gso.org.tr/", "https://www.ebso.org.tr/", "https://www.iso.org.tr/", "https://www.aso.org.tr/",
              "https://www.ostim.org.tr/firmalar", "https://www.iosb.org.tr/", "https://www.titck.gov.tr/dinamikmodul/43", "https://data.ibb.gov.tr/api/3/action/package_search?q=firma",
              "https://acikveri.bizizmir.com/api/3/action/package_search?q=firma", "https://huggingface.co/api/datasets?search=turkish-compan&limit=50", "https://huggingface.co/api/datasets?search=sirket&limit=50",
              "https://huggingface.co/api/datasets?search=ticaret&limit=50", "https://api.github.com/search/repositories?q=mersis+OR+%22ticaret+sicil%22&per_page=60", "https://zenodo.org/api/records?q=turkey+companies+registry&size=15",
              "https://ticaret.gov.tr/ithalat/dahilde-isleme-rejimi", "https://www.opensanctions.org/datasets/tr_kap/"):
        t = _voir(R, u)
        try:
            j = json.loads(t)
            if isinstance(j, list): print("   ", [(d.get("id"), d.get("downloads")) for d in j], flush=True)
            elif "items" in j: print("   ", [(d["full_name"], (d.get("license") or {}).get("spdx_id"), d["size"]) for d in j["items"]], flush=True)
            elif "result" in j: print("   ", j["result"]["count"], [(d["name"], [(r.get("format")) for r in d["resources"]][:3]) for d in j["result"]["results"]], flush=True)
        except Exception:
            pass

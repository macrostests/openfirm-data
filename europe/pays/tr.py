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


def _robots(u):
    q = urllib.parse.urlsplit(u)
    try:
        with urllib.request.urlopen(urllib.request.Request(f"{q.scheme}://{q.netloc}/robots.txt", headers={"User-Agent": "OpenFirm/1.0 (+https://openfirm.ch; contact@openfirm.ch)"}), timeout=30) as r:
            return repr(r.read(3000).decode("utf-8", "replace")[:300])
    except Exception as e:
        return f"{type(e).__name__} {str(e)[:120]}"


def _captcha(t):
    return [t[max(0, m.start() - 90):m.end() + 90].replace("\n", " ") for m in list(re.finditer(r"(?i)captcha|turnstile|guvenlik ?kod|güvenlik ?kod|doğrulama kod", t))[:3]]


def sonde(R):
    for u in ("https://ebelge.gib.gov.tr/", "https://sorgu.efatura.gov.tr/", "https://ggbs.tarim.gov.tr/", "https://bilgibankasi.ito.org.tr/", "https://www.atonet.org.tr/", "https://ttbs.ticaret.gov.tr/", "https://www.eticaret.gov.tr/",
              "https://www.titck.gov.tr/", "https://data.ibb.gov.tr/", "https://acikveri.bizizmir.com/", "https://ticaret.gov.tr/", "https://www.resmigazete.gov.tr/", "https://www.kap.org.tr/", "https://www.bddk.org.tr/", "https://lisans.epdk.gov.tr/", "https://uye.tobb.org.tr/"):
        print(f"[tr] robots {u} : {_robots(u)}", flush=True)
    V = {}
    for u in ("https://uye.tobb.org.tr/organizasyon/firma-index.jsp", "https://www.btso.org.tr/hizmetler/online-islemler/kayitli-uyeler", "https://www.btso.org.tr/hizmetler/online-islemler/oda-sicil-no-sorgulama",
              "https://www.kto.org.tr/uyelerimiz.php", "https://www.kayso.org.tr/tr/uyelerimiz", "https://gso.org.tr/tr/uye-firmalar.html", "https://www.ebso.org.tr/uyeler", "https://eoda.iso.org.tr/UyeArama/UyeArama",
              "https://www.aso.org.tr/firmarehberi/", "https://www.kso.org.tr/tr-TR/Dynamic/Category/uyeler", "https://www.tursab.org.tr/uye-acentalar",
              "https://lisans.epdk.gov.tr/epvys-web/faces/pages/lisans/petrolBayilik/petrolBayilikOzetSorgula.xhtml", "https://www.gto.org.tr/", "https://www.adaso.org.tr/", "https://www.ato.org.tr/", "https://www.atso.org.tr/",
              "https://www.kocaeliso.org.tr/", "https://koto.org.tr/", "https://www.mtso.org.tr/", "https://www.dto.org.tr/", "https://www.dso.org.tr/", "https://www.eso.org.tr/", "https://www.kayserito.org.tr/", "https://www.samsuntso.org.tr/", "https://www.tim.org.tr/tr/"):
        t = V[u] = _voir(R, u, 350, r"(?i)firma|uye|üye|rehber|sorgu|page=|sayfa|\.xlsx?|\.pdf")
        if t:
            print("    captcha :", _captcha(t), "; formulaires", [f[:260] for f in re.findall(r"<form[^>]*>", t)][:4], "; ajax", list(dict.fromkeys(re.findall(r"""["']((?:https?:)?/[^"'\s<>]*(?:api|ajax|getdata|search|ara|liste)[^"'\s<>]*)["']""", t, re.I)))[:10], flush=True)

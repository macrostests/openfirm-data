"""Portugal : listes officielles ouvertes d'entreprises, réunies par NIF/NIPC."""
import io, json, os, re, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, n=3000000, h=None):
    try:
        if not R.permis(u):
            return "robots", b"", {}
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **(h or {})}), timeout=60) as r:
            return r.status, r.read(n), dict(r.headers)
    except urllib.error.HTTPError as e:
        return e.code, b"", {}
    except Exception as e:
        return type(e).__name__ + " " + str(e)[:80], b"", {}


def sonde(R):
    pd = R.pd
    R.r2().download_file("openfirm-site", "_state/europe/pt/entreprises.parquet", "/tmp/b.parquet"); b = pd.read_parquet("/tmp/b.parquet"); g = b["numero_registre"].fillna("")
    print("[pt] numero_registre", g.str.replace(r"\d", "9", regex=True).str.replace(r"[A-Za-z]", "a", regex=True).value_counts().head(12).to_dict()); print("[pt] id = numero_registre", int((b["numero"] == g).sum()), "9 chiffres valides", int(g.str.fullmatch(r"\d{9}").sum()), "1er chiffre", g[g.str.fullmatch(r"\d{9}")].str[0].value_counts().to_dict(), "individuelle", b["individuelle"].value_counts().to_dict())
    import urllib.robotparser
    for h in ("dados.gov.pt", "dadosabertos.turismodeportugal.pt", "dadosabertos.imt-ip.pt", "www.base.gov.pt", "www.impic.pt", "transparencia.gov.pt", "ppr.transparencia.gov.pt", "portugal2030.pt", "portugal2020.pt", "recuperarportugal.gov.pt", "www.ifap.pt", "www.sicae.pt", "www.seg-social.pt", "www.portaldasfinancas.gov.pt", "static.portaldasfinancas.gov.pt", "www.iapmei.pt", "rnt.turismodeportugal.pt", "registos.turismodeportugal.pt", "www.ers.pt", "www.citius.mj.pt", "dados.justica.gov.pt", "diretorio.fiz.co", "www.einforma.pt", "data.open-contracting.org", "geocatalogo.icnf.pt", "dadosabertos.cm-lisboa.pt", "opendata.porto.hosting", "www.imt-ip.pt", "www.asf.com.pt", "www.cmvm.pt", "www.bportugal.pt"):
        s, d, k = lire(R, f"https://{h}/robots.txt", 5000)
        t = d.decode("utf8", "replace")
        print("[robots]", h, s, "|", " / ".join(x.strip() for x in t.splitlines() if x.strip() and not x.startswith("#"))[:700] if "<html" not in t.lower() else "page html")


def recolte(R):
    raise RuntimeError("pt : pas prêt")

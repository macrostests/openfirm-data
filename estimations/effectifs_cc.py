#!/usr/bin/env python3
"""Effectifs écrits par les sociétés sur leur propre site, lus dans les copies archivées par Common Crawl.

Rien n'est demandé aux sites. Seuls les domaines déjà reliés à une société (liste privée, dépôt du site) sont lus.
Sortie chiffrée : domaine, adresse de la page, extraits courts autour d'un nombre d'employés ou d'un chiffre d'affaires.
Le journal ne montre que des comptes.
"""
import argparse
import concurrent.futures as cf
import collections
import gzip
import html
import json
import os
import random
import re
import sys
import time
import zlib

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from cc_sites import derniere_collecte, fichiers_index, get  # noqa: E402
from collect import run  # noqa: E402

PAGES = (r"(ueber|uber-|%C3%BCber|/about|a-propos|propos|chi-siamo|qui-sommes|portr|unternehmen|firma|firmen|entreprise|societe|company|azienda|"
         r"geschicht|histor|histoire|storia|team|equipe|jobs|karriere|carriere|emploi|lavora|career|arbeitgeber|stellen|facts|fakten|zahlen|chiffres|"
         r"leitbild|wir-|nous|noi|profil)")
NB = r"\d{1,3}(?:['’`´. ]\d{3})+|\d{1,6}"
GENS = r"Mitarbeit\w*|Angestellte\w*|Beschäftigte\w*|Fachkräfte\w*|Fachleute\w*|Personen|personnes|persone|collaborat\w*|employé\w*|salarié\w*|collaborator\w*|dipendent\w*|employees|people|staff|spécialistes|professionnels"
R1 = re.compile(r"(?<![\d.,'’/+-])(?:%s)\s?\+?\s+(?:[A-Za-zÀ-ÿ\-]+\s+){0,3}?(?:%s)\b" % (NB, GENS))
R2 = re.compile(r"(?:Umsatz|chiffre d['’]affaires|cifra d['’]affari|fatturato|turnover|revenue)\b[^.;:]{0,60}?\d[\d.,']*\s*(?:Mio|Millionen|millions?|milioni|Mia|Milliarden|milliards?|billion)", re.I)


def lire(rec):
    url, dom, wf, off, ln = rec
    raw = gzip.decompress(get("https://data.commoncrawl.org/" + wf, (off, off + ln - 1)))
    p = raw.split(b"\r\n\r\n", 2)
    corps = p[2] if len(p) == 3 else b""
    if corps[:2] == b"\x1f\x8b":
        corps = gzip.decompress(corps)
    t = corps[:1_500_000].decode("utf-8", "replace")
    t = re.sub(r"(?is)<(script|style|noscript|select|option)[^>]*>.*?</\1>", " | ", t)
    t = re.sub(r"(?i)</(p|div|li|h\d|td|tr|section)>|<br[^>]*>", " | ", t)
    t = re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", t)))
    e = [[t[max(0, m.start() - 110):m.start()], m.group(0), t[m.end():m.end() + 80]] for m in list(R1.finditer(t))[:25]]
    c = [t[max(0, m.start() - 60):m.end() + 60] for m in list(R2.finditer(t))[:5]]
    return {"d": dom, "u": url, "e": e, "c": c} if e or c else None


def main():
    a = argparse.ArgumentParser()
    a.add_argument("--domaines")
    a.add_argument("--partie", type=int)
    a.add_argument("--parties", type=int)
    a.add_argument("--minutes", type=int, default=60)
    a.add_argument("--pages", type=int, default=9, help="pages au plus par site")
    a = a.parse_args()
    import duckdb
    ici = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    doms = [x.strip() for x in open(a.domaines) if x.strip()]
    print("domaines", len(doms), flush=True)
    crawl = derniere_collecte()
    fich = fichiers_index(crawl)   # l'index est trié par adresse : les .ch tiennent dans quelques fichiers, lus par toutes les machines
    json.dump([{"d": x} for x in doms], open("/tmp/doms.json", "w"))

    def index(f, n=[0]):
        for k in range(6):
            try:
                c = duckdb.connect()
                c.execute("INSTALL httpfs; LOAD httpfs; SET http_retries=5;")
                r = c.execute("SELECT url, url_host_registered_domain, warc_filename, warc_record_offset, warc_record_length, length(url_path) "
                              "FROM read_parquet(?) WHERE url_host_tld='ch' AND fetch_status=200 AND content_mime_detected='text/html' "
                              "AND (length(url_path) < 5 OR regexp_matches(lower(url_path), ?)) AND length(url_path) < 90 "
                              "AND url_host_registered_domain IN (SELECT d FROM read_json_auto('/tmp/doms.json'))", [f, PAGES]).fetchall()
                n[0] += 1
                if n[0] % 10 == 0:
                    print("index", n[0], "/", len(fich), flush=True)
                return r
            except Exception as e:
                err = str(e)[:80]
                time.sleep(8 * (k + 1))
        print("index abandonné", err)
        return []
    t0 = time.time()
    par = collections.defaultdict(list)
    with cf.ThreadPoolExecutor(4) as ex:
        for rows in ex.map(index, fich):
            for r in rows:
                if zlib.crc32(r[1].encode()) % a.parties == a.partie:   # chaque machine garde un site sur dix
                    par[r[1]].append(r)
    cand = [r[:5] for v in par.values() for r in sorted(v, key=lambda r: r[5])[:a.pages]]
    random.Random(3).shuffle(cand)
    print("index lu en %d s, sites %d, pages retenues %d" % (time.time() - t0, len(par), len(cand)), flush=True)
    fin = time.time() + a.minutes * 60
    res, lus, err = [], 0, 0
    ex = cf.ThreadPoolExecutor(10)
    futs = [ex.submit(lire, r) for r in cand]
    for f in cf.as_completed(futs):
        try:
            x = f.result()
            lus += 1
            if x:
                res.append(x)
        except Exception:
            err += 1
        if (lus + err) % 3000 == 0:
            print("lu", lus, "erreurs", err, "avec extrait", len(res), flush=True)
        if time.time() > fin:
            break
    ex.shutdown(wait=False, cancel_futures=True)
    print("FIN lu", lus, "sur", len(cand), "erreurs", err, "avec extrait", len(res), "sites", len({r["d"] for r in res}), flush=True)
    run("effectifs-%s-p%d" % (crawl, a.partie), lambda w: [w(r) for r in res] and None, "out", os.path.join(ici, "cle_publique.pem"))
    os._exit(0)


if __name__ == "__main__":
    main()

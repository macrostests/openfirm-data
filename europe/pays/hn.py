"""Honduras : essais de sources officielles (fisc, achats publics, licences, portail de transparence)."""
import html as H, io, json, re, subprocess, urllib.parse



def forme(j, p=""):   # chemins et types d'un JSON, sans valeur
    o = {}
    def v(x, c):
        if isinstance(x, dict):
            for k, y in x.items():
                v(y, c + "." + k)
        elif isinstance(x, list):
            for y in x[:5]:
                v(y, c + "[]")
        else:
            o[c] = o.get(c, 0) + 1
    v(j, p); return o


def sonde(R):
    import collections, gzip
    P = R.Poli()
    try:   # fournisseurs certifiés par l'ONCAE
        c, e, b = P.lire("https://oncae.gob.hn/proveedores-certificados/", timeout=180); t = b.decode("utf-8", "replace"); L = re.findall(r"(?is)<tr[^>]*>(.*?)</tr>", t)
        T = [[re.sub(r"\s+", " ", H.unescape(re.sub(r"<[^>]+>", " ", q))).strip() for q in re.findall(r"(?is)<t[dh][^>]*>(.*?)</t[dh]>", l)] for l in L]
        print("ONCAE", len(T), collections.Counter(map(len, T)).most_common(4)); [print("   ", q[0][:150], "|", q[3:5]) for q in T[:3] + T[500::260]]
        print("TIRAGE", L[3][:900])
    except Exception as x:
        print("ONCAE", type(x).__name__, str(x)[:150])
    for u in ("https://oncae.gob.hn/datos-abiertos/", "https://www.sefin.gob.hn/datos-abiertos/", "https://www.sefin.gob.hn/exoneraciones/", "https://www.conatel.gob.hn/avisos?tipo=operadores", "https://www.conatel.gob.hn/informacion", "https://arsateca.arsa.hn/categoria/listados/", "https://arsateca.arsa.hn/categoria/listados/listado-oficial-de-productos-farmaceticos/", "https://arsateca.arsa.hn/categoria/listados/listado-oficial-de-direccion-de-alimentos-y-bebidas/", "https://arsateca.arsa.hn/listados-de-certificados-de-bpm-de-medicamentos-y-cosmeticos-vigentes/", "https://consucoop.hn/detalle-de-cooperativas-de-ahorro-y-credito-supervisadas/", "https://www.sefin.gob.hn/consulta-de-beneficiarios/"):
        try:
            c, e, b = P.lire(u, timeout=90); t = b.decode("utf-8", "replace"); A = [H.unescape(a) for a in dict.fromkeys(re.findall(r'href=["\']([^"\'#]+)', t))]
            print("LIENS", u, c, len(A), " ; ".join(a for a in A if re.search(r"(?i)\.(xlsx?|csv|zip|json|pdf|jsonl|gz)\b|download|descarg|listado|storage|documento|datosabiertos|informacion", a) and not re.search("wp-json|plugins", a))[:4200])
        except Exception as x:
            print("LIENS", u, type(x).__name__, str(x)[:120])
    try:
        c, e, b = P.lire("https://datosabiertos.oncae.gob.hn/datosabiertos/data.json", timeout=90); print("DATAJSON", c, len(b), b[:1500])
    except Exception as x:
        print("DATAJSON", type(x).__name__, str(x)[:120])
    for pub in (122, 25, 123, 113):   # marchés publics : que dit le numéro fiscal ? Le 5e chiffre 9 est celui d'une personne morale (à vérifier sur les formes sociales)
        u = f"https://data.open-contracting.org/en/publication/{pub}/download?name=full.jsonl.gz"; ch = f"/tmp/o{pub}.gz"
        try:
            if not R.permis(u):
                print("OCDS", pub, "robots"); continue
            R.telecharger(u, ch); n = 0; cinq = collections.Counter(); RT = {}; F = collections.Counter(); sch = collections.Counter(); ro = collections.Counter()
            for l in gzip.open(ch, "rt", encoding="utf-8", errors="replace"):
                r = json.loads(l); r = r.get("compiledRelease") or r; n += 1
                if n <= 40:
                    F.update(forme(r).keys())
                for p in r.get("parties") or []:
                    ro.update(p.get("roles") or []); i = p.get("identifier") or {}; z = re.sub(r"\D", "", str(i.get("id") or "")); sch[str(i.get("scheme"))] += 1; nom = str(p.get("name") or "")
                    if set(p.get("roles") or []) & {"supplier", "tenderer", "payee"}:
                        RT.setdefault(z if len(z) in (13, 14) else "X" + nom, [nom, bool(R.SOCIETE.search(nom)), p.get("address"), bool(p.get("contactPoint"))])
            for z, v in RT.items():
                cinq[(len(z) if z[:1] != "X" else 0, z[4:5] if z[:1] != "X" else "", v[1])] += 1
            print("OCDS", pub, n, "dossiers", len(RT), "fournisseurs ; (longueur, 5e chiffre, mot de société)", cinq.most_common(20)); print("   schémas", sch.most_common(6), ro.most_common(8)); print("   champs", sorted(k for k in F if "part" in k or "supplier" in k)[:60])
            print("   exemples", [v[0] for z, v in RT.items() if len(z) == 14 and z[4:5] == "9" and not v[1]][:25]); print("   adresses", [str(v[2])[:120] for z, v in RT.items() if z[4:5] == "9" and v[2]][:4])
        except Exception as x:
            print("OCDS", pub, type(x).__name__, str(x)[:150])

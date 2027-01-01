"""Groenland. Les sociétés groenlandaises sont inscrites au registre danois (CVR, communes 955 à 960). En attendant cet accès : licences de tourisme
publiées par le ministère de l'Industrie et des Matières premières, avec le numéro CVR, et identifiants LEI déjà connus."""
import html, io, json, re

U = "https://www.businessingreenland.gl/da/turismelicens/turismelicens-og-dispensationer"
SRC = "Naalakkersuisut (Groenland), licences de tourisme et dispenses"
FORME = re.compile(r"(?i)(?<![^\W_])(aps|a/s|i/s|p/s|k/s|ivs|a\.m\.b\.a|amba|smba|fmba)(?![^\W_])")
ORG = re.compile(r"(?i)kommun|museum|forening|selskab|destination|\bfond|visit |holding|council|hotel sisimiut")


def tables(t):
    propre = lambda c: re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]+>", " ", c))).strip()
    return [[[propre(c) for c in re.findall(r"(?s)<t[dh]\b[^>]*>(.*?)</t[dh]>", l)] for l in re.findall(r"(?s)<tr\b[^>]*>(.*?)</tr>", x)] for x in re.findall(r"(?s)<table\b.*?</table>", t)]


def sonde(R):
    P = R.Poli(); k, en, b = P.lire(U); T = tables(b.decode("utf-8", "replace"))
    for x in T:
        print("== table", len(x), x[0], "largeurs", sorted({len(l) for l in x}), "CVR lisibles", sum(any(re.fullmatch(r"\d{8}", c.replace(" ", "")) for c in l) for l in x))
        print("  sans forme", [l[1] for l in x[1:] if len(l) > 1 and not FORME.search(l[1])]); print("  sans CVR", [l[:5] for l in x[1:] if not any(re.fullmatch(r"\d{8}", c.replace(" ", "")) for c in l)])
    R.r2().download_file("openfirm-site", "_state/europe/gl/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet"); print("base", a["numero"].notna().sum(), a["numero_registre"].fillna("").map(R.masque).value_counts().head(5).to_dict(), sorted(a["nom"].str[:40])[:110])

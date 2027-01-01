"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, unicodedata, urllib.parse


def texte(b, mode="-layout"):
    open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", *([mode] if mode else []), "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
    return re.sub("[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff\ufffd\u0640\x08\xad]", "", unicodedata.normalize("NFKC", t))


def cache(t):   # noms de personnes masqués avant tout affichage
    return re.sub(r"((?:ا?ل?سي?د(?:ة|ات|ه|ين)?|سادة|اسم المالك|الشيخ)\s*/?\s*:?)(.{2,160}?)(?=بصفت|مال[كك]|نياب|أصحاب|اصحاب|ا ?لشرك|مفو|$)", r"\1 ### ", t)


def sonde(R):
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    B = "https://www.lloc.gov.bh"
    for p in ("الشروط والاحكام", "إخلاء المسؤولية"):
        c, e, b = P.lire(B + "/page/" + urllib.parse.quote(p)); print("##", T(b.decode("utf-8", "replace"))[700:2100])
    for n in (3920, 3845, 3700, 3550, 3450, 3299, 3200, 3100, 3000):
        b = P.lire(f"{B}/OG/{n}.pdf", timeout=300)[2]
        for m in ("", "-layout"):
            t = texte(b, m); L = [i for i, x in enumerate(t.split("\f")) if re.search(r"القيد رقم|رقم القيد|قيد رقم", x)]; p = t.split("\f")
            print("=====", n, m or "simple", "pages avec القيد", L[:30])
            if L:
                q = re.sub(r"[ \t]+", " ", p[L[len(L) // 2]] if n > 3000 else p[L[-1]]); q = re.sub(r"\n+", " / ", q) if not m else q
                print(cache(q)[:2300 if not m else 1300])

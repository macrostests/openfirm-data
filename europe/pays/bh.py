"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, unicodedata, urllib.parse


def texte(b, mode="-layout"):
    open("/tmp/a.pdf", "wb").write(b); t = subprocess.run(["pdftotext", mode, "/tmp/a.pdf", "-"], capture_output=True).stdout.decode("utf-8", "replace")
    return re.sub("[\u200b-\u200f\u202a-\u202e\u2066-\u2069\ufeff]", "", unicodedata.normalize("NFKC", t))


def sonde(R):
    subprocess.run("which pdftotext || sudo apt-get install -y -qq poppler-utils", shell=True, stdout=subprocess.DEVNULL)
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    B = "https://www.lloc.gov.bh"
    for p in ("الشروط والاحكام", "إخلاء المسؤولية"):
        c, e, b = P.lire(B + "/page/" + urllib.parse.quote(p)); x = T(b.decode("utf-8", "replace")); i = x.rfind(p[:5], 0, len(x) // 2 + 1); print("##", p, c, len(x)); print(x[1800:6500])
    for n in (3930, 3920, 3910, 3895, 3870, 3845, 3820, 3800, 3770, 3740, 3700, 3650, 3601, 3550, 3500, 3450, 3400, 3350, 3299, 3250, 3200, 3100, 3000, 2900, 2800):
        try:
            c, e, b = P.lire(f"{B}/OG/{n}.pdf", timeout=300)
        except R.Refus as x:
            print(n, x); break
        except Exception as x:
            print(n, type(x).__name__, str(x)[:100]); continue
        if b[:4] != b"%PDF":
            print("==", n, c, len(b), b[:60]); continue
        t = texte(b); k = lambda r: len(re.findall(r, t))
        print("==", n, c, len(b), t.count("\f"), "pages", len(t), "caractères ; وكيل", k("اسم الوكيل"), "; قيد", k("رقم قيد الوكالة"), "; سجل", k("السجل التجاري"), "; القيد", k("القيد رقم|رقم القيد"), "; تحويل", k("تحويل"), "; تصفية", k("تصفية"), "; ذمم", k("ذ\s?\.\s?م\s?\.\s?م"), "CR", k(r"\bCR\b"))
        print("   ", [re.sub(r"[\s.]+", " ", l)[:110] for l in t[:12000].split("\n") if re.search("إعالن|إعلان|�إعالن|شرك|وكاالت|وكالات", l)][:12])
        L = [l for l in t.split("\n") if "اسم الوكيل" in l]; print("   ", [re.sub(r"\s{2,}", "|", l) for l in L[:6]])

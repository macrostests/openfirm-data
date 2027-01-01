"""Bahreïn : recherche de listes officielles d'entreprises."""
import json, re, subprocess, urllib.parse


def sonde(R):
    P = R.Poli()
    T = lambda t: re.sub(r"\s+", " ", re.sub(r"(?s)<[^>]+>", " ", re.sub(r"(?s)<(script|style).*?</\1>", "", t)))
    def voir(u, n=0, saut=0, **k):
        try:
            c, e, b = P.lire(u, **k); t = b.decode("utf-8", "replace")
            print("##", u[:160], c, e.get("Content-Type"), len(b), b[:8], flush=True)
            if n:
                print("   ", T(t)[saut:saut + n] if "<html" in t[:3000].lower() else t[saut:saut + n])
            return t
        except Exception as x:
            print("##", u[:160], type(x).__name__, str(x)[:160], flush=True)
    B = "https://etendering.tenderboard.gov.bh"
    t = voir(B + "/Tenders/publicDash") or ""
    x = T(t); i = x.find("Terms & Conditions"); print("CONDITIONS", x[i:i + 5000])
    for m in re.finditer(r"RegVendorPublic|refreshRegisteredSupplierTab|Registered Local|International Suppliers|PreQual", t):
        print("@@", repr(t[max(0, m.start() - 900):m.start() + 900]))
    t = voir(B + "/Tenders/ReportAction?eventFlag=RegVendorPublic", 4000) or ""
    print([m.group(0)[:300] for m in re.finditer(r"<(?:form|input|select|a)\b[^>]*>", t)][:80]); print("tr", t.count("<tr"))
    for s in re.findall(r"(?s)<script[^>]*>(.*?)</script>", t):
        if re.search(r"(?i)submit|ajax|action", s):
            print("SCRIPT", s[:5000])
    i = t.find("<tbody"); print(t[i:i + 2500])
    for u in ("/Terms/", "/Disclaimer/"):
        voir("https://www.tenderboard.gov.bh" + u, 3000, 1000)

import re, json, time, urllib.request, urllib.error, urllib.parse


def lire(R, u, m=6000000, t=90, **h):
    if not R.permis(u):
        print(f"[ke] {u} : robots.txt interdit", flush=True); return None, ""
    time.sleep(1.2)
    try:
        with urllib.request.urlopen(urllib.request.Request(u, headers={**R.UA, **h}), timeout=t) as r:
            b = r.read(m); print(f"[ke] {u} : {r.status} {r.headers.get('Content-Type')} {len(b)} o ; {r.geturl() if r.geturl() != u else ''}", flush=True)
            return b, r.headers.get("Content-Type") or ""
    except urllib.error.HTTPError as e:
        print(f"[ke] {u} : HTTP {e.code} {e.headers.get('server')} {e.headers.get('cf-mitigated')}", flush=True)
    except Exception as e:
        print(f"[ke] {u} : {type(e).__name__} {str(e)[:120]}", flush=True)
    return None, ""


def sonde(R):
    s = R.r2_json("ke/stats.json"); print("[ke] base actuelle", s, flush=True)
    try:
        R.r2().download_file("openfirm-site", "_state/europe/ke/entreprises.parquet", "/tmp/a.parquet"); a = R.pd.read_parquet("/tmp/a.parquet")
        print(len(a), a["source"].value_counts().head(8).to_dict(), a["numero"].str.replace(r"\d", "9", regex=True).str.replace("[A-Z]", "A", regex=True).value_counts().head(12).to_dict(), flush=True)
    except Exception as e:
        print(type(e).__name__, str(e)[:100])
    for b in ("https://new.kenyalaw.org", "https://gazettes.africa", "https://tenders.go.ke", "https://www.kra.go.ke", "https://nca.go.ke", "https://www.epra.go.ke", "https://africaopendata.org", "https://open.africa"):
        try:
            time.sleep(1); print(b, "robots", re.sub(r"\s*\n\s*", " | ", R.get(b + "/robots.txt", 40).decode("utf-8", "replace"))[:700], flush=True)
        except Exception as e:
            print(b, "robots", type(e).__name__, str(e)[:100], flush=True)
    for u in ("https://new.kenyalaw.org/gazettes/", "https://new.kenyalaw.org/gazettes/2026", "https://new.kenyalaw.org/akn/ke/officialGazette/2026-03-06/41/eng@2026-03-06", "https://new.kenyalaw.org/akn/ke/officialGazette/2026-03-06/41/eng@2026-03-06/source",
              "https://gazettes.africa/gazettes/ke/", "https://gazettes.africa/gazettes/ke/2025",
              "https://tenders.go.ke/", "https://tenders.go.ke/api/suppliers", "https://tenders.go.ke/api/active-tenders?perpage=5&page=1", "https://tenders.go.ke/api/ocds/tenders?fy=2023-2024",
              "https://open.africa/api/3/action/package_search?q=kenya+companies&rows=30", "https://open.africa/api/3/action/package_search?q=kenya+business+licences&rows=30",
              "https://www.kra.go.ke/helping-tax-payers/faqs/withholding-vat-agents", "https://nca.go.ke/contractors/", "https://www.epra.go.ke/licensees", "https://products.pharmacyboardkenya.org/ppb_admin/pages/public_view_premises.php", "https://practice.pharmacyboardkenya.org/"):
        b, ct = lire(R, u, 40000000)
        if not b:
            continue
        c = b[:3000000].decode("utf-8", "replace")
        if "pdf" in ct:
            open("/tmp/g.pdf", "wb").write(b); import subprocess
            print(subprocess.run("which pdftotext; pip list 2>/dev/null | grep -i pdf; pdftotext -layout /tmp/g.pdf /tmp/g.txt; wc /tmp/g.txt; grep -icE 'dissol|struck' /tmp/g.txt; grep -oE '(PVT|CPR|C\\.|LLP|BN)[-/ .][A-Z0-9/ -]{3,14}' /tmp/g.txt | sed 's/[0-9]/9/g' | sort | uniq -c | sort -rn | head -20", shell=True, capture_output=True, text=True).stdout, flush=True); continue
        if "json" in ct:
            try:
                j = json.loads(c); print("   clés", list(j)[:20] if isinstance(j, dict) else len(j))
                if "result" in j:
                    for p in j["result"]["results"]:
                        print("   -", p["title"][:90], p.get("license_id"), p.get("num_resources"), p["name"][:80])
                else:
                    print("   ", {k: (v if isinstance(v, (int, str)) and len(str(v)) < 60 else type(v).__name__) for k, v in j.items()} if isinstance(j, dict) else list(j[0]))
            except Exception as e:
                print("  ", type(e).__name__)
            continue
        l = re.findall(r'(?:href|src|action)="([^"#]+)"', c); print("   titre", re.findall(r"<title>([^<]*)", c)[:1], len(l), "liens", [x[:110] for x in dict.fromkeys(l) if not re.search(r"\.(css|png|svg|ico|jpg)", x)][:45], "captcha" if "captcha" in c.lower() else "", flush=True)


def recolte(R):
    raise RuntimeError("pas encore prêt")

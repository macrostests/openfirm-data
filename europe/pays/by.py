import json, re, urllib.parse


def _essai(R, P, u, voir=0, **k):
    try:
        c, e, b = P.lire(u, timeout=k.pop("timeout", 40), **k)
    except R.Refus as x:
        print("[by] REFUS", u[:150], str(x)[:120], flush=True); return b""
    except Exception as x:
        print("[by] raté", u[:150], type(x).__name__, str(x)[:120], flush=True); return b""
    t = re.search(rb"(?is)<title[^>]*>(.*?)</title>", b)
    print("[by]", c, len(b), (e.get("content-type") or "")[:40], u[:150], "| titre :", t.group(1).decode("utf-8", "replace").strip()[:100] if t else "", flush=True)
    if voir and c == 200:
        x = b.decode("utf-8", "replace"); x = re.sub(r"(?is)<(script|style).*?</\1>|<[^>]+>", " ", x); print("    texte :", re.sub(r"\s+", " ", x)[:voir], flush=True)
    return b if c == 200 else b""


def _liens(b, motif, base=""):
    L = sorted(set(re.findall(r'(?i)href="([^"]+)"', b.decode("utf-8", "replace")))); L = [x for x in L if re.search(motif, x, re.I)]
    print("    liens :", len(L), L[:40], flush=True); return L


def _js(R, P, base, b, motif=r"claim|api|core|search|liquid|unp"):
    J = sorted(set(re.findall(r"/_next/static/chunks/[^\"'\\ ]+?\.js", b.decode("utf-8", "replace")))); print("    programmes :", len(J), flush=True); vu = set()
    for j in J[:40]:
        try:
            _, _, t = P.lire(urllib.parse.urljoin(base, j), timeout=60)
        except R.Refus as x:
            print("[by] REFUS", str(x)[:100], flush=True); return
        except Exception as x:
            print("    raté", type(x).__name__, flush=True); continue
        t = t.decode("utf-8", "replace")
        vu |= {x for x in re.findall(r"[\"'`]((?:https?:/)?/[^\"'`\s]{3,140})[\"'`]", t) if re.search(motif, x, re.I)}
        for m in re.finditer(r"(?i)fetch\(|axios\.|captcha", t):
            c = t[max(0, m.start() - 60):m.end() + 160]
            if re.search("(?i)claim|core|unp|captcha|search", c) and len(vu) < 400:
                vu.add("~ " + c.replace("\n", " "))
    for x in sorted(vu)[:90]:
        print("    >", x[:260], flush=True)


def _prog(R, P, u, motifs):
    b = _essai(R, P, u, timeout=120); t = b.decode("utf-8", "replace")
    A = sorted({x for x in re.findall(r"[\"'`]([^\"'`\s]{4,200})[\"'`]", t) if re.search(r"^https?://|^/?(?:spd|api|tech|odata|opendata|assets|portal)/|find\?|aggregate|collection", x)}); print("    adresses :", [a for a in A if "w3.org" not in a][:90], flush=True); vu = 0
    for m in re.finditer(motifs, t):
        vu += 1
        if vu <= 14:
            print("    ~", re.sub(r"\s+", " ", t[max(0, m.start() - 220):m.end() + 320]), flush=True)
    return t


def sonde(R):
    # 31.12 : grp.nalog.gov.by (un numéro à la fois) répond 429 après cinq demandes : ne plus l'interroger. Registre des PME (lkfl) : captcha.
    P = R.Poli(); B = "https://tech.eaeunion.org/tech/registers/35-1/"
    b = _essai(R, P, B + "assets/config.json"); print("    réglages :", b.decode("utf-8", "replace")[:2500], flush=True)
    h = _essai(R, P, B + "ru/registryList/conformityDocs").decode("utf-8", "replace"); r = re.findall(r"runtime\.\w+\.js", h)
    t = _essai(R, P, B + r[0]).decode("utf-8", "replace") if r else ""; N = dict(re.findall(r'(\d+):"([0-9a-f]{16})"', t)); print("    morceaux :", len(N), flush=True)
    for k in ("592", "233", "767", "470", "432", "165", "38"):
        if k in N:
            x = _essai(R, P, f"{B}{k}.{N[k]}.js").decode("utf-8", "replace"); n = 0
            for m in re.finditer(r"spd|collection|\\$match|unifiedCountryCode|/find|/aggregate|limit=|captcha", x):
                n += 1
                if n % 3 == 1 and n < 60:
                    print("    ~", re.sub(r"\s+", " ", x[max(0, m.start() - 120):m.end() + 260]), flush=True)
    b = _essai(R, P, "https://justbel.info/claim/search"); J = sorted(set(re.findall(r"/_next/static/chunks/[^\"'\\ ]+?\.js", b.decode("utf-8", "replace"))))
    for j in J:
        x = _essai(R, P, urllib.parse.urljoin("https://justbel.info/", j)).decode("utf-8", "replace")
        for m in re.finditer(r"LiquidationAPI/FindMyRequest|api\.justbel\.info/api|claim/search\?reg=|totalCount|shown:", x):
            print("    ~", re.sub(r"\s+", " ", x[max(0, m.start() - 700):m.end() + 900]), flush=True)
    b = _essai(R, P, "https://api.justbel.info/robots.txt")

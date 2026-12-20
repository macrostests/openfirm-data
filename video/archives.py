"""Films d'archives (Internet Archive, collection Prelinger) pour la vidéo de lancement OpenFirm Monde (20.12.2026).
   « sheet <id> » : télécharge le film, note la licence, fait une planche d'images (une toutes les 4 s, avec le temps).
   « cut <id> <début s> <durée s> <nom> » : extrait le passage, 1920x1080, 30 i/s, sans son."""
import json, os, subprocess, sys, urllib.request

UA = {"User-Agent": "OpenFirm-video/1.0 (contact@openfirm.ch)"}
os.makedirs("sortie", exist_ok=True)


def meta(ident):
    return json.loads(urllib.request.urlopen(urllib.request.Request(f"https://archive.org/metadata/{ident}", headers=UA), timeout=120).read())


PETIT = False


def fichier(m):
    vids = [f for f in m.get("files", []) if f.get("name", "").lower().endswith((".mp4", ".mpeg", ".mpg", ".mov", ".ogv", ".avi"))]
    def rang(f):
        n, fmt = f["name"].lower(), f.get("format", "").lower()
        taille = int(f.get("size", 0) or 0)
        bonus = 3 if "h.264 hd" in fmt else 2 if fmt in ("h.264", "mpeg4") else 1 if n.endswith(".mp4") else 0
        if PETIT:   # planches : le plus petit MP4 suffit
            return (n.endswith(".mp4"), -taille)
        return (taille < 2_500_000_000, bonus, taille)
    return max(vids, key=rang) if vids else None


def telecharger(ident):
    m = meta(ident); f = fichier(m)
    md = m.get("metadata", {})
    info = {"id": ident, "titre": md.get("title"), "date": md.get("date") or md.get("year"), "licence": md.get("licenseurl"),
            "droits": md.get("rights") or md.get("possible-copyright-status"), "fichier": f and f["name"], "format": f and f.get("format"),
            "taille": f and f.get("size")}
    print(json.dumps(info, ensure_ascii=False), flush=True)
    chemin = f"/tmp/{ident}" + os.path.splitext(f["name"])[1]
    if not os.path.exists(chemin) and PETIT is False and os.path.exists(chemin + ".petit"):
        pass
    if not os.path.exists(chemin):
        u = f"https://archive.org/download/{ident}/" + urllib.request.quote(f["name"])
        subprocess.run(["curl", "-sSL", "--retry", "5", "-A", UA["User-Agent"], "-o", chemin, u], check=True)
    return chemin, info


def duree(chemin):
    return float(subprocess.check_output(["ffprobe", "-v", "error", "-show_entries", "format=duration", "-of", "csv=p=0", chemin]).decode().strip())


def sheet(ident):
    chemin, info = telecharger(ident)
    d = duree(chemin); info["duree_s"] = round(d, 1)
    json.dump(info, open(f"sortie/{ident}.json", "w"), ensure_ascii=False, indent=1)
    # une image toutes les 4 s, avec le temps écrit dessus ; planches de 6 x 8
    vf = ("fps=1/4,scale=320:-2,drawtext=text='%{pts\\:hms}':x=6:y=6:fontsize=20:fontcolor=yellow:box=1:boxcolor=black@0.6,"
          "tile=6x8:padding=4:color=black")
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", chemin, "-vf", vf, "-q:v", "4", f"sortie/{ident}_%02d.jpg"], check=True)
    print(f"{ident} : {d:.0f} s, planches faites", flush=True)


def cherche(q, n):
    """Films Prelinger marqués domaine public seulement (licenseurl publicdomain ou mark)."""
    global PETIT
    u = ("https://archive.org/advancedsearch.php?q=" + urllib.request.quote(f"collection:prelinger AND ({q})") +
         "&fl[]=identifier&fl[]=licenseurl&fl[]=title&fl[]=year&rows=200&output=json")
    docs = json.loads(urllib.request.urlopen(urllib.request.Request(u, headers=UA), timeout=120).read())["response"]["docs"]
    pd_ = [d for d in docs if "publicdomain" in str(d.get("licenseurl", "")) or "mark" in str(d.get("licenseurl", ""))]
    print(f"[cherche] {q} : {len(docs)} films, {len(pd_)} du domaine public : {[(d['identifier'], d.get('title')) for d in pd_[:12]]}", flush=True)
    PETIT = True
    for d in pd_[:n]:
        try:
            sheet(d["identifier"])
        except Exception as e:
            print(f"ÉCHEC {d['identifier']} : {e}", flush=True)
    PETIT = False


def cut(ident, debut, dur, nom, entier=False):
    chemin, info = telecharger(ident)
    vf = "scale=1920:1080:force_original_aspect_ratio=increase,crop=1920:1080,fps=30,format=yuv420p"
    if entier:   # image entière, pas recadrée (4:3 → 1440x1080)
        vf = "scale=-2:1080,fps=30,format=yuv420p"
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-ss", str(debut), "-i", chemin, "-t", str(dur), "-an", "-vf", vf,
                    "-c:v", "libx264", "-crf", "16", "-preset", "veryfast", f"sortie/{nom}.mp4"], check=True)
    json.dump(dict(info, debut=debut, duree=dur), open(f"sortie/{nom}.json", "w"), ensure_ascii=False, indent=1)
    subprocess.run(["ffmpeg", "-v", "error", "-y", "-i", f"sortie/{nom}.mp4", "-vf", "fps=2,scale=320:-2,tile=8x1:padding=4",
                    "-frames:v", "1", "-q:v", "4", f"sortie/{nom}_controle.jpg"], check=True)
    print(f"{nom} : {ident} de {debut} s, {dur} s", flush=True)


if __name__ == "__main__":
    for ligne in open("video/a_faire.txt"):
        p = ligne.split()
        if not p or p[0].startswith("#"):
            continue
        try:
            if p[0] == "sheet":
                sheet(p[1])
            elif p[0] == "cherche":
                cherche(" ".join(p[2:]), int(p[1]))
            elif p[0] == "cut":
                cut(p[1], float(p[2]), float(p[3]), p[4])
            elif p[0] == "entier":
                cut(p[1], float(p[2]), float(p[3]), p[4], entier=True)
        except Exception as e:
            print(f"ÉCHEC {ligne.strip()} : {type(e).__name__} {str(e)[:200]}", flush=True)

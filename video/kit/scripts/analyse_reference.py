"""Analyse d'une vidéo de référence (une vidéo qui marche) : on en tire la RECETTE, jamais les images.

Usage : python analyse_reference.py video.mp4 [dossier_sortie]
Sortie : recette.json, recette.md (lisible sur téléphone), planche.jpg (images clés), crochet.jpg (0 à 3 s).

Ce que ça mesure :
- durée, format, images/s ;
- coupes (détection de changement de plan par ffmpeg), durée moyenne d'un plan, rythme par tranche de 5 s ;
- crochet : instant de la 1re coupe, mouvement dans la 1re seconde ;
- son : tempo, temps forts, part des coupes posées sur un temps (à ±80 ms), instant du plus gros « drop » (saut des graves) ;
- silences (pauses de voix ou coupures de musique), volume moyen par seconde.
Outils : ffmpeg, OpenCV, librosa (gratuits). Rien n'est envoyé en ligne.
"""
import json, os, re, subprocess, sys

import cv2
import numpy as np


def sh(cmd):
    return subprocess.run(cmd, capture_output=True, text=True).stderr


def main(src, out):
    os.makedirs(out, exist_ok=True)
    cap = cv2.VideoCapture(src)
    fps = cap.get(cv2.CAP_PROP_FPS) or 30
    n = int(cap.get(cv2.CAP_PROP_FRAME_COUNT))
    w, h = int(cap.get(cv2.CAP_PROP_FRAME_WIDTH)), int(cap.get(cv2.CAP_PROP_FRAME_HEIGHT))
    duree = n / fps if n else 0

    # 1. Coupes (seuil 0,3 sur le score de scène de ffmpeg)
    log = sh(["ffmpeg", "-hide_banner", "-i", src, "-vf", "select='gt(scene,0.3)',showinfo", "-an", "-f", "null", "-"])
    coupes = [round(float(x), 2) for x in re.findall(r"pts_time:([\d.]+)", log)]
    plans = np.diff([0] + coupes + [duree]) if duree else np.array([])
    rythme = [sum(1 for c in coupes if a <= c < a + 5) for a in range(0, int(duree) + 1, 5)]

    # 2. Mouvement dans la 1re seconde (différence moyenne entre images, 0-255)
    mouv, prev = [], None
    for i in range(int(fps)):
        ok, f = cap.read()
        if not ok:
            break
        g = cv2.cvtColor(cv2.resize(f, (160, int(160 * h / max(w, 1)))), cv2.COLOR_BGR2GRAY)
        if prev is not None:
            mouv.append(float(np.mean(cv2.absdiff(g, prev))))
        prev = g

    # 3. Images : crochet (0 ; 0,5 ; 1 ; 2 ; 3 s) et planche (12 images régulières)
    def image(t, larg=360):
        cap.set(cv2.CAP_PROP_POS_MSEC, t * 1000)
        ok, f = cap.read()
        if not ok:
            return None
        f = cv2.resize(f, (larg, int(larg * h / max(w, 1))))
        cv2.putText(f, f"{t:.1f}s", (8, 24), cv2.FONT_HERSHEY_SIMPLEX, 0.7, (255, 255, 255), 2)
        return f
    cro = [x for x in (image(t) for t in (0, 0.5, 1, 2, 3) if t < duree) if x is not None]
    if cro:
        cv2.imwrite(f"{out}/crochet.jpg", np.hstack(cro))
    pl = [x for x in (image(duree * (k + 0.5) / 12, 240) for k in range(12)) if x is not None]
    if pl:
        lignes = [np.hstack(pl[i:i + 6]) for i in range(0, len(pl) - len(pl) % 6 or len(pl), 6) if len(pl[i:i + 6]) == 6]
        cv2.imwrite(f"{out}/planche.jpg", np.vstack(lignes) if lignes else np.hstack(pl))

    # 4. Son
    son = {}
    wav = f"{out}/_son.wav"
    subprocess.run(["ffmpeg", "-loglevel", "error", "-y", "-i", src, "-vn", "-ac", "1", "-ar", "22050", wav])
    if os.path.exists(wav) and os.path.getsize(wav) > 1000:
        import librosa
        y, sr = librosa.load(wav, sr=22050)
        tempo, beats = librosa.beat.beat_track(y=y, sr=sr)
        bt = librosa.frames_to_time(beats, sr=sr)
        sur_temps = sum(1 for c in coupes if len(bt) and np.min(np.abs(bt - c)) < 0.08)
        S = np.abs(librosa.stft(y, n_fft=2048, hop_length=512))
        fr = librosa.fft_frequencies(sr=sr, n_fft=2048)
        graves = S[fr < 120].sum(0)
        tg = librosa.frames_to_time(np.arange(len(graves)), sr=sr, hop_length=512)
        # drop : plus gros rapport (graves 0,5 s après) / (graves 0,5 s avant)
        k = int(0.5 * sr / 512); best, tdrop = 0, None
        for i in range(k, len(graves) - k):
            r = graves[i:i + k].mean() / (graves[i - k:i].mean() + 1e-6)
            if r > best:
                best, tdrop = r, float(tg[i])
        rms = librosa.feature.rms(y=y, hop_length=sr)[0]
        sil = re.findall(r"silence_start: ([\d.]+)|silence_end: ([\d.]+)",
                         sh(["ffmpeg", "-hide_banner", "-i", wav, "-af", "silencedetect=n=-38dB:d=0.3", "-f", "null", "-"]))
        son = {"tempo_bpm": round(float(np.atleast_1d(tempo)[0]), 1), "nb_temps": int(len(bt)),
               "coupes_sur_un_temps": f"{sur_temps}/{len(coupes)}",
               "drop_s": round(tdrop, 2) if tdrop and best > 3 else None, "force_drop": round(float(best), 1),
               "volume_par_seconde": [round(float(v), 3) for v in rms],
               "silences": [float(a or b) for a, b in sil]}
        os.remove(wav)

    r = {"fichier": os.path.basename(src), "duree_s": round(duree, 2), "format": f"{w}x{h}", "ips": round(fps, 2),
         "vertical": h > w, "nb_coupes": len(coupes), "coupes_s": coupes,
         "plan_moyen_s": round(float(plans.mean()), 2) if len(plans) else None,
         "plan_le_plus_long_s": round(float(plans.max()), 2) if len(plans) else None,
         "premiere_coupe_s": coupes[0] if coupes else None, "coupes_par_tranche_5s": rythme,
         "mouvement_1re_seconde": round(float(np.mean(mouv)), 1) if mouv else None, "son": son}
    json.dump(r, open(f"{out}/recette.json", "w"), ensure_ascii=False, indent=1)

    md = [f"# Recette de {r['fichier']}", "",
          f"- Durée {r['duree_s']} s, {r['format']}, {'vertical' if r['vertical'] else 'horizontal'}.",
          f"- {r['nb_coupes']} coupes, un plan dure {r['plan_moyen_s']} s en moyenne (le plus long : {r['plan_le_plus_long_s']} s).",
          f"- Première coupe à {r['premiere_coupe_s']} s. Mouvement dans la 1re seconde : {r['mouvement_1re_seconde']} (0 = image fixe, >15 = très vif).",
          f"- Coupes par tranche de 5 s : {r['coupes_par_tranche_5s']}."]
    if son:
        md += [f"- Tempo {son['tempo_bpm']} BPM ; coupes posées sur un temps : {son['coupes_sur_un_temps']}.",
               f"- Drop : {son['drop_s']} s (force {son['force_drop']}). Silences : {son['silences'][:10]}."]
    md += ["", "À reprendre : la structure (crochet, rythme, place du drop, durée). Jamais les images, la voix ou le montage d'origine."]
    open(f"{out}/recette.md", "w").write("\n".join(md))
    print("\n".join(md))


if __name__ == "__main__":
    main(sys.argv[1], sys.argv[2] if len(sys.argv) > 2 else "analyse")

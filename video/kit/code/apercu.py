"""Aperçu : quelques images d'une scène, sans encoder. usage : apercu.py <nom> t1 t2 ..."""
import json, sys, cv2, numpy as np
import scenes3 as S
nom = sys.argv[1]; ts = [float(x) for x in sys.argv[2:]]
sc = [s for s in json.load(open("plan3.json")) if s["nom"] == nom][0]
voulu = {int(t * S.FPS): t for t in ts}
class Faux:
    def __init__(self, n): self.n = 0
    def ecrire(self, bgra):
        if self.n in voulu:
            bgra = S.post(bgra, self.n)
            cv2.imwrite(f"/tmp/ap_{nom}_{voulu[self.n]}.jpg", cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR), [cv2.IMWRITE_JPEG_QUALITY, 88])
        self.n += 1
        if self.n > max(voulu): raise StopIteration
    def fermer(self): pass
S.Encodeur = Faux
kw = {k: v for k, v in sc.items() if k not in ("nom", "type", "d", "rouge", "glitch")}
S.MODE.update({"rouge": sc.get("rouge", False), "glitch": sc.get("glitch", [])})
try:
    getattr(S, sc["type"])(nom, sc["d"], **kw)
except StopIteration:
    pass
ims = [cv2.resize(cv2.imread(f"/tmp/ap_{nom}_{t}.jpg"), (960, 540)) for t in ts]
while len(ims) % 2: ims.append(np.zeros_like(ims[0]))
rows = [np.hstack(ims[i:i + 2]) for i in range(0, len(ims), 2)]
cv2.imwrite(f"/tmp/ap_{nom}.jpg", np.vstack(rows))

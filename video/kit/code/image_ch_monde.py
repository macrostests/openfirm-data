"""Image pour le commentaire LinkedIn : la Suisse en ligne, le monde bientôt (4:5, 1080x1350)."""
import numpy as np, cv2, cairocffi as cairo, math
import globe2 as G
import scenes3 as S
from globe2 import Camera
W2, H2 = 1080, 1350
# Suisse seule allumée (particules à moins de 2,2° du centre du pays)
import json
nch = sum(int(min(1800, max(3, round(k ** 0.42 * 1.4)))) for lon, lat, k, cc in json.load(open('points.json')) if cc == 'ch')
ecl_ch = np.full(len(G.LUM), 0.07, np.float32); ecl_ch[-nch:] = 1.0
a = G.vers_uint8(G.rendre(Camera(8.2, 46.75, 1.2, f=1500), eclat=ecl_ch, gain=0.42))
b = G.vers_uint8(G.rendre(Camera(-10, 28, 5.0), gain=0.8))
b = S._grad(b)
def crop(im, w, h, cy=0.5):
    H, W = im.shape[:2]; y0 = int(H * cy - h / 2); x0 = (W - w) // 2
    y0 = max(0, min(H - h, y0)); return im[y0:y0 + h, x0:x0 + w]
img = np.zeros((H2, W2, 3), np.uint8); img[:] = S.NUIT[::-1]
img[0:675] = crop(a, 1080, 675, 0.5)
img[675:1350] = crop(b, 1080, 675, 0.5)
bgra = np.ascontiguousarray(cv2.cvtColor(img, cv2.COLOR_BGR2BGRA))
s = cairo.ImageSurface.create_for_data(memoryview(bgra.reshape(-1)), cairo.FORMAT_ARGB32, W2, H2); c = cairo.Context(s)
def tx(t, x, y, z, pol, col, a=1.0):
    c.select_font_face(pol); c.set_font_size(z); c.set_source_rgba(*S.rgb(col, a)); c.move_to(x, y); c.show_text(t)
for y0, couleur in ((0, S.GLACE), (675, S.VERMILLON)):
    g = cairo.LinearGradient(0, y0 + 380, 0, y0 + 675); g.add_color_stop_rgba(0, *S.rgb(S.NUIT, 0)); g.add_color_stop_rgba(1, *S.rgb(S.NUIT, 0.85))
    c.set_source(g); c.rectangle(0, y0, W2, 675); c.fill()
c.set_source_rgba(*S.rgb(S.ACIER, 0.8)); c.rectangle(0, 674, W2, 2); c.fill()
tx("SWITZERLAND", 60, 520, 26, S.MONO, S.GLACE)
tx("Live now.", 60, 600, 72, S.MOY, S.BLANC)
tx("798 979 ACTIVE ENTITIES  ·  COMMERCIAL REGISTER", 60, 645, 18, S.MONO, S.GLACE, 0.8)
tx("THE WORLD", 60, 675 + 520, 26, S.MONO, S.VERMILLON)
tx("Coming soon.", 60, 675 + 600, 72, S.MOY, S.BLANC)
tx("234 COUNTRIES AND TERRITORIES  ·  100 000 000+ COMPANIES", 60, 675 + 645, 18, S.MONO, S.GLACE, 0.8)
logo = cairo.ImageSurface.create_from_png("/home/claude/video-of/logo.png")
sc = 0.26; c.save(); c.translate(W2 - 60 - logo.get_width() * sc, 50); c.scale(sc, sc); c.set_source_surface(logo, 0, 0); c.paint(); c.restore()
s.flush()
cv2.imwrite("OpenFirm Switzerland to World.png", cv2.cvtColor(bgra, cv2.COLOR_BGRA2BGR))
